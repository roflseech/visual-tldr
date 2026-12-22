"""Reads source code without a compiler: what a file declares, what it imports, which words it uses.

C#, Python, JavaScript, TypeScript, C, C++, Rust, Java and Kotlin are read this way. Of other languages only the lines are known (PLAIN).

Comments and the insides of strings are replaced by spaces. So every offset in `code` is the same offset in `text`, and
nothing that is only talked about is taken for code. What an import means is worked out in resolve.py.
"""
import bisect
import collections
import functools
import re
from dataclasses import dataclass, field

ID = r'[^\W\d]\w*'
WORD = re.compile(r'[^\W\d][\w$]*|\$[\w$]+')


# ---------------------------------------------------------------- comments and strings

SLASHES, BLOCK, HASH = r'//[^\n]*', r'/\*.*?(?:\*/|\Z)', r'\#[^\n]*'
PLAIN = r'[^*/]+|\*(?!/)|/(?!\*)'
NESTED = r'/\*(?:' + PLAIN + r'|/\*(?:' + PLAIN + r'|/\*(?:' + PLAIN + r')*\*/)*\*/)*(?:\*/|\Z)'  # Rust and Kotlin let one comment hold another: /* src/**/foo.rs */
DOUBLE, SINGLE = r'"(?:\\.|[^"\\\n])*"', r"'(?:\\.|[^'\\\n])*'"
LONG_DOUBLE, LONG_SINGLE = r'"(?:\\.|[^"\\])*"', r"'(?:\\.|[^'\\])*'"  # may run over several lines
TRIPLE, TRIPLE_SINGLE = r'"""(?:\\.|[^\\])*?(?:"""|\Z)', r"'''(?:\\.|[^\\])*?(?:'''|\Z)"
CHAR = r"'(?:\\(?:[uU]\{?[0-9a-fA-F]+\}?|x[0-9a-fA-F]+|[0-7]{1,3}|.)|[^'\\\n])'"

BRACE_HOLE = re.compile(r'(?<!\{)\{(?!\{)([^{}]+)\}')  # f"…{x}…" and $"…{x}…"
DOLLAR_HOLE = re.compile(r'\$\{([^{}]*)\}|\$([^\W\d]\w*)')


def lexer(*parts):
    return re.compile('|'.join(parts), re.S | re.M)


def spaces(s):
    return ' ' * len(s) if '\n' not in s else re.sub(r'[^\n]', ' ', s)


def hollow(s, holes=None):
    """A string with nothing in it. Its quotes stay, so that one can still see where a string is, and so does code inside it: f"{name}"."""
    out = list(spaces(s))
    out[0], out[-1] = s[0] if s[0] in '"\'`' else ' ', s[-1] if s[-1] in '"\'`' else ' '
    for m in holes.finditer(s) if holes else ():
        a, b = next(m.span(i) for i in range(1, holes.groups + 1) if m.group(i) is not None)
        out[a:b] = re.sub(r'["\'`{}]', ' ', s[a:b])
    return ''.join(out)


def blank_with(lex, comments, holes=None, held=None):
    """Makes the function that blanks a language: `comments` are the beginnings of a comment, `held` says which strings can have code in them.
    Every such function also takes `keep`: then only the comments go, and the strings stay."""
    def strip(m):
        s = m.group()
        if s.startswith(comments):
            return spaces(s)
        return hollow(s, holes if holes and (held is None or held(s)) else None)

    def blank(text, keep=False):
        return lex.sub((lambda m: spaces(m.group()) if m.group().startswith(comments) or is_docstring(m) else m.group()) if keep else strip, text)
    return blank


def is_docstring(m):
    """Whether a string of Python only explains the function, the class or the file that it begins."""
    return m.group().lstrip('rRuU')[:3] in ('"""', "'''") and m.string[max(0, m.start() - 300):m.start()].rstrip()[-1:] in ('', ':')


JS_PARTS = r'(?<!:)//[^\n]*|/\*.*?(?:\*/|\Z)|"(?:\\.|[^"\\\n])*"|(?<![\w$])\'(?:\\.|[^\'\\\n])*\'|`|/'
JS_TOKEN, JS_IN_HOLE = re.compile(JS_PARTS, re.S), re.compile(JS_PARTS + '|[{}]', re.S)
JS_REGEX = re.compile(r'/(?![*/])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\[\n])+/[a-z]*')
JS_TEMPLATE = re.compile(r'\\.|`|\$\{', re.S)
JS_BEFORE_REGEX = re.compile(r'(?:[(,=:\[!&|?{;+\-*%~^<]|=>|\b(?:return|typeof|case|in|of|do|else|void|delete|throw|new|await|yield))\s*\Z')


def blank_js(text, keep=False):
    """JavaScript needs more than a pattern: templates hold code that holds templates, and a slash can begin a regular expression."""
    out, at, pos, holes = [], 0, 0, []  # holes: for each open ${ how many braces are open inside it

    def put(a, b, new):
        nonlocal at
        out.append(text[at:a])
        out.append(text[a:b] if keep and not text.startswith(('//', '/*'), a) else new)
        at = b

    def template(start):
        """Blanks the text of a template up to its end, or up to the next piece of code in it. Its line breaks go as well, since no statement ends there."""
        p = start
        while True:
            m = JS_TEMPLATE.search(text, p)
            if not m:
                put(start, len(text), ' ' * (len(text) - start))
                return len(text)
            if m.group() == '`':
                put(start, m.start(), ' ' * (m.start() - start))
                return m.end()
            if m.group() == '${':
                put(start, m.end(), ' ' * (m.end() - start))
                holes.append(0)
                return m.end()
            p = m.end()

    while True:
        m = (JS_IN_HOLE if holes else JS_TOKEN).search(text, pos)
        if not m:
            break
        s, pos = m.group(), m.end()
        if s == '{':
            holes[-1] += 1
        elif s == '}':
            if holes[-1]:
                holes[-1] -= 1
            else:
                holes.pop()
                put(m.start(), m.end(), ' ')
                pos = template(m.end())
        elif s == '`':
            pos = template(m.end())
        elif s == '/':
            before = text[max(0, m.start() - 12):m.start()]
            r = JS_REGEX.match(text, m.start()) if not before.strip() or JS_BEFORE_REGEX.search(before) else None
            if r:
                put(r.start(), r.end(), '"' + ' ' * (r.end() - r.start() - 2) + '"')  # it stands for a value, like a string
                pos = r.end()
        elif s[0] == '/':
            put(m.start(), m.end(), spaces(s))
        else:
            put(m.start(), m.end(), hollow(s))
    out.append(text[at:])
    return ''.join(out)


SCRIPT = re.compile(r'<script\b[^>]*>(.*?)</script\s*>', re.S | re.I)
FRONT = re.compile(r'\A---\n(.*?)\n---', re.S)


def blank_markup(text, keep=False):
    """Vue, Svelte and Astro: only the scripts are code. The names of components stay where the template uses them: <UserCard …>."""
    out = list(re.sub(r'<!--.*?-->', lambda m: spaces(m.group()), text, flags=re.S) if keep else spaces(text))
    for m in re.finditer(r'</?([A-Z][\w.]*)', text) if not keep else ():
        out[m.start(1):m.end(1)] = m.group(1)
    for m in [*SCRIPT.finditer(text), *FRONT.finditer(text)]:
        out[m.start(1):m.end(1)] = blank_js(m.group(1), keep)
    return ''.join(out)


CPP = lexer(SLASHES, BLOCK, r'\bR"(?P<raw>[^()\s\\]{0,16})\(.*?\)(?P=raw)"', DOUBLE, r"(?<![0-9a-fA-F])" + CHAR)
CSHARP = lexer(SLASHES, BLOCK, r'\$*"""(?:.*?)"""', r'(?:\$@|@\$|@)"(?:[^"]|"")*"', r'\$?' + DOUBLE, CHAR)
PYTHON = lexer(r'\#[^\n]*', r'(?i:\b(?:[rbuft]|[rb][rbft]|[ft]r))?(?:' + '|'.join((TRIPLE, TRIPLE_SINGLE, DOUBLE, SINGLE)) + ')')

SLASH_COMMENTS = ('//', '/*')
blank_cpp = blank_with(CPP, SLASH_COMMENTS)
blank_csharp = blank_with(CSHARP, SLASH_COMMENTS, BRACE_HOLE, lambda s: '$' in s[:3])
blank_python = blank_with(PYTHON, ('#',), BRACE_HOLE, lambda s: re.match(r'(?i)[rb]?[ft]', s))
blank_rust = blank_with(lexer(SLASHES, NESTED, r'\bb?r(?P<raw>\#*)".*?"(?P=raw)', r'b?' + LONG_DOUBLE, CHAR), SLASH_COMMENTS, BRACE_HOLE)
blank_java = blank_with(lexer(SLASHES, BLOCK, TRIPLE, DOUBLE, CHAR), SLASH_COMMENTS)
blank_kotlin = blank_with(lexer(SLASHES, NESTED, r'"""(?:.*?)"""', DOUBLE, CHAR), SLASH_COMMENTS, DOLLAR_HOLE)


# ---------------------------------------------------------------- brackets

def match_brackets(code):
    """{offset of an opening bracket: offset of its closing one}. Code that does not add up, as between #if and #else, costs as little as possible."""
    closing, stack, open_ = {}, [], {'(': 0, '[': 0, '{': 0}
    for m in re.finditer(r'[()\[\]{}]', code):
        c, at = m.group(), m.start()
        if c in open_:
            stack.append((c, at))
            open_[c] += 1
            continue
        want = {')': '(', ']': '[', '}': '{'}[c]
        if not open_[want]:
            continue
        while stack:
            kind, start = stack.pop()
            open_[kind] -= 1
            closing[start] = at
            if kind == want:
                break
    for _, start in stack:
        closing[start] = len(code)
    return closing


# ---------------------------------------------------------------- what a file declares

TYPES = ('class', 'struct', 'interface', 'trait', 'enum', 'record', 'union', 'object', 'impl', 'module')
CALLED = ('function', 'method', 'constructor')


@dataclass
class Decl:
    """Something a file declares: a type, a function, a method, a constant."""
    name: str
    kind: str
    start: int           # where its own line begins, decorators and annotations not counted
    end: int
    owner: str = ''      # the type it belongs to
    body: int = None     # where its body begins; None if it has none
    public: bool = True
    marks: tuple = ()    # its decorators, annotations or attributes
    words: frozenset = frozenset()  # what stands before its name: static, override, abstract, …

    @property
    def full(self):
        return f'{self.owner}.{self.name}' if self.owner else self.name


@dataclass
class Import:
    """One name, or one file, that a file takes from elsewhere."""
    spec: str            # as it is written: './user', 'os.path', 'com.acme.User'
    at: int
    names: tuple = ()    # (name there, name here); ('*', here) is the whole module under a name, ('*', '') opens all its names
    kind: str = 'import'  # 'export' for what is only handed on, 'include', 'mod', …
    end: int = 0


@dataclass
class Rule:
    kind: str
    pattern: object
    where: str = 'any'   # 'top': not inside a type; 'type': only directly inside a type


@dataclass
class Language:
    name: str
    extensions: tuple
    blank: object
    rules: list = field(default_factory=list)
    imports: object = None
    blocks: str = 'braces'          # 'indent': Python
    lines_end: bool = False         # a statement may end with its line
    family: str = ''                # languages whose files can use each other
    branches: object = None
    marks: object = None            # finds the decorators above a declaration
    skip: frozenset = frozenset()   # words that look like the name of a function but are none

    @property
    def plain(self):
        """Whether only the lines of its files are known here."""
        return not self.rules


def rx(pattern, flags=re.M):
    return re.compile(pattern.replace('ID', ID), flags)


BRANCHES = re.compile(r'\b(?:if|for|foreach|while|case|catch|when|elif|except)\b|&&|\|\||\?\?|\s\?\s|\b(?:and|or)\b')
AT_MARKS = re.compile(r'@(?!interface\b)([\w.]+)')
C_WORDS = frozenset('if for while switch return sizeof catch else do defined case throw new delete using alignof decltype static_assert typeof await yield super this function assert when until synchronized try elif foreach lock fixed nameof in is as not and or'.split())

JS_WORDS = r'(?:export\s+)?(?:default\s+)?(?:declare\s+)?'
JS_NAME = r'[^\W\d][\w$]*|\$[\w$]*'
JS_RULES = [
    Rule('type', rx(r'(?<![\w.$])' + JS_WORDS + r'(?:abstract\s+)?(?:const\s+)?(?P<kind>class|interface|enum|namespace|module)\s+(?P<name>' + JS_NAME + r')(?=[\s<{])')),
    Rule('type', rx(r'^[ \t]*' + JS_WORDS + r'(?P<kind>type)\s+(?P<name>' + JS_NAME + r')\s*(?=[<=])'), 'top'),
    Rule('function', rx(r'(?<![\w.$])' + JS_WORDS + r'(?:async\s+)?function\s*\*?\s*(?P<name>' + JS_NAME + r')\s*(?=[<(])'), 'top'),
    Rule('default', rx(r'^[ \t]*export\s+(?P<name>default)\s+(?!(?:async\s+)?function\s*\*?\s*[\w$]|(?:abstract\s+)?class\s+(?!extends\b)[\w$]|interface\b|enum\b|[\w$]+\s*;?[ \t]*$)'), 'top'),
    Rule('value', rx(r'^[ \t]*' + JS_WORDS + r'(?:const|let|var)\s+(?P<name>' + JS_NAME + r')\s*(?=[:=!;,\n])(?!=\s*(?:await\s+)?(?:require|import)\s*\([^()]*\)\s*(?:;|\n|\Z))'), 'top'),
    Rule('assigned', rx(r'^[ \t]*(?:module\.)?(?P<exports>exports)\.(?P<name>' + JS_NAME + r')\s*=(?!=)'), 'top'),
    Rule('assigned', rx(r'^[ \t]*(?P<owner>[\w$]+(?:\.[\w$]+)*?)(?:\.prototype)?\.(?P<name>' + JS_NAME + r')\s*=(?!=)'), 'top'),
    Rule('method', rx(r'^[ \t]*(?:(?:public|private|protected|static|async|get|set|override|readonly|abstract|declare|accessor)\s+|@[\w.]+(?:\([^()]*(?:\([^()]*\)[^()]*)*\))?\s*|\*\s*)*(?P<name>#?(?:' + JS_NAME + r'))\s*\??\s*(?:<[^;{}()]*>)?\s*(?=\()'), 'type'),
    Rule('field', rx(r'^[ \t]*(?:(?:public|private|protected|static|override|readonly|declare)\s+|@[\w.]+(?:\([^()]*\))?\s*)*(?P<name>#?(?:' + JS_NAME + r'))\s*[?!]?(?=\s*[:=;])'), 'type'),
]

PY_RULES = [
    Rule('class', rx(r'^[ \t]*class\s+(?P<name>ID)')),
    Rule('function', rx(r'^[ \t]*(?:async\s+)?def\s+(?P<name>ID)')),
    Rule('value', rx(r'^(?P<name>ID)[ \t]*(?::[^=\n]+)?=(?!=)'), 'top'),
]


RUST_PUB = r'(?:pub(?:\s*\([^)]*\))?\s+)?'
RUST_RULES = [
    Rule('impl', rx(r'^[ \t]*(?:unsafe\s+)?impl\b(?P<rest>[^{;]*)(?=\{)')),
    Rule('function', rx(r'^[ \t]*' + RUST_PUB + r'(?:(?:default|const|async|unsafe|extern(?:\s+"[^"]*")?)\s+)*fn\s+(?P<name>(?:r\#)?ID)')),
    Rule('type', rx(r'^[ \t]*' + RUST_PUB + r'(?:unsafe\s+)?(?:auto\s+)?(?P<kind>struct|enum|union|trait|mod|type)\s+(?P<name>ID)')),
    Rule('value', rx(r'^[ \t]*' + RUST_PUB + r'(?:const|static(?:\s+mut)?)\s+(?!fn\b|unsafe\b|async\b|extern\b)(?P<name>ID)\s*:'), 'top'),
    Rule('macro', rx(r'^[ \t]*macro_rules!\s*(?P<name>ID)')),
]

ANNOTATION = r'@[\w.]+(?:\([^()]*(?:\([^()]*\)[^()]*)*\))?'
JAVA_RULES = [
    Rule('constant', rx(r'^[ \t]*(?P<name>[A-Z][A-Z0-9_]*)\s*(?=\{)'), 'type'),
    Rule('type', rx(r'(?<![\w.])(?P<kind>class|interface|enum|@interface|record(?=\s+\w+\s*[(<]))\s+(?P<name>ID)')),
    Rule('method', rx(r'^[ \t]*(?:(?:' + ANNOTATION + r'|public|protected|private|static|final|abstract|synchronized|native|default|strictfp|<[^;{}()=]*?>)\s+)*(?:(?!new\b|return\b|throw\b)[\w.]+(?:\s*<[^;{}()=]*>)?(?:\s*\[\s*\])*\s+)?(?P<name>ID)\s*(?=\()'), 'type'),
    Rule('value', rx(r'^[ \t]*(?:(?:public|protected|private|final|static)\s+)*static\s+(?:final\s+)?[\w.]+(?:\s*<[^;{}()=]*>)?(?:\s*\[\s*\])*\s+(?P<name>ID)\s*(?==)'), 'type'),
]

KOTLIN_WORDS = r'(?:(?:' + ANNOTATION + r'|public|private|internal|protected|open|override|abstract|final|suspend|inline|operator|infix|tailrec|external|actual|expect|lateinit|const|data|sealed|value|inner|companion|annotation|enum|fun)\s+)*'
KOTLIN_RULES = [
    Rule('constant', rx(r'^[ \t]*(?P<name>[A-Z]\w*)\s*(?:\([^()]*\))?\s*(?=\{)'), 'type'),
    Rule('type', rx(r'^[ \t]*' + KOTLIN_WORDS + r'(?P<kind>class|interface|object|typealias)\b[ \t]*(?P<name>ID)?')),
    Rule('function', rx(r'^[ \t]*' + KOTLIN_WORDS + r'fun\s+(?:<[^>]*>\s+)?(?:(?P<owner>\w[\w.]*(?:<[^>()]*>)?\??)\.)?(?P<name>ID|`[^`\n]+`)\s*(?=\()')),
    Rule('value', rx(r'^[ \t]*' + KOTLIN_WORDS + r'(?:val|var)\s+(?P<name>ID)'), 'top'),
]

CSHARP_ATTR = r'(?:\[[^\[\]]*(?:\[[^\[\]]*\][^\[\]]*)*\]\s*)*'
CSHARP_RULES = [
    Rule('namespace', rx(r'(?<![\w.])namespace\s+(?P<name>[\w.]+)\s*(?=\{)')),
    Rule('type', rx(r'(?<![\w.@])(?P<kind>class|struct|interface|enum|record\s+class|record\s+struct|record)\s+(?P<name>@?ID)(?=[\s<({:;,])')),
    Rule('method', rx(r'^[ \t]*' + CSHARP_ATTR + r'(?:(?:public|private|protected|internal|static|virtual|override|abstract|sealed|async|extern|partial|new|unsafe|readonly|required)\s+)*(?:(?:(?!return\b|throw\b)[\w.]+(?:\s*<[^;{}()=]*>)?|\([^()]*\))[?\[\],\s]*\s+)?(?:\w+(?:<[^<>]*>)?\.)?(?P<name>ID)\s*(?:<[^;{}()=]*>)?\s*(?=\()'), 'type'),
    Rule('property', rx(r'^[ \t]*' + CSHARP_ATTR + r'(?:(?:public|private|protected|internal|static|virtual|override|abstract|sealed|new|readonly|required)\s+)+(?:(?!class\b|struct\b|interface\b|enum\b|record\b)[\w.]+(?:\s*<[^;{}()=]*>)?|\([^()]*\))[?\[\],\s]*\s+(?P<name>ID)\s*(?=\{|=>)'), 'type'),
    Rule('value', rx(r'^[ \t]*' + CSHARP_ATTR + r'(?:(?:public|private|protected|internal|new)\s+)*(?:const|static\s+readonly|readonly\s+static)\s+[\w.]+(?:\s*<[^;{}()=]*>)?[?\[\],\s]*\s+(?P<name>ID)\s*(?==)'), 'type'),
]

CPP_MACRO = r'(?:(?:[A-Z][A-Z0-9_]+(?:\s*\([^()]*\))?|__\w+__\s*\(\([^()]*(?:\([^()]*\)[^()]*)*\)\)|__declspec\s*\([^()]*\)|alignas\s*\([^()]*\)|\[\[[^\]]*\]\])\s+)*'
CPP_RULES = [
    Rule('namespace', rx(r'(?<![\w.])(?:inline\s+)?namespace(?:\s+(?P<name>[\w:]+))?\s*(?=\{)')),
    Rule('namespace', rx(r'\bextern\s+"[^"\n]*"\s*(?=\{)')),
    Rule('type', rx(r'(?<![\w.])(?P<kind>class|struct|union|enum(?:\s+(?:class|struct))?)\s+' + CPP_MACRO + r'(?P<name>(?:\w+::)*\w+)(?:\s*<[^;{}()]*>)?\s*(?:final\s*)?(?::(?!:)[^;{}()]*(?:\([^()]*\)[^;{}()]*)*)?(?=\{)')),
    Rule('typedef', rx(r'(?<![\w.])typedef\s+(?P<kind>struct|union|enum)\b(?:\s+\w+)?\s*(?=\{)')),
    Rule('type', rx(r'^[ \t]*(?:template\s*<[^;{}]*>\s*)?(?P<kind>using)\s+(?P<name>ID)\s*=')),
    Rule('macro', rx(r'^[ \t]*\#[ \t]*define[ \t]+(?P<name>ID)')),
    Rule('function', rx(r'^[ \t]*(?:[A-Za-z_][\w:<>,*&\[\] \t]*[ \t*&>])?(?P<owner>(?:\w+(?:<[^<>;{}()\n]*>)?::)*)(?P<name>~?ID|operator\s*(?:\(\)|[^\s\w(]+|\w+))\s*(?=\()')),
]



# ---------------------------------------------------------------- imports, as they are written

def quoted(src, at):
    """The text of the string whose opening quote stands at this offset."""
    q = src.text[at:at + 1]
    end = src.code.find(q, at + 1)
    return src.text[at + 1:end] if q in ('"', "'", '`') and end > 0 else ''


def split_names(text, sign=r'\s+as\s+'):
    """"a, type b as c" → (('a', 'a'), ('b', 'c'))"""
    out = []
    for part in text.split(','):
        part = re.sub(r'^\s*(?:type|typeof)\s+(?!as\b)', '', part).strip()
        if part:
            there, *here = re.split(sign, part)
            out.append((there.strip(), (here[0] if here else there).strip()))
    return tuple(out)


JS_FROM = re.compile(r'(?<![\w.$])(import|export)\b\s*(?P<what>(?:(?:type|typeof|defer|source)\s+(?!from\b))?(?:[\w$]+\s*(?:,\s*)?)?(?:\{[^{}]*\}|\*(?:\s*as\s+[\w$]+)?)?)\s*\bfrom\s*(?P<q>["\'])')
JS_BARE = re.compile(r'(?<![\w.$])import\s*(?P<q>["\'])')
JS_REQUIRE = re.compile(r'(?<![\w.$])(?:require|import)\s*\(\s*(?P<q>["\'`])[^"\'`]*["\'`](?:\s*\)(?P<after>\.[\w$]+)?)?')
JS_TAKES = re.compile(r'(?:const|let|var|import|,)\s+(?P<what>\{[^{}]*\}|[\w$]+)\s*=\s*\(?\s*(?:await\s+)?\Z')  # what stands before a require


def js_imports(src):
    code = src.code
    for m in JS_FROM.finditer(code):
        what, names = m.group('what').strip(), []
        what = re.sub(r'^type\s+(?=[\w${*])', '', what)
        for inner in re.findall(r'\{([^}]*)\}', what):
            names += split_names(inner)
        rest = re.sub(r'\{[^}]*\}', '', what)
        for part in rest.split(','):
            star = re.match(r'\s*\*(?:\s*as\s+([\w$]+))?', part)
            if star:
                names.append(('*', star.group(1) or ''))
            elif part.strip():
                names.append(('default', part.strip()))
        end = code.find(m.group('q'), m.end())
        yield Import(quoted(src, m.end() - 1), m.start(), tuple(names), m.group(1), end + 1)
    for m in JS_BARE.finditer(code):
        yield Import(quoted(src, m.end() - 1), m.start(), (), 'import', code.find(m.group('q'), m.end()) + 1)
    for m in JS_REQUIRE.finditer(code):
        takes = JS_TAKES.search(code, max(0, m.start() - 400), m.start())
        what = takes.group('what') if takes else ''
        if what.startswith('{'):
            names = split_names(what[1:-1], r'\s*:\s*')
        else:
            names = ((m.group('after')[1:] if m.group('after') else '*', what),) if what else ()
        yield Import(quoted(src, m.start('q')), takes.start() if takes else m.start(), names, 'import', m.end())


PY_FROM = re.compile(r'^[ \t]*from[ \t]+(?P<spec>\.*[ \t]*[\w.]*)[ \t]+import[ \t]+(?:\((?P<many>[^)]*)\)|(?P<names>[^\n;]*(?:\\\n[^\n;]*)*))', re.M)
PY_IMPORT = re.compile(r'^[ \t]*import[ \t]+(?P<names>[\w.]+(?:[ \t]+as[ \t]+\w+)?(?:[ \t]*,[ \t]*[\w.]+(?:[ \t]+as[ \t]+\w+)?)*)', re.M)


def python_imports(src):
    for m in PY_FROM.finditer(src.code):
        listed = (m.group('many') or m.group('names') or '').replace('\\\n', ' ').replace('\n', ' ')
        yield Import(m.group('spec').replace(' ', ''), m.start(), tuple(('*', '') if there == '*' else (there, here) for there, here in split_names(listed)), 'import', m.end())
    for m in PY_IMPORT.finditer(src.code):
        for there, here in split_names(m.group('names')):
            yield Import(there, m.start(), (('*', here),), 'import', m.end())


RUST_USE = re.compile(r'(?<![\w.])(?P<pub>pub(?:\s*\([^)]*\))?\s+)?use\s+(?P<tree>[^;]+);')
RUST_MOD = re.compile(r'^[ \t]*(?:pub(?:\s*\([^)]*\))?\s+)?mod\s+(?P<name>\w+)\s*;', re.M)
RUST_EXTERN = re.compile(r'^[ \t]*(?P<pub>pub\s+)?extern\s+crate\s+(?P<name>\w+)(?:\s+as\s+(?P<here>\w+))?\s*;', re.M)
RUST_PATH = re.compile(r'(?<![\w:.])[a-z_]\w*(?:::\w+)+')  # written out in the code: crate::cart::total(), or grep::searcher::Searcher without any `use`


def rust_tree(text, start=()):
    """a::b::{c::{self, D}, e as f, *} → [(path, name here)]"""
    text = text.strip()
    if not text:
        return
    depth, piece, parts = 0, '', []
    for c in text:
        depth += (c == '{') - (c == '}')
        if c == ',' and not depth:
            parts.append(piece)
            piece = ''
        else:
            piece += c
    for part in filter(str.strip, [*parts, piece]):
        head, brace, inner = part.partition('{')
        steps = [s.strip() for s in head.strip().split('::') if s.strip()]
        if brace:
            yield from rust_tree(inner.rpartition('}')[0], (*start, *steps))
            continue
        last = steps[-1] if steps else ''
        there, _, here = last.partition(' as ')
        path = (*start, *steps[:-1], *([] if there.strip() == 'self' and (start or len(steps) > 1) else [there.strip()]))
        yield path, (here or (path[-1] if path else '')).strip()


def rust_imports(src):
    for m in RUST_MOD.finditer(src.code):
        yield Import(m.group('name'), m.start(), (), 'mod', m.end())
    for m in RUST_EXTERN.finditer(src.code):
        yield Import(m.group('name'), m.start(), ((m.group('name'), m.group('here') or m.group('name')),), 'export' if m.group('pub') else 'use', m.end())
    for m in RUST_USE.finditer(src.code):
        for path, here in rust_tree(re.sub(r'\s+', ' ', m.group('tree'))):
            name = path[-1] if path else ''
            yield Import('::'.join(path[:-1]) if len(path) > 1 else name, m.start(), (('*', '') if name == '*' else (name, here),), 'export' if m.group('pub') else 'use', m.end())
    used = [(m.start(), m.end()) for m in RUST_USE.finditer(src.code)]
    for m in RUST_PATH.finditer(src.code):
        if any(a <= m.start() < b for a, b in used):
            continue
        path = m.group().split('::')
        yield Import('::'.join(path[:-1]), m.start(), ((path[-1], ''),), 'path', m.end())


JVM_IMPORT = re.compile(r'^[ \t]*import\s+(?P<static>static\s+)?(?P<spec>[\w.`]+)(?:\.(?P<star>\*))?(?:\s+as\s+(?P<here>\w+))?', re.M)
JVM_PACKAGE = re.compile(r'^[ \t]*package\s+([\w.`]+)', re.M)


def jvm_imports(src):
    for m in JVM_IMPORT.finditer(src.code):
        spec = m.group('spec').replace('`', '').rstrip('.')
        if m.group('star'):
            yield Import(spec, m.start(), (('*', ''),), 'static' if m.group('static') else 'import', m.end())
        else:
            package, _, name = spec.rpartition('.')
            yield Import(package, m.start(), ((name, m.group('here') or name),), 'static' if m.group('static') else 'import', m.end())


CSHARP_USING = re.compile(r'^[ \t]*(?P<all>global\s+)?using\s+(?P<static>static\s+)?(?:(?P<here>\w+)\s*=\s*)?(?P<spec>[\w.]+)\s*(?:<[^;]*>)?\s*;', re.M)
CSHARP_SPACE = re.compile(r'\bnamespace\s+([\w.]+)\s*([;{])')


def csharp_imports(src):
    for m in CSHARP_USING.finditer(src.code):
        yield Import(m.group('spec'), m.start(), (('*', m.group('here') or ''),), 'global' if m.group('all') else 'static' if m.group('static') else 'import', m.end())


C_INCLUDE = re.compile(r'^[ \t]*\#[ \t]*(?:include|import)[ \t]*(?:(?P<q>")|<(?P<spec>[^>\n]+)>)', re.M)


def c_imports(src):
    for m in C_INCLUDE.finditer(src.code):
        yield Import(quoted(src, m.start('q')) if m.group('q') else m.group('spec'), m.start(), (('*', ''),), 'include' if m.group('q') else 'system', m.end())



# ---------------------------------------------------------------- the languages

JS = dict(rules=JS_RULES, imports=js_imports, lines_end=True, family='js')
LANGUAGES = [
    Language('TypeScript', ('.ts', '.tsx', '.mts', '.cts'), blank_js, **JS),
    Language('JavaScript', ('.js', '.jsx', '.mjs', '.cjs'), blank_js, **JS),
    Language('Vue', ('.vue',), blank_markup, **JS),
    Language('Svelte', ('.svelte',), blank_markup, **JS),
    Language('Astro', ('.astro',), blank_markup, **JS),
    Language('Python', ('.py', '.pyi', '.pyw'), blank_python, PY_RULES, python_imports, 'indent', True, 'python'),
    Language('Rust', ('.rs',), blank_rust, RUST_RULES, rust_imports, 'braces', False, 'rust', marks=re.compile(r'\#\[\s*([\w:]+)')),
    Language('Java', ('.java',), blank_java, JAVA_RULES, jvm_imports, 'braces', False, 'jvm', skip=C_WORDS),
    Language('Kotlin', ('.kt', '.kts'), blank_kotlin, KOTLIN_RULES, jvm_imports, 'braces', True, 'jvm'),
    Language('C#', ('.cs',), blank_csharp, CSHARP_RULES, csharp_imports, 'braces', False, 'csharp', marks=re.compile(r'\[\s*(?:\w+\s*:\s*)?([A-Za-z_][\w.]*)'), skip=C_WORDS),
    Language('C++', ('.cpp', '.cc', '.cxx', '.hpp', '.hh', '.hxx', '.ipp', '.inl', '.cu', '.ino'), blank_cpp, CPP_RULES, c_imports, 'braces', False, 'c', skip=C_WORDS),
    Language('C', ('.c', '.h'), blank_cpp, CPP_RULES, c_imports, 'braces', False, 'c', skip=C_WORDS),
]

# Of these only the lines are known: how many there are, which ones changed, in which folder and when. Nobody here reads their names and links.
PLAIN = [
    ('//', {'Go': '.go', 'PHP': '.php', 'Swift': '.swift', 'Dart': '.dart', 'Scala': '.scala .sc', 'Objective-C': '.m .mm', 'F#': '.fs .fsx', 'Zig': '.zig', 'Solidity': '.sol', 'Groovy': '.groovy'}),
    ('#', {'Ruby': '.rb .rake', 'Elixir': '.ex .exs', 'GDScript': '.gd', 'Perl': '.pl .pm', 'R': '.r', 'Julia': '.jl', 'Nim': '.nim'}),
    ('--', {'Lua': '.lua .luau', 'Haskell': '.hs', 'Elm': '.elm'}), (';', {'Clojure': '.clj .cljs .cljc'}), ('%', {'Erlang': '.erl'}),
]
for sign, some in PLAIN:
    blank_plain = blank_with(lexer(*([SLASHES, BLOCK] if sign == '//' else [re.escape(sign) + r'[^\n]*']), DOUBLE, SINGLE), (sign, '/*'))
    LANGUAGES += [Language(name, tuple(ends.split()), blank_plain) for name, ends in some.items()]
BY_EXTENSION = {e: language for language in LANGUAGES for e in language.extensions}
CODE = tuple(BY_EXTENSION)


def language_of(path):
    name = path.rsplit('/', 1)[-1]
    dot = name.rfind('.')
    return BY_EXTENSION.get(name[dot:].lower()) if dot > 0 else None


# ---------------------------------------------------------------- one file

class Source:
    """One source file. `code` is `text` without comments and strings; everything else is worked out when somebody asks."""

    def __init__(self, path, raw, language=None):
        self.path, self.language = path, language or language_of(path)
        encoding = 'utf-16' if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8-sig'
        self.text = raw.decode(encoding, 'replace').replace('\r\n', '\n').replace('\r', '\n')
        self.bundled = len(self.text) > 3_000_000 or len(self.text) > 20_000 and len(self.text) > 400 * (self.text.count('\n') + 1)  # nobody writes lines like that
        if self.bundled:
            self.language = None

    @functools.cached_property
    def code(self):
        code = self.language.blank(self.text) if self.language else spaces(self.text)
        return without_rust_tests(code) if self.language and self.language.family == 'rust' else code

    @functools.cached_property
    def told(self):
        """The text without its comments; the strings are still there."""
        return self.language.blank(self.text, True) if self.language else self.text

    @functools.cached_property
    def inner_tests(self):
        """The unit tests that a file of Rust holds itself, as code; '' for all others."""
        if not self.language or self.language.family != 'rust' or 'test' not in self.text:
            return ''
        code = self.language.blank(self.text)
        return '\n'.join(code[a:b] for a, b in rust_tests(code))

    @functools.cached_property
    def starts(self):
        return [0] + [m.end() for m in re.finditer('\n', self.text)]

    def line(self, offset):
        return bisect.bisect_right(self.starts, offset)

    @property
    def line_count(self):
        return len(self.starts) - (1 if self.text.endswith('\n') or not self.text else 0)

    @functools.cached_property
    def words(self):
        return collections.Counter(WORD.findall(self.code))

    @functools.cached_property
    def all_words(self):
        """Every word in the file, comments and strings included: a cheap way to skip files that cannot matter."""
        return frozenset(WORD.findall(self.text))

    @functools.cached_property
    def shape(self):
        """The code as its brackets see it: of #if … #else … #endif only the first way, or a function would open twice and close once."""
        return first_branch(self.code) if self.language and self.language.family in ('c', 'csharp') else self.code

    @functools.cached_property
    def closing(self):
        return match_brackets(self.shape)

    @functools.cached_property
    def braces(self):
        """Where the braces open, and for each the one around it (by its place in the list, or -1)."""
        opens = sorted(a for a in self.closing if self.shape[a] == '{')
        around, stack = [], []
        for i, a in enumerate(opens):
            while stack and self.closing[opens[stack[-1]]] <= a:
                stack.pop()
            around.append(stack[-1] if stack else -1)
            stack.append(i)
        return opens, around

    def brace_around(self, offset):
        """The offset of the innermost brace that is open here, or None."""
        opens, around = self.braces
        i = bisect.bisect_left(opens, offset) - 1
        while i >= 0 and self.closing[opens[i]] <= offset:
            i = around[i]
        return opens[i] if i >= 0 else None

    @functools.cached_property
    def imports(self):
        return [i for i in self.language.imports(self) if i.spec] if self.language and self.language.imports else []

    @functools.cached_property
    def space(self):
        """The namespace or package that the file says it belongs to."""
        pattern = {'jvm': JVM_PACKAGE, 'csharp': CSHARP_SPACE}.get(self.language.family if self.language else '')
        m = pattern.search(self.code) if pattern else None
        return m.group(1).replace('`', '') if m else ''

    @functools.cached_property
    def decls(self):
        if not self.language or not self.language.rules:
            return []
        return in_braces(self) if self.language.blocks == 'braces' else in_lines(self)

    @functools.cached_property
    def top(self):
        """What the file declares for others: {name: declaration}, without the members of its types."""
        out = {}
        for d in self.decls:
            if not d.owner or d.kind not in (*CALLED, 'property', 'value'):
                out.setdefault(d.name, d)
        return out

    @functools.cached_property
    def given_names(self):
        """Words that this file uses as the name of a field, a variable or a parameter: there they are no mention of a type."""
        return {m.group(2) for m in GIVEN.finditer(self.code) if m.group(1) not in NO_TYPE}

    def signature(self, d):
        """How a declaration begins, on one line: its name with parameters and result, without its body."""
        stop = d.body if d.body is not None else d.end
        if self.language.blocks == 'indent' and d.body is not None:
            stop = d.body
        return re.sub(r'\s+', ' ', self.text[d.start:min(stop, d.start + 1200)]).strip().rstrip('{:=;').rstrip()

    def bases(self, d):
        """The types that a class says it is built on."""
        head = self.code[d.start:min(d.body if d.body is not None else d.end, d.start + 1200)]
        family, name = self.language.family, re.escape(d.name.rpartition('.')[2])
        if family == 'python':
            m = re.search(name + r'\s*(?:\[[^\]]*\])?\s*\((.*)\)', head, re.S)
        elif family in ('csharp', 'c') or self.language.name == 'Kotlin':
            m = re.search(name + r'\b[^:{]*(?<!:):(?!:)(.*)', head, re.S)
        else:
            m = re.search(r'\b(?:extends|implements|with)\b(.*)', head, re.S)
        if not m:
            return []
        said = re.sub(r'\([^()]*\)|\bwhere\b.*|\w+\s*=\s*[\w.]+', ' ', m.group(1), flags=re.S)
        while '<' in said and re.search(r'<[^<>]*>', said):
            said = re.sub(r'<[^<>]*>', ' ', said)
        return [w for w in re.findall(r'(?:[\w$]+(?:\.|::))*([^\W\d][\w$]*)', re.sub(r'\[[^\[\]]*\]', ' ', said)) if w not in ('extends', 'implements', 'with', 'public', 'private', 'protected', 'virtual', 'object', 'by')]

    def branches(self, d):
        return len(BRANCHES.findall(self.code, d.body if d.body is not None else d.start, d.end))

    def doc(self, d, limit=600):
        """The comment above a declaration, or the string that a Python function begins with."""
        return clean_doc(self, d)[:limit]

    @functools.cached_property
    def about(self):
        """What the file says about itself at its top."""
        m = re.match(r'\s*(?:#![^\n]*\n\s*)?((?:/\*.*?\*/|(?:(?://|#(?!\[|include|define|if|pragma)|--)[^\n]*\n?[ \t]*)+|[rRuU]?""".*?"""|[rRuU]?\'\'\'.*?\'\'\')\s*)', self.text[:6000], re.S)
        said = plain_comment(m.group(1)) if m else ''
        return '' if NOT_ABOUT.search(said[:400]) else said[:600]


NOT_ABOUT = re.compile(r'copyright|licen[sc]e|spdx|eslint|@ts-|prettier|jshint|generated|coding[:=]|noqa|mypy:|pylint|clang-format|vim:|-\*-|istanbul', re.I)
GIVEN = re.compile(r'([\w>\]?*&]+)\s+([^\W\d]\w*)\s*(?=[;={,)]|=>|$)', re.M)
NO_TYPE = frozenset('''abstract and as async await break case catch class const continue default delete do else enum export extends extern final finally fn for from if implements import in instanceof
interface internal is let match mod mut new not null operator or out override package private protected public pub readonly ref return sealed static struct super switch this throw throws trait try type typeof use using
val var virtual void when where while with yield impl dyn def module self'''.split())


def first_branch(code):
    """Blanks what stands between #else (or #elif) and #endif, line by line."""
    if '#' not in code:
        return code
    out, open_ = [], []
    for line in code.split('\n'):
        m = re.match(r'[ \t]*#[ \t]*(if|ifdef|ifndef|elif|elifdef|elifndef|else|endif)\b', line)
        if m:
            how = m.group(1)
            if how.startswith('if'):
                open_.append(False)
            elif how == 'endif':
                open_ and open_.pop()
            elif open_:
                open_[-1] = True
            out.append(spaces(line))
        else:
            out.append(spaces(line) if any(open_) else line)
    return '\n'.join(out)


RUST_TEST = re.compile(r'#\[\s*(?:cfg\(\s*(?:all\(\s*)?test\b[^\]]*|(?:\w+::)*test(?:\([^\]]*\))?)\s*\]')
RUST_ITEM = re.compile(r'\s*(?:pub(?:\s*\([^)]*\))?\s+)?(?:(?:default|async|unsafe|const|extern(?:\s+"[^"]*")?)\s+)*(?:(?P<use>use)|const|mod|fn|struct|enum|union|trait|impl|static|type|macro_rules!)(?!\w)')


def rust_tests(code):
    """Where the tests stand that Rust keeps in the file itself: what follows #[cfg(test)] or #[test], mostly mod tests { … }"""
    out, at, closing = [], 0, {}
    for m in RUST_TEST.finditer(code):
        if m.start() < at:
            continue
        closing, at = closing or match_brackets(code), m.end()
        while True:  # more attributes
            more = re.compile(r'\s*#\[').match(code, at)
            if not more:
                break
            at = closing.get(more.end() - 1, len(code)) + 1
        item = RUST_ITEM.match(code, at)
        while at < len(code):
            sign = re.compile(r'[;,{}()\[\]]').search(code, at)
            c, at = sign.group() if sign else '', sign.end() if sign else len(code)
            if c in ')]}':  # it was the last field of something
                at -= len(c)
                break
            if c in '([{':
                at = closing.get(at - 1, len(code)) + 1
            if c == ';' or c == ',' and not item or c == '{' and not (item and item.group('use')):
                break
        out.append((m.start(), at))
    return out


def without_rust_tests(code):
    """They say nothing about how the program works."""
    for a, b in rust_tests(code):
        code = code[:a] + spaces(code[a:b]) + code[b:]
    return code


# ---------------------------------------------------------------- declarations between braces

BEFORE_TYPE_BRACE = re.compile(r'[:<,|&=(\[?]\s*\Z|\b(?:extends|keyof|is|readonly|asserts)\s+\Z')
GOES_ON = re.compile(r'\s*(?:[.?:+\-*/%&|^<>=,]|\b(?:extends|implements|with|where|throws|instanceof|in|as|satisfies)\b)')
OPEN_END = re.compile(r'(?:[=+\-*/%&|^<,(\[:]|\s\?|=>|\b(?:return|extends|implements|with|where|throws|in|as|new|await|typeof))\s*\Z')


def past_angle(src, at, stop):
    """The offset behind <…>, or None if this "<" opens nothing: generics may hold brackets, defaults and arrows."""
    depth, i, sign = 0, at, re.compile(r'=>|[<>(\[{;]')
    while True:
        m = sign.search(src.shape, i, stop)
        if not m or m.group() == ';':
            return None
        c, i = m.group(), m.end()
        if c in '([{':
            i = src.closing.get(m.start(), stop) + 1
        elif c in '<>':
            depth += 1 if c == '<' else -1
            if not depth:
                return i


def past_type(src, at, stop, signs):
    """Goes over a type that stands at `at` and returns where the first of the wanted signs ("=" or "=>") comes, or None."""
    i, sign = at, re.compile(r'=>|==|[=(\[{<;]')
    while True:
        m = sign.search(src.shape, i, stop)
        if not m or m.group() == ';':
            return None
        c = m.group()
        if c == signs:
            return m.start()
        if c == '<':
            i = past_angle(src, m.start(), stop) or stop
        elif c in '([{':
            i = src.closing.get(m.start(), stop) + 1
        else:
            i = m.end()


NEXT, WRAPPER = re.compile(r'\s*'), re.compile(r'(?:React\.)?[\w$]+\s*(?=[<(])')


def function_at(src, at, stop, deep=0):
    """Where the body of the function begins that stands here: (a) => …, <T,>(a: T): T => …, function () {…}, memo((props) => …). None for other values."""
    code, at = src.shape, re.compile(r'\s*(?:async\b\s*)?').match(src.shape, at, stop).end()
    if re.compile(r'function\b').match(code, at, stop):
        p = code.find('(', at, stop)
        body = find_body(src, src.closing.get(p, stop) + 1, stop)[0] if p > 0 else None
        return body if body is not None else at
    if code[at:at + 1] == '<':
        at = past_angle(src, at, stop)
        if at is None:
            return None
        at = NEXT.match(code, at).end()
    if code[at:at + 1] == '(':
        close = src.closing.get(at, stop)
        after = NEXT.match(code, close + 1).end()
        arrow = after if code.startswith('=>', after) else past_type(src, after, stop, '=>') if code[after:after + 1] == ':' else None
        if arrow is not None and arrow < stop:
            return NEXT.match(code, arrow + 2).end()
        return function_at(src, at + 1, close, deep + 1) if deep < 3 and after >= stop else None
    m = re.compile(r'[\w$]+\s*=>\s*').match(code, at, stop)
    if m:
        return m.end()
    m = WRAPPER.match(code, at, stop) if deep < 3 else None
    if m:
        at = m.end() if code[m.end()] == '(' else past_angle(src, m.end(), stop)
        if at and code[at:at + 1] == '(':
            return function_at(src, at + 1, src.closing.get(at, stop), deep + 1)
    return None


KOTLIN_HEAD = re.compile(r'\s*(?:(?:@\w+|private|protected|internal|public|actual|expect)\s+)*constructor\s*\(')


def goes_on(code, low, at):
    """Whether a statement goes on after the line break at this offset, since its last sign or the next one asks for more."""
    before = code[low:at].rstrip()[-60:]
    return bool(OPEN_END.search(before) or GOES_ON.match(code, at))


def statement_end(src, at, stop):
    """Where a statement without a body ends: at a semicolon, or with its line if the language allows that and nothing goes on."""
    code, i = src.shape, at
    sign = re.compile(r'[(\[{;\n)\]}]')
    while True:
        m = sign.search(code, i, stop)
        if not m:
            return stop
        c, p = m.group(), m.start()
        if c in '([{':
            i = src.closing.get(p, stop) + 1
        elif c in ')]}':
            return p
        elif c == ';':
            return p
        else:
            if src.language.lines_end and not goes_on(code, at, p):
                return p
            i = p + 1


def find_body(src, at, stop):
    """(where the body of a declaration opens, where it ends). Without a body: (None, the end of the statement)."""
    code, i, js = src.shape, at, src.language.family == 'js'
    sign = re.compile(r'[(\[{;\n=]' if src.language.lines_end else r'[(\[{;=]')
    while True:
        m = sign.search(code, i, stop)
        if not m:
            return None, stop
        c, p = m.group(), m.start()
        if c in '([':
            i = src.closing.get(p, stop) + 1
        elif c == '{':
            end = src.closing.get(p, stop)
            if js and (BEFORE_TYPE_BRACE.search(code, max(at, p - 12), p) and not code[max(0, p - 4):p].rstrip().endswith('=>') or re.match(r'[ \t]*\{', code[end + 1:end + 40])):
                i = end + 1  # the brace of a type: function f(): {a: string} {
                continue
            return p, min(end + 1, stop)
        elif c == ';':
            return None, p
        elif c == '=':
            if js:  # the type of a result can have arrows: (): (() => void) {
                i = p + 1
                continue
            if code[p:p + 2] == '=>':
                after = re.compile(r'\s*').match(code, p + 2).end()
                if code[after:after + 1] == '{':
                    return after, min(src.closing.get(after, stop) + 1, stop)
                return after, statement_end(src, after, stop)
            if src.language.name == 'Kotlin':  # fun area() = width * height
                after = re.compile(r'[=\s]*').match(code, p).end()
                return after, statement_end(src, after, stop) if code[after:after + 1] != '{' else min(src.closing.get(after, stop) + 1, stop)
            i = p + 1
        else:
            after = re.compile(r'\s*').match(code, p).end()
            if code[after:after + 1] == '{' or goes_on(code, at, p) or src.language.name == 'Kotlin' and KOTLIN_HEAD.match(code, p):
                i = p + 1
                continue
            return None, p


CPP_AFTER = re.compile(r'\s*(?:(?:const|volatile|override|final|mutable|try|&&?|noexcept|throw|requires|[A-Z][A-Z0-9_]+\b|__\w+__)\s*)*(?:->\s*[^{;=]+)?')


def cpp_body(src, open_paren, stop):
    """The body of a C or C++ function, (None, end) for a prototype, or None if this is no function at all."""
    code, at = src.shape, src.closing.get(open_paren, stop) + 1
    while True:  # noexcept(…), __attribute__((…)), MACRO(…)
        at = CPP_AFTER.match(code, at).end()
        if code[at:at + 1] == '(' and re.search(r'(?:noexcept|throw|requires|__\w+__|[A-Z][A-Z0-9_]+)\s*\Z', code[max(0, at - 40):at]):
            at = src.closing.get(at, stop) + 1
            continue
        break
    c = code[at:at + 1]
    if c == '{':
        return at, min(src.closing.get(at, stop) + 1, stop)
    if c == ':' and code[at + 1:at + 2] != ':':  # a constructor: Name(int a) : a_(a), b_{1} { … }
        i = at + 1
        while True:
            m = re.compile(r'[({;]').search(code, i, stop)
            if not m or m.group() == ';':
                return None
            end = src.closing.get(m.start(), stop)
            if m.group() == '{' and not re.search(r'[\w>]\s*\Z', code[max(0, m.start() - 20):m.start()]):
                return m.start(), min(end + 1, stop)
            i = end + 1
    if c == ';' or c == '=' and re.match(r'=\s*(?:0|default|delete)\s*;', code[at:at + 20]):
        return None, code.find(';', at)
    return None


def in_braces(src):
    """What a file with braces declares: at its top, in its namespaces and in its types, but not what stands inside a function."""
    code, language, js = src.shape, src.language, src.language.family == 'js'
    found = []
    for rule in language.rules:
        for m in rule.pattern.finditer(code):
            at = m.start('name') if 'name' in m.re.groupindex and m.group('name') else m.end()
            found.append((at, m, rule))
    found.sort(key=lambda f: (f[0], f[1].start()))
    whole = main_wrapper(src, found) if js else None
    out, boxes, last = [], [], -1  # boxes: the types and namespaces that are open here, as (declaration, name, body, end)
    for at, m, rule in found:
        while boxes and boxes[-1][3] <= at:
            boxes.pop()
        if at < last:
            continue
        brace, box = src.brace_around(at), boxes[-1] if boxes else None
        if brace != (box[2] if box else whole):
            continue  # inside a function, or in the middle of an expression
        inside = box and box[0] is not None and box[0].kind in TYPES and box[0].kind != 'module'
        if rule.where == 'type' and not inside or rule.where == 'top' and inside:
            continue
        stop = box[3] if box else len(code)
        d = one_decl(src, m, rule, box, stop)
        if d is None:
            continue
        if isinstance(d, tuple):  # a namespace, or an impl: only its inside counts
            boxes.append(d)
            continue
        if out and out[-1].name == d.name and out[-1].start == d.start:
            continue
        out.append(d)
        if d.kind in TYPES and d.body is not None:
            boxes.append((d, d.full, d.body, d.end))
        else:
            last = d.end
    return out


def one_decl(src, m, rule, box, stop):
    code, language, kind, groups = src.shape, src.language, rule.kind, m.groupdict()
    name, start, after = groups.get('name'), first_sign(code, m.start()), m.end()
    owner = (box[1] or '') if box else ''
    if kind in ('namespace', 'impl'):
        body = code.find('{', after)
        if kind == 'impl':
            name = impl_owner(groups['rest'])
        promised = frozenset({'override'} if kind == 'impl' and re.search(r'\bfor\b(?!\s*<)', groups['rest']) else ())  # impl Iterator for Lines: whoever knows the trait calls it
        return (Decl(name, 'impl', start, start, words=promised) if kind == 'impl' else None), name if kind == 'impl' else owner, body, src.closing.get(body, stop)
    if kind == 'typedef':
        body = code.find('{', after - 1)
        end = src.closing.get(body, stop)
        said = re.compile(r'\s*(?:__\w+__\s*\(\(.*?\)\)\s*)?\*?(\w+)[^;]*;').match(code, end + 1)
        return Decl(said.group(1), groups['kind'], start, said.end(), owner, body) if said else None
    if name is None:
        if language.name == 'Kotlin' and groups.get('kind') == 'object':  # companion object { … }: its members belong to the class
            body, end = find_body(src, after, stop)
            return (box[0] if box else None, owner, body, end) if body is not None else None
        return None
    if name in language.skip:
        return None
    if kind == 'constant':  # DOUBLE { … } in an enum: its methods belong to the enum
        return None if box[0].kind != 'enum' else box[0], owner, code.find('{', after), src.closing.get(code.find('{', after), stop)
    head = code[start:m.start('name')]
    said = frozenset(WORD.findall(re.sub(r'\([^()]*\)|\[[^\[\]]*\]', ' ', head)))
    if box and box[0] is not None and box[0].kind == 'impl':
        said |= box[0].words
    if kind == 'type':
        kind = ' '.join((groups.get('kind') or 'type').split())
        kind = {'mod': 'module', 'namespace': 'module', 'type': 'type', 'using': 'type', 'typealias': 'type', 'typedef': 'type', '@interface': 'interface'}.get(kind, kind.split()[0])
        if 'enum' in said:
            kind = 'enum'
        if language.name in ('TypeScript', 'JavaScript') and kind == 'type':
            return Decl(name, kind, start, statement_end(src, after, stop), owner, None, 'export' in said, marks_above(src, start), said)
        if language.name == 'Rust' and kind == 'module' and code[after:after + 40].lstrip()[:1] == ';':
            return None  # mod user; names a file, it does not declare one
        if language.family == 'c' and kind == 'type':
            return Decl(name, kind, start, statement_end(src, after, stop), owner, None, True, (), said)
        body, end = find_body(src, after, stop)
        if language.family == 'csharp' and re.search(r'\bwhere\b[^{;]*\Z', code[max(0, m.start() - 80):m.start()]):
            return None  # where T : class
        d = Decl(name.strip('@[]').rpartition('::')[2], kind, start, end, owner or name.rpartition('::')[0].replace('::', '.'), body, True, marks_above(src, start), said)
    elif kind == 'value':
        end = statement_end(src, after, stop)
        text = code[after:min(end, after + 400)]
        equals = past_type(src, after, end, '=') if language.family == 'js' else None
        body = function_at(src, equals + 1, end) if equals is not None else None
        if body is not None:
            kind = 'function'
        elif language.family == 'js' and re.match(r'\s*(?::[^=;{}]+)?=\s*(?:React\.)?class\b', text):
            kind, body = 'class', code.find('{', after, end)
        d = Decl(name, kind, start, end, owner, body, True, marks_above(src, start), said)
    elif kind == 'default':
        end = statement_end(src, after, stop)
        called, a_class = function_at(src, after, end), re.match(r'(?:abstract\s+)?class\b', code[after:after + 40])
        d = Decl(name, 'class' if a_class else 'function' if called is not None else 'value', start, end, owner, code.find('{', after, end) if a_class else called, True, marks_above(src, start), said)
    elif kind == 'assigned':
        end = statement_end(src, after, stop)
        body = function_at(src, after, end)
        if body is None and groups.get('exports') is None:
            return None  # a.b = 5 declares nothing
        d = Decl(name, 'function' if body is not None else 'value', start, end, (groups.get('owner') or '').replace('module.exports', '').replace('exports', '').removesuffix('.prototype').strip('.'), body, True, (), said)
    elif kind == 'field':
        end = statement_end(src, after, stop)
        equals = past_type(src, after, end, '=')
        body = function_at(src, equals + 1, end) if equals is not None else None
        d = Decl(name, 'method' if body is not None else 'property', start, end, owner, body, True, marks_above(src, start), said)
    elif kind == 'macro':
        end = src.closing.get(code.find('{', after), stop) + 1 if language.family == 'rust' else define_end(code, after)
        d = Decl(name, 'macro', start, end, '', after, True, marks_above(src, start), said)
    elif language.family == 'c':
        d = cpp_function(src, m, head, start, stop, box, owner)
        if d is None:
            return None
    else:
        body, end = find_body(src, after, stop)
        if language.name == 'Java' and box and box[0] is not None and box[0].kind == 'enum' and not head.strip() and name != box[0].name:
            return (box[0], owner, body, end) if body is not None else None  # RED(255) { … }: its methods belong to the enum
        if language.name in ('Java', 'C#') and body is None and code[end:end + 1] not in (';', ''):
            return None
        if kind == 'method' and language.family == 'js' and body is None and code[after:after + 1] == '(' and not code[src.closing.get(after, stop) + 1:end].strip().startswith((':', '')):
            return None
        own = groups.get('owner')
        if own:
            owner = re.sub(r'<.*|\?', '', own).rpartition('.')[2] if language.name == 'Kotlin' else own.replace('::', '.').strip('.')
        if kind == 'function' and owner and not (box and box[0] is not None and box[0].kind == 'module' and not own):
            kind = 'method'
        if kind == 'method' and owner and name == owner.rpartition('.')[2] or name == 'constructor' and language.family == 'js':
            kind = 'constructor'
        d = Decl(name.strip('`').removeprefix('r#'), kind, start, end, owner, body, True, marks_above(src, start), said)
    d.public = is_public(src, d)
    return d


def cpp_function(src, m, head, start, stop, box, owner):
    code, name = src.shape, m.group('name')
    if re.search(r'[=]|\b(?:return|new|delete|throw|case|goto|else|using|typedef|define|include|pragma|if)\b', head) or not head.strip() and not box and not re.match(r'[ \t]*' + ID, code[start:start + 80]):
        return None
    found = cpp_body(src, m.end(), stop)
    if not found or found[1] < 0:
        return None
    body, end = found
    own = m.group('owner').replace('::', '.').strip('.')
    own = re.sub(r'<[^<>]*>', '', own)
    inside = bool(box and box[0] is not None)
    if body is None and not inside:  # a prototype: in a header it is what others use, elsewhere it only repeats
        if not head.strip() or own or not src.path.lower().endswith(('.h', '.hpp', '.hh', '.hxx')):
            return None
    if not head.strip() and not own and not inside and name.isupper():
        return None  # a macro that looks like a function
    owner = own or owner
    last = owner.rpartition('.')[2]
    kind = 'constructor' if last and name.lstrip('~') == last else 'method' if owner and (inside or own) else 'function'
    return Decl(name, kind, start, end + (0 if body is not None else 1), owner, body, True, (), frozenset(WORD.findall(head)))


def define_end(code, at):
    while True:
        end = code.find('\n', at)
        if end < 0:
            return len(code)
        if code[end - 1:end] != '\\':
            return end
        at = end + 1


def first_sign(code, at):
    while at < len(code) and code[at] in ' \t\n':
        at += 1
    return at


def impl_owner(rest):
    """impl<T: Clone> fmt::Display for Wrapper<T> where … → Wrapper"""
    rest = re.split(r'\bwhere\b', rest)[0]
    while re.search(r'<[^<>]*>', rest):
        rest = re.sub(r'<[^<>]*>', '', rest)
    rest = re.split(r'\bfor\b', rest)[-1]
    names = re.findall(r'\w+', rest.replace('dyn ', ' ').replace('mut ', ' '))
    return names[-1] if names else ''


def main_wrapper(src, found):
    """Older JavaScript wraps a whole file into one function. Then what stands in that function is what the file declares."""
    opens, around = src.braces
    if src.imports and any(i.kind == 'export' or re.match(r'import\s*[\w{*"\']', src.code[i.at:i.at + 30]) for i in src.imports) or not re.match(r'[\s;!+(]*(?:function\b|\(|define\s*\(|\$\(|"use strict"|var\b)', src.code[:20000]):
        return None  # a module has a file to itself
    if any(src.brace_around(at) is None and rule.where != 'type' and rule.kind != 'assigned' for at, _, rule in found):
        return None
    big = [a for a, up in zip(opens, around) if up == -1 and src.closing[a] - a > .6 * len(src.code)]
    return big[0] if big else None


# ---------------------------------------------------------------- declarations by indent

def in_lines(src):
    """What a file of Python declares: a declaration goes on as long as its lines stand further right than its first one."""
    code, text_lines = src.code, src.code.split('\n')
    found = sorted(((m.start('name'), m, rule) for rule in src.language.rules for m in rule.pattern.finditer(code)), key=lambda f: f[0])
    out, open_, inside = [], [], bracket_lines(src)
    for at, m, rule in found:
        while open_ and open_[-1].end <= at:
            open_.pop()
        around = open_[-1] if open_ else None
        if around and (around.kind != 'class' or rule.where == 'top'):
            continue
        name, start, kind = m.group('name'), first_sign(code, m.start()), rule.kind
        if kind == 'value':
            end, body = value_end(src, at), None
        else:
            indent, colon = start - src.starts[src.line(start) - 1], header_colon(src, m.end())
            body, last = colon + 1, src.line(colon) - 1
            for i in range(last + 1, len(text_lines)):
                line = text_lines[i]
                if i in inside:
                    last = i
                elif line.strip():
                    if len(line) - len(line.lstrip(' \t')) <= indent:
                        break
                    last = i
            end = src.starts[last] + len(text_lines[last])
        owner = around.full if around else ''
        if kind == 'function' and owner:
            kind = 'constructor' if name == '__init__' else 'method'
        d = Decl(name, kind, start, end, owner, body, True, marks_above(src, start), frozenset(WORD.findall(code[start:m.start('name')])))
        d.public = is_public(src, d)
        out.append(d)
        if body is not None:
            open_.append(d)
    return out


def header_colon(src, at):
    """The colon that ends "def name(…) -> …:", also when it stands lines further down."""
    code, i = src.code, at
    while True:
        m = re.compile(r'[(\[{:\n]').search(code, i)
        if not m:
            return len(code) - 1
        if m.group() == ':' or m.group() == '\n':
            return m.start()
        i = src.closing.get(m.start(), len(code)) + 1


@functools.lru_cache(maxsize=4)
def bracket_lines(src):
    """The lines that go on inside a bracket that an earlier line opened: their indent means nothing."""
    out = set()
    for a, b in src.closing.items():
        first, last = src.line(a), src.line(b)
        if last > first:
            out.update(range(first, last))
    return out


def value_end(src, at):
    code, i = src.code, at
    while True:
        m = re.compile(r'[(\[{\n]').search(code, i)
        if not m:
            return len(code)
        if m.group() == '\n':
            if code[m.start() - 1:m.start()] != '\\':
                return m.start()
            i = m.end()
        else:
            i = src.closing.get(m.start(), len(code)) + 1


# ---------------------------------------------------------------- what stands around a declaration

def marks_above(src, start):
    """The names of the decorators, annotations or attributes that belong to a declaration."""
    pattern = src.language.marks or AT_MARKS
    signs = {'csharp': '[', 'rust': '#['}.get(src.language.family, '@')
    found, n, depth = [], src.line(start) - 2, 0
    own = src.code[src.starts[n + 1]:start + 200].split('\n')[0]
    if own.lstrip().startswith(signs):
        found += pattern.findall(own)
    while n >= 0:
        line = src.code[src.starts[n]:src.starts[n + 1] - 1]
        depth += line.count(')') + line.count(']') - line.count('(') - line.count('[')
        if line.lstrip().startswith(signs):
            found += pattern.findall(line)
        elif depth <= 0 and line.strip() or not line.strip() and not src.text[src.starts[n]:src.starts[n + 1] - 1].strip():
            break
        n -= 1
    return tuple(found)


def is_public(src, d):
    language, words, name = src.language, d.words, d.name
    if language.family == 'js':
        return not ({'private', 'protected'} & words or name.startswith('#')) if d.owner and d.kind != 'function' else 'export' in words or name == 'default' or name in src_exports(src)
    if language.family == 'python':
        return not name.startswith('_') or name.startswith('__') and name.endswith('__')
    if language.name == 'Rust':
        return 'pub' in words or d.kind == 'macro'
    if language.family == 'c':
        return 'static' not in words
    if language.name in ('Java', 'C#'):
        return 'public' in words or 'protected' in words or 'internal' in words
    return 'private' not in words


JS_GIVES = re.compile(r'\bexport\s*(?:type\s*)?\{(?P<list>[^}]*)\}(?!\s*from)|\bmodule\.exports\s*=\s*\{(?P<object>[^{}]*)\}'
                      r'|\bexport\s+default\s+(?:(?:async\s+)?function\s*\*?\s*|(?:abstract\s+)?class\s+)?(?!extends\b|async\b|function\b|class\b|new\b)(?P<default>[^\W\d][\w$]*)|\bmodule\.exports\s*=\s*(?!function\b|class\b|async\b|new\b|require\b)(?P<whole>[^\W\d][\w$]*)')


@functools.lru_cache(maxsize=None)
def src_exports(src):
    """What a JavaScript file hands out under which name: export {a, b as c}, module.exports = {a, b: c}, export default a → {name outside: name in the file}"""
    out = {}
    for m in JS_GIVES.finditer(src.code):
        if m.group('list') is not None:
            out.update((there, here) for here, there in split_names(m.group('list')))
        elif m.group('object') is not None:
            out.update((there, here) for there, here in split_names(m.group('object'), r'\s*:\s*') if re.fullmatch(r'[\w$]+', here))
        else:
            out.setdefault('default', m.group('default') or m.group('whole'))
    return out


FOR_TOOLS = re.compile(r'^.*(?:\beslint-|@ts-\w|\bprettier-ignore|\bbiome-ignore|\boxlint-|\b(?:istanbul|c8|v8) ignore|\bnoqa\b|\btype:\s*ignore|\bpylint:|\bmypy:|\bNOLINT|\bclang-format|\bnoinspection\b|#(?:end)?region\b).*$', re.M)


def plain_comment(raw):
    """The words of a comment, without its signs and tags, and without what it says to a tool."""
    raw = FOR_TOOLS.sub('', raw)
    s = re.sub(r'^[ \t]*(?:///?!?|/\*\*?!?|\*/|\*(?!\*)|#+!?|--+)', ' ', raw, flags=re.M)
    s = re.sub(r'\*/|"""|\'\'\'', ' ', s)
    s = re.sub(r'\{@\w+\s+([^}]*)\}', r'\1', s)
    s = re.split(r'\n\s*(?:@\w+|:param|:return|Args:|Arguments:|Parameters\b|Returns:|Example|```|>>>|# Example|# Panics|# Errors|# Safety)', s)[0]
    s = re.sub(r'</?(?:p|b|i|em|code|pre|summary|remarks|para|br|ul|li)\b[^>]*>', ' ', s)
    s = re.sub(r'<(?:see|seealso|paramref|typeparamref|inheritdoc)\s*(?:cref|name|langword)?="?(?:\w:)?([^"/>]*)"?\s*/?>', lambda m: m.group(1).rpartition('.')[2], s)
    return re.sub(r'\s+', ' ', s).strip()


def clean_doc(src, d):
    if src.language.family == 'python' and d.body is not None:
        m = re.compile(r'\s*[rRuU]?("""|\'\'\'|"|\')').match(src.text, d.body)
        if m:
            end = src.text.find(m.group(1), m.end())
            return plain_comment(src.text[m.end():end]) if end > 0 else ''
    n, lines, depth = src.line(d.start) - 2, [], 0
    while n >= 0:
        line, code = src.text[src.starts[n]:src.starts[n + 1] - 1], src.code[src.starts[n]:src.starts[n + 1] - 1]
        depth += code.count(')') + code.count(']') - code.count('(') - code.count('[')
        if code.strip() and (code.lstrip()[:1] in '@[' or code.lstrip()[:2] == '#[' or depth > 0):
            n -= 1  # a decorator between the comment and its declaration
            continue
        if not line.strip() or code.strip():
            break
        lines.append(line)
        n -= 1
    return plain_comment('\n'.join(reversed(lines)))


def sentence(doc, limit=150):
    """The first sentence of a comment, cut at a word."""
    m = re.match(r'(.{25,}?[.;:])\s', doc)
    s = (m.group(1) if m else doc).rstrip(':;')
    return s if len(s) <= limit else s[:limit - 1].rsplit(' ', 1)[0] + '…'
