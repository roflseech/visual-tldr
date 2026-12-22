"""Reads types and their members from C# source, with the attributes that Unity looks at.

Offsets in `code` match offsets in `text`, because comments and strings are replaced by spaces.
"""
import bisect
import collections
import functools
import html
import re

IDENT = re.compile(r'[A-Za-z_]\w*')
LEX = re.compile(
    r'//[^\n]*|/\*.*?\*/|\$*""".*?"""|(?:\$@|@\$|@)"(?:[^"]|"")*"|\$?"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])+\'', re.S)
HOLE = re.compile(r'(?<!\{)\{(?!\{)([^{}]+)\}')
BRACES = re.compile(r'[{}]')
PARENS = re.compile(r'[()]')
TYPE = re.compile(r'(?<![\w.@])(class|struct|interface|enum|record\s+class|record\s+struct|record)\s+(@?[A-Za-z_]\w*)')
NAMESPACE = re.compile(r'\bnamespace\s+([\w.]+)\s*([;{])')
USING = re.compile(r'^[ \t]*(global\s+)?using\s+(?:static\s+)?(?:\w+\s*=\s*)?([\w.]+)\s*;', re.M)
CALLABLE = re.compile(r'([A-Za-z_][\w.]*)\s*(?:<[^()]*>)?\s*\(')
ASSIGN = re.compile(r'(?<![=!<>])=(?![=>])')

# Words that are no names of types, fields or methods.
KEYWORDS = set('''abstract add and as ascending async await base break by case catch checked class const continue default delegate
descending do else enum event explicit extern false file finally fixed for foreach from get global goto group if implicit in init
interface internal into is join let lock nameof namespace new not null on operator or orderby out override params partial private
protected public readonly record ref remove required return scoped sealed select set sizeof stackalloc static struct switch this
throw true try typeof unchecked unmanaged unsafe using virtual volatile when where while with yield'''.split())

def blank(s):
    return ' ' * len(s) if '\n' not in s else re.sub(r'[^\n]', ' ', s)


class CsFile:
    """One source file. Offsets in `code` match offsets in `text`: comments and strings are replaced by spaces."""

    def __init__(self, root, path, raw=None):
        self.path = path
        raw = raw if raw is not None else (root / path).read_bytes()
        encoding = 'utf-16' if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8-sig'
        self.text = raw.decode(encoding, 'replace').replace('\r\n', '\n').replace('\r', '\n')

    @functools.cached_property
    def code(self):
        return LEX.sub(self._strip, self.text)

    def _strip(self, m):
        s = m.group()
        if s[0] in "/'":
            return blank(s)
        start = s.index('"')
        if '$' not in s[:start]:
            return blank(s)
        out = list(blank(s))  # an interpolated string: the code inside its {holes} stays
        for hole in HOLE.finditer(s):
            a, b = hole.span(1)
            out[a:b] = s[a:b].replace('"', ' ')
        return ''.join(out)

    @functools.cached_property
    def starts(self):
        return [0] + [m.end() for m in re.finditer('\n', self.text)]

    def line(self, offset):
        return bisect.bisect_right(self.starts, offset)

    @functools.cached_property
    def braces(self):
        return pairs(self.code, BRACES)

    @functools.cached_property
    def parens(self):
        return pairs(self.code, PARENS)

    @functools.cached_property
    def spaces(self):
        found = []
        for m in NAMESPACE.finditer(self.code):
            end = len(self.code) if m.group(2) == ';' else self.braces.get(m.end() - 1, len(self.code))
            found.append((m.start(), end, m.group(1)))
        return found

    def space_at(self, offset):
        return '.'.join(name for start, end, name in self.spaces if start <= offset < end)

    @functools.cached_property
    def visible(self):
        seen = {''}
        for start, _, _ in self.spaces:
            parts = self.space_at(start).split('.')
            seen.update('.'.join(parts[:i]) for i in range(1, len(parts) + 1))
        seen.update(m.group(2) for m in USING.finditer(self.code))
        return seen

    @functools.cached_property
    def types(self):
        return list(read_types(self, 0, len(self.code)))


def pairs(code, brackets):
    closing, stack = {}, []
    for m in brackets.finditer(code):
        if m.group() in '{(':
            stack.append(m.start())
        elif stack:
            closing[stack.pop()] = m.start()
    for start in stack:
        closing[start] = len(code)
    return closing


class TypePart:
    """One declaration of a type (a partial type has several)."""

    def __init__(self, f, kind, name, head, at, body, end):
        self.file, self.kind, self.name, self.at, self.body, self.end = f, kind.split()[0], name.lstrip('@'), at, body, end
        self.space = f.space_at(at)
        before = f.code[head:at]
        self.first = head + len(before) - len(before.lstrip())
        self.attributes = re.findall(r'\[\s*(?:\w+\s*:\s*)?([A-Za-z_][\w.]*)', before)
        self.modifiers = set(IDENT.findall(re.sub(r'\[[^\]]*\]', ' ', before)))
        self.doc = clean_doc(f.text[head:at])
        header = f.code[at:body if body is not None else end]
        bases = re.split(r'\bwhere\b', header.partition(':')[2])[0]
        while re.search(r'<[^<>]*>|\([^()]*\)', bases):
            bases = re.sub(r'<[^<>]*>|\([^()]*\)', '', bases)
        self.bases = [b.strip().rsplit('.', 1)[-1] for b in bases.split(',') if b.strip()] if self.kind != 'enum' else []


def read_types(f, start, stop):
    """The outermost types between two offsets."""
    code, last = f.code, -1
    for m in TYPE.finditer(code, start, stop):
        if m.start() < last or m.group(2) in KEYWORDS:
            continue
        if code[max(0, m.start() - 80):m.start()].rstrip()[-1:] in (':', ','):
            continue  # a generic constraint: "where T : class"
        position, body = m.end(), None
        while True:
            n = re.compile(r'[{;(]').search(code, position, stop)
            if not n:
                end = stop
                break
            if n.group() == '(':
                position = f.parens.get(n.start(), stop) + 1
                continue
            if n.group() == '{':
                body = n.start()
                end = f.braces.get(body, stop)
            else:
                end = n.start()
            break
        head = max(start, 1 + max(code.rfind(c, 0, m.start()) for c in ';{}'))
        yield TypePart(f, m.group(1), m.group(2), head, m.start(), body, end)
        last = end


def clean_doc(raw):
    lines = [l.strip()[3:].strip() for l in raw.split('\n') if l.strip().startswith('///')]
    s = ' '.join(lines)
    m = re.search(r'<summary>(.*?)</summary>', s, re.S)
    s = m.group(1) if m else s
    s = re.sub(r'<\w+\s+(?:cref|name|langword|href)="(?:\w:)?([^"]*)"\s*/>', lambda m: m.group(1).split('(')[0].rsplit('.', 1)[-1], s)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()


def sentence(doc, limit=150):
    m = re.match(r'(.{25,}?[.;:])\s', doc)
    s = (m.group(1) if m else doc).rstrip(':;')
    return s if len(s) <= limit else s[:limit - 1].rsplit(' ', 1)[0] + '…'


def flat(s):
    """The same text with whatever stands in brackets blanked: a parameter's "= 0" is not the declaration's own "="."""
    out, depth = [], 0
    for ch in s:
        if ch in ')]':
            depth = max(0, depth - 1)
        out.append(ch if not depth or ch == '\n' else ' ')
        if ch in '([':
            depth += 1
    return ''.join(out)


Member = collections.namedtuple('Member', 'owner kind name start end body modifiers attributes explicit')


def read_members(f, part, owner=None):
    """Methods, properties, fields and nested types of one type declaration."""
    if part.body is None or part.kind == 'enum':
        return
    owner = owner or part.name
    code, i, head, stop = f.code, part.body + 1, part.body + 1, part.end
    mark = re.compile(r'[{;(]')
    while True:
        m = mark.search(code, i, stop)
        if not m:
            return
        if m.group() == '(':
            i = f.parens.get(m.start(), stop) + 1
            continue
        header = code[head:m.start()]
        body = m.start() if m.group() == '{' else None
        end = m.start() if body is None else f.braces.get(body, stop)
        left = flat(header).split('=>')[0]
        nested = TYPE.search(left)
        if nested and nested.group(2) not in KEYWORDS:
            for inner in read_types(f, head, min(stop, end + 1)):
                yield Member(owner, 'type', inner.name, inner.first, inner.end, inner.body, inner.modifiers, inner.attributes, False)
                yield from read_members(f, inner, owner + '.' + inner.name)
        else:
            if body is not None and (ASSIGN.search(left) or re.match(r'\s*(?:=(?!=)|[;,).\]])', code[end + 1:end + 40])):
                semicolon = code.find(';', end, stop)  # an initializer: "= new X { … };" or "{ get; } = value;"
                end = semicolon if semicolon >= 0 else end
            member = read_header(header, owner, head, end, body)
            if member:
                yield member
        i = head = end + 1


def read_header(header, owner, head, end, body):
    attributes, rest, offset = [], header, 0
    while True:
        stripped = rest.lstrip()
        offset += len(rest) - len(stripped)
        rest = stripped
        if rest.startswith('#'):
            cut = rest.find('\n') + 1 or len(rest)
        elif rest.startswith('['):
            depth = cut = 0
            for cut, ch in enumerate(rest, 1):
                depth += (ch == '[') - (ch == ']')
                if not depth:
                    break
            attributes += re.findall(r'(?:^\[|,)\s*(?:\w+\s*:\s*)?([A-Za-z_][\w.]*)', re.sub(r'\([^()]*\)', '', rest[:cut]))
        else:
            break
        rest, offset = rest[cut:], offset + cut
    if not rest.strip():
        return None
    left = flat(rest).split('=>')[0]
    equals = ASSIGN.search(left)
    left = left[:equals.start()] if equals else left
    words = IDENT.findall(left)
    modifiers = {w for w in words if w in KEYWORDS}
    start = head + offset
    if 'operator' in modifiers or 'this' in modifiers:
        return Member(owner, 'operator', 'operator', start, end, body, modifiers, attributes, True)
    if not equals:
        for m in CALLABLE.finditer(left):
            name = m.group(1)
            if name in KEYWORDS:
                continue
            short = owner.rsplit('.', 1)[-1]
            kind = 'constructor' if name == short else 'method'
            return Member(owner, kind, name.rsplit('.', 1)[-1], start, end, body, modifiers, attributes, '.' in name)
    if not words:
        return None
    tail = re.findall(r'[A-Za-z_][\w.]*', left)[-1]
    kind = 'property' if body is not None and not equals or '=>' in rest else 'field'
    return Member(owner, kind, tail.rsplit('.', 1)[-1], start, end, body, modifiers, attributes, '.' in tail)
