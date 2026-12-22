"""Reads the code of a system, or of a whole project: what is in it, who uses whom, what git knows about it, and what looks odd."""
import collections
import math
import os
import re
import time
from datetime import datetime
from pathlib import Path

from .common import FOLDER, clean_paths, clip, code_host, count, die, git, list_files, listing, only_lines, project_of, project_root, read_json, read_own, report_folder, shown_name, under, write_json, EMPTY_TREE
from .hide import hide_all
from .languages import CALLED, language_of, sentence
from .project import Project, read_history

HEAVY_LINES, HEAVY_BRANCHES = 60, 15


def read_modules(project, name, specs):
    """The parts of a report: {name: [paths]}. A path may be a folder, a file, the name of a system, or "Name=path;path"."""
    modules, labelled, each = {}, False, []
    for spec in specs:
        label, sign, path = spec.partition('=')
        if not sign or '/' in label or '\\' in label:
            label, path = '', spec
        labelled = labelled or bool(label)
        each += [(label.strip(), one.strip().replace('\\', '/')) for one in path.split(';') if one.strip()]
    for label, path in each:
        if path in project.systems and not (project.root / path).exists():
            modules.setdefault(label or path, []).extend(project.systems[path])
        elif re.search(r'[*?\[]', path):
            hits = sorted(p.relative_to(project.root).as_posix() for p in project.root.glob(path))
            if not hits:
                die(f'nothing matches {path}')
            modules.setdefault(label or name, []).extend(hits)
        else:
            path = clean_paths(project.root, [path], project.listed)[0]
            modules.setdefault(label or (Path(path).stem if Path(path).suffix else Path(path).name), []).append(path)
    return modules if labelled and len(modules) > 1 else {name: [p for some in modules.values() for p in some]}


class Groups:
    """Which part of the report a file belongs to, and which system of the project it belongs to otherwise."""

    def __init__(self, project, name, modules):
        self.project, self.name, self.modules = project, name, modules
        self.many = len(modules) > 1
        self.paths = [p for some in modules.values() for p in some]
        self.files = {p for p in self.paths if p in project.base.known}
        self.folders = [p for p in self.paths if p not in self.files]
        homes = [p if p in self.folders else os.path.dirname(p) for p in self.paths]
        self.home = os.path.commonpath([h or '.' for h in homes]).replace('\\', '/') if homes and all(homes) else ''
        self.partly = set()

    def own(self, path):
        return path in self.files or any(under(path, f) for f in self.folders)

    def module(self, path):
        for name, some in self.modules.items():
            if any(path == p or p not in self.files and under(path, p) for p in some):
                return name
        return None

    def outer(self, path):
        """The system outside the report that a file belongs to. One that is only partly in the report shows up as its rest."""
        name = self.project.system_of(path)
        return f'{name} (rest)' if name in self.partly else name

    def part(self, path):
        """What the colours stand for: the module, or the folder inside a single system."""
        if self.many:
            return self.module(path) or ''
        rest = self.short(path).split('/')
        return rest[0] if len(rest) > 1 else ''

    def short(self, path):
        return path[len(self.home) + 1:] if self.home and path.startswith(self.home + '/') else path


class Tally:
    """How often something is used, the first places, and the names that are used most."""

    def __init__(self):
        self.n, self.places, self.names = 0, [], collections.Counter()

    def add(self, n, places=(), name=None):
        self.n += n
        self.places += [p for p in places if p not in self.places][:max(0, 6 - len(self.places))]
        if name:
            self.names[name] += n

    def row(self, **more):
        return {**more, 'n': self.n, 'names': [n for n, _ in self.names.most_common(12)], 'places': self.places}


# ---------------------------------------------------------------- the scan

def scan(args):
    began = time.time()
    out = Path(args.out).expanduser().resolve() if args.out else None
    if out and not args.name:  # the same report again, with more in it or with fresh code
        asked = read_json(out / 'request.json')
        if not asked:
            die(f'no report to update in {out.as_posix()}; a new one needs --name and at least one --path')
        root = project_of(out, asked.get('project')) or die('the report does not say which project it belongs to')
        asked = {'paths': [], 'since': '14 days ago', 'days': 90, **asked}
        if not asked['paths'] and not args.path:
            die('this report has no code in it yet; give at least one --path')
        asked['paths'] += [p for p in args.path or [] if p not in asked['paths']]
        asked.update({k: v for k, v in (('since', args.since), ('days', args.days)) if v})
    elif args.name and (args.path or args.all):
        root = project_root(args.project or '.')
        asked = {'name': args.name, 'paths': args.path or ['*every system*'], 'since': args.since or '14 days ago', 'days': args.days or 90}
    else:
        die('a new report needs --name and at least one --path (or --all for every system); to update a report give its folder with --out')
    project = Project(project_root(root))
    if not project.code:
        die(f'no code found in {root} that this skill can read')
    project.base
    everything = asked['paths'] == ['*every system*']
    modules = project.main_systems if everything else read_modules(project, asked['name'], asked['paths'])
    facts = hide_all(read_facts(project, asked, modules, everything))
    out = report_folder(out, project.root, asked['name'])
    out.mkdir(parents=True, exist_ok=True)
    read_own(out / 'facts.json')
    before = read_json(out / 'request.json') or {}
    asked = {**{k: v for k, v in before.items() if k == 'diff'}, **asked}  # the report may also be about a change
    if out.parent.name != FOLDER:
        asked['project'] = project.root.as_posix()
    else:
        del facts['root']  # the report lies in the project
    write_json(out / 'request.json', asked)
    write_json(out / 'facts.json', facts)
    digest(facts, out, len(project.code), time.time() - began)


def read_facts(project, asked, modules, everything=False):
    base, groups = project.base, Groups(project, asked['name'], modules)
    own = [p for p in project.own if groups.own(p)]
    named = lambda p: any(x == p or project.extra(p) and under(x, project.extra(p)) for x in groups.paths)
    beside = {p for p in own if project.is_extra(p) and not named(p)}  # examples and tools belong to it only if somebody asked for them
    if everything:
        beside = {p for name, files in project.systems.items() if name not in modules for p in files}
    own = [p for p in own if p not in beside] or own or [p for p in project.code if groups.own(p)]
    if not own:
        die('no code under: ' + listing([p for some in modules.values() for p in some], 6))
    inside = set(own)
    groups.partly = {} if everything else {s for s in {project.system_of(p) for p in own} if any(p not in inside for p in project.systems.get(s, ()))}
    if not groups.many and groups.partly:  # the whole of its system may be the report itself, called by another name
        groups.partly = {s for s in groups.partly if s in project.systems}
    ids = {p: i for i, p in enumerate(own)}
    links, uses, used_by, tests, taken = (collections.defaultdict(Tally) for _ in range(5))
    packages, home = collections.defaultdict(Tally), {p: groups.module(p) for p in own}
    for p in own:
        f = base.source(p)
        found, outside = base.uses(p)
        for u in found:
            places = [[p, f.line(o)] for o in u.offsets]
            if u.path in inside:
                links[p, u.path].add(u.n, places, u.name or None)
            elif u.path not in project.tests:
                uses[groups.outer(u.path), p].add(u.n, places, u.name or module_name(u.path))
        for name, (n, at) in outside.items():
            packages[name].add(n, [[p, f.line(at)]])
    for p in readers(project, own, inside):
        if everything and p not in project.tests:
            continue  # nobody is outside, apart from examples and tools
        f = base.source(p)
        for u in base.uses(p)[0]:
            if u.path in inside:
                places = [[p, f.line(o)] for o in u.offsets]
                if p in project.tests:
                    tests[p, u.path].add(u.n, places, u.name or None)
                else:
                    used_by[groups.outer(p), u.path].add(u.n, places, u.name or module_name(u.path))
                    taken[u.path, u.name].add(u.n, places)
    folders = {m: project.paths_of(m) for m in modules} if everything else modules
    labels, between = list(modules), collections.defaultdict(Tally)
    if groups.many:
        for (a, b), t in links.items():
            if home[a] != home[b]:
                row = between[labels.index(home[a]), labels.index(home[b])]
                row.add(t.n, t.places[:2])
                row.names.update(t.names or {module_name(b): t.n})
    changes = read_changes(project, own, asked['since'])
    history = read_history(project, asked['days'], groups.module)
    rows = [file_row(project, groups, p, ids[p], changes, history) for p in own]
    findings = find_problems(project, groups, own, rows, links, uses, used_by, between, labels, tests)
    seen = history['groups'] if history else {}
    by_module = collections.defaultdict(list)
    for r in rows:
        by_module[home[r['path']]].append(r)
    return {
        'system': asked['name'], 'project': project.name, 'root': project.root.as_posix(), 'whole': everything, 'home': groups.home, 'paths': asked['paths'], 'about': project.about('') if everything else '',
        'scanned': datetime.now().strftime('%Y-%m-%d %H:%M'), 'head': changes['head'], 'since': changes['since'], 'web': code_host(project.root),
        'languages': collections.Counter(base.source(p).language.name for p in own).most_common(), 'plain': project.plain(own),
        'modules': [{'name': m, 'paths': folders[m][:40], 'files': len(by_module[m]), 'lines': sum(r['lines'] for r in by_module[m]), 'changed': sum(r['changed'] for r in by_module[m]),
                     'about': next((s for s in (project.about(x) for x in folders[m] if x.strip('/') and x not in groups.files) if s), ''), **seen.get(m, {'commits': 0, 'last': None})} for m in modules],
        'moduleLinks': [t.row(**{'from': a, 'to': b, 'both': (b, a) in between}) for (a, b), t in between.items()],
        'files': rows,
        'links': [t.row(**{'from': ids[a], 'to': ids[b], 'both': (b, a) in links}) for (a, b), t in links.items()],
        'uses': grouped(uses, ids), 'usedBy': grouped(used_by, ids),
        'taken': [t.row(file=ids[p], name=name) for (p, name), t in sorted(taken.items(), key=lambda x: -x[1].n)[:60] if name],
        'packages': [t.row(name=name) for name, t in sorted(packages.items(), key=lambda x: -x[1].n)][:60],
        'starts': [[p, line, what] for p, line, what in project.starts if p in inside][:20],
        'tests': tested(tests), 'findings': findings, 'commits': changes['commits'],
        'projectMap': project_map(project, inside, changes, history),
        'history': {k: v for k, v in history.items() if k in ('days', 'from', 'to', 'commits', 'here')} if history else None,
        'beside': project.told(p for p in project.own if p in beside and p not in inside), 'leftOut': dict(collections.Counter(project.aside.values())),
    }


def readers(project, own, inside):
    """The other files that may use one of these. In a big project a quick look at the words of a file spares reading most of them."""
    base = project.base
    others = [p for p in project.code if p not in inside]
    if len(others) < 700:
        return others
    wanted = {name.rpartition('.')[2] for p in own for name in base.source(p).top}
    for p in own:
        parts = p.rsplit('.', 1)[0].split('/')
        wanted.update(parts[-3:])
        wanted.update(w for x in parts[-2:] for w in re.findall(r'\w+', x))
    wanted.update(w for name in base.js_packages for w in re.findall(r'\w+', name))
    return [p for p in others if wanted & base.source(p).all_words]


def grouped(table, ids):
    rows = {}
    for (group, path), t in table.items():
        row = rows.setdefault(group, {'tally': Tally(), 'links': []})
        row['tally'].add(t.n, t.places[:2])
        row['tally'].names.update(t.names)
        row['links'].append({'file': ids[path], 'n': t.n, 'places': t.places[:3]})
    return sorted((r['tally'].row(group=g, links=sorted(r['links'], key=lambda l: -l['n'])) for g, r in rows.items()), key=lambda r: -r['n'])


def tested(tests):
    by = collections.defaultdict(Tally)
    for (test, path), t in tests.items():
        by[test].add(t.n, t.places[:1])
        by[test].names.update({path: t.n})
    return [{'path': p, 'n': t.n, 'files': [n for n, _ in t.names.most_common(8)]} for p, t in sorted(by.items(), key=lambda x: -x[1].n)]


def file_row(project, groups, path, i, changes, history):
    f = project.base.source(path)
    called = [d for d in f.decls if d.kind in CALLED]
    size = lambda d: f.line(d.end) - f.line(d.start) + 1
    longest = max(called, key=size, default=None)
    hardest = max(called, key=f.branches, default=None)
    ranges = changes['ranges'].get(path, [])
    tops = [d for d in f.decls if not d.owner or d.owner in ('', None) or d.kind not in (*CALLED, 'property', 'value') and '.' not in d.owner]
    main, bare = max(tops, key=size, default=None), lambda name: re.sub(r'[\W_]', '', name).lower()
    main = next((d for d in tops if bare(d.name) == bare(module_name(path))), None) or (main if main and size(main) * 2 > sum(map(size, tops)) else None)
    doc = f.about or (f.doc(main) if main else '')  # the comment of a small helper would say something wrong about the whole file
    return {'id': i, 'path': path, 'name': shown_name(path), 'short': groups.short(path), 'folder': groups.part(path), 'kind': f.language.name, 'lines': f.line_count,
            'code': sum(1 for l in f.code.split('\n') if l.strip()), 'declares': [[d.name, f.line(d.start), f.line(d.end)] for d in [d for d in tops if d.public][:14] or tops[:8]], 'functions': len(called), 'doc': clip(doc, 400),
            'longest': {'name': longest.full, 'lines': size(longest), 'line': f.line(longest.start), 'end': f.line(longest.end)} if longest else None,
            'hardest': {'name': hardest.full, 'branches': f.branches(hardest), 'line': f.line(hardest.start), 'end': f.line(hardest.end)} if hardest else None,
            'changed': sum(b - a + 1 for a, b in ranges), 'ranges': ranges, 'isNew': path in changes['new'], 'commits': history['files'].get(path, 0) if history else 0}


def module_name(path):
    """What a whole file is called by those who import it."""
    *folders, name = path.split('/')
    stem = name.split('.')[0]
    if stem in ('index', '__init__', 'mod', 'lib', 'main', 'init'):
        return next((f for f in reversed(folders) if f not in ('src', 'lib', 'source')), stem)
    return stem


def project_map(project, inside, changes, history):
    rows = []
    for name, files in project.systems.items():
        lines = {p: project.base.source(p).line_count for p in files}
        mine = sum(n for p, n in lines.items() if p in inside)
        seen = history['systems'].get(name, {}) if history else {}
        rows.append({'name': name, 'files': len(files), 'lines': sum(lines.values()), 'changed': sum(changes['all'].get(p, 0) for p in files), 'here': mine > 0, 'mine': mine, 'commits': seen.get('commits', 0), 'last': seen.get('last')})
    return sorted(rows, key=lambda r: -r['lines'])


def read_changes(project, own, since):
    """What git says about these files since a date or a commit: changed lines, new files, the last commits."""
    root, inside = project.root, set(own)
    none = {'since': None, 'ranges': {}, 'new': set(), 'commits': [], 'all': {}, 'head': None}
    if git(root, 'rev-parse', '--git-dir') is None:
        return none
    paths = own if len(own) < 60 else sorted({p.rsplit('/', 1)[0] if '/' in p else '.' for p in own})
    paths = paths if len(paths) < 200 else ['.']  # the length of a command has an end, on Windows sooner than elsewhere
    named = (git(root, 'rev-parse', '--verify', '-q', f'{since}^{{commit}}') or '').strip()  # a commit instead of a date
    base = named or (git(root, 'rev-list', '-1', f'--before={since}', 'HEAD') or '').strip() or EMPTY_TREE
    ranges, path = {}, None
    for line in (git(root, 'diff', '-U0', '--no-color', '--no-renames', '--relative', base, '--', *paths) or '').split('\n'):
        if line.startswith('+++ '):
            path = line[6:].rstrip('\t') if line.startswith('+++ b/') else None
        elif line.startswith('@@') and path in inside:
            m = re.match(r'@@ -\S+ \+(\d+)(?:,(\d+))? @@', line)
            first, n = int(m.group(1)), int(m.group(2) or 1)
            if n:
                ranges.setdefault(path, []).append([first, first + n - 1])
    new = set((git(root, 'diff', '--name-only', '--diff-filter=A', '--no-renames', '--relative', base, '--', *paths) or '').split('\n')) & inside
    for p in set((git(root, 'ls-files', '-o', '--exclude-standard', '--', *paths) or '').split('\n')) & inside:
        new.add(p)
        ranges[p] = [[1, max(1, project.base.source(p).line_count)]]
    everything = {}
    for line in (git(root, 'diff', '--numstat', '--no-renames', '--relative', base) or '').split('\n'):
        cells = line.split('\t')
        if len(cells) == 3 and cells[0].isdigit():
            everything[cells[2]] = int(cells[0])
    start = int(git(root, 'log', '-1', '--format=%ct', named) or 0) + 1 if named else int(re.search(r'--max-age=(\d+)', git(root, 'rev-parse', f'--since={since}')).group(1))
    log = [l.split('\t', 3) for l in (git(root, 'log', '-12', '--format=%h%x09%cs%x09%ct%x09%s', '--', *paths) or '').split('\n') if l.count('\t') >= 3]
    head = (git(root, 'log', '-1', '--format=%h%x09%cs%x09%s') or '').strip().split('\t', 2)
    loose = [l for l in (git(root, 'status', '--porcelain', '--untracked-files=all', '--', *paths) or '').split('\n') if language_of(l.strip('"'))]
    return {'since': {'label': since, 'commit': base[:8], 'date': datetime.fromtimestamp(start).strftime('%Y-%m-%d'), 'commits': int(git(root, 'rev-list', '--count', f'--since={start}', 'HEAD', '--', *paths) or 0)},
            'ranges': ranges, 'new': new, 'all': everything, 'commits': [{'hash': c[0], 'date': c[1], 'title': c[3], 'new': int(c[2]) >= start} for c in log],
            'head': {**dict(zip(('hash', 'date', 'title'), head)), 'open': len(loose)} if len(head) == 3 else None}


# ---------------------------------------------------------------- what to look at

FINDINGS = {'mutual': 'Use each other', 'circle': 'Go round in a circle', 'heavy': 'Long or branchy', 'unused': 'Possibly unused', 'testonly': 'Only tests use it', 'left': 'Left open in the code'}
FOUND_BY_NAME = re.compile(r'^(?:main|setup|teardown|init|default|constructor|toString|toJSON|valueOf|equals|hashCode|compareTo|clone|finalize|dispose|__\w+__|test\w*|Test\w*|Main|ToString|Equals|GetHashCode|Dispose|Close|describe|hash|encode|decode|register|boot|up|down|handle|run|call|invoke|perform|initialize|build|_\w+|render|componentDidMount|componentDidUpdate|componentWillUnmount|getServerSideProps|getStaticProps|getStaticPaths|generateMetadata|generateStaticParams|loader|action|meta|links|headers|middleware|config|metadata|revalidate|dynamic|runtime|GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS|load|fetch|scheduled|queue|email|tail|alarm|on[A-Z]\w*|On[A-Z]\w*)$')
LEFT_OPEN = re.compile(r'(?:(?://|\#|/\*|--|<!--)[^\n]*?|^[ \t]*\*[^\n]*?)\b(TODO|FIXME|HACK|XXX)\b(?:\([^)\n]*\))?[\s:]*([^\n]*)', re.M)


def find_problems(project, groups, own, rows, links, uses, used_by, between, labels, tests):
    base, found = project.base, []
    for (a, b), t in between.items():
        if a < b and (b, a) in between:
            back = between[b, a]
            say = [listing([n for n, _ in x.names.most_common(3)], 3) for x in (t, back)]
            found.append({'kind': 'mutual', 'title': f'{labels[a]} ⇄ {labels[b]}', 'modules': True, 'places': [t.places[0], back.places[0]], 'weight': min(t.n, back.n),
                          'detail': f'{labels[a]} uses {say[0]} ({count(t.n)}); {labels[b]} uses {say[1]} ({count(back.n)}).'})
    into, back = ({r['group']: r for r in grouped(x, collections.defaultdict(int))} for x in (uses, used_by))
    for name in () if groups.many else into.keys() & back.keys():
        a, b = into[name], back[name]
        found.append({'kind': 'mutual', 'title': f'{groups.name} ⇄ {name}', 'modules': True, 'places': [a['places'][0], b['places'][0]], 'weight': min(a['n'], b['n']),
                      'detail': f"{groups.name} uses {listing(a['names'], 3)} ({count(a['n'])}); {name} uses {listing(b['names'], 3)} ({count(b['n'])})."})
    if not groups.many or len(own) < 400:
        for ring in circles([p for p in own if base.source(p).language.family != 'rust'], links):  # the modules of a crate are one piece, there it is normal
            if len(ring) == 2:
                a, b = sorted(ring)
                t, back_ = links[a, b], links[b, a]
                if not groups.many or groups.module(a) == groups.module(b):
                    found.append({'kind': 'mutual', 'title': f'{shown_name(a)} ⇄ {shown_name(b)}', 'places': [t.places[0], back_.places[0]], 'weight': min(t.n, back_.n), 'detail': f'They use each other: {count(t.n)} one way, {count(back_.n)} the other.'})
            else:
                way = shortest_ring(ring, links)
                found.append({'kind': 'circle', 'title': f'{len(ring)} files', 'weight': len(ring), 'places': [links[a, b].places[0] for a, b in zip(way, way[1:] + way[:1])],
                              'detail': 'Each of them leads to all the others: ' + listing([shown_name(p) for p in ring], 9) + '. The shortest way round: ' + ' → '.join(shown_name(p) for p in [*way, way[0]]) + '.'})
    found += unused(project, groups, own, tests)
    for p in own:
        f = base.source(p)
        for d in f.decls:
            if d.kind in CALLED and d.body is not None:
                lines, forks = f.line(d.end) - f.line(d.start) + 1, f.branches(d)
                if lines >= HEAVY_LINES and forks >= 4 or forks >= HEAVY_BRANCHES:
                    found.append({'kind': 'heavy', 'title': d.full, 'file': shown_name(p), 'detail': f'{count(lines, "line")}, {count(forks, "branch", "branches")}.', 'places': [[p, f.line(d.start), f.line(d.end)]], 'lines': lines, 'branches': forks, 'weight': lines + 3 * forks})
        for m in LEFT_OPEN.finditer(f.text):
            if f.code[m.start(1):m.end(1)].strip() or len(m.group(2).strip(' */#-.')) < 4:
                continue  # a name in the code, not a note
            line = f.line(m.start(1))
            found.append({'kind': 'left', 'title': shown_name(p), 'detail': clip(f'{m.group(1)}: {m.group(2).strip(" */#-")}', 180), 'places': [[p, line]], 'weight': m.group(1) in ('FIXME', 'HACK')})
    order = list(FINDINGS)
    return sorted(found, key=lambda r: (order.index(r['kind']), not r.get('modules'), -(r.get('weight') or 0)))


def circles(own, links):
    """Sets of files of which each leads to every other (Tarjan's way, without recursion)."""
    out, at, low, stack, on, n = [], {}, {}, [], set(), 0
    follow = collections.defaultdict(list)
    for a, b in links:
        follow[a].append(b)
    for start in own:
        if start in at:
            continue
        work = [(start, iter(follow[start]))]
        at[start] = low[start] = n
        n += 1
        stack.append(start)
        on.add(start)
        while work:
            p, more = work[-1]
            for q in more:
                if q not in at:
                    at[q] = low[q] = n
                    n += 1
                    stack.append(q)
                    on.add(q)
                    work.append((q, iter(follow[q])))
                    break
                if q in on:
                    low[p] = min(low[p], at[q])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[p])
                if low[p] == at[p]:
                    ring = []
                    while True:
                        q = stack.pop()
                        on.discard(q)
                        ring.append(q)
                        if q == p:
                            break
                    if len(ring) > 1:
                        out.append(ring)
    return sorted(out, key=len, reverse=True)


def shortest_ring(ring, links):
    """The shortest way round inside a set of files that all lead to each other."""
    follow, inside, best = collections.defaultdict(list), set(ring), None
    for a, b in links:
        if a in inside and b in inside:
            follow[a].append(b)
    for start in ring[:60]:
        came, line = {start: None}, collections.deque([start])
        while line:
            p = line.popleft()
            for q in follow[p]:
                if q == start:
                    way = [p]
                    while came[way[-1]] is not None:
                        way.append(came[way[-1]])
                    if best is None or len(way) < len(best):
                        best = way[::-1]
                    line.clear()
                    break
                if q not in came:
                    came[q] = p
                    line.append(q)
    return best or ring[:2]


def unused(project, groups, own, tests):
    """Declarations whose name stands nowhere else. Only names are compared, so a common name hides an unused one, never the other way round."""
    base, candidates = project.base, []
    said, elsewhere = collections.Counter(), collections.Counter()
    for p in own:
        said.update(base.source(p).words)
    bare = lambda d: d.name.lstrip('#')  # a private method of JavaScript
    declared = collections.Counter(d.name for p in own for d in base.source(p).decls)
    given, foreign = given_out(project, own), from_outside(project)
    for p in own:
        f = base.source(p)
        if f.language.name in ('C', 'C++') and p.endswith(('.h', '.hpp', '.hh')) or project.is_extra(p):
            continue
        for d in f.decls:
            if d.kind in ('property', 'module', 'extension', 'constructor', 'macro') or d.marks or {'override', 'extern', 'virtual', 'abstract', 'partial', 'declare', 'operator'} & d.words or FOUND_BY_NAME.match(d.name) or len(d.name) < 3:
                continue
            if d.public and f.language.family != 'js' and project.library(p) or 'static' in d.words and d.kind == 'class' and re.search(r'\(\s*this\s', f.code[d.start:d.end]) or d.owner in foreign or d.name in foreign and d.kind not in CALLED:
                continue
            if d.kind == 'method' and (declared[d.name] > 1 or d.owner.rpartition('.')[2] in given or f.language.family == 'c') or d.kind != 'method' and d.owner and f.language.family in ('c', 'js') or f.language.name in ('Vue', 'Svelte', 'Astro'):
                continue
            inside = len(re.findall(r'(?<![\w$])' + re.escape(bare(d)) + r'(?![\w$])', f.code[d.start:d.end])) if d.kind in CALLED else 1
            if said[bare(d)] - declared[d.name] - (inside - 1 if declared[d.name] == 1 else 0) <= 0 and d.name not in given:
                candidates.append((p, d))
    names = {bare(d) for _, d in candidates}
    in_tests, inside_ = collections.Counter(), set(own)
    for p in project.code if names else ():
        if p not in inside_:
            hit = names & base.source(p).all_words
            (in_tests if p in project.tests else elsewhere).update(hit)
    other = said_outside_code(project, names - set(elsewhere))
    out = []
    for p, d in candidates:
        if elsewhere[bare(d)] or bare(d) in other:
            continue
        f, what = base.source(p), {'method': 'method', 'function': 'function', 'value': 'constant'}.get(d.kind, d.kind)
        kind = 'testonly' if in_tests[bare(d)] else 'unused'
        out.append({'kind': kind, 'title': d.full, 'file': shown_name(p), 'places': [[p, f.line(d.start), f.line(d.end)]], 'weight': f.line(d.end) - f.line(d.start) + 1,
                    'detail': f'Outside of tests nothing names this {what}.' if kind == 'testonly' else f'Nothing else in the project names this {what}' + (', but others may, since it is public.' if d.public and f.language.family == 'rust' else '.')})
    whole = {(f['places'][0][0], f['title']) for f in out}
    return [f for f in out if (f['places'][0][0], f['title'].rpartition('.')[0]) not in whole]


def from_outside(project):
    """Types built on one that the project does not declare: their methods may be called by whoever made that one."""
    base, on = project.base, {}
    for p in project.code:
        f = base.source(p)
        for d in f.decls:
            if d.kind not in CALLED and d.kind not in ('value', 'property', 'macro', 'module', 'type'):
                on.setdefault(d.full, set()).update(f.bases(d))
    known, out = {n.rpartition('.')[2] for n in on}, set()
    while True:
        names = {n.rpartition('.')[2] for n in out}
        more = {n for n, bases in on.items() if n not in out and any(b not in known or b in names for b in bases)}
        if not more:
            return out
        out |= more


def given_out(project, own):
    """Names that a package offers to the world: nobody in the project needs to use them."""
    base, out = project.base, set()
    seen, line = set(), [p for name in base.js_packages for p in base.js_doors(name)]
    while line and len(seen) < 3000:
        q = line.pop()
        if q in seen:
            continue
        seen.add(q)
        g = base.source(q)
        out.update(n for n, d in g.top.items() if d.public)
        for i in g.imports:
            if i.kind == 'export':
                out.update(there for there, _ in i.names if there != '*')
                target = base.js_file(q, i.spec)
                if target:
                    line.append(target)
    for p in own:
        if p.endswith('__init__.py'):
            out.update(here for i in base.source(p).imports for _, here in i.names)
            out.update(re.findall(r'["\'](\w+)["\']', (re.search(r'__all__\s*=\s*[\[(](.*?)[\])]', base.source(p).text, re.S) or [None, ''])[1]))
    return out


OTHER_FILES = ('*.html', '*.htm', '*.xml', '*.yml', '*.yaml', '*.json', '*.toml', '*.ini', '*.cfg', '*.tpl', '*.hbs', '*.ejs', '*.pug', '*.jinja', '*.j2', '*.md', '*.mdx', '*.rst', '*.txt', '*.sql', '*.graphql', '*.gql', '*.proto',
               '*.gradle', '*.cmake', 'CMakeLists.txt', 'Makefile', '*.mk', '*.sh', '*.ps1', '*.bat', 'Dockerfile*', '*.tscn', '*.tres', '*.xaml', '*.razor', '*.cshtml', '*.prefab', '*.asset', '*.unity', '*.ipynb')


NOT_OURS = [f':(exclude,glob)**/{x}' for x in ('facts.json', 'changes.json', 'report.json', 'report.html', 'visual-briefs/**', 'skills/visual-tldr/**')]  # our reports name everything


def said_outside_code(project, names):
    """Which of these names stand in templates, settings, docs or scripts: from there they may be called, or be meant for others."""
    if not names:
        return set()
    out, names = set(), sorted(names)
    if git(project.root, 'rev-parse', '--git-dir') is None:
        pattern = re.compile(r'\b(' + '|'.join(map(re.escape, names)) + r')\b')
        for p in list_files(project.root, [x.lstrip('*') for x in OTHER_FILES if x.startswith('*.')]):
            if (project.root / p).stat().st_size < 1_000_000:
                out.update(pattern.findall((project.root / p).read_text(encoding='utf-8', errors='replace')))
        return out
    for i in range(0, len(names), 250):
        found = git(project.root, 'grep', '--untracked', '-I', '-h', '-o', '-w', '-F', *[x for n in names[i:i + 250] for x in ('-e', n)], '--', *OTHER_FILES, *NOT_OURS, seconds=30)
        out.update((found or '').split('\n'))
    return out


# ---------------------------------------------------------------- what is printed for the one who writes the brief

def digest(d, out, scanned, seconds):
    say, files = print, d['files']
    lines, changed = sum(f['lines'] for f in files), sum(f['changed'] for f in files)
    short = {f['path']: f['short'] for f in files}
    where = lambda p: f'{short.get(p[0], p[0])}:{p[1]}' + (f'-{p[2]}' if len(p) > 2 and p[2] != p[1] else '')
    since, many = d['since'], len(d['modules']) > 1
    say(f"# {d['system']} in {d['project']}  ({scanned:,} files read in {seconds:.1f} s)" + (f"\n{d['about']}" if d['about'] else ''))
    if many:
        say('\n## Parts')
        for m in d['modules'][:40]:
            say(f"- {m['name']}: {count(m['files'], 'file')}, {count(m['lines'], 'line')}" + (f", {m['changed']:,} changed" if m['changed'] else '') + (f", {count(m['commits'], 'commit')} in {d['history']['days']} days" if d['history'] else '')
                + (f' — {m["about"]}' if m['about'] else ''))
        say('\n## Who uses whom (places)')
        for l in sorted(d['moduleLinks'], key=lambda l: -l['n'])[:36]:
            say(f"- {d['modules'][l['from']]['name']} → {d['modules'][l['to']]['name']} ({l['n']}): {listing(l['names'], 5)}; e.g. {where(l['places'][0])}")
        if len(d['moduleLinks']) > 36:
            say(f"- and {len(d['moduleLinks']) - 36} weaker ones in facts.json")
        lonely = [m['name'] for i, m in enumerate(d['modules']) if not any(i in (l['from'], l['to']) for l in d['moduleLinks'])]
        if lonely:
            say(f"- no link by name to the others: {listing(lonely, 12)}")
    elif d['home']:
        say(f"paths below are relative to {d['home']}/")
    say(f"\n{count(len(files), 'file')}, {count(lines, 'line')} ({', '.join(f'{n} {k}' for n, k in d['languages'][:4])})" + (f", {changed:,} lines added or changed since {since['date']}" if since else '; not in git, so nothing is known about changes'))
    if d['plain']:
        say(f"{only_lines(d['plain'])}. Read that code yourself.")
    if d['starts']:
        say('Starts at: ' + listing([f'{where([p, line])} ({what})' for p, line, what in d['starts']], 6))
    into = collections.Counter()
    for l in d['links']:
        into[l['to']] += l['n']
    for g in d['usedBy']:
        for l in g['links']:
            into[l['file']] += l['n']
    say('\n## Files that matter most (by how much others use them, and by size)')
    ranked = sorted(files, key=lambda f: -(into[f['id']] * 3 + f['lines']))
    for f in ranked[:12 if many else 34]:
        hard = f['hardest']
        say(f"- {f['short']} ({count(f['lines'], 'line')}, used in {count(into[f['id']])}" + (f", {f['changed']:,} changed" if f['changed'] else '') + (', new' if f['isNew'] else '') + ')'
            + (f": {listing(dict.fromkeys(d[0] for d in f['declares']), 6)}" if f['declares'] else '') + (f". {sentence(f['doc'])}" if f['doc'] else '') + (f" Most branches: {hard['name']} at {hard['line']} ({hard['branches']})" if hard and hard['branches'] > 9 else ''))
    if len(ranked) > (12 if many else 34):
        say('- and ' + listing([f['short'] for f in ranked[12 if many else 34:]], 20))
    if d['taken']:
        say('\n## What others take from it')
        for t in d['taken'][:14]:
            say(f"- {t['name']} ({files[t['file']]['short']}): {count(t['n'])}, e.g. {where(t['places'][0])}")
    for title, table in (('It uses these systems', d['uses']), ('These systems use it', d['usedBy'])):
        if table or not d['whole']:
            say(f'\n## {title}')
        for g in table[:14]:
            say(f"- {g['group']} ({g['n']}): {listing(g['names'], 6)}; e.g. {where(g['places'][0])}")
        if len(table) > 14:
            say('- and ' + listing([f"{g['group']} ({g['n']})" for g in table[14:]], 20))
        if not table and not d['whole']:
            say('- none found')
    if d['packages']:
        say('\n## From outside the project')
        say('- ' + ', '.join(f"{p['name']} ({p['n']})" for p in d['packages'][:24]))
    say(f"\n## Tests that use it: {len(d['tests'])}" + (' (' + listing([Path(t['path']).name for t in d['tests']], 8) + ')' if d['tests'] else ''))
    say('\n## Worth a look')
    for kind, title in FINDINGS.items():
        rows = [f for f in d['findings'] if f['kind'] == kind]
        if rows:
            say(f'{title} ({len(rows)}):')
            for f in rows[:10]:
                say(f"- {f['title']}: {f['detail']} " + ' / '.join(where(p) for p in f['places'][:4]))
            if len(rows) > 10:
                say(f'- and {len(rows) - 10} more in facts.json')
    h = d['history']
    if h:
        order = sorted(d['projectMap'], key=lambda r: (-r['commits'], r['name']))
        say(f"\n## What changes most ({count(h['commits'], 'commit')}, {h['from']} to {h['to']})")
        say('- ' + ', '.join(f"{r['name']} {r['commits']}" for r in order[:12] if r['commits']) + ('' if d['whole'] else f". This report's code: {count(h['here']['commits'], 'commit')}"))
    if d['commits']:
        say(f"\n## The last commits that touched it ({since['commits'] or 'none'} since {since['date']})")
        for c in d['commits'][:8]:
            say(f"- {c['date']} {c['hash']} {c['title'][:110]}")
    if d['head']:
        say(f"\nRead at commit {d['head']['hash']} ({d['head']['date']})" + (f", with {count(d['head']['open'], 'file')} not committed" if d['head']['open'] else ''))
    if d['beside']:
        say('Around it, so not in this report: ' + ', '.join(f"{x['name']} ({count(x['files'], 'file')})" for x in d['beside'][:12]) + '. Name such a folder with --path to have it in one.')
    if d['leftOut']:
        say('Left out: ' + ', '.join(f'{count(n, "file")} ({why})' for why, n in d['leftOut'].items()))
    say(f"\nSaved: {(out / 'facts.json').as_posix()}")


# ---------------------------------------------------------------- finding a topic

def find(args):
    """Where the project talks about a topic. Systems that use many of the words come before those that repeat one, and a word that stands everywhere says little."""
    project = Project(project_root(args.project))
    words = [w.lower() for w in args.words]
    pattern = '[A-Za-z0-9_]*(' + '|'.join(map(re.escape, words)) + ')[A-Za-z0-9_]*'
    hits, known = collections.Counter(), set(project.code)

    def said(text):
        """The words in one name. A short one has to be a part of its own: "ai" is in EnemyAI, not in "wait"."""
        parts = {p.lower() for p in re.findall(r'[A-Z]+(?![a-z])|[A-Z]?[a-z]+', text)}
        return [w for w in words if w in text.lower() and (len(w) > 3 or w in parts)]
    docs = {p for p in project.listed if p.lower().endswith(('.md', '.mdx', '.rst', '.adoc')) and not project.left_out(p)}
    endings = sorted({'*.' + p.rsplit('.', 1)[-1] for p in known | docs if '.' in p})
    found = git(project.root, 'grep', '-o', '-i', '-I', '-E', '--untracked', '-e', pattern, '--', *endings, seconds=40) if endings else ''
    if found is not None or git(project.root, 'rev-parse', '--git-dir'):
        for (path, text), n in collections.Counter(l.partition(':')[::2] for l in (found or '').split('\n') if ':' in l).items():
            hits.update({(path, w): n for w in said(text)})
    else:
        for path in known | docs:
            for m in re.finditer(pattern, (project.root / path).read_text(encoding='utf-8', errors='replace'), re.I):
                hits.update((path, w) for w in said(m.group()))
    systems, told = {}, collections.Counter()
    for (path, word), n in hits.items():
        if path in docs:
            told[path] += n
        elif path in known and path not in project.tests:
            row = systems.setdefault(project.system_of(path), {'words': collections.Counter(), 'files': collections.Counter()})
            row['words'][word] += n
            row['files'][path] += n
    spread = collections.Counter(w for row in systems.values() for w in row['words'])
    weight = {w: math.log2(1 + len(systems) / n) for w, n in spread.items()}
    named = lambda path: [w for w in words if w in path.rsplit('/', 1)[-1].lower()]

    def score(name, row):
        in_names = {w: sum(w in p.rsplit('/', 1)[-1].lower() for p in row['files']) for w in row['words']}
        return sum(weight[w] * (math.log2(1 + n) + 2 * math.log2(1 + in_names[w]) + 4 * (w in name.lower())) for w, n in row['words'].items())
    print(f'Systems that mention {", ".join(words)}:')
    around = lambda name: name not in project.main_systems and name in project.systems
    ranked = sorted(systems.items(), key=lambda r: (around(r[0]), -score(*r)))
    for name, row in ranked[:args.top]:
        files = [p for p in row['files'] if named(p)]
        print(f'- {name}: ' + ', '.join(f'{w} {n}' for w, n in row['words'].most_common()) + f" in {count(len(row['files']), 'file')}" + (', not the project itself' if around(name) else ''))
        print('    most: ' + ', '.join(f'{p} ({n})' for p, n in row['files'].most_common(5)) + (f'; named so: {listing(sorted(files), 6)}' if files else ''))
    if len(ranked) > args.top:
        print(f'- and {len(ranked) - args.top} more with fewer: ' + listing([n for n, _ in ranked[args.top:]], 25))
    if not ranked:
        print('- none. Try other words that the code might use for it.')
    if told:
        print('Docs that mention them: ' + ', '.join(f'{p} ({told[p]})' for p in sorted(told, key=lambda p: (-len(named(p)), -told[p]))[:10]))
    print('A word can mean something else here (a "session" may be a database one), so look into a file before you take it.')


# ---------------------------------------------------------------- the commands

def arguments(command):
    where = 'the folder of the project; without it, the folder you are in'
    p = command('find', find, 'Which systems and files are about some words, by what their code, names and docs say')
    p.add_argument('words', nargs='+', help='several words for the same thing find more, e.g. login session token')
    p.add_argument('--project', default='.', help=where)
    p.add_argument('--top', type=int, default=8, help='how many systems to show with their files')

    p = command('scan', scan, 'Reads code into facts.json: sizes, who uses whom, packages, tests, history, and what looks wrong')
    p.add_argument('--name', help='what the report is called; needed for a new one')
    p.add_argument('--path', action='append', metavar='PATH', help='a folder, a file or a pattern, or the end of its path; "Name=folder" or "Name=a.ts;b.ts" makes a part with this name; can be given many times')
    p.add_argument('--all', action='store_true', help='every system of the project, for an overview')
    p.add_argument('--project', help=where)
    p.add_argument('--out', help='the report folder; without it, one in the project. With only this, an existing report is read afresh')
    p.add_argument('--since', help='marks what changed since a date, a time ("2026-01-31 18:30", "3 days ago") or a commit; 14 days without it')
    p.add_argument('--days', type=int, help='how far back to count commits; 90 without it')
