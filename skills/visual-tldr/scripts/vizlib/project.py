"""What a project consists of: which files are its own code, which systems they form, where it starts, and how often its parts change."""
import collections
import concurrent.futures
import functools
import posixpath
import re
from datetime import datetime, timedelta

from .common import FOLDER, TEST_PATH, clean_paths, count, die, git, list_files, listing, project_root, read_json, store, under, why_aside, write_json, MADE
from .languages import language_of, sentence
from .resolve import MANIFESTS, Codebase, loose_json

DULL = {  # names of folders that say nothing about what lies in them
    'src', 'source', 'sources', 'lib', 'libs', 'main', 'java', 'kotlin', 'scala', 'python', 'js', 'ts', 'javascript', 'typescript', 'app', 'code', 'com', 'org', 'net', 'io', 'dev', 'de', 'co', 'internal', 'pkg', 'include',
    'commonmain', 'jvmmain', 'androidmain', 'iosmain', 'jsmain', 'nativemain', 'assets', 'scripts', '_scripts', 'packages', 'modules', 'apps', 'crates', 'index'}
EXTRA = re.compile(r'((.+[.-])?(examples?|samples?|benchmarks?)|demos?|docs?|documentation|bench|benches|fuzz(ing)?|jmh|conformance|playgrounds?|\..+)$', re.I)  # folders with what stands around a project
EXTRA_PROJECT = re.compile(r'[A-Z][\w.]*\.(Examples?|Samples?|Benchmarks?|Demos?)$')  # C#: Garden.Benchmarks beside Garden
TOOLS = re.compile(r'(scripts?|tools?|build|ci|xtask|website|build-?(src|support|logic|tools))$', re.I)  # the same, but only at the top of a project or of a package: the tools/ of a program are its own
SOURCE = re.compile(r'(src|sources?|assets|app|lib|include|java|kotlin)$', re.I)  # below these everything is the project itself: src/tools, com/example, Assets/Scripts
SETUP = re.compile(r'(^|/)(\.[^/]+|build\.rs|(setup|noxfile|fabfile)\.py|[^/]+\.gradle\.kts|[^/]+\.(config|conf|setup|workspace)\.[cm]?[jt]s|(gulp|grunt)file(\.[\w-]+)*\.[cm]?[jt]s)$', re.I)  # files that build and check a package
SETUP_NAME, ON_REQUEST = 'Project setup', 'left out on request'
LISTS = re.compile(r'(^|/)(packages|apps|crates|modules|services|plugins|libs|features|domains|components|systems|adapters|extensions|projects|integrations)$', re.I)  # folders whose job it is to hold the parts
MOST = 26  # more parts than this nobody takes in at a glance


def corrections(root, inside=''):
    """What was decided about the systems of a project. `inside`: the folder in which a larger repository holds it; the paths then start there."""
    at = lambda paths: [f'{inside}/{p}' for p in paths] if inside else paths
    return {k: {name: at(paths) for name, paths in x.items()} if isinstance(x, dict) else at(x) for k, x in (read_json(store(root) / 'project.json') or {}).items()}


class Project:
    """The files of a project, sorted into its own code, its tests and what is left aside, and its code cut into systems."""

    def __init__(self, root, listed=None, read=None, known=None, decided=None):
        """`listed` and `read` give another state of the project than the one on the disk; `known` {path: Source} are files that were read before."""
        self.root, self.name, self.sources, self.size = root, root.name, known or {}, {}
        self.known = corrections(root) if decided is None else decided
        self.listed = list_files(root) if listed is None else listed
        self.read = read or (lambda p: (root / p).read_bytes())
        self.aside, self.code = {}, []  # path → why it is left out; the paths of the project's own code
        for p in self.listed:
            if language_of(p):
                why = self.left_out(p)
                if why:
                    self.aside[p] = why
                else:
                    self.code.append(p)
        self.tests = {p for p in self.code if TEST_PATH.search(p)}
        self.manifests = [p for p in self.listed if p.rsplit('/', 1)[-1] in MANIFESTS and why_aside(p) not in ('third party', 'build output')]

    def plain(self, paths):
        """The languages among these files whose names and links nobody here reads: [[name, files]]"""
        some = collections.Counter(f.language.name for f in map(self.base.source, paths) if f.language and f.language.plain)
        return [[name, some[name]] for name in sorted(some, key=lambda n: (-some[n], n))]

    def left_out(self, path):
        if any(under(path, k) for k in self.known.get('keep', ())):
            return None
        if any(under(path, x) for x in self.known.get('leaveOut', ())):
            return ON_REQUEST
        return why_aside(path)

    @functools.cached_property
    def base(self):
        """All the code, read. What turns out to be generated or bundled is put aside."""
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            raw = dict(zip(self.code, pool.map(self.try_read, self.code, chunksize=64)))
        self.size = {p: len(data or b'') for p, data in raw.items()}
        code = []
        for p in self.code:
            data = raw[p]
            keep = any(under(p, k) for k in self.known.get('keep', ()))
            why = None if keep else 'not there' if data is None else 'generated' if MADE.search(data[:1500].decode('utf-8', 'replace')) else None
            if why:
                self.aside[p] = why
            else:
                code.append(p)
        self.code = code
        base = Codebase(self.root, code, lambda p: raw[p] if p in raw else self.read(p), self.manifests)
        base.sources.update((p, self.sources[p]) for p in code if p in self.sources)
        for p in code:
            if base.source(p).bundled:
                self.aside[p] = 'bundled'
        self.code = [p for p in code if p not in self.aside]
        base.paths = self.code
        base.known = set(self.code)
        self.tests &= base.known
        return base

    def try_read(self, path):
        try:
            return self.read(path)
        except OSError:
            return None

    # ------------------------------------------------ systems

    @functools.cached_property
    def own(self):
        """The code that does the work: without tests."""
        return [p for p in self.code if p not in self.tests]

    @functools.cached_property
    def cut(self):
        """{folder: name of the system}; a folder whose own files are meant, without its subfolders, ends in /."""
        rest, open_ = collections.Counter(), collections.Counter()
        for p in self.own:
            if self.extra(p) is None:
                rest[laid(p)] += self.weight(p)
                if not self.named_system(p):
                    open_[laid(p)] += self.weight(p)
        asked = self.known.get('systemsIn') or ()
        size = {f: sum(w for p, w in open_.items() if in_part(p, f)) for f in cut_folders(rest, rest.get, asked, self.tops)}
        size, few = {f: n for f, n in size.items() if n}, min(CRUMB, sum(size.values()) / 500)
        crumbs = {f: up + '/' for f in size for up in [posixpath.dirname(f)] if size[f] < few and up + '/' in size and up not in asked and f not in self.tops}  # they belong to the files beside them
        names = name_folders([f for f in size if f not in crumbs], self.name, size)
        return {**names, **{f: names[up] for f, up in crumbs.items() if up in names}}

    def weight(self, path):
        if path in self.size:
            return self.size[path]
        try:
            return (self.root / path).stat().st_size
        except OSError:
            return 1

    def named_system(self, path):
        for name, places in (self.known.get('systems') or {}).items():
            if any(under(path, x) for x in places):
                return name
        return None

    # ------------------------------------------------ what stands around the project itself

    def around(self, path):
        """The folder of examples, docs, benchmarks or tools in which a file lies, as far as names tell; '' for a file that sets up a package, None for all others."""
        steps, up = path.split('/')[:-1], ''
        for i, step in enumerate(steps):
            folder = posixpath.join(up, step)
            if EXTRA.match(step) or EXTRA_PROJECT.match(step) or TOOLS.match(step) and up in self.tops:
                return folder
            if SOURCE.match(step):
                inner = next((k for k in range(i + 1, len(steps)) if EXTRA_PROJECT.match(steps[k]) or EXTRA.match(steps[k]) and steps[k + 1:k + 2] in (['java'], ['kotlin'])  # src/jmh/java
                              or step == 'Assets' and steps[k] == 'Editor'), None)  # Unity never ships what lies in such a folder
                if inner:
                    return '/'.join(steps[:inner + 1])
                break
            up = folder
        return '' if SETUP.search(path) and posixpath.dirname(path) in self.tops else None

    @functools.cached_property
    def tops(self):
        """The folder of the project and those of its packages."""
        return {''} | {posixpath.dirname(p) for p in self.listed if PACKAGE.search(p)}

    @functools.cached_property
    def after_all(self):
        """Folders that are the project itself, whatever they are called: they hold most of its code, or its own code uses what is in them."""
        size, rest = collections.Counter(), []
        for p in self.own:
            folder = self.around(p)
            size[folder or ''] += self.weight(p)
            if folder is None:
                rest.append(p)
        whole = sum(size.values())
        size.pop('', None)
        out = {f for f in size if TOOLS.match(posixpath.basename(f)) and size[f] > .3 * whole}
        left = set(size) - out
        if sum(size[f] for f in left) > .9 * whole:
            return set(size)
        for p in rest if left else ():
            words = {w for i in self.base.source(p).imports for w in re.split(r'[^\w-]+', i.spec)}
            if any(posixpath.basename(f) in words for f in left):
                left -= {self.around(u.path) for u in self.base.uses(p)[0]}
        return set(size) - left

    @functools.lru_cache(maxsize=None)
    def extra(self, path):
        """The folder of examples, docs, benchmarks or tools in which a file lies; '' for a file that sets up a package; None for all that the project itself is made of."""
        if any(under(path, x) for some in (*(self.known.get('systems') or {}).values(), self.known.get('systemsIn') or (), self.known.get('keep') or ()) for x in some):
            return None
        folder = self.around(path)
        return None if folder in self.after_all else folder

    def is_extra(self, path):
        return self.extra(path) is not None

    def extra_name(self, folder):
        name = posixpath.basename(folder)
        return SETUP_NAME if not name else f'/{folder}' if name in self.cut.values() or name in (self.known.get('systems') or {}) else name

    @functools.lru_cache(maxsize=None)
    def system_of(self, path):
        """The system that a file belongs to. Tests are one of their own, and so are examples, docs and tools; a file that is no code goes with the nearest folder that has some."""
        named = self.named_system(path)
        if named:
            return named
        if TEST_PATH.search(path):
            return 'Tests'
        if self.is_extra(path):
            return self.extra_name(self.extra(path))
        path = laid(path)
        folder = posixpath.dirname(path)
        if folder + '/' in self.cut:
            return self.cut[folder + '/']
        while True:
            if folder in self.cut:
                return self.cut[folder]
            if not folder:
                break
            folder = posixpath.dirname(folder)
        inside = [k for k in self.cut if k.startswith(posixpath.dirname(path) + '/')]  # above the systems: a README beside packages/, or a settings file
        if len(inside) == 1:
            return self.cut[inside[0]]
        steps = path.split('/')[:-1]  # pictures, data and texts that lie in no system go by the first folder that holds none
        return next((step for i, step in enumerate(steps, 1) if '/'.join(steps[:i]) not in self.above), self.name)

    @functools.cached_property
    def above(self):
        """The folders of the systems and all folders around them."""
        return {'/'.join(steps[:i]) for steps in (k.rstrip('/').split('/') for k in self.cut) for i in range(1, len(steps) + 1)}

    @functools.cached_property
    def systems(self):
        """{name: its files}, the biggest first."""
        out = collections.defaultdict(list)
        for p in self.own:
            out[self.system_of(p)].append(p)
        size = {name: sum(self.weight(p) for p in files) for name, files in out.items()}
        return {name: out[name] for name in sorted(out, key=size.get, reverse=True)}

    def paths_of(self, name):
        """The folders and files that a system is made of."""
        named = (self.known.get('systems') or {}).get(name)
        some = self.systems.get(name, ())
        return named or list(dict.fromkeys(real_folder(p, k) for k, n in self.cut.items() if n == name for p in some if in_part(laid(p), k))) or list(dict.fromkeys(self.extra(p) or p for p in some))

    # ------------------------------------------------ what is said about it, and where it starts

    def about(self, folder):
        """What the README or the package of a folder says it is."""
        base = folder.rstrip('/') + '/' if folder.strip('/') else ''
        near = [base, posixpath.dirname(base.rstrip('/')) + '/'] if base.count('/') > 1 and posixpath.basename(base.rstrip('/')).lower() in DULL else [base]  # packages/x/src is x
        read = lambda path: (self.try_read(path) or b'').decode('utf-8', 'replace') if path in self.beside else ''
        for up in near:
            for name in ('package.json', 'Cargo.toml', 'pyproject.toml'):
                text = read(up + name)
                data = loose_json(text) if text and name.endswith('.json') else None
                said = data.get('description') if isinstance(data, dict) else (re.search(r'^\s*description\s*=\s*("{3}|\'{3}|["\'])\s*(.+?)\s*\1', text, re.M | re.S) or [''] * 3)[2]
                if isinstance(said, str) and len(said) > 12:
                    return sentence(re.sub(r'\s+', ' ', said).strip(), 200)
        for up in near:
            for name in ('README.md', 'readme.md', 'Readme.md', 'README.rst', 'README'):
                said = first_words(read(up + name))
                if said:
                    return said
        return ''

    @functools.cached_property
    def beside(self):
        return set(self.listed)

    @functools.cached_property
    def starts(self):
        """Where the program begins: [(path, line, what)]"""
        out = []
        for p in self.manifests:
            if p.endswith('package.json') and not TEST_PATH.search(p):
                data, folder = loose_json((self.try_read(p) or b'').decode('utf-8', 'replace')), posixpath.dirname(p)
                if not isinstance(data, dict):
                    continue
                bins = data.get('bin')
                for command, target in (bins.items() if isinstance(bins, dict) else [(data.get('name', ''), bins)] if isinstance(bins, str) else ()):
                    hit = self.base.js_try(posixpath.normpath(posixpath.join(folder, target))) or self.base.js_try(posixpath.normpath(posixpath.join(folder, re.sub(r'^(\./)?(dist|build|lib|out)/', 'src/', target)))) if isinstance(target, str) else None
                    if hit:
                        out.append((hit, 1, f'command {command}'))
                if isinstance(data.get('name'), str) and data.get('name') in self.base.js_packages and any(k in data for k in ('main', 'module', 'exports')):
                    hit = self.base.js_entry(data['name'], '')
                    if hit:
                        out.append((hit, 1, f'package {data["name"]}'))
        for p in self.listed:
            if p.rsplit('/', 1)[-1] == 'pyproject.toml':
                text = (self.try_read(p) or b'').decode('utf-8', 'replace')
                part = re.search(r'^\[(?:project\.scripts|tool\.poetry\.scripts)\]\s*\n(.*?)(?=^\[|\Z)', text, re.M | re.S)
                for command, module, name in re.findall(r'^\s*["\']?([\w.-]+)["\']?\s*=\s*["\']([\w.]+):(\w+)', part.group(1), re.M) if part else ():
                    hit = self.base.python_file(p, module)
                    d = self.base.source(hit).top.get(name) if hit else None
                    if hit:
                        out.append((hit, self.base.source(hit).line(d.start) if d else 1, f'command {command}'))
        for p in self.own:
            f = self.base.source(p)
            m = STARTS.get(f.language.name) if f.language else None
            hit = m and m.search(f.code if f.language.name != 'Python' else f.text)
            if hit:
                out.append((p, f.line(hit.start()), 'main'))
        seen, rows = set(), []
        for row in out:
            if row[0] not in seen:
                seen.add(row[0])
                rows.append(row)
        return rows


    @functools.cached_property
    def packages(self):
        """{folder with a manifest: whether it is a library}. A library has no start of its own, and its public names are there for others."""
        out = {posixpath.dirname(p): True for p in self.listed if PACKAGE.search(p)}
        for p, _, what in self.starts:
            if not what.startswith('package') and not self.is_extra(p) and self.package_of(p, out) in out:
                out[self.package_of(p, out)] = False
        return out

    @staticmethod
    def package_of(path, packages):
        folder = posixpath.dirname(path)
        while folder not in packages and folder:
            folder = posixpath.dirname(folder)
        return folder

    def library(self, path):
        """Whether a file belongs to something that others install: then its public names need no user in here."""
        return self.packages.get(self.package_of(path, self.packages), False)

    def side(self, name):
        """Whether a system holds only examples, docs, benchmarks or tools, or next to nothing in languages that nobody here reads, such as a recipe for a package manager."""
        some = self.systems[name]
        return all(map(self.is_extra, some)) or all(language_of(p).plain for p in some) and sum(map(self.weight, some)) * 100 < sum(map(self.weight, self.own))

    def told(self, paths):
        """What stands around the project, or is in none of its systems, in a few words: [{name, files, lines, paths}]"""
        by = collections.defaultdict(list)
        for p in paths:
            by[self.system_of(p)].append(p)
        return [{'name': n, 'files': len(some), 'lines': sum(self.base.source(p).line_count for p in some), 'paths': list(dict.fromkeys(self.extra(p) or p for p in some))[:12]} for n, some in by.items()]

    @functools.cached_property
    def main_systems(self):
        """The systems the project itself is made of: {name: files}"""
        some = {n: files for n, files in self.systems.items() if not self.side(n)}
        return some or self.systems


PACKAGE = re.compile(r'(^|/)(package\.json|Cargo\.toml|pom\.xml|build\.gradle(\.kts)?|pyproject\.toml|setup\.(py|cfg)|[^/]+\.csproj)$')
STARTS = {
    'Python': re.compile(r'^if\s+__name__\s*==\s*["\']__main__["\']', re.M), 'Rust': re.compile(r'^(?:pub\s+)?(?:async\s+)?fn\s+main\s*\(', re.M),
    'Java': re.compile(r'\bpublic\s+static\s+void\s+main\s*\('), 'Kotlin': re.compile(r'^(?:suspend\s+)?fun\s+main\s*\(', re.M), 'C#': re.compile(r'\bstatic\s+(?:async\s+)?(?:void|int|Task(?:<int>)?)\s+Main\s*\('),
    'C': re.compile(r'^(?:int|void)\s+main\s*\(', re.M), 'C++': re.compile(r'^(?:int|void|auto)\s+main\s*\(', re.M)}


def first_words(text):
    """The first sentence of a README that is one: no badge, no heading, no HTML."""
    text = re.sub(r'<!--.*?-->', ' ', text.replace('\r\n', '\n'), flags=re.S)
    text = re.sub(r'^[^\n]+\n(?:=+|-{3,})[ \t]*$|<[^>\n]+>|^[ \t]*\[!.*$|!\[[^\]\n]*\]\([^)\n]*\)', ' ', text, flags=re.M)
    for block in re.split(r'\n\s*\n', text):
        lines = [l for l in block.strip().split('\n') if not re.match(r'\s*(#|=+\s*$|-+\s*$|\||```|\[!\[|[*+-] |> )', l)]
        words = re.sub(r'\s+', ' ', re.sub(r'\[([^\]]*)\](?:\([^)]*\)|\[[^\]]*\])|<?https?://\S+', r'\1', ' '.join(lines))).strip()
        if len(re.findall(r'[A-Za-z]{2,}', words)) >= 5 and not re.search(r'\blicen[sc]ed?\b|^\W*(?:note|warning|important|caution|attention|disclaimer|deprecated)\b|^\W*(?:this is )?(?:a )?work in progress|^\W*(?:see|visit|read|please|for (?:more|full|further|details))\b', words, re.I):
            return sentence(re.sub(r'[*_`]{1,3}', '', words), 200)
    return ''


# ---------------------------------------------------------------- cutting the code into systems

CRUMB = 4000  # characters: a folder with less code than this is only a system of its own if somebody says so
SOURCE_SET = re.compile(r'(^|/)src(/[^/]+/(?:java|kotlin)(?:-\w+)?)(?=/.*\.(?:java|kts?)$)')


def laid(path):
    """A path without its source set: what src/main/java, src/debug/java and src/jvmMain/kotlin hold of one package belongs together."""
    return SOURCE_SET.sub(r'\1src', path)


def real_folder(path, folder):
    """Which folder of the disk stands behind a folder of laid paths, seen from one of its files."""
    m = SOURCE_SET.search(path)
    return folder[:m.start(2)] + m.group(2) + folder[m.start(2):] if m and len(folder) > m.start(2) else folder


def in_part(path, folder):
    return posixpath.dirname(path) + '/' == folder if folder.endswith('/') else under(path, folder)


def cut_folders(paths, weight, lists=(), packages=()):
    """The folders that stand for systems. The heaviest one is opened again and again, until no part of the picture outweighs the rest. A package stays in one piece, unless it holds most of the project."""
    inside, own, size = collections.defaultdict(set), collections.Counter(), collections.Counter()
    for p in paths:
        folder, w = posixpath.dirname(p), weight(p)
        own[folder] += w
        while True:
            size[folder] += w
            if not folder:
                break
            up = posixpath.dirname(folder)
            inside[up].add(folder)
            folder = up
    parts, whole = {''} if size else set(), sum(own.values()) or 1

    def opened(folder):
        """What shows when a folder is opened; an ending / stands for the files directly in it."""
        now = folder
        while len(inside[now]) == 1 and not own[now]:  # nothing to see on the way down
            now = next(iter(inside[now]))
        return now, ({now + '/'} if own[now] and inside[now] else set()) | inside[now]
    for folder in lists:
        if folder in size:  # said by hand: every folder in here is a system
            for up in [f for f in size if folder == f or folder.startswith(f + '/') or not f]:
                parts -= {up}
                parts |= {x for x in inside[up] if x != folder and not folder.startswith(x + '/')} | ({up + '/'} if own[up] else set())
            parts |= inside[folder]
    fixed = {x for folder in lists for x in inside[folder]}
    shut = set(fixed)
    while True:
        open_ = [f for f in parts - shut if not f.endswith('/') and (inside[f] or not f)]
        if not open_:
            break
        big = max(open_, key=lambda f: (size[f], f))
        if big and size[big] <= whole / 2 and (big in packages or LISTS.search(posixpath.dirname(big))):
            shut.add(big)
            continue
        now, more = opened(big)
        parent = posixpath.dirname(now)
        share = size[big] / whole
        crowded = len(parts) + len(more) - 1 > MOST
        if not more:  # a chain of folders down to one with files
            parts = parts - {big} | {now}
            shut.add(now)
            continue
        listed = LISTS.search(now) or now == ''
        if listed and len(more) <= 70 or share > .5 and len(more) <= 45 or not crowded and (share > .35 or len(parts) < 12 and share > .22 or len(parts) < 6 and share > .04):
            parts = parts - {big} | more
        else:
            parts = parts - {big} | {now}
            shut.add(now)
    return sorted(parts, key=lambda f: -(own[f[:-1]] if f.endswith('/') else size[f]))


def name_folders(folders, whole, weight=None):
    """{folder: a short name nobody has to look up}: its last word that says something. Of folders that would be called the same, the one nearest to the top keeps the plain name."""
    parts = {f: [x for x in f.strip('/').split('/') if x] for f in folders}
    said = {f: [x for x in p if x.lower() not in DULL] for f, p in parts.items()}
    plain = [f for f in folders if parts[f] and not said[f]]  # src/ holds the project itself
    names = {f: said[f][-1] if said[f] else whole if plain == [f] or not plain and not parts[f] else parts[f][-1] if parts[f] else 'root files' for f in folders}
    alike, weight = collections.defaultdict(list), weight or {}
    for f in folders:
        alike[names[f]].append(f)
    for name, some in alike.items():
        if len(some) < 2:
            continue
        most = max(weight.get(f, 1) for f in some)
        first = min((f for f in some if weight.get(f, 1) * 5 >= most), key=lambda f: (len(parts[f]), -weight.get(f, 1)))
        taken, open_ = (set(names.values()) - {name}) | {name}, [f for f in some if f != first]
        told = collections.Counter(x for f in some for x in set(parts[f]))

        def choices(f):
            p = parts[f]
            own = [x for x in p if told[x] == 1 and x != name]
            return [*(f'{x}/{p[-1]}' if x != p[-1] else x for x in own), *('/'.join(p[-n:]) for n in (2, 3) if len(p) >= n), f.rstrip('/') or 'root files']
        while open_:
            wanted = collections.Counter(c for f in open_ for c in dict.fromkeys(choices(f)))
            free = [(n, i, c) for i, f in enumerate(open_) for n, c in enumerate(choices(f)) if c not in taken and wanted[c] == 1]
            if not free:
                names.update((f, f.rstrip('/') or 'root files') for f in open_)
                break
            _, i, pick = min(free)  # whoever finds a short name first, takes it; that often frees one for the others
            names[open_.pop(i)] = pick
            taken.add(pick)
    return names


# ---------------------------------------------------------------- what git knows

def read_history(project, days, mine=None):
    """How many commits touched each system in the last `days` days of the project's history. One call of git, capped in time. `mine`: which group of a report a path belongs to."""
    root = project.root
    last = (git(root, 'log', '-1', '--format=%cs') or '').strip()
    if not last:
        return None
    first = (datetime.strptime(last, '%Y-%m-%d') - timedelta(days=days)).strftime('%Y-%m-%d')
    log = git(root, 'log', '--no-merges', '--no-renames', '--name-only', '--relative', f'--since={first} 00:00', '--format=%x01%cs%x09%h%x09%s', seconds=25)
    if log is None:
        return None
    code, out = set(project.code), {'systems': {}, 'groups': {}, 'files': collections.Counter(), 'here': {'commits': 0, 'last': None}}
    commits = log.split('\x01')[1:]
    for commit in commits:  # newest first
        head, *paths = commit.split('\n')
        date = head.split('\t')[0]
        paths = [p for p in paths if p in code and p not in project.tests]
        out['files'].update(paths)
        touched = sorted({project.system_of(p) for p in paths})
        groups = {mine(p) for p in paths} - {None} if mine else set()
        for table, names in ((out['systems'], touched), (out['groups'], groups)):
            for name in names:
                table.setdefault(name, {'commits': 0, 'last': date})['commits'] += 1
        if groups:
            out['here']['commits'] += 1
            out['here']['last'] = out['here']['last'] or date
    return {'days': days, 'from': first, 'to': last, 'commits': len(commits), **out}


# ---------------------------------------------------------------- the command

def show(project):
    """What the project consists of, for whoever has to decide whether the cut makes sense."""
    base, sizes = project.base, collections.Counter()
    for p in project.code:
        sizes[base.source(p).language.name] += base.source(p).line_count
    total = sum(sizes.values()) or 1
    print(f'# {project.name}: {count(len(project.code), "code file")}, {count(total, "line")} (' + ', '.join(f'{n} {k / total:.0%}' for n, k in sizes.most_common(5) if k / total >= .01) + ')')
    said = project.about('')
    if said:
        print(said)
    lines = lambda files: sum(base.source(p).line_count for p in files)
    main = project.main_systems
    print(f'\n## Systems ({len(main)}), cut from the folders' + (' and as you named them' if project.known.get('systems') or project.known.get('systemsIn') else ''))

    def say(name, files, about=False):
        places = project.paths_of(name)
        what = next((s for s in (project.about(x) for x in places if x.strip('/')) if s), '') if about else ''
        print(f'- {name}: {count(len(files), "file")}, {count(lines(files), "line")} ({listing([x or "/" for x in places], 3)})' + (f' — {what}' if what else ''))
    for name, files in list(main.items())[:45]:
        say(name, files, True)
    if len(main) > 45:
        print('- and ' + listing(list(main)[45:], 30))
    beside = [n for n in project.systems if n not in main]
    if beside or project.tests:
        print('\n## Around it: not the project itself, so an overview leaves it out')
        for name in beside[:12]:
            say(name, project.systems[name])
        if len(beside) > 12:
            print('- and ' + listing(beside[12:], 30))
        if project.tests:
            print(f'- Tests: {count(len(project.tests), "file")}, {count(lines(project.tests), "line")}')
    first = [s for s in project.starts if not project.is_extra(s[0])]
    if project.starts:
        print('\n## Where it starts')
        for p, line, what in first[:14]:
            print(f'- {p}:{line} ({what})')
        if len(project.starts) > len(first[:14]):
            print(f'- and {len(project.starts) - len(first[:14])} more' + (' in examples and tools' if len(first) <= 14 else ''))
    if project.aside:
        why = collections.defaultdict(list)
        for p, w in project.aside.items():
            why[w].append(p)
        print('\n## Left out')
        for w, some in why.items():
            asked = [x for x in project.known.get('leaveOut', ()) if any(under(p, x) for p in some)] if w == ON_REQUEST else []
            folders = collections.Counter('/'.join(p.split('/')[:2 if p.count('/') > 1 else 1]) for p in some)
            print(f'- {w}: {count(len(some), "file")} ({listing(asked or [f for f, _ in folders.most_common()], 4)})')
    return project


def show_or_correct(args):
    root = project_root(args.project)
    path = store(root) / 'project.json'
    known = {} if args.reset else read_json(path) or {}
    listed = list_files(root)
    if args.leave_out:
        known['leaveOut'] = sorted({*known.get('leaveOut', []), *clean_paths(root, args.leave_out, listed)})
    if args.keep:
        kept = clean_paths(root, args.keep, listed)
        known['keep'] = sorted({*known.get('keep', []), *kept})
        known['leaveOut'] = [x for x in known.get('leaveOut', []) if x not in kept]
    if args.systems_in:
        known['systemsIn'] = clean_paths(root, args.systems_in, listed)
    for spec in args.system or ():
        name, sign, places = spec.partition('=')
        if not sign or not name.strip():
            die(f'--system wants "Name=folder,folder", not {spec}')
        found = clean_paths(root, [x.strip() for x in places.split(',') if x.strip()], listed)
        known.setdefault('systems', {}).pop(name.strip(), None)
        if found:
            known['systems'][name.strip()] = found
    if args.reset or args.leave_out or args.keep or args.systems_in or args.system:
        store(root, make=True)
        write_json(path, {k: v for k, v in known.items() if v})
    project = Project(root, listed)
    if not project.code:
        die(f'no code found in {root} that this skill can read; ideas, tables and documents need no project, only "build"')
    show(project)
    print('\nIf a system is no system, or two belong together, say so once and every command follows it: --system "Name=folder,folder", --systems-in "folder", --leave-out "folder", --keep "folder" for a system that was taken for something around the project (all of it is kept in ' + f'{FOLDER}/project.json).')


def arguments(command):
    p = command('project', show_or_correct, 'Which systems a project has, how they were found, and which files were left out. The options correct that; every other command follows them')
    p.add_argument('--project', default='.', help='the folder of the project; without it, the folder you are in')
    p.add_argument('--system', action='append', metavar='NAME=FOLDER,FOLDER', help='these folders or files are one system of this name; "Name=" forgets it')
    p.add_argument('--systems-in', action='append', metavar='FOLDER', help='every folder in here is a system')
    p.add_argument('--leave-out', action='append', metavar='FOLDER', help='not the project\'s own code, such as a copied library')
    p.add_argument('--keep', action='append', metavar='FOLDER', help='the project\'s own code, although it was left out')
    p.add_argument('--reset', action='store_true', help='forget all corrections')
