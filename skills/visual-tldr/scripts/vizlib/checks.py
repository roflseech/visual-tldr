"""Looks for what a diff does not show by itself: mistakes that people and AI make easily, and that a reader overlooks easily.

Every check prefers to stay silent over crying wolf. What it finds is a place to look at, not a verdict.
"""
import collections
import posixpath
import re
import sys

from .code import given_out, unused
from .common import TEST_PATH, clip, count, git, listing, shown_names, why_aside
from .compare import Part, tight
from .hide import SECRET_FILES, SECRETS, hide_lines
from .languages import CALLED, language_of
from .settings import packages

LOOKED_FOR = ('conflict marks and placeholders, names that are gone but still used, imports that lead nowhere, packages that nobody asked for, secrets, changed signatures with callers that did not change, tests that are gone, switched off or check less, '
              'swallowed errors, switched off warnings, unsafe calls, edited migrations, new code that nobody uses or that exists already, systems that now use each other, debug output, very big files')

NODE = set('assert async_hooks buffer child_process cluster console constants crypto dgram diagnostics_channel dns domain events fs http http2 https inspector module net os path perf_hooks process punycode querystring readline repl stream '
           'string_decoder sys test timers tls trace_events tty url util v8 vm wasi worker_threads zlib bun deno vscode electron'.split())
PY_NAMES = {'yaml': 'pyyaml', 'cv2': 'opencv', 'pil': 'pillow', 'sklearn': 'scikit', 'skimage': 'scikit', 'bs4': 'beautifulsoup', 'crypto': 'pycrypto', 'openssl': 'pyopenssl', 'git': 'gitpython', 'attr': 'attrs', 'serial': 'pyserial', 'usb': 'pyusb', 'mysqldb': 'mysqlclient',
            'zmq': 'pyzmq', 'win32api': 'pywin32', 'win32con': 'pywin32', 'win32gui': 'pywin32', 'pkg_resources': 'setuptools', 'google': 'google', 'flask_sqlalchemy': 'flask-sqlalchemy', 'fitz': 'pymupdf', 'gi': 'pygobject', 'wx': 'wxpython', 'telegram': 'python-telegram-bot'}
PLACEHOLDER = re.compile(r'(?://|\#|/\*|--|<!--)\s*(?:\.{3}|…)\s*(?:the\s+)?(?:existing|rest|remaining|other|previous|unchanged|same|keep|more)\b|(?://|\#|/\*|--|<!--)[^\n]{0,30}\b(?:rest of (?:the |your )?(?:code|file|function|method|class|component|implementation)|existing code|code (?:remains|stays) (?:the same|unchanged)|(?:your|add) (?:code|implementation|logic) here|implementation goes here)\b', re.I)
UNDONE = re.compile(r'\bNotImplementedException\b|\braise NotImplementedError\b|\b(?:todo|unimplemented)!\s*\(|\b(?:throw new \w*Error|fatalError|panic|error|raise|throw \w*Exception)\s*\(\s*["\'`](?:not (?:yet )?implemented|todo\b|implement me)|\bTODO\s*\(\s*["\')]', re.I)
OFF = re.compile(r'\beslint-disable|@ts-(?:ignore|nocheck)\b|\#\s*type:\s*ignore|\#\s*noqa|\#\s*pyright:\s*ignore|\bpylint:\s*disable|\#!?\[allow\(|@SuppressWarnings|@Suppress\(|//\s*NOLINT|\#pragma warning disable|\bbiome-ignore|\boxlint-disable')
ANY = re.compile(r'(?::\s*|\bas\s+|<)any\b(?!\w)')
SKIPPED = re.compile(r'@(?:pytest\.mark\.|unittest\.)?(?:skip|xfail)\b(?!if)|\[\s*Ignore\b|@Disabled\b|@Ignore\b|\#\[ignore|\(\s*Skip\s*=\s*"')  # a skip in the middle of a test mostly depends on the computer it runs on
ONLY = re.compile(r'(?<![\w.$])(?:describe|it|test|context|suite)\.only\s*\(|(?<![\w.$])f(?:describe|it)\s*\(\s*["\'`]')
CHECKS = re.compile(r'(?<![\w$])(?:expect|assert\w*|should|verify|EXPECT_\w+|ASSERT_\w+|REQUIRE\w*|CHECK\w*|Assert\.\w+)\s*[(!.\s]')
STOPS = re.compile(r'^\s*debugger\s*;?\s*$|\bbreakpoint\(\)|\bpdb\.set_trace\(|\bdbg!\s*\(|\bDebugger\.Break\(')
DEBUG = {'js': re.compile(r'\bconsole\.(?:log|debug|dir|table|trace)\s*\('), 'python': re.compile(r'^\s*print\s*\('), 'jvm': re.compile(r'\bSystem\.out\.print|\.printStackTrace\(\s*\)|^\s*println\s*\('),
         'csharp': re.compile(r'\bConsole\.Write(?:Line)?\s*\(|\bDebug\.Log\w*\s*\(')}
EMPTY_CATCH = re.compile(r'\bcatch\b\s*(?:\((?![^(){}]*\b(?:_|ignored?|expected|unused)\b)[^(){}]*\)|[\w\s.:]*)?\s*\{(\s*)\}|\bexcept\b[^:\n]*:([^\S\n]*(?:\n\s*)?)(?:pass|\.\.\.)[ \t]*(?=\n|\Z)')
RISKY = [('certificates are not checked', re.compile(r'\brejectUnauthorized\s*:\s*false|\bverify\s*=\s*False\b|\b[Ii]nsecureSkipVerify\s*:\s*true|NODE_TLS_REJECT_UNAUTHORIZED|CURLOPT_SSL_VERIFY(?:PEER|HOST)\W+(?:false|0)|\bcurl\b[^\n]*\s(?:-k|--insecure)\b|danger_accept_invalid_certs\(true|ssl\._create_unverified_context')),
         ('a command is put together as text and run in a shell', re.compile(r'\bshell\s*=\s*True\b|\bos\.system\s*\(|\b(?:exec|execSync)\s*\(\s*`[^`]*\$\{|\b(?:exec|execSync)\s*\(\s*["\'][^"\']*["\']\s*\+')),
         ('text is run as code', re.compile(r'(?<![\w.$])eval\s*\((?!\s*\))|\bnew\s+Function\s*\(|(?<![\w.])exec\s*\(\s*(?:f["\']|\w+\s*[,)])')),
         ('HTML is put into a page as it is', re.compile(r'\bdangerouslySetInnerHTML\b|\.innerHTML\s*[+]?=(?!=)|\bv-html\s*=|\{@html\b|\|\s*safe\b|\bmark_safe\s*\(')),
         ('data from outside can run code while it is read', re.compile(r'\bpickle\.loads?\s*\(|\byaml\.load\s*\((?![^)]*Safe)|\bBinaryFormatter\b')),
         ('a query is put together as text', re.compile(r'\b(?:execute|executemany|query|raw|queryRawUnsafe|exec)\s*\(\s*(?:f["\']|`[^`]*\$\{|["\'][^"\'\n]*["\']\s*(?:\+|%|\.format\())[^\n]*', re.I)),
         ('every website may call it', re.compile(r'Access-Control-Allow-Origin["\']?\s*[,:=]\s*["\']\*|\ballow_origins\s*=\s*\[\s*["\']\*|\borigin\s*:\s*["\']\*["\']')),
         ('a pipeline with secrets runs code of strangers', re.compile(r'\bpull_request_target\b|\bpermissions\s*:\s*write-all'))]
SQL_WORD = re.compile(r'\b(?:select|insert|update|delete|drop|create|alter)\b', re.I)
DROPS = re.compile(r'\bDROP\s+(?:TABLE|COLUMN|DATABASE|SCHEMA)\b|\bTRUNCATE\s+(?:TABLE\s+)?\w|\b(?:drop_table|remove_column|drop_column|dropTable|dropColumn|DropTable|DropColumn|DeleteModel|RemoveField)\b|\bDELETE\s+FROM\s+\w+\s*;', re.I)
MIGRATIONS = re.compile(r'(^|/)(migrations?|db/migrate|alembic/versions)/', re.I)
LOCKS = {'package.json': ('package-lock.json', 'yarn.lock', 'pnpm-lock.yaml', 'bun.lock', 'bun.lockb', 'npm-shrinkwrap.json'), 'pyproject.toml': ('poetry.lock', 'uv.lock', 'pdm.lock'), 'Pipfile': ('Pipfile.lock',), 'Cargo.toml': ('Cargo.lock',)}
HISTORY = re.compile(r'(^|/)(change_?log|history|changes|release|news|visual-briefs)|upgrad|migrat|breaking', re.I)  # texts that tell what used to be
COMMON = re.compile(r'^(?:main|init|setup|teardown|run|start|stop|handler|handle|default|render|update|create|delete|remove|get|set|load|save|open|close|index|config|props|state|options|test\w*|Test\w*|to_?string|from_?json|to_?json|GET|POST|PUT|PATCH|DELETE|loader|action|meta|metadata|generateMetadata|getServerSideProps|getStaticProps|upgrade|downgrade|execute)$', re.I)


class Findings:
    def __init__(self):
        self.rows = []

    def __call__(self, level, title, text, places=(), kind=''):
        self.rows.append({'level': level, 'title': title, 'text': text, 'places': [list(p) for p in places][:10], **({'kind': kind} if kind else {})})


def spots(files, pattern, keep=lambda f, line: True):
    """[[path, line, line]] of the new lines in which a pattern stands."""
    return [[f.path, n, n] for f in files for n, line in f.new_lines() if pattern.search(line) and keep(f, line)]


def names_of(places, most=5):
    """The names of files, with their folder where two of them are called the same."""
    return listing(list(shown_names(p[0] for p in places).values()), most)


def written_out(f, line):
    """Whether a line of code holds a password or a key itself. In settings a simple one is mostly for a computer at home, so there it has to look like a real one."""
    found = set()
    hide_lines(f.path, [line], found)
    return any(len(x) > 11 and re.search(r'\d', x) and re.search(r'[A-Za-z]', x) if f.type != 'Code' else len(x) > 5 for x in found)


def check(root, s, new, old, files, rows, reach, values, links):
    say, base = Findings(), lambda p: p.rsplit('/', 1)[-1]
    read = [f for f in files if not f.aside and not f.binary]
    code = [f for f in read if f.type in ('Code', 'Templates') and f.state != 'removed' and not new.is_extra(f.path)]
    tests = [f for f in read if f.type == 'Tests']
    in_code = lambda f, n, line: f.after is None or f.after.told[f.after.starts[n - 1]:f.after.starts[n - 1] + len(line)].strip() != ''

    marks = spots([f for f in read if f.type != 'Docs'], re.compile(r'^(?:<{7} |>{7} |={7}$)'))
    if marks:
        say('high', 'Conflict marks left in', names_of(marks), marks)
    holes = spots([f for f in read if f.type in ('Code', 'Templates', 'Tests', 'Styles')], PLACEHOLDER)
    if holes:
        say('high', 'A placeholder instead of code', f'{count(len(holes), "comment")} in {names_of(holes)} {"says" if len(holes) == 1 else "say"} that something belongs there. Look whether code was lost.', holes)
    secret = [(what, [f.path, n, n]) for f in read for n, line in f.new_lines() for what, pattern in SECRETS if pattern.search(line) and not re.search(r'example|dummy|fake|x{6}|0{12}|placeholder|1234567890', line, re.I)]
    if secret:
        say('high', 'Something that looks like a secret', f'{listing(dict.fromkeys(w for w, _ in secret), 4)} in {names_of([p for _, p in secret])}. Once pushed it has to be replaced, even if a later commit removes it.', [p for _, p in secret])
    plain = [[f.path, n, n] for f in read if f.type in ('Code', 'Templates', 'Scripts', 'Settings', 'Data', 'CI', 'Deployment') and not SECRET_FILES.search(f.path) for n, line in f.new_lines() if in_code(f, n, line) and [f.path, n, n] not in [p for _, p in secret] and written_out(f, line)]
    if plain:
        say('mid', f'{count(len(plain), "line")} with a password or a key', f'{names_of(plain)}. This page hides it, but everybody who can read the repository sees it. It mostly belongs into the environment, or into a store for secrets.', plain)
    held = [f for f in files if f.state == 'added' and SECRET_FILES.search(f.path) and not TEST_PATH.search(f.path)]
    if held:
        say('high', 'A file that usually holds secrets', f'{listing([f.path for f in held], 4)} {"is" if len(held) == 1 else "are"} new here. What {"it says" if len(held) == 1 else "they say"} is hidden on this page, but not in the repository.', [[f.path, 1, 1] for f in held if f.hunks])
    kept = [f for f in files if f.state in ('changed', 'renamed') and SECRET_FILES.search(f.path) and not TEST_PATH.search(f.path) and f.added + f.removed]
    if kept:
        say('mid', 'Secrets that live in the repository', f'{listing([f.path for f in kept], 4)} {"was" if len(kept) == 1 else "were"} changed. Everybody who can read the repository can read {"it" if len(kept) == 1 else "them"}; this page shows only the names.', [[f.path, f.first or 1, f.first or 1] for f in kept if f.hunks])

    gone_names(say, reach)
    gone_files(say, root, s, new, files)
    lost_imports(say, new, files, s, root)
    unasked(say, new, files)
    package_changes(say, new, files, values)
    signatures(say, rows, reach)
    check_tests(say, files, tests)

    empty = []
    for f in code:
        fresh = {n for n, _ in f.new_lines()} if f.after else ()
        for m in EMPTY_CATCH.finditer(f.after.code) if fresh else ():
            i = 1 if m.group(1) is not None else 2
            a, b = f.after.line(m.start()), f.after.line(m.end() - 1)
            if fresh & set(range(a, b + 1)) and not f.after.text[m.start(i):m.end(i)].strip():  # a comment inside says why
                empty.append([f.path, a, b])
    if empty:
        say('mid', f'Errors swallowed in {count(len(empty))}', f'{names_of(empty)}: what goes wrong there is neither handled nor told to anybody.', empty)
    risky = collections.defaultdict(list)
    for f in [x for x in read if x.type in ('Code', 'Templates', 'CI', 'Deployment', 'Scripts') and x.state != 'removed' and not new.is_extra(x.path) or x.type == 'CI']:
        for n, line in f.new_lines():
            if in_code(f, n, line):
                for what, pattern in RISKY:
                    if pattern.search(line) and (what != 'a query is put together as text' or SQL_WORD.search(line)):
                        risky[what].append([f.path, n, n])
    if risky:
        say('mid', 'Look twice at these for safety', '; '.join(f'{w} ({names_of(p, 3)})' for w, p in risky.items()) + '.', [p for some in risky.values() for p in some])
    undone = spots(code, UNDONE)
    if undone:
        python = all(p[0].endswith('.py') for p in undone)  # there an abstract method says it this way
        say('low' if python else 'mid', 'Not implemented yet', f'{count(len(undone))} in {names_of(undone)}.', undone)
    databases(say, read)
    circles_of_systems(say, links)
    public_gone(say, new, old, rows)

    stops = spots(code + tests, STOPS, lambda f, line: language_of(f.path))
    if stops:
        say('mid', 'A stop for the debugger was left in', names_of(stops), stops)
    debug = []
    for f in code:
        pattern = DEBUG.get(f.after.language.family) if f.after else None
        if pattern and not (f.before and any(pattern.search(l) for l in f.before.told.split('\n'))) and not re.search(r'(^|/)(cli|cmd|bin|scripts?|tools?|console|logger|logging|debug)([/._-]|$)', f.path, re.I) and not any(p == f.path for p, _, _ in new.starts):
            debug += [[f.path, n, n] for n, line in f.new_lines() if pattern.search(line) and in_code(f, n, line)]
    if debug:
        say('low', f'Output for debugging in {count(len(debug), "new line")}', f'{names_of(debug)}; {"this file" if len({p[0] for p in debug}) == 1 else "these files"} printed nothing before.', debug)
    off = spots(code + tests, OFF)
    before = sum(1 for f in code + tests for l in f.old_lines() if OFF.search(l))
    if len(off) > before:
        say('mid' if len(off) - before >= 6 else 'low', f'Warnings switched off in {count(len(off), "new line")}', f'{names_of(off)}. Each one hides what a checker had to say.', off)
    loose = spots([f for f in code if f.path.endswith(('.ts', '.tsx', '.mts', '.vue', '.svelte'))], ANY, lambda f, line: not re.match(r'\s*(//|\*|/\*)', line))
    was = sum(1 for f in code for l in f.old_lines() if ANY.search(l))
    if len(loose) - was >= 3:
        say('low', f'The type any in {count(len(loose), "new line")}', f'{names_of(loose)}. The compiler checks nothing there.', loose)

    heavy = [r for r in rows if r['kind'] in CALLED and r['state'] != 'removed' and not r.get('same') and r['path'] not in new.tests and (r['branches'][1] >= 20 and r['branches'][1] > (r['branches'][0] or 0) or r['size'] >= 120 and r['branches'][1] >= 8 and r['lines'] >= 30)]
    if heavy:
        heavy.sort(key=lambda r: -r['branches'][1])
        say('low', f'{count(len(heavy), "function")} hard to follow', '; '.join(f"`{r['short']}` {r['size']} lines, {r['branches'][1]} branches" + (f" (was {r['branches'][0]})" if r['branches'][0] is not None and r['branches'][0] != r['branches'][1] else '') for r in heavy[:6]) + '.', [r['places'][0] for r in heavy])
    twice(say, new, rows, files)
    nobody(say, new, rows, files)
    if new.tests:
        of_code = [r for r in rows if r['kind'] in CALLED and r['public'] and not re.fullmatch(r'__\w+__', r['short']) and r['state'] != 'removed' and not r.get('same') and r['lines'] and r['path'] not in new.tests and not new.is_extra(r['path'])]
        bare = [r for r in of_code if not reach.tested_by(r)]
        if len(bare) >= 3:
            bare.sort(key=lambda r: -(r.get('weight') or 0))
            say('low', f'{len(bare)} of {len(of_code)} new or changed public functions are named by no test', listing(dict.fromkeys(f"`{r['short']}`" for r in bare), 8) + '. They may still be tested through others.', [r['places'][0] for r in bare])
    in_docs(say, root, s, new, rows, {(p, name) for p, _, name, _, _ in reach.lost})

    runs = [f for f in read if f.type in ('CI', 'Deployment') or f.path.startswith(('.husky/', '.githooks/'))]
    hooks = [v for v in values if v['path'].endswith('package.json') and v['label'] in ('preinstall', 'install', 'postinstall', 'prepare')]
    if hooks:
        say('mid', 'A script that runs by itself when the packages are installed', '; '.join(f"{v['label']}: {v['after'] if v['after'] is not None else 'gone'}" for v in hooks[:3]), [p for v in hooks for p in v.get('places', ())])
    if runs:
        say('low', f'{count(len(runs), "file")} for pipelines and servers', listing([base(f.path) for f in runs], 6) + '. What stands there runs with other rights than the program itself.', [[f.path, f.first or 1, f.first or 1] for f in runs if f.hunks])
    big = [f for f in files if f.state != 'removed' and (f.size or 0) > 5_000_000]
    if big:
        say('mid' if any(f.size > 50_000_000 for f in big) else 'low', f'{count(len(big), "very big file")}', ', '.join(f'{base(f.path)} ({f.size / 1e6:.0f} MB)' for f in big[:6]) + '. They stay in the history for good.')
    if s.at == 'index':
        rest = {l[3:] for l in (git(root, 'status', '--porcelain', '--untracked-files=no') or '').split('\n') if l[1:2] == 'M'}
        half = [f.path for f in files if f.path in rest]
        if half:
            say('mid', f'{count(len(half), "file")} changed again after staging', listing([base(p) for p in half], 6) + '. This report shows them as they are staged; the newer changes would not be in the commit.')
    return say.rows


# ---------------------------------------------------------------- names, imports, packages

def gone_names(say, reach):
    by = collections.defaultdict(list)
    for p, line, name, home, row in reach.lost:
        by[name, home].append([p, line, line])
    if not by:
        return
    rows = sorted(by.items(), key=lambda x: -len(x[1]))
    say('high', f'{count(len(by), "name")} gone, but still used outside the change', '; '.join(f'`{n}` (was in {home.rsplit("/", 1)[-1]}) in {names_of(places, 3)}' for (n, home), places in rows[:6]) + (f'; and {len(rows) - 6} more' if len(rows) > 6 else '') + '.', [p for _, places in rows for p in places])


def gone_files(say, root, s, new, files):
    """Files that are gone or have moved, while others still name them by their old path: a build script, a page, a scene."""
    there = {'/'.join(p.split('/')[-2:]) for p in new.beside}
    tails = {'/'.join(f.was.split('/')[-2:]): f for f in files if f.state in ('removed', 'renamed') and '/' in f.was and f.was not in new.beside and not f.aside and not f.path.endswith('.meta')}
    tails = {t: f for t, f in tails.items() if t not in there and len(t) > 9 and '.' in t.rsplit('/', 1)[-1]}
    if not tails or len(tails) > 400:
        return
    where = ['--cached'] if s.at == 'index' else [s.at] if s.at else ['--untracked']
    told = git(root, 'grep', '-n', '-o', '-F', '-I', *[x for t in tails for x in ('-e', t)], *where, '--', '.', *(f':(exclude,glob)**/{x}' for x in ('visual-briefs/**', 'node_modules/**', '*.lock', '*.svg', '*.map')), seconds=30) or ''
    hits = collections.defaultdict(list)
    for line in told.split('\n'):
        m = re.fullmatch((re.escape(s.at) + ':' if s.at not in (None, 'index') else '') + r'(.+?):(\d+):(.+)', line)
        if m and not why_aside(m.group(1)) and not HISTORY.search(m.group(1)):
            hits[m.group(3)].append([m.group(1), int(m.group(2)), int(m.group(2))])
    if hits:
        docs = all(re.search(r'\.(md|mdx|rst|adoc|txt)$', p[0]) for some in hits.values() for p in some)
        say('low' if docs else 'mid', f'{count(len(hits), "file")} gone or moved, but still named by the old path', '; '.join(f'`{t}` in {names_of(some, 3)}' for t, some in list(hits.items())[:6]) + '.', [p for some in hits.values() for p in some])


def lost_imports(say, new, files, s, root):
    """Imports in the change that name a file, or a name in it, that is not there."""
    base, nowhere, unknown = new.base, [], []
    there, folders = new.beside, {posixpath.dirname(p) for p in new.beside}
    folders |= {f[:i] for f in folders for i, c in enumerate(f) if c == '/'}
    for f in files:
        if not f.after or f.aside or f.state == 'removed' or f.path not in base.known:
            continue
        family = f.after.language.family
        fresh = {n for n, _ in f.new_lines()}
        for i in f.after.imports if family in ('js', 'python') else ():
            line = f.after.line(i.at)
            if line not in fresh:
                continue
            spec = i.spec.split('?')[0].split('!')[-1]
            if family == 'js':
                if not spec.startswith('.'):
                    continue
                target, path = base.js_file(f.path, spec), posixpath.normpath(posixpath.join(posixpath.dirname(f.path), spec))
                if not target:
                    if path in there or path in folders and any(path + '/index' + e in there for e in ('.json', '.css', '.scss')) or any(p.startswith(path + '.') for p in there if p.startswith(path)) or (root / path).exists() or re.search(r'generated|\bdist\b|\bbuild\b|\$types|\+types|\.wasm$|__', path) or '..' in path:
                        continue
                    nowhere.append((spec, [f.path, line, line]))
                    continue
            else:
                target = base.python_file(f.path, i.spec)
                if not target:
                    head = i.spec.strip('.').split('.')[0]
                    ours = i.spec.startswith('.') or any(posixpath.basename(x) == head and x + '/__init__.py' in there for x in folders)
                    path = i.spec.strip('.').replace('.', '/')
                    if ours and path and not any(x == path or x.endswith('/' + path) for x in folders) and not any(p.rsplit('.', 1)[0].endswith(path) for p in there if posixpath.basename(path) in p) and not re.search(r'version|_ext|generated|_pb2', path):
                        nowhere.append((i.spec, [f.path, line, line]))
                    continue
            words, src = base.source(target).all_words, base.source(target)
            opens = any('*' in [n for n, _ in j.names] or j.kind == 'mod' for j in src.imports) or '__getattr__' in words or not src.language or 'exports' in words and family == 'js'
            for name, _ in i.names:
                if name in ('*', 'default', '') or name in words or opens or target.endswith(('.vue', '.svelte', '.astro', '.d.ts')):
                    continue
                if family == 'python' and (base.python_file(f.path, i.spec + ('' if i.spec.endswith('.') else '.') + name) or posixpath.join(posixpath.dirname(target), name) in folders):
                    continue
                unknown.append((f'{name} from {i.spec}', [f.path, line, line]))
    if nowhere:
        say('high', f'{count(len(nowhere), "import")} of a file that is not there', listing([f'`{x}` in {p[0].rsplit("/", 1)[-1]}' for x, p in nowhere], 6) + '.', [p for _, p in nowhere])
    if unknown:
        say('high', f'{count(len(unknown), "imported name")} that the other file does not have', listing([f'`{x}` in {p[0].rsplit("/", 1)[-1]}' for x, p in unknown], 6) + '.', [p for _, p in unknown])


def unasked(say, new, files):
    """Packages that the new code imports and no list of packages names: made up, forgotten, or there only by luck."""
    base, found, lists = new.base, {}, {}

    def asked(family):
        if family not in lists:
            wanted = {'js': r'(^|/)(package\.json|deno\.jsonc?)$', 'python': r'(^|/)(pyproject\.toml|setup\.(py|cfg)|Pipfile|requirements[^/]*\.(txt|in)|environment\.ya?ml|tox\.ini)$|(^|/)requirements/', 'rust': r'(^|/)Cargo\.toml$'}[family]
            text = {p: (new.try_read(p) or b'').decode('utf-8', 'replace') for p in new.listed if re.search(wanted, p)}
            lists[family] = {k.lower() for p, t in text.items() for k in packages(p, t)} | {k.lower() for k in base.js_packages} if family == 'js' else '\n'.join(text.values()).lower()
        return lists[family]
    standard = getattr(sys, 'stdlib_module_names', None)
    for f in files:
        if not f.after or f.aside or f.state == 'removed' or f.path not in base.known or f.after.language.family not in ('js', 'python', 'rust'):
            continue
        family, fresh = f.after.language.family, {n for n, _ in f.new_lines()}
        for name, (_, at) in base.uses(f.path)[1].items():
            line = f.after.line(at)
            if line not in fresh or not asked(family) or name in found:
                continue
            low = name.lower()
            if family == 'js':
                if not re.fullmatch(r'(?:@[a-z0-9~][\w.-]*/)?[a-z0-9~][\w.-]*', name) or name in NODE or f'@types/{low.lstrip("@").replace("/", "__")}' in asked(family) or low in asked(family) or not re.search(r'\bfrom\s*["\']|\brequire\(|\bimport\b', f.after.text[f.after.starts[line - 1]:][:300]):
                    continue
            elif family == 'python':
                if standard is None or name in standard or low.startswith('_') or any(x in asked(family) for x in (low, low.replace('_', '-'), PY_NAMES.get(low, low))):
                    continue
                above = [l for l in f.after.text[:at].split('\n')[-12:] if l.strip()]
                if re.match(r'\s', f.after.text[f.after.starts[line - 1]:][:1]) and any('TYPE_CHECKING' in l for l in above):
                    continue  # only for the checker of types
                if any(p == f'{low}.py' or p.endswith((f'/{low}.py', f'/{low}/__init__.py')) or p.startswith(f'{low}/') for p in new.beside):
                    continue
            elif low in ('std', 'core', 'alloc', 'test', 'proc_macro', 'self', 'super', 'crate') or re.search(rf'(?<![\w-]){re.escape(low).replace("_", "[-_]")}(?![\w-])', asked(family)) or name[:1].isupper() or name in f.after.top:
                continue
            found[name] = [f.path, line, line]
    if found:
        say('mid', f'{count(len(found), "package")} imported, but named in no list of packages', listing([f'`{n}`' for n in found], 6) + '. Either the entry is missing, or the package came along by chance, or it does not exist.', list(found.values()))


def package_changes(say, new, files, values):
    asked = [v for v in values if v['what'] == 'Package']
    before = {v['name'] for v in asked if v['before'] is not None}
    born = list({v['name']: v for v in asked if v['before'] is None and v['name'] not in before and '/vendor/' not in v['path']}.values())
    if born:
        say('mid' if len(born) < 12 else 'low', f'{count(len(born), "new package")}', listing([f'`{v["name"]}` {v["after"]}' for v in born], 8) + '. Its code runs with yours: is it the one that is meant, who makes it, is it needed?'.replace('Its code runs', 'Their code runs' if len(born) > 1 else 'Its code runs').replace('is it the one that is meant, who makes it, is it needed', 'are they the ones that are meant, who makes them, are they needed' if len(born) > 1 else 'is it the one that is meant, who makes it, is it needed'), [p for v in born for p in v.get('places', ())])
    major = lambda x: (re.search(r'(\d+)(?:\.\d+)?', str(x)) or [None, None])[1]
    jumps = [v for v in asked if v['before'] not in (None, 'any') and v['after'] not in (None, 'any') and major(v['before']) and major(v['after']) and major(v['before']) != major(v['after']) and not re.search(r'[/:]', f"{v['before']}{v['after']}")]
    if jumps:
        say('low', f'{count(len(jumps), "package")} with another major version', listing([f"`{v['name']}` {v['before']} → {v['after']}" for v in {v['name']: v for v in jumps}.values()], 6) + '. A new major version may break what worked.', [p for v in jumps for p in v.get('places', ())])
    changed = {f.path for f in files}
    for path in dict.fromkeys(v['path'] for v in asked):
        folder, name = posixpath.split(path)
        locks = [posixpath.join(d, x) if d else x for x in LOCKS.get(name, ()) for d in dict.fromkeys((folder, ''))]
        there = [x for x in locks if x in new.beside]
        if there and not any(x in changed for x in there):
            say('mid', f'{path} asks for other packages, but {there[0].rsplit("/", 1)[-1]} did not change', 'Whoever installs from the lock file gets the old ones, or an error.', [p for v in asked if v['path'] == path for p in v.get('places', ())][:3])


# ---------------------------------------------------------------- signatures, tests

TYPE_BEFORE_NAME = ('Java', 'C#', 'C', 'C++')  # there a parameter ends with its name; elsewhere it begins with it


def arguments_of(signature, name, language=''):
    """[(name, needed, how it is written)] of the parameters in the first round brackets behind the name; None if there are none to read."""
    at = signature.find('(', signature.find(name) + len(name)) if name in signature else signature.find('(')
    if at < 0:
        return None
    deep, start, parts, text = 0, at + 1, [], signature
    for i in range(at, len(text)):
        c = text[i]
        if c in '([{<' and not (c == '<' and text[i - 1:i] == ' '):
            deep += 1
        elif c in ')]}' or c == '>' and text[i - 1:i] not in ('=', '-', ' '):
            deep -= 1
            if deep <= 0:
                parts.append(text[start:i])
                break
        elif c == ',' and deep == 1:
            parts.append(text[start:i])
            start = i + 1
    else:
        return None
    out = []
    for p in (p.strip() for p in parts):
        if p and p not in ('self', '&self', '&mut self', 'cls', '*', '/', 'void', 'mut self'):
            head = re.sub(r'^(?:@\w+(?:\([^)]*\))?\s*|\[[^\]]*\]\s*|public |private |protected |readonly |final |const |ref |out |in |params |this |mut |vararg |\{|\[|\.\.\.|\*{1,2}|&)+', '', p)
            m = re.search(r'([\w$]+)\s*(?:\[\s*\])?\s*[})\]]*\s*(?:=(?!=).*)?$', head, re.S) if language in TYPE_BEFORE_NAME else re.match(r'([\w$]+)', head)
            out.append((m.group(1) if m else head[:40], not re.search(r'=|\?\s*:|\?$|^\.\.\.|^\*|\bparams\b|\bvararg\b|\|\s*None', p), re.sub(r'\s+', '', p)))
    return out


def signatures(say, rows, reach):
    hard, soft = [], []
    for r in rows:
        if not r.get('signature') or r['state'] in ('added', 'removed') or r['path'] in reach.new.tests:
            continue
        users = reach.users_of(r)
        if not users or r['owner'] and reach.declared[r['short']] > 1:  # several types have a method of this name: who means which is not known
            continue
        a, b = (arguments_of(x, r['short'], r['language']) for x in r['signature'])
        if a is None or b is None:
            continue
        if [x[0] for x in b[:len(a)]] == [x[0] for x in a]:
            more = b[len(a):]
            if any(needed for _, needed, _ in more):
                hard.append((r, users, 'needs ' + listing([f'`{n}`' for n, needed, _ in more if needed], 3) + ' as well'))
            elif [x[2] for x in a] != [x[2] for x in b[:len(a)]] and any(x[1] < y[1] for x, y in zip(a, b)):
                soft.append((r, users, 'needs something that was optional'))
        else:
            lost = [x[0] for x in a if x[0] not in {y[0] for y in b}]
            hard.append((r, users, 'no longer takes ' + listing([f'`{n}`' for n in lost], 3) if lost else 'takes its parameters in another order'))
    for level, some in (('mid', hard), ('low', soft)):
        if some:
            some.sort(key=lambda x: -len(x[1]))
            say(level, f'{count(len(some), "function")} called differently now, with callers that did not change', '; '.join(f"`{r['short']}` {what}, used in {names_of([[p] for p in users], 3)}" for r, users, what in some[:5]) + '.', [[p, line, line] for r, users, _ in some for p, (line, _) in users.items()])


def check_tests(say, files, tests):
    last = lambda n: n.rpartition('.')[2] if ' ' not in n else n
    born = {last(n) for f in files for n in getattr(f, 'cases', {}).get('added', ())}
    gone, fewer = [], []
    for f in tests:
        c = getattr(f, 'cases', None)
        if not c:
            continue
        lost = [n for n in c['removed'] if last(n) not in born]
        if f.state == 'removed':
            gone += [(n, f) for n in lost]
        elif len(lost) > len(c['added']):  # of as many new ones they may be the same under another name
            gone += [(n, f) for n in lost]
        if f.state in ('changed', 'renamed') and len(lost) <= len(c['added']):
            minus, plus = sum(len(CHECKS.findall(l)) for l in f.old_lines()), sum(len(CHECKS.findall(l)) for _, l in f.new_lines())
            if minus - plus >= 3 and plus < minus * .7:
                fewer.append((minus - plus, f))
    if gone:
        where = collections.Counter(f.base for _, f in gone)
        say('mid', f'{count(len(gone), "test")} gone', listing([f'“{clip(n, 60)}”' for n, _ in gone], 5) + ' (' + listing([f'{b} {n}' for b, n in where.most_common()], 4) + ').', [[f.path, f.first or 1, f.first or 1] for f in {f.path: f for _, f in gone}.values() if f.state != 'removed'])
    if fewer:
        say('mid', 'Tests that check less than before', '; '.join(f'{f.base}: {n} fewer checks' for n, f in sorted(fewer, key=lambda x: -x[0])[:5]) + '.', [[f.path, f.first or 1, f.first or 1] for _, f in fewer])
    off = spots(tests, SKIPPED)
    off += [[f.path, f.cases['lines'][n]] * 1 + [f.cases['lines'][n]] for f in tests for n in getattr(f, 'cases', {}).get('off', ()) if [f.path, f.cases['lines'][n], f.cases['lines'][n]] not in off]
    off = [p for i, p in enumerate(off) if p not in off[:i]]
    if off:
        say('mid', f'{count(len(off), "test")} switched off', names_of(off) + '.', off)
    only = spots(tests, ONLY)
    if only:
        say('mid', 'Only some of the tests run', f'{names_of(only)}: “only” keeps all the others of the file from running.', only)


# ---------------------------------------------------------------- databases, systems, what others rely on

def databases(say, files):
    old = [f for f in files if MIGRATIONS.search(f.path) and f.state in ('changed', 'removed') and f.type == 'Database' and re.search(r'\d{3,}|_\d+', f.base)]
    if old:
        say('mid', f'{count(len(old), "existing migration")} changed', listing([f.base for f in old], 4) + '. A database that ran it before will not run it again.', [[f.path, f.first or 1, f.first or 1] for f in old if f.state != 'removed'])
    drops = spots([f for f in files if (MIGRATIONS.search(f.path) or f.end == '.sql') and f.type != 'Tests'], DROPS)
    if drops:
        say('mid', 'Data is deleted', f'{names_of(drops)}: what stands in these tables or columns is gone afterwards.', drops)


def circles_of_systems(say, links):
    pairs = {(l['from'], l['to']): l for l in links if l['state'] != 'gone'}
    both, told = [(l, pairs[l['to'], l['from']]) for l in links if l['state'] == 'new' and (l['to'], l['from']) in pairs], set()
    for l, back in both:
        if {l['from'], l['to']} in told or len(told) > 3:
            continue
        told.add(frozenset((l['from'], l['to'])))
        take = lambda x: f'{x["from"]} takes {listing([f"`{n}`" for n in x["names"]], 3)}'
        say('mid', f'{l["from"]} and {l["to"]} use each other now', f'{take(l)} (new), {take(back)}' + (' (new)' if back['state'] == 'new' else '') + '. Neither can be changed or tested alone any more.', [[*p, p[1]] for p in l['places'][:2] + back['places'][:1]])


def public_gone(say, new, old, rows):
    if not old.base.js_packages and not any(new.packages.values()):
        return
    out = []
    before, after = (given_out(p, []) if p.base.js_packages else set() for p in (old, new))
    now = {r['short'] for r in rows if r['state'] != 'removed'}
    for r in rows:
        if r['state'] not in ('removed', 'renamed') or not r['public'] or r['owner'] or r['path'] in old.tests or old.is_extra(r['path']):
            continue
        name = r['was'] if r['state'] == 'renamed' and r.get('was') else r['name']
        if r['language'] in ('TypeScript', 'JavaScript', 'Vue', 'Svelte', 'Astro'):
            if name in before and name not in after:
                out.append((name, r))
        elif old.library(r['old'][0]) and name not in now and not any(name in new.base.source(p).top for p in new.own if name in new.base.source(p).all_words) and not re.search(r'(^|/)(internal|_\w+)', r['old'][0]):
            out.append((name, r))
    if out:
        say('mid', f'{count(len(out), "public name")} gone', listing([f'`{n}`' for n, _ in out], 8) + '. Whoever uses this package from outside may need ' + ('it.' if len(out) == 1 else 'them.'), [[p[0], p[1], p[2]] for _, r in out for p in r['places'][:1]])


# ---------------------------------------------------------------- new code that is not needed

def pair_names(a, b):
    names = shown_names((a, b))
    return names[a], names[b]


def twice(say, new, rows, files):
    """New functions whose code, or whose telling name, is there already."""
    base = new.base
    born = [r for r in rows if r['state'] == 'added' and r['kind'] in CALLED and r['path'] not in new.tests and not new.is_extra(r['path'])]
    if not born or len(new.own) > 4000:
        return
    fresh = {(r['path'], r['places'][0][1]) for r in born}
    parts = {}
    for r in born:
        src = base.source(r['path'])
        d = next((d for d in src.decls if d.full == r['name'] and src.line(d.start) == r['places'][0][1]), None)
        if d and d.body is not None and r['size'] >= 4 and r['lines'] >= 4:
            parts.setdefault(tight(Part(r['path'], src, d).nameless), []).append(r)
    lengths = sorted({len(k) for k in parts if len(k) >= 120})
    same, named, by_name = [], [], collections.defaultdict(list)
    wanted = {r['short'] for r in born if not r['owner'] and len(r['short']) >= 8 and not COMMON.match(r['short']) and len(re.findall(r'[A-Z]?[a-z]+|[A-Z]+|\d+', r['short'])) > 1}
    for p in new.own:
        if new.is_extra(p) or not lengths and not wanted:
            continue
        src = base.source(p)
        if not lengths and not wanted & src.all_words:
            continue
        for d in src.decls:
            if d.kind not in CALLED or d.body is None or (p, src.line(d.start)) in fresh:
                continue
            if d.name in wanted and not d.owner:
                by_name[d.name].append([p, src.line(d.start), src.line(d.end)])
            if lengths and d.end - d.start >= lengths[0] and src.line(d.end) - src.line(d.start) >= 3:
                key = tight(Part(p, src, d).nameless)
                if len(key) in lengths and key in parts:
                    same += [(r, [p, src.line(d.start), src.line(d.end)], d.full) for r in parts[key]]
    same += [(b, a['places'][0], a['name']) for k, some in parts.items() if len(k) >= 120 for a, b in zip(some, some[1:])]
    if same:
        say('mid', f'{count(len(same), "new function")} with code that is there already', '; '.join(f"`{r['short']}` in {pair_names(r['path'], p[0])[0]} is the same as `{name}` in {pair_names(r['path'], p[0])[1]}" for r, p, name in same[:5]) + '.', [x for r, p, _ in same for x in (r['places'][0], p)])
    told = {r['name'] for r, _, _ in same}
    for r in born:
        hits = by_name.get(r['short'], ()) if r['name'] not in told and not r['owner'] else ()
        hits = [h for h in hits if h[0] != r['path'] and base.source(h[0]).language.family == base.source(r['path']).language.family and not siblings(h[0], r['path'])]
        if 0 < len(hits) <= 3:
            named.append((r, hits))
    if named and len(named) <= 8:
        say('low', f'{count(len(named), "new function")} with a name that is taken', '; '.join(f"`{r['short']}` in {r['path'].rsplit('/', 1)[-1]}, and in {names_of(hits, 3)}" for r, hits in named[:5]) + '. One of them may be enough.', [x for r, hits in named for x in (r['places'][0], hits[0])])


def siblings(a, b):
    """tty_unix.go and tty_windows.go, Button.ios.tsx and Button.android.tsx: the same thing, made for different places."""
    x, y = ([w for w in re.split(r'[_.\-/]', p.rsplit('.', 1)[0]) if w] for p in (a, b))
    return len(x) == len(y) and sum(i != j for i, j in zip(x, y)) == 1 or x[:-1] == y or y[:-1] == x


def nobody(say, new, rows, files):
    """New code that nothing names."""
    own = [f.path for f in files if f.after and f.type == 'Code' and f.state != 'removed' and not f.aside and f.path in new.base.known and f.path not in new.tests]
    born = {(r['path'], r['name']) for r in rows if r['state'] == 'added'}
    if not own or not born:
        return
    out = [x for x in unused(new, None, own, None) if (x['places'][0][0], x['title']) in born]
    for kind, title, text in (('unused', 'that nothing uses', 'Finished later, called in a way that a search for names does not see, or not needed.'), ('testonly', 'that only tests use', 'The program itself never calls it.')):
        some = [x for x in out if x['kind'] == kind]
        if some:
            say('low', f'{count(len(some), "new declaration")} {title}', listing([f"`{x['title']}` in {x['file']}" for x in some], 6) + '. ' + text, [x['places'][0] for x in some])


def in_docs(say, root, s, new, rows, lost):
    """Names that are gone and that the documentation still explains. `lost`: where the code still uses them, although they are gone."""
    now = {r['short'] for r in rows if r['state'] != 'removed'}
    names = sorted({r['old'] and (r['was'] if r['state'] == 'renamed' and r.get('was') else r['short']) for r in rows if r['state'] in ('removed', 'renamed') and r['old'] and r['old'][0] not in new.tests})
    names = [n for n in names if n and n not in now and len(n) > 5 and (re.search(r'[a-z][A-Z]|_', n))][:60]
    if not names:
        return
    where = ['--cached'] if s.at == 'index' else [s.at] if s.at else ['--untracked']
    told = git(root, 'grep', '-n', '-o', '-w', '-F', '-I', *[x for n in names for x in ('-e', n)], *where, '--', '*.md', '*.mdx', '*.rst', '*.adoc', seconds=30) or ''
    hits = collections.defaultdict(list)
    for line in told.split('\n'):
        m = re.fullmatch((re.escape(s.at) + ':' if s.at not in (None, 'index') else '') + r'(.+?):(\d+):(.+)', line)
        if m and not HISTORY.search(m.group(1)) and not any(m.group(3) in new.base.source(p).words for p in new.own if (p, m.group(3)) not in lost):
            hits[m.group(3)].append([m.group(1), int(m.group(2)), int(m.group(2))])
    if hits:
        say('low', 'The docs still explain what is gone', '; '.join(f'`{n}` in {names_of(p, 3)}' for n, p in list(hits.items())[:5]) + '.', [x for p in hits.values() for x in p])
