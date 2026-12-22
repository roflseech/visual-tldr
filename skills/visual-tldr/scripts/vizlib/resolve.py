"""What an import means: which file of the project it names, and who uses what from whom.

Each language says it in its own way - a path, a module, a package, a namespace - but the answer has one form:
this file uses that name, which is declared in that file, at these places.
"""
import bisect
import collections
import functools
import json
import posixpath
import re

from .languages import BY_EXTENSION, Source, language_of, src_exports

JS_ENDS = ('.ts', '.tsx', '.d.ts', '.mts', '.cts', '.js', '.jsx', '.mjs', '.cjs', '.vue', '.svelte', '.astro')
JS_SWAP = {'.js': ('.ts', '.tsx', '.js', '.jsx'), '.jsx': ('.tsx', '.jsx'), '.mjs': ('.mts', '.mjs'), '.cjs': ('.cts', '.cjs')}
MANIFESTS = ('package.json', 'tsconfig.json', 'jsconfig.json', 'Cargo.toml')
WHOLE_NAME = re.compile(r'(?<![\w.$])(?:global::)?([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+)')


Use = collections.namedtuple('Use', 'path name n offsets')  # the file and the name that are used, how often, and where first


def loose_json(text):
    """JSON the way tsconfig files have it: with comments and with a comma too many."""
    text = re.sub(r'("(?:\\.|[^"\\\n])*")|//[^\n]*|/\*.*?\*/', lambda m: m.group(1) or ' ', text, flags=re.S)
    try:
        return json.loads(re.sub(r',(\s*[}\]])', r'\1', text))
    except ValueError:
        return {}


def join(folder, path):
    """A path relative to a folder of the project; None if it leads out of the project."""
    p = posixpath.normpath(posixpath.join(folder, path))
    return None if p.startswith('..') else '' if p == '.' else p


def shared(a, b):
    """How many folders two paths have in common: of two files that fit, the nearer one is meant."""
    n = 0
    for x, y in zip(a.split('/'), b.split('/')):
        if x != y:
            break
        n += 1
    return n


class Codebase:
    """The source files of a project. Files are read when somebody asks for them, and only once."""

    def __init__(self, root, paths, read=None, manifests=None):
        self.root, self.read = root, read or (lambda p: (root / p).read_bytes())
        self.paths = [p for p in paths if language_of(p)]
        self.known = set(self.paths)
        self.manifests = [p for p in (paths if manifests is None else manifests) if p.rsplit('/', 1)[-1] in MANIFESTS]
        self.sources, self.origins = {}, {}

    def source(self, path):
        if path not in self.sources:
            try:
                self.sources[path] = Source(path, self.read(path))
            except (OSError, TypeError):  # deleted, or a link to nowhere
                self.sources[path] = Source(path, b'')
        return self.sources[path]

    def of(self, *families):
        return [self.source(p) for p in self.paths if BY_EXTENSION[self.ending(p)].family in families]

    @staticmethod
    def ending(path):
        return '.' + path.rsplit('.', 1)[-1].lower()

    def text(self, path):
        try:
            return self.read(path).decode('utf-8', 'replace')
        except (OSError, TypeError, AttributeError):
            return ''

    # ------------------------------------------------ who uses what

    @functools.lru_cache(maxsize=None)
    def uses(self, path):
        """(what this file uses from other files of the project, {package from outside: (how often, first offset)})."""
        f = self.source(path)
        if not f.language or not f.language.imports:
            return [], {}
        self.found, self.packages = {}, {}
        getattr(self, 'use_' + f.language.family)(f)
        found, packages = self.found, self.packages
        rows = [Use(target, name, n, tuple(sorted(at))) for (target, name), (n, at) in found.items() if target != path]
        return sorted(rows, key=lambda u: (u.offsets, u.path, u.name)), packages  # in the order of the text, so that the same code always gives the same report

    def add(self, target, name, at, n=1):
        row = self.found.setdefault((target, name), [0, []])
        row[0] += n
        if len(row[1]) < 6:
            row[1].append(at)

    def outside(self, name, at):
        n, first = self.packages.get(name, (0, at))
        self.packages[name] = (n + 1, first)

    def mentions(self, f, names, skip=(), after_dot=()):
        """(name, offset, offset behind it) for each place where one of these names stands by itself, not as .name of something else."""
        wanted = [n for n in names if n in f.words]
        if not wanted:
            return
        spans = sorted(skip)
        starts = [a for a, _ in spans]
        for m in re.finditer(r'(?<![\w$])(?:' + '|'.join(map(re.escape, sorted(wanted, key=len, reverse=True))) + r')(?![\w$])', f.code):
            a = m.start()
            k = bisect.bisect_right(starts, a) - 1
            if k >= 0 and a < spans[k][1] or f.code[a - 1:a] == '.' and f.code[max(0, a - 3):a] != '...' and m.group() not in after_dot:
                continue
            yield m.group(), a, m.end()

    def by_names(self, f, given, spaces_, skip, joint=r'\s*(?:\?\.|\.)\s*([\w$]+)', after_dot=()):
        """Counts the mentions of what was imported: `given` {name here: (file, name there)}, `spaces_` {name here: function(member) → (file, name)}."""
        member, seen = re.compile(joint), collections.Counter()
        for name, a, b in self.mentions(f, [*given, *spaces_], skip, after_dot):
            seen[name] += 1
            if name in given:
                self.add(*given[name], a)
                continue
            m = member.match(f.code, b)
            hit = spaces_[name](m.group(1) if m else None)
            if hit:
                self.add(*hit, a)
        return seen

    def origin(self, path, name, deep=0):
        """Where a name is really declared, when the file it is taken from only hands it on. (path, name), or None if it is not known there."""
        key = (path, name)
        if key in self.origins:
            return self.origins[key]
        self.origins[key] = None  # files that hand on to each other
        f, hit = self.source(path), None
        family = f.language.family if f.language else ''
        own = src_exports(f).get(name, name) if family == 'js' else name  # export {own as name}
        if own in f.top and (family != 'rust' or f.top[own].kind != 'module'):
            hit = (path, own)
        elif f.language and deep < 12:
            follow = {'js': self.js_file, 'python': self.python_file}.get(family)
            if family == 'rust':
                hit = self.rust_origin(f, name, deep)
            for i in f.imports if follow and not hit else ():
                wanted = name if i.kind == 'export' else own
                for there, here in i.names:
                    if here != wanted and not (there == '*' and not here):
                        continue
                    target = follow(path, i.spec)
                    if family == 'python' and there != '*':
                        inner = follow(path, f'{i.spec}.{there}' if i.spec.strip('.') else i.spec + there)
                        if inner and inner != target:
                            hit = (inner, '')
                            break
                    if target and target != path:
                        hit = (target, '') if there == '*' and here else self.origin(target, wanted if there == '*' else there, deep + 1)
                    if hit:
                        break
                if hit:
                    break
            if not hit and family == 'js' and (own != name or name == 'default' and re.search(r'\bmodule\.exports\s*=|\bexport\s+default\b', f.code)):
                hit = (path, '' if own == 'default' else own)  # a value that is no declaration of its own
        self.origins[key] = hit
        return hit

    # ------------------------------------------------ JavaScript and TypeScript

    @functools.cached_property
    def js_packages(self):
        """{name of a package in this project: (its folder, its package.json)}"""
        out = {}
        for p in self.manifests:
            if p.endswith('package.json'):
                data = loose_json(self.text(p))
                if isinstance(data, dict) and isinstance(data.get('name'), str):
                    out.setdefault(data['name'], (posixpath.dirname(p), data))
        return out

    @functools.lru_cache(maxsize=None)
    def js_config(self, folder):
        """The paths that the nearest tsconfig.json gives a name: [(pattern, [targets])], and the folder it counts from."""
        for name in ('tsconfig.json', 'jsconfig.json'):
            path = f'{folder}/{name}' if folder else name
            if path in self.manifests:
                found = self.js_paths(path)
                if found:
                    return found
        return self.js_config(posixpath.dirname(folder)) if folder else ([], None)

    def js_paths(self, path, deep=0):
        data, folder = loose_json(self.text(path)), posixpath.dirname(path)
        options = data.get('compilerOptions') or {} if isinstance(data, dict) else {}
        base = join(folder, options['baseUrl']) if isinstance(options.get('baseUrl'), str) else None
        if isinstance(options.get('paths'), dict):
            return [(k, [join(base if base is not None else folder, t) for t in v if isinstance(t, str)]) for k, v in options['paths'].items() if isinstance(v, list)], base
        if base is not None:
            return [], base
        more = data.get('extends') if isinstance(data, dict) else None
        others = [*(more if isinstance(more, list) else [more]), *[r.get('path') for r in (data.get('references') or []) if isinstance(r, dict)]] if isinstance(data, dict) else []
        for x in others if deep < 5 else ():
            if isinstance(x, str) and x.startswith('.'):
                p = join(folder, x)
                for q in (p, f'{p}.json', f'{p}/tsconfig.json') if p else ():
                    if self.text(q):
                        found = self.js_paths(q, deep + 1)
                        if found:
                            return found
        return None

    def js_try(self, base):
        """The file that a path without its ending stands for."""
        if base is None:
            return None
        end = posixpath.splitext(base)[1]
        for e in JS_SWAP.get(end, ()):
            if base[:-len(end)] + e in self.known:
                return base[:-len(end)] + e
        if base in self.known:
            return base
        for e in JS_ENDS:
            if base + e in self.known:
                return base + e
        for e in JS_ENDS:
            p = f'{base}/index{e}' if base else 'index' + e
            if p in self.known:
                return p
        return None

    @functools.lru_cache(maxsize=None)
    def js_file(self, path, spec):
        folder, spec = posixpath.dirname(path), spec.split('?')[0]
        if spec.startswith('.'):
            return self.js_try(join(folder, spec))
        paths, base = self.js_config(folder)
        for pattern, targets in sorted(paths, key=lambda x: -len(x[0])):
            head, star, tail = pattern.partition('*')
            if spec == pattern or star and spec.startswith(head) and spec.endswith(tail) and len(spec) >= len(head) + len(tail):
                middle = spec[len(head):len(spec) - len(tail)] if star else ''
                for t in targets:
                    hit = self.js_try(t.replace('*', middle)) if t is not None else None
                    if hit:
                        return hit
        if base is not None:
            hit = self.js_try(join(base, spec))
            if hit:
                return hit
        parts = spec.split('/')
        name = '/'.join(parts[:2]) if spec.startswith('@') else parts[0]
        if name in self.js_packages:
            return self.js_entry(name, spec[len(name) + 1:])
        for sign in ('@/', '~/', '~~/', '#/', '$lib/', 'src/', 'app/'):
            if spec.startswith(sign):
                rest, up = spec[len(sign):], folder
                while True:
                    for inside in {'$lib/': ('src/lib',), 'src/': ('src',), 'app/': ('app', 'src/app')}.get(sign, ('src', 'app', '')):
                        hit = self.js_try(join(up, f'{inside}/{rest}' if inside else rest))
                        if hit:
                            return hit
                    if not up:
                        break
                    up = posixpath.dirname(up)
        return None

    def js_entry(self, name, rest):
        """The source behind a package of the same project. Its package.json mostly names what the build makes of it, such as dist/index.js."""
        folder, data = self.js_packages[name]
        named, exports = [], data.get('exports')

        def leaves(x):
            if isinstance(x, str):
                named.append(x)
            for y in x.values() if isinstance(x, dict) else x if isinstance(x, list) else ():
                leaves(y)
        if isinstance(exports, dict) and any(k.startswith('.') for k in exports):
            leaves(exports.get('./' + rest if rest else '.'))
            for k, v in exports.items() if rest and not named else ():
                head, star, tail = k.partition('*')
                if star and ('./' + rest).startswith(head) and ('./' + rest).endswith(tail):
                    leaves(v)
                    named[:] = [x.replace('*', ('./' + rest)[len(head):len('./' + rest) - len(tail)]) for x in named]
        elif not rest:
            leaves(exports)
        if not rest:
            named += [data[k] for k in ('source', 'types', 'typings', 'module', 'main', 'browser') if isinstance(data.get(k), str)]
        for x in named:
            for y in dict.fromkeys((x, re.sub(r'^(\./)?(?:dist|build|lib|out|es|esm|cjs|\.output)/(?:(?:esm|cjs|es|types|src)/)?', 'src/', x), re.sub(r'^(\./)?(?:dist|build|lib|out|es|esm|cjs)/', '', x))):
                hit = self.js_try(join(folder, re.sub(r'\.d\.(ts|mts|cts)$', '', y))) or self.js_try(join(folder, re.sub(r'\.[cm]?js$', '', y)))
                if hit:
                    return hit
        for inside in ('src', '', 'lib', 'source'):
            hit = self.js_try(join(folder, posixpath.join(inside, rest))) if rest or inside or True else None
            if hit:
                return hit
        return self.js_try(join(folder, 'src/main')) if not rest else None

    def js_doors(self, name):
        """Every file through which others get at a package of this project: its main one, and one for each path in its exports."""
        exports = self.js_packages[name][1].get('exports')
        ways = ['', *(k[2:] for k in exports if k.startswith('./') and '*' not in k and not k.endswith(('.json', '.css')))] if isinstance(exports, dict) else ['']
        return [p for p in dict.fromkeys(self.js_entry(name, w) for w in ways) if p]

    def use_js(self, f):
        given, spaces_, skip = {}, {}, [(i.at, i.end) for i in f.imports]
        for i in f.imports:
            target = self.js_file(f.path, i.spec)
            if not target:
                if not i.spec.startswith(('.', '/')) and '${' not in i.spec:
                    self.outside(i.spec.removeprefix('node:').split('/')[0] if not i.spec.startswith('@') else '/'.join(i.spec.split('/')[:2]), i.at)
                continue
            if not i.names:
                self.add(target, '', i.at)
            for there, here in i.names:
                if there == '*':
                    if here and i.kind != 'export':
                        spaces_[here] = lambda member, t=target: (member and self.origin(t, member)) or (t, '')
                    else:
                        self.add(target, '', i.at)
                    continue
                hit = self.origin(target, there) or (target, '')
                if i.kind == 'export' or here not in f.words:
                    self.add(*hit, i.at)
                else:
                    given[here] = hit
        seen = self.by_names(f, given, spaces_, skip)
        for name in given.keys() - seen.keys():  # imported, but not named again: a type in a comment, or one import too many
            self.add(*given[name], next(i.at for i in f.imports if any(h == name for _, h in i.names)))
        for name in spaces_.keys() - seen.keys():
            self.add(*spaces_[name](None), next(i.at for i in f.imports if any(h == name for _, h in i.names)))

    # ------------------------------------------------ Python

    @functools.cached_property
    def python_index(self):
        """{last part of a module's name: [(folders and name, path)]}"""
        out = collections.defaultdict(list)
        for p in self.paths:
            if p.endswith(('.py', '.pyi')):
                parts = p.rsplit('.', 1)[0].split('/')
                if parts[-1] == '__init__':
                    parts = parts[:-1]
                if parts:
                    out[parts[-1]].append((parts, p))
        return out

    @functools.lru_cache(maxsize=None)
    def python_file(self, path, spec):
        dots = len(spec) - len(spec.lstrip('.'))
        if dots:
            folder = path.split('/')[:-1]
            if dots - 1 > len(folder):
                return None
            base = folder[:len(folder) - dots + 1] + [x for x in spec[dots:].split('.') if x]
            joined = '/'.join(base)
            return next((c for c in (joined + '.py', joined + '/__init__.py' if joined else '__init__.py', joined + '.pyi', joined + '/__init__.pyi') if c in self.known), None)
        wanted, fits = spec.split('.'), []
        for parts, p in self.python_index.get(wanted[-1], ()):
            if parts[-len(wanted):] != wanted:
                continue
            above = parts[:-len(wanted)]
            home = '/'.join(above)
            if (home + '/__init__.py' if home else '__init__.py') in self.known and above:
                continue  # its full name is longer
            near = path.startswith(home + '/') if home else True
            if len(wanted) > 1 or near or above[-1:] in (['src'], ['lib'], ['python']) or p.endswith('__init__.py'):
                fits.append((shared(p, path), -len(parts), p))
        return max(fits)[2] if fits else None

    def use_python(self, f):
        given, spaces_, dotted, skip = {}, {}, [], [(i.at, i.end) for i in f.imports]
        for i in f.imports:
            target = self.python_file(f.path, i.spec)
            for there, here in i.names:
                if there == '*' and here:  # import a.b as c
                    if not target:
                        self.outside(i.spec.split('.')[0], i.at)
                    elif here == i.spec and '.' in here:
                        dotted.append((here, target, i.at))
                    else:
                        spaces_[here] = lambda member, t=target: (member and self.origin(t, member)) or (t, '')
                    continue
                if there == '*':
                    if not target:
                        i.spec.startswith('.') or self.outside(i.spec.split('.')[0], i.at)
                        continue
                    self.add(target, '', i.at)
                    for name, d in self.source(target).top.items():
                        if d.public and name in f.words:
                            given[name] = (target, name)
                    continue
                inner = self.python_file(f.path, f'{i.spec}.{there}' if i.spec.strip('.') else i.spec + there)
                if inner and not (target and there in self.source(target).top):
                    spaces_[here] = lambda member, t=inner: (member and self.origin(t, member)) or (t, '')
                elif target:
                    given[here] = self.origin(target, there) or (target, '')
                elif not i.spec.startswith('.'):
                    self.outside(i.spec.split('.')[0], i.at)
        seen = self.by_names(f, given, spaces_, skip, r'\s*\.\s*(\w+)')
        for name, target, at in dotted:
            self.add(target, '', at)
            for m in re.finditer(r'(?<![\w.])' + re.escape(name) + r'\.(\w+)', f.code):
                self.add(*(self.origin(target, m.group(1)) or (target, '')), m.start())
        for name in (given.keys() | spaces_.keys()) - seen.keys():
            at = next((i.at for i in f.imports if any(h == name for _, h in i.names)), 0)
            self.add(*(given.get(name) or spaces_[name](None)), at)

    # ------------------------------------------------ Rust

    @functools.cached_property
    def rust_crates(self):
        """[(name as code writes it, folder, the file it starts with)]. A program has no name, because nobody can use it."""
        out = [('', posixpath.dirname(p), p) for p in self.paths if re.search(r'(^|/)(src/bin|examples)/[^/]+/main\.rs$', p)]
        for p in self.manifests:
            if not p.endswith('Cargo.toml'):
                continue
            text, folder = self.text(p), posixpath.dirname(p)
            part = re.search(r'^\[package\](.*?)(?=^\[|\Z)', text, re.M | re.S)
            name = re.search(r'^\s*name\s*=\s*"([^"]+)"', part.group(1), re.M) if part else None
            lib = re.search(r'^\[lib\](.*?)(?=^\[|\Z)', text, re.M | re.S)
            own = re.search(r'^\s*name\s*=\s*"([^"]+)"', lib.group(1), re.M) if lib else None
            at = re.search(r'^\s*path\s*=\s*"([^"]+)"', lib.group(1), re.M) if lib else None
            if name:
                start = next((x for x in (join(folder, at.group(1)) if at else None, join(folder, 'src/lib.rs'), join(folder, 'src/main.rs')) if x in self.known), None)
                out.append(((own or name).group(1).replace('-', '_'), folder, start))
            for part in re.findall(r'^\[\[bin\]\](.*?)(?=^\[|\Z)', text, re.M | re.S):
                at = re.search(r'^\s*path\s*=\s*"([^"]+)"', part, re.M)
                start = join(folder, at.group(1)) if at else None
                if start in self.known and not re.search(r'(^|/)src(/bin)?/[^/]+$', start):
                    out.append(('', posixpath.dirname(start), start))
        return sorted(out, key=lambda c: -len(c[1]))

    def rust_home(self, path):
        """(the folder where the crate's modules begin, the steps from there to this file)"""
        crate = next((c for c in self.rust_crates if not c[1] or path.startswith(c[1] + '/')), None)
        start = crate[2] if crate else None
        base = posixpath.dirname(start) if start else None
        if base is None or not path.startswith(base + '/' if base else ''):
            return posixpath.dirname(path), []  # a test, an example or a build script: a crate of its own
        rest = path[len(base) + 1 if base else 0:].removesuffix('.rs').split('/')
        if rest[-1] in ('mod', 'lib', 'main') and (rest[-1] == 'mod' or len(rest) == 1):
            rest = rest[:-1]
        return base, rest

    def rust_module(self, base, steps):
        """The file of a module, and the steps that go on inside it."""
        for n in range(len(steps), -1, -1):
            stem = '/'.join([base, *steps[:n]] if base else steps[:n])
            for p in (f'{stem}.rs', f'{stem}/mod.rs') if n else (join(base, 'lib.rs'), join(base, 'main.rs')):
                if p in self.known:
                    return p, steps[n:]
        return None, steps

    @functools.lru_cache(maxsize=None)
    def rust_path(self, path, spec):
        """What crate::a::b::C means in this file: (file, the steps left inside it), or None for something from outside."""
        steps, (base, here) = spec.split('::'), self.rust_home(path)
        if steps[0] in ('crate', 'self', 'super'):
            at = [] if steps[0] == 'crate' else list(here)
            for n, s in enumerate(steps):
                if s == 'super':
                    at = at[:-1]
                elif s not in ('crate', 'self'):
                    return self.rust_module(base, at + steps[n:])
            return self.rust_module(base, at)
        crate = next((c for c in self.rust_crates if c[0] == steps[0]), None)
        if crate and crate[2]:
            return self.rust_module(posixpath.dirname(crate[2]), steps[1:])
        file, left = self.rust_module(base, here + steps)  # a module beside this one
        return (file, left) if file and len(left) < len(steps) else None

    def rust_origin(self, f, name, deep):
        for i in f.imports:
            if i.kind not in ('export', 'use'):
                continue
            for there, here in i.names:
                if here == name or there == '*' and i.kind == 'export':
                    hit = self.rust_path(f.path, f'{i.spec}::{name if there == "*" else there}' if i.spec != there else there)
                    if hit and hit[0] and hit[0] != f.path:
                        if not hit[1]:
                            return hit[0], ''
                        found = self.origin(hit[0], hit[1][0], deep + 1)
                        if found or there != '*':
                            return found or (hit[0], '')
        return None

    @functools.cached_property
    def rust_needs(self):
        """The packages from outside that a Cargo.toml asks for, as code writes them."""
        out = set()
        for p in self.manifests:
            for part, rows in re.findall(r'^\[([^\]\n]*dependencies[^\]\n]*)\](.*?)(?=^\[|\Z)', self.text(p), re.M | re.S) if p.endswith('Cargo.toml') else ():
                out |= {part.rpartition('.')[2]} if not part.endswith('dependencies') else set(re.findall(r'^\s*"?([\w-]+)"?\s*[.=]', rows, re.M))
        return {x.strip('"\'').replace('-', '_') for x in out}

    def use_rust(self, f):
        brought = {here for i in f.imports if i.kind != 'path' for _, here in i.names}
        given, spaces_, skip = {}, {}, [(i.at, i.end) for i in f.imports if i.kind in ('use', 'export') or i.kind == 'path' and i.spec.split('::')[0] not in brought]

        def named(file, left):
            """The declaration that a path ends in; a variant of an enum counts for the enum."""
            while left:
                hit = self.origin(file, left[0])
                if not hit or hit[1]:
                    return hit or (file, '')
                file, left = hit[0], left[1:]  # a module that this one only hands on
            return file, ''
        for i in f.imports:
            first = i.spec.split('::')[0]
            if i.kind == 'mod' or i.kind == 'path' and first in brought:  # a path that begins with a name from a `use` is counted below
                continue
            for there, here in i.names:
                star = there == '*'
                hit = self.rust_path(f.path, i.spec if star or i.spec == there else f'{i.spec}::{there}')
                if not hit or not hit[0]:
                    if first not in ('crate', 'self', 'super', 'test') and not first[:1].isupper() and (i.kind != 'path' or first in self.rust_needs):  # use Colour::* opens an enum
                        self.outside(first, i.at)
                    continue
                file, left = hit
                if i.kind == 'path':
                    self.add(*named(file, left), i.at)
                elif star:
                    self.add(file, '', i.at)
                    for name, d in self.source(file).top.items() if not left else ():
                        if name in f.words:
                            given.setdefault(name, (file, name))
                else:
                    file, name = named(file, left)
                    if name:
                        given[here] = (file, name)
                    else:  # a module: user::find()
                        spaces_[here] = lambda member, t=file: (member and self.origin(t, member)) or (t, '')
        seen = self.by_names(f, given, spaces_, skip, r'\s*::\s*(\w+)')
        for name in (given.keys() | spaces_.keys()) - seen.keys():
            at = next((i.at for i in f.imports if any(h == name for _, h in i.names)), None)
            if at is not None:
                self.add(*(given.get(name) or spaces_[name](None)), at)

    # ------------------------------------------------ languages with namespaces and packages

    @functools.lru_cache(maxsize=None)
    def spaces_of(self, family):
        """{name: {namespace: file}} for every type, and for what Kotlin declares beside types."""
        out = collections.defaultdict(dict)

        def fits(path, name):
            """Of several files that declare the same type: the one called like it, and of a type written once per platform the common one."""
            return posixpath.basename(path).split('.')[0] == name, re.search(r'(^|/)src/(commonMain|main)/', path) is not None, -len(path)
        for f in self.of(family):
            if f.language.name == 'Kotlin':
                for d in f.decls:  # fun Source.buffer() stands outside of every type, and others import it by its name
                    if d.kind == 'method' and d.owner and f.brace_around(d.start) is None:
                        out[d.name].setdefault(f.space, f.path)
                m = re.search(r'@file:\s*(?:\[\s*)?(?:JvmMultifileClass\s+)?JvmName\s*\(\s*"(\w+)"', f.text)  # the name under which Java sees its functions
                out[m.group(1) if m else posixpath.basename(f.path)[:-3] + 'Kt'].setdefault(f.space, f.path)
            for name, d in f.top.items():
                if d.kind in ('value', 'macro') or d.owner and d.kind not in ('class', 'interface', 'enum', 'struct', 'record'):
                    continue
                space = (f'{f.space}.{d.owner}' if f.space else d.owner) if d.owner else f.space
                known = out[name].get(space)
                if known is None or fits(f.path, name) > fits(known, name):
                    out[name][space] = f.path
        return out

    @functools.cached_property
    def everywhere(self):
        """Namespaces that a "global using" opens for the whole project."""
        return {i.spec for f in self.of('csharp') if 'global' in f.words for i in f.imports if i.kind == 'global'}

    def by_space(self, f, table, open_, given, after_dot=()):
        """Links to every known type that this file names and can see: through its namespace, through an import, or under a name of its own."""
        skip = [(i.at, i.end) for i in f.imports]
        near = {}
        for name in table.keys() & f.words.keys():
            if name in given or name in f.top or name in f.given_names and not name[:1].isupper():
                continue
            if name[:1].islower() and f.language.family == 'jvm' and name in self.method_names:
                continue
            path = next((p for s, p in table[name].items() if s in open_), None)
            if path and path != f.path:
                near[name] = (path, name)
        return self.by_names(f, {**near, **given}, {}, skip, after_dot=after_dot)

    @functools.lru_cache(maxsize=None)
    def real_spaces(self, family):
        """The namespaces or packages of all files, and those around them."""
        return {'.'.join(steps[:n]) for s in {f.space for f in self.of(family) if f.space} for steps in [s.split('.')] for n in range(1, len(steps) + 1)}

    def written_out(self, f, table, around=()):
        """A type under its whole name, which needs no import: garden.money.Price.of(). In C# the name can also go on from a namespace `around` this one."""
        spaces = self.real_spaces(f.language.family)
        starts = {s.split('.')[0] for s in spaces} | {s[len(a) + 1:].split('.')[0] for a in around for s in spaces if s.startswith(a + '.')}
        for m in WHOLE_NAME.finditer(f.code) if starts & f.words.keys() else ():
            steps, a = m.group(1).split('.'), m.start()
            if steps[0] not in starts or any(i.at <= a < i.end for i in f.imports) or re.search(r'\b(namespace|package)\s+$', f.code[max(0, a - 20):a]):
                continue
            for n in range(1, len(steps)):
                known = table.get(steps[n], {})
                hit = next((known[s] for start in ('', *around) for s in ['.'.join([*filter(None, [start]), *steps[:n]])] if s in known and s in spaces), None)
                if hit:
                    if hit != f.path:
                        self.add(hit, steps[n], a)
                    break

    def use_csharp(self, f):
        table, open_ = self.spaces_of('csharp'), set(self.everywhere)
        for m in re.finditer(r'\bnamespace\s+([\w.]+)', f.code):
            parts = m.group(1).split('.')
            open_.update('.'.join(parts[:i]) for i in range(1, len(parts) + 1))
        given, around = {}, sorted(open_ - self.everywhere, key=len, reverse=True)
        for i in f.imports:
            here = i.names[0][1]
            space, _, name = i.spec.rpartition('.')
            if here and name in table and space in table[name]:
                given[here] = (table[name][space], name)
            elif not here:
                open_.add(i.spec)
                if i.spec not in self.known_spaces:
                    self.outside('.'.join(i.spec.split('.')[:1 if i.spec.startswith(('System', 'UnityEngine', 'UnityEditor')) else 2]), i.at)
        open_.add('')
        clash = {n for n in table.keys() & f.words.keys() if n in f.given_names}  # Color Color: here the word is a field
        self.by_space(f, {n: v for n, v in table.items() if n in f.words and n not in clash}, open_, given)
        self.written_out(f, table, around)

    @functools.cached_property
    def known_spaces(self):
        """Every namespace of the project, and every namespace around one."""
        out = set()
        for spec in {s for spaces in self.spaces_of('csharp').values() for s in spaces}:
            parts = spec.split('.')
            out.update('.'.join(parts[:i]) for i in range(1, len(parts) + 1))
        return out

    @functools.cached_property
    def method_names(self):
        """Names that some type of the project gives a method: used bare, they may mean that method and not a function beside it."""
        return {d.name for f in self.of('jvm') for d in f.decls if d.kind == 'method'}

    def use_jvm(self, f):
        table, open_, given = self.spaces_of('jvm'), {f.space}, {}
        for i in f.imports:
            for there, here in i.names:
                if there == '*':
                    open_.add(i.spec)
                    continue
                spec, name = i.spec, there
                hit = table.get(name, {}).get(spec)
                while not hit and '.' in spec:  # a nested type, or a method through "import static"
                    spec, _, name = spec.rpartition('.')
                    hit = table.get(name, {}).get(spec) if name[:1].isupper() else None
                    if not name[:1].isupper():
                        break
                if hit:
                    given[here] = (hit, name)
                else:
                    self.outside('.'.join(i.spec.split('.')[:3 if i.spec.startswith(('com.', 'org.', 'io.', 'net.')) else 2]), i.at)
        seen = self.by_space(f, table, open_, given, {n for n in given if n[:1].islower()})
        self.written_out(f, table)
        for i in f.imports:
            for _, here in i.names:
                if here in given and not seen[here]:
                    self.add(*given[here], i.at)

    # ------------------------------------------------ languages that take in whole files

    @functools.cached_property
    def by_stem(self):
        out = collections.defaultdict(list)
        for p in self.paths:
            out[posixpath.basename(p)].append(p)
        return out

    def c_file(self, path, spec):
        near = join(posixpath.dirname(path), spec)
        if near in self.known:
            return near
        fits = [p for p in self.by_stem.get(posixpath.basename(spec), ()) if p == spec or p.endswith('/' + posixpath.normpath(spec).lstrip('./'))]
        return max(fits, key=lambda p: (shared(p, path), 'include/' in p, -len(p))) if fits else None

    def names_from(self, f, target, at, seen=None):
        """What a file takes from another one that it opens as a whole: the names declared there that it mentions."""
        known = {name: (target, name) for name, d in self.source(target).top.items() if name in f.words and name not in f.top}
        before = len(self.found)
        self.by_names(f, known, {}, [(at, at + 1)])
        if len(self.found) == before:
            self.add(target, '', at)

    def use_c(self, f):
        for i in f.imports:
            target = self.c_file(f.path, i.spec)
            if target and target != f.path:
                self.names_from(f, target, i.at)
            elif not target and i.kind == 'system':
                self.outside(i.spec.split('/')[0], i.at)
