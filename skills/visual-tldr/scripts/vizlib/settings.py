"""Reads settings, tables and lists of packages, to tell which value was changed from what to what.

YAML and TOML are read by a small reader of our own: it knows what settings are made of, not every corner of these languages.
"""
import collections
import csv
import io
import json
import re

from .resolve import loose_json

NUMBER = re.compile(r'[-+]?(?:\d[\d_]*(?:\.\d+)?|\.\d+)(?:[eE][-+]?\d+)?')
WORDS = {'true': True, 'yes': True, 'on': True, 'false': False, 'no': False, 'off': False, 'null': None, '~': None, '': None}


def scalar(text, yaml=False):
    """A plain value the way it is written in a file: 12, 0.5, true, "text"."""
    s = text.strip()
    if len(s) > 1 and s[0] == s[-1] and s[0] in '"\'':
        return s[1:-1]
    if s.lower() in WORDS and (yaml or s.lower() in ('true', 'false')):
        return WORDS[s.lower()]
    if NUMBER.fullmatch(s):
        n = float(s.replace('_', ''))
        return int(n) if n.is_integer() and '.' not in s and 'e' not in s.lower() else n
    return s


def cut_comment(line, sign='#'):
    """A line without the comment at its end. A sign inside quotes is no comment."""
    quote = ''
    for i, c in enumerate(line):
        if quote:
            quote = '' if c == quote else quote
        elif c in '"\'' and (not i or line[i - 1] in ' \t=:[{,('):
            quote = c
        elif c == sign and (not i or line[i - 1] in ' \t'):
            return line[:i].rstrip()
    return line.rstrip()


def flow(text, yaml=True):
    """[a, b] and {a: b} on one line."""
    s = text.strip()
    if s[:1] not in '[{' or s[-1:] not in ']}':
        return scalar(s, yaml)
    parts, deep, quote, start = [], 0, '', 1
    for i, c in enumerate(s[1:-1], 1):
        if quote:
            quote = '' if c == quote else quote
        elif c in '"\'':
            quote = c
        elif c in '[{(':
            deep += 1
        elif c in ']})':
            deep -= 1
        elif c == ',' and not deep:
            parts.append(s[start:i])
            start = i + 1
    parts = [p.strip() for p in [*parts, s[start:-1]] if p.strip()]
    if s[0] == '[':
        return [flow(p, yaml) for p in parts]
    out = {}
    for p in parts:
        key, _, x = p.partition('=' if not yaml else ':')
        out[key.strip().strip('"\'')] = flow(x, yaml)
    return out


# ---------------------------------------------------------------- YAML

YAML_KEY = re.compile(r'("(?:\\.|[^"\\])*"|\'(?:[^\']|\'\')*\'|[^\s#:{}\[\],&*!|>\'"%@`-][^#:]*?|-[^\s#:][^#:]*?|[^\s:{}\[\]]+(?::[^\s:]+)+)\s*:(?=\s|$)')


def read_yaml(text):
    """(data, {path of a value: its line})"""
    rows, block = [], None  # (indent, line number, text)
    for n, raw in enumerate(text.replace('\t', '  ').split('\n'), 1):
        indent = len(raw) - len(raw.lstrip(' '))
        if block is not None:  # a text over several lines, after | or >
            if not raw.strip() or indent > block[0]:
                block[1].append(raw.strip())
                continue
            block = None
        line = cut_comment(raw)
        if not line.strip() or line.startswith('%'):
            continue
        rows.append([indent, n, line.strip()])
        m = re.search(r'(?:^|[\s:-])([|>][+-]?\d?)$', line)
        if m:
            block = (indent, [])
            rows[-1].append(block[1])
    parts, lines = [[]], {}
    for r in rows:
        if r[2] == '---' or r[2].startswith('--- '):
            parts.append([])
        elif r[2] != '...':
            parts[-1].append(r)
    parts = [p for p in parts if p]
    if len(parts) < 2:
        return (yaml_node(parts[0], 0, '', lines)[0] if parts else {}), lines
    out = {}
    for i, p in enumerate(parts, 1):  # several documents in one file, as Kubernetes has them
        at = {}
        data = yaml_node(p, 0, '', at)[0]
        meta = data.get('metadata') if isinstance(data, dict) else None
        name = f"{data.get('kind')} {meta.get('name')}" if isinstance(meta, dict) else str(i)
        out[name] = data
        lines.update({f'{name}.{k}': n for k, n in at.items()})
    return out, lines


def yaml_node(rows, i, path, lines):
    """What begins at row i, and the row behind it."""
    if i >= len(rows):
        return None, i
    indent, first = rows[i][0], rows[i][2]
    if first == '-' or first.startswith('- '):
        out = []
        while i < len(rows) and rows[i][0] == indent and (rows[i][2] == '-' or rows[i][2].startswith('- ')):
            rest, here = rows[i][2][1:].strip(), f'{path}[{len(out) + 1}]'
            lines[here] = rows[i][1]
            if not rest:
                i += 1
                x, i = yaml_node(rows, i, here, lines) if i < len(rows) and rows[i][0] > indent else (None, i)
            elif YAML_KEY.match(rest) or rest.startswith('- '):
                rows[i] = [indent + len(rows[i][2]) - len(rest), rows[i][1], rest, *rows[i][3:]]
                x, i = yaml_node(rows, i, here, lines)
            else:
                x, i = yaml_value(rows, i, rest, here, lines)
            out.append(x)
        return out, i
    if not YAML_KEY.match(first):
        text = []
        while i < len(rows) and rows[i][0] >= indent:
            text.append(rows[i][2])
            i += 1
        return flow(' '.join(text)), i
    out = {}
    while i < len(rows) and rows[i][0] == indent:
        m = YAML_KEY.match(rows[i][2])
        if not m:
            i += 1
            continue
        key, rest = m.group(1).strip('"\''), rows[i][2][m.end():].strip()
        here = f'{path}.{key}' if path else key
        lines[here] = rows[i][1]
        rest = re.sub(r'^(?:[&!][^\s]*\s*)+', '', rest)
        if rest:
            out[key], i = yaml_value(rows, i, rest, here, lines)
            continue
        i += 1
        deeper = i < len(rows) and (rows[i][0] > indent or rows[i][0] == indent and rows[i][2].startswith('-'))
        out[key], i = yaml_node(rows, i, here, lines) if deeper else (None, i)
    while i < len(rows) and rows[i][0] > indent:  # written in a way that this reader does not know
        i += 1
    return out, i


def yaml_value(rows, i, rest, path, lines):
    indent = rows[i][0]
    if re.fullmatch(r'[|>][+-]?\d?', rest) and len(rows[i]) > 3:
        return ' '.join(x for x in rows[i][3] if x), i + 1
    i += 1
    opened = lambda s: sum(s.count(c) for c in '[{') - sum(s.count(c) for c in ']}') if s[:1] in '[{' else 0
    while i < len(rows) and (opened(rest) > 0 or rows[i][0] > indent):
        rest += ' ' + rows[i][2]
        i += 1
    return flow(rest), i


# ---------------------------------------------------------------- TOML, INI, .env, .properties

INI_KEY = re.compile(r'^\s*(?:export\s+)?("[^"]*"|\'[^\']*\'|[\w.$@/*-]+(?:\s*\.\s*(?:"[^"]*"|[\w-]+))*)\s*([=:])\s*(.*)$')


def read_ini(text, toml=False):
    """(data, {path of a value: its line})"""
    out, lines, here, path, rows, i = {}, {}, None, '', text.split('\n'), 0
    here = out
    while i < len(rows):
        n, line = i + 1, cut_comment(rows[i])
        i += 1
        if not line.strip() or line.lstrip()[:1] in ';#!':
            continue
        m = re.match(r'\s*(\[\[?)\s*(.+?)\s*\]\]?\s*$', line)
        if m and not INI_KEY.match(line):
            steps = [x.strip('"\' ') for x in re.findall(r'"[^"]*"|\'[^\']*\'|[^.]+', m.group(2))] if toml else [m.group(2)]
            here, path = out, '.'.join(steps)
            for k in steps[:-1]:
                here = here.setdefault(k, {})
                here = here[-1] if isinstance(here, list) else here
            if m.group(1) == '[[':
                rows_ = here.setdefault(steps[-1], [])
                rows_.append({})
                here, path = rows_[-1], f'{path}[{len(rows_)}]'
            else:
                here = here.setdefault(steps[-1], {})
            here = here if isinstance(here, dict) else {}
            lines[path] = n
            continue
        m = INI_KEY.match(line)
        if not m:
            continue
        key, x = m.group(1).strip('"\''), m.group(3).strip()
        if toml and x[:3] in ('"""', "'''"):
            while i < len(rows) and not (len(x) > 5 and x.endswith(x[:3])):
                x += ' ' + rows[i].strip()
                i += 1
            x = '"' + x[3:-3].strip() + '"'
        while toml and x[:1] in '[{' and x[:1] and sum(x.count(c) for c in '[{') > sum(x.count(c) for c in ']}') and i < len(rows):
            x += ' ' + cut_comment(rows[i]).strip()
            i += 1
        steps = [k.strip('"\' ') for k in re.findall(r'"[^"]*"|\'[^\']*\'|[^.]+', key)] if toml else [key]
        to = here
        for k in steps[:-1]:
            to = to.setdefault(k, {}) if isinstance(to, dict) else {}
        if isinstance(to, dict):
            to[steps[-1]] = flow(x, yaml=False) if toml else scalar(x)
        lines[f'{path}.{".".join(steps)}' if path else '.'.join(steps)] = n
    return out, lines


# ---------------------------------------------------------------- scenes and resources of the Godot engine

def read_godot(text):
    """({node or part: {property: value}}, {path of a value: its line}). What belongs to the resource itself, or to a section of the project settings, stands at the top."""
    out, lines, files, here, path, rows, i = {}, {}, {}, None, '', text.split('\n'), 0
    here = out
    while i < len(rows):
        n, line = i + 1, rows[i].strip()
        i += 1
        head = re.fullmatch(r'\[(\w+)((?:\s+\w+=(?:"(?:\\.|[^"\\])*"|[^\s\]"]+(?:\([^)]*\))?))*)\s*\]', line)
        if head:
            kind, said = head.group(1), dict(re.findall(r'(\w+)="((?:\\.|[^"\\])*)"', head.group(2)))
            here, path = {}, ''
            if kind == 'ext_resource':
                files[said.get('id', '')] = said.get('path', '').rsplit('/', 1)[-1]
            elif kind == 'connection':
                here = out.setdefault('connections', {})
                here[f"{said.get('from')} {said.get('signal')}"] = f"{said.get('to')} {said.get('method')}"
            elif kind in ('resource', 'gd_scene', 'gd_resource'):
                here = out if kind == 'resource' else {}
            else:
                up = said.get('parent', '.')
                path = {'node': (f'{up}/' if up != '.' else '') + said.get('name', '?'), 'sub_resource': said.get('id', '') if said.get('id', '').startswith(said.get('type', '?')) else f"{said.get('type')} {said.get('id')}"}.get(kind, kind).replace('.', '_')
                here = out.setdefault(path, {})
                lines[path] = n
            continue
        key, sign, x = line.partition('=')
        if not sign or line[0] == ';':
            continue
        while i < len(rows) and (sum(x.count(c) for c in '[{(') > sum(x.count(c) for c in ']})') or x.count('"') % 2):
            x += ' ' + rows[i].strip()
            i += 1
        x = re.sub(r'ExtResource\(\s*"?([^")]*)"?\s*\)', lambda m: files.get(m.group(1)) or m.group(), x.strip())
        name = key.strip().strip('"').replace('.', '_')
        here[name] = scalar(re.sub(r'^(?:Vector|Rect)\w+\(([^()]*)\)$', r'\1', x))
        lines[f'{path}.{name}' if path else name] = n
    return out, lines


# ---------------------------------------------------------------- tables

def read_table(text, end):
    """A table with one row for each thing: {first cell: {heading: value}}"""
    head = text.split('\n', 1)[0]
    rows = [r for r in csv.reader(io.StringIO(text), delimiter='\t' if end == '.tsv' else ';' if head.count(';') > head.count(',') else ',') if r]
    if not rows:
        return {}
    heads = rows[0]
    out = {}
    for r in rows[1:]:
        out[r[0]] = {heads[i] if i < len(heads) else str(i + 1): scalar(x) for i, x in enumerate(r) if i}
    return out


def read_values(path, text):
    """(what a file of settings or data says, {path of a value: its line}), or None if it is another kind of file."""
    name = path.rsplit('/', 1)[-1].lower()
    end = '.' + name.rsplit('.', 1)[-1] if '.' in name else ''
    try:
        if end in ('.json', '.jsonc', '.json5', '.webmanifest', '.arb') or name in ('.eslintrc', '.prettierrc', '.babelrc', '.swcrc') and text.lstrip()[:1] == '{':
            data = json.loads(text) if '//' not in text and '/*' not in text else loose_json(text)
            return data, json_lines(text)
        if end in ('.yml', '.yaml') or name in ('.clang-format', '.prettierrc'):
            return read_yaml(text)
        if end == '.toml':
            return read_ini(text, toml=True)
        if name[:1] == '.' and name.endswith('rc') and all(re.match(r'\s*(?:$|[#;]|[^\s=]+\s*=)', line) for line in text.split('\n')):  # of a command line tool; a name in it can hold colons and dots: //registry.example.com/:email=…
            rows = [(f'[{line.partition("=")[0].strip()}]', line.partition('=')[2], n) for n, line in enumerate(text.split('\n'), 1) if '=' in line and line.lstrip()[:1] not in '#;']
            return {k: scalar(x) for k, x, _ in rows}, {k: n for k, _, n in rows}
        if end in ('.ini', '.cfg', '.conf', '.properties', '.editorconfig') or name.startswith('.env.'):  # a sample; the real one is never read (hide.py)
            return read_ini(text)
        if end in ('.tscn', '.tres', '.godot'):
            return read_godot(text)
        if end in ('.csv', '.tsv'):
            return read_table(text, end), {}
    except (ValueError, IndexError, RecursionError, csv.Error):
        pass
    return None


def json_lines(text):
    """The line of every key that stands in the file only once; others can't be told apart without a real reader."""
    seen, out = collections.Counter(), {}
    for n, line in enumerate(text.split('\n'), 1):
        for key in re.findall(r'"((?:\\.|[^"\\])*)"\s*:', line):
            seen[key] += 1
            out[key] = n
    return {k: n for k, n in out.items() if seen[k] == 1}


# ---------------------------------------------------------------- packages

PACKAGE_FILES = re.compile(
    r'(^|/)(package\.json|deno\.jsonc?|requirements[^/]*\.(txt|in)|constraints[^/]*\.txt|pyproject\.toml|Pipfile|setup\.cfg|environment\.ya?ml|Cargo\.toml|pom\.xml|(build|settings)\.gradle(\.kts)?|libs\.versions\.toml'
    r'|[^/]+\.(cs|fs|vb)proj|Directory\.(Packages|Build)\.(props|targets)|packages\.config|Packages/manifest\.json)$')
RUNS_FILES = re.compile(r'(^|/)\.github/workflows/[^/]+\.ya?ml$|(^|/)action\.ya?ml$|(^|/)([^/]*\.)?(Dockerfile|Containerfile)(\.[^/]*)?$|(^|/)(docker-)?compose[^/]*\.ya?ml$|(^|/)\.gitlab-ci\.ya?ml$|(^|/)\.pre-commit-config\.ya?ml$')
REQUIREMENT = re.compile(r'^\s*([A-Za-z0-9][\w.-]*)(?:\[[^\]]*\])?\s*((?:(?:[<>=!~]=?=?|@)\s*[^;#,\s]+\s*,?\s*)*)')
JS_PARTS = ('dependencies', 'devDependencies', 'peerDependencies', 'optionalDependencies')


def requirement(text):
    m = REQUIREMENT.match(text)
    return (m.group(1), re.sub(r'\s+', '', m.group(2)).rstrip(',') or 'any') if m else None


def version_of(x):
    """The version in what a list of packages says about one of them."""
    if isinstance(x, dict):
        return next((k if k == 'workspace' else str(x[k]) for k in ('version', 'git', 'path', 'url', 'workspace', 'ref') if k in x), 'any')
    return 'any' if x in (None, '') else str(x)


def packages(path, text):
    """{package: version} of what a file asks for, or {}."""
    name, out = path.rsplit('/', 1)[-1], {}
    table = lambda t: {k: version_of(x) for k, x in t.items()} if isinstance(t, dict) else {}
    if RUNS_FILES.search(path):
        found = re.findall(r'^\s*(?:-\s*)?(?:uses|image|repo)\s*:\s*["\']?([^\s"\'#]+)|^\s*FROM\s+(?:--\S+\s+)?(\S+)', text, re.M | re.I)
        for one in (a or b for a, b in found):
            if one.startswith(('.', '$')) or one.lower() == 'scratch':
                continue
            at = '@' if '@' in one else ':' if ':' in one.rsplit('/', 1)[-1] else None
            who, version = one.rsplit(at, 1) if at else (one, 'any')
            out[who] = version if who not in out or out[who] == version else f'{out[who]}, {version}'
        return out
    if not PACKAGE_FILES.search(path):
        return out
    if name in ('package.json', 'manifest.json', 'deno.json', 'deno.jsonc'):
        data = loose_json(text)
        for part in (*JS_PARTS, 'imports') if isinstance(data, dict) else ():
            out.update(table(data.get(part)))
    elif name.endswith('.toml') or name == 'Pipfile':
        data = read_ini(text, toml=True)[0]
        get = lambda *steps: (lambda d: [d := d.get(s) if isinstance(d, dict) else None for s in steps] and d)(data)
        lists = [get('project', 'dependencies'), *(x for t in (get('project', 'optional-dependencies'), get('dependency-groups')) if isinstance(t, dict) for x in t.values()), get('build-system', 'requires')]
        for one in (x for l in lists if isinstance(l, list) for x in l if isinstance(x, str)):
            hit = requirement(one)
            if hit:
                out[hit[0]] = hit[1]
        for part in ('dependencies', 'dev-dependencies', 'build-dependencies', 'packages', 'dev-packages', 'libraries', 'plugins'):
            out.update(table(data.get(part)))
        versions = data.get('versions') if isinstance(data.get('versions'), dict) else {}  # Gradle keeps the numbers apart: version.ref = "kotlin"
        for part in ('libraries', 'plugins'):
            for k, x in (data.get(part) or {}).items() if isinstance(data.get(part), dict) else ():
                ref = (x.get('version.ref') or (x.get('version') or {}).get('ref') if not isinstance(x.get('version'), str) else None) if isinstance(x, dict) else None
                out[k] = version_of(versions.get(ref, ref)) if ref else out[k]
        for t in (get('workspace', 'dependencies'), get('tool', 'poetry', 'dependencies'), get('tool', 'poetry', 'dev-dependencies'), *(g.get('dependencies') for g in (get('tool', 'poetry', 'group') or {}).values() if isinstance(g, dict)),
                  *(p for t in (data.get('target') or {}).values() if isinstance(t, dict) for p in (t.get('dependencies'), t.get('dev-dependencies')))):
            out.update(table(t))
        out.pop('python', None)
    elif name.startswith(('requirements', 'constraints')):
        for line in text.split('\n'):
            hit = requirement(line) if line.strip() and line.strip()[0] not in '#-' else None
            if hit:
                out[hit[0]] = hit[1]
    elif name.startswith('environment.'):
        data = read_yaml(text)[0]
        for one in (data.get('dependencies') or []) if isinstance(data, dict) else ():
            hit = requirement(one.replace('=', '==', 1) if '==' not in one else one) if isinstance(one, str) else None
            if hit:
                out[hit[0]] = hit[1]
    elif name == 'pom.xml':
        for block in re.findall(r'<(?:dependency|plugin|parent)>(.*?)</(?:dependency|plugin|parent)>', text, re.S):
            who, version = (re.search(rf'<{t}>\s*([^<]+?)\s*</{t}>', block) for t in ('artifactId', 'version'))
            if who:
                out[who.group(1)] = version.group(1) if version else 'any'
    elif name.endswith(('proj', '.props', '.targets')) or name == 'packages.config':
        for tag in re.findall(r'<(?:PackageReference|PackageVersion|package)\b[^>]*>', text):
            who, version = re.search(r'\b(?:Include|Update|id)="([^"]+)"', tag), re.search(r'\bversion="([^"]+)"', tag, re.I)
            if who:
                out[who.group(1)] = version.group(1) if version else 'any'
    elif 'gradle' in name:
        out.update((f'{a}:{b}', c or 'any') for a, b, c in re.findall(r'["\']([\w.-]+):([\w.-]+)(?::([^"\'@]+))?["\']', text))
        out.update(re.findall(r'\bid\s*\(?\s*["\']([\w.-]+)["\']\s*\)?\s*version\s*["\']([^"\']+)', text))
    elif name == 'setup.cfg':
        for block in re.findall(r'^(?:install_requires|tests_require)\s*=\s*\n((?:[ \t]+[^\n]+\n?)+)', text, re.M):
            out.update(hit for hit in map(requirement, block.split('\n')) if hit)
    return out


def without_packages(path, data):
    """The rest of such a file: its settings."""
    if not isinstance(data, dict) or not PACKAGE_FILES.search(path):
        return data
    data = {k: x for k, x in data.items() if k not in (*JS_PARTS, 'dependency-groups', 'dev-dependencies', 'build-dependencies', 'libraries')}
    if isinstance(data.get('project'), dict):
        data['project'] = {k: x for k, x in data['project'].items() if k not in ('dependencies', 'optional-dependencies')}
    if isinstance(data.get('workspace'), dict):
        data['workspace'] = {k: x for k, x in data['workspace'].items() if k != 'dependencies'}
    poetry = (data.get('tool') or {}).get('poetry') if isinstance(data.get('tool'), dict) else None
    if isinstance(poetry, dict):
        data['tool'] = {**data['tool'], 'poetry': {k: x for k, x in poetry.items() if k not in ('dependencies', 'dev-dependencies', 'group')}}
    return data


# ---------------------------------------------------------------- what is different

def value(x):
    """A number, or None: 12, 0.5, "250 ms", true."""
    if isinstance(x, bool):
        return float(x)
    if isinstance(x, (int, float)):
        return float(x)
    m = re.match(r'\s*[$€£¥]?\s*([-+]?\d[\d,_]*\.?\d*)', x) if isinstance(x, str) and len(x) < 24 else None
    return float(re.sub(r'[,_]', '', m.group(1))) if m else None


def ratio(a, b):
    """How much a number changed, in percent. Below zero (decibels, depths) a percentage says nothing."""
    if any(isinstance(x, bool) or isinstance(x, str) and re.match(r'[\W\d_]*\d+\.\d+\.\d', x) for x in (a, b)):  # 1.2.3 is a version
        return None
    x, y = value(a), value(b)
    if x is None or y is None or x <= 0 or y < 0 or x == y:
        return None
    r = (y - x) / x * 100
    return round(r, 1) if abs(r) < 10 else round(r)


def blank(x):
    return x in (None, '', [], {})


def alike(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return abs(a - b) <= 1e-5 * max(1e-4, abs(a), abs(b))
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(alike, a, b))
    return a == b or blank(a) and blank(b) and a != [] != b


def entries(n):
    return f'{n:,} ' + ('entry' if n == 1 else 'entries')


def entry_keys(rows):
    """What tells the entries of a list apart: a field that all have and that no two share, best a name or an id."""
    if not rows or not all(isinstance(r, dict) for r in rows):
        return None
    for field in sorted(rows[0], key=lambda k: not re.search(r'(^|_|\.)(id|key|name|item|type|kind|slot|uses|path)', k, re.I)):
        listed = [r.get(field) for r in rows]
        if all(isinstance(x, str) and 0 < len(x) < 60 for x in listed) and len(set(listed)) == len(listed):
            return field
    return None


def differences(a, b, path=''):
    """(path, before, after) for every simple value that differs. Entries of lists are matched by what tells them apart."""
    if alike(a, b):
        return
    if isinstance(a, dict) and isinstance(b, dict):
        for k in dict.fromkeys((*a, *b)):
            here = f'{path}.{k}' if path else str(k)
            if k in a and k in b:
                yield from differences(a[k], b[k], here)
            elif not blank(a.get(k)) or not blank(b.get(k)):
                yield here, brief(a.get(k)), brief(b.get(k))
        return
    if isinstance(a, list) and isinstance(b, list):
        simple = lambda l: not any(isinstance(x, (dict, list)) for x in l)
        if simple(a) and simple(b) and (len(a) == len(b) <= 6 or not a or not b):
            yield path, a if len(a) <= 6 else entries(len(a)), b if len(b) <= 6 else entries(len(b))
            return
        field = entry_keys(a + b if not set(map(str, a)) & set(map(str, b)) else a) and entry_keys(a)
        if field and entry_keys(b) == field:
            old, new = {r[field]: r for r in a}, {r[field]: r for r in b}
            for k in new:
                if k in old:
                    yield from differences(old[k], new[k], f'{path}[{k}]')
            born, gone = [k for k in new if k not in old], [k for k in old if k not in new]
        elif len(a) == len(b) and not simple(b):
            for i, (x, y) in enumerate(zip(a, b)):
                yield from differences(x, y, f'{path}[{i + 1}]')
            return
        else:
            x, y = ([json.dumps(v, ensure_ascii=False, sort_keys=True) for v in l] for l in (a, b))
            words = lambda v: str(v) if not isinstance(v, (dict, list)) else next((str(s) for s in (v.values() if isinstance(v, dict) else v) if isinstance(s, str) and s), 'one')
            more, less = collections.Counter(y) - collections.Counter(x), collections.Counter(x) - collections.Counter(y)
            born, gone = [words(json.loads(k)) for k in more.elements()], [words(json.loads(k)) for k in less.elements()]
        if born or gone:
            told = [f'+{k}' for k in born[:5]] + [f'−{k}' for k in gone[:5]]
            yield path, entries(len(a)), entries(len(b)) + ': ' + ', '.join(told) + (' …' if len(born) > 5 or len(gone) > 5 else '')
        return
    yield path, brief(a), brief(b)


def brief(x):
    """A value in a form that fits into a cell of a table."""
    if isinstance(x, dict):
        simple = [f'{k}: {v}' for k, v in x.items() if not isinstance(v, (dict, list))]
        return ', '.join(simple[:4]) + (' …' if len(simple) < len(x) or len(simple) > 4 else '') if simple else entries(len(x))
    if isinstance(x, list) and (len(x) > 6 or any(isinstance(v, (dict, list)) for v in x)):
        return entries(len(x))
    return x
