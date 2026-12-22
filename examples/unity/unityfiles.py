"""Reads what the page needs from a Unity project's text files: assets, string tables, and where things stand in the scenes.
It only reads. `open_project(folder)` has to come first."""
import os, re

ROOT, GUID = None, {}
FILES, MODS, ROOTS, INSIDE = {}, {}, {}, {}
MASK, MODEL_ROOT = 0x7fffffffffffffff, '-8679921383154817045'      # the second one: the root of every imported model
ONE = ([0, 0, 0], [0, 0, 0, 1], [1, 1, 1])                         # position, rotation, scale of something that is not moved


def open_project(folder):
    global ROOT
    ROOT = folder
    for base, _, names in os.walk(os.path.join(folder, 'Assets')):
        for name in names:
            if name.endswith('.meta'):
                path = os.path.join(base, name)
                with open(path, encoding='utf-8', errors='replace') as file:
                    found = re.search(r'guid: ([0-9a-f]{32})', file.read(400))
                if found:
                    GUID[found[1]] = os.path.relpath(path[:-5], folder).replace('\\', '/')


def text(path):
    with open(os.path.join(ROOT, path), encoding='utf-8-sig', errors='replace') as file:
        return file.read()


# ---- one asset -------------------------------------------------------------------------------------------------------

def field(path, name):
    """The value of a simple field, or None."""
    found = re.search(rf'(?m)^\s*(?:- )?{name}: ?(.*(?:\n\s{{4,}}type: \d}})?)$', text(path))
    return value(found[1]) if found else None


def value(raw):
    """A number, a word, or the path of the asset that is meant."""
    raw = ' '.join(raw.split())
    if raw.startswith('{fileID'):
        guid = re.search(r'guid: ([0-9a-f]{32})', raw)
        return GUID.get(guid[1], '?' + guid[1]) if guid else None
    try:
        return float(raw) if '.' in raw else int(raw)
    except ValueError:
        return raw or None


def rows(path, name, *fields):
    """The rows of a list of structs, of every list with this name: [(value of each field), …]"""
    out, column = [], None
    for line in unfold(text(path)):
        start, words = len(line) - len(line.lstrip(' -')), line.strip(' -')
        if column is not None and (len(line) - len(line.lstrip()) < column or start == column and not line.lstrip().startswith('- ')):
            column = None                                             # the list is over
        if column is not None:
            key, _, raw = words.partition(':')
            if line.startswith(' ' * column + '- '):
                out.append(dict.fromkeys(fields))
            if key in fields and out[-1][key] is None:
                out[-1][key] = value(raw)
        elif words == name + ':':
            column = start
    return [tuple(row.values()) for row in out]


def unfold(words):
    """The lines, with a value that goes on in the next line put back into one."""
    return re.sub(r',\n\s+(?=[\w}]+(?:: \d+)?\})', ', ', words).splitlines()


def refs(path, name):
    """The assets in a list of references."""
    found = re.search(rf'(?m)^( *){name}:\n((?:\1- .*\n?)*)', text(path))
    return [value(line.strip()[2:]) for line in found[2].splitlines()] if found else []


def line_of(path, word, nth=1):
    """The number of the line that holds a word, so that the page can show it."""
    for number, line in enumerate(text(path).splitlines(), 1):
        if word in line:
            nth -= 1
            if not nth:
                return number
    raise SystemExit(f'{word!r} is not in {path}')


def at(path, word, more=0, nth=1):
    """'file:line' or 'file:line-line', as the page wants it."""
    line = line_of(path, word, nth)
    return f'{path}:{line}-{line + more}' if more else f'{path}:{line}'


# ---- texts the player reads --------------------------------------------------------------------------------------------

def table(name, language='en'):
    """A string table of Unity Localization: {id: text}"""
    path = next(p for p in GUID.values() if p.endswith(f'/{name}_{language}.asset'))
    out, key, body = {}, None, None
    for line in text(path).splitlines():
        start, words = re.match(r'  - m_Id: (\d+)', line), re.match(r'    m_Localized: ?(.*)', line)
        if start:
            key, body = start[1], None
        elif words and key:
            out[key] = body = words[1]
        elif body is not None and re.match(r'      \S', line):         # a long text goes on in the next line
            out[key] = body = body + ' ' + line.strip()
        else:
            body = None
    return {key: unquote(words) for key, words in out.items()}


def keys(name):
    """The names of the entries of a string table: {name: id}"""
    path = next(p for p in GUID.values() if p.endswith(f'/{name} Shared Data.asset'))
    return {key: number for number, key in re.findall(r'- m_Id: (\d+)\n\s+m_Key: (.*)', text(path))}


def unquote(words):
    if words[:1] == '"':
        words = re.sub(r'\\x([0-9A-Fa-f]{2})|\\u([0-9A-Fa-f]{4})', lambda m: chr(int(m[1] or m[2], 16)), words[1:-1]).replace('\\"', '"').replace('\\n', ' ')
    elif words[:1] == "'":
        words = words[1:-1].replace("''", "'")
    return ' '.join(words.split())


# ---- places in the scenes ------------------------------------------------------------------------------------------------

def parts(path):
    """The objects of a scene or prefab: {id: (class, only a stand-in?, text)}"""
    if path not in FILES:
        cut = re.split(r'(?m)^--- !u!(\d+) &(-?\d+)( stripped)?\s*$', text(path))
        FILES[path] = {cut[n + 1]: (int(cut[n]), bool(cut[n + 2]), cut[n + 3]) for n in range(1, len(cut), 4)}
    return FILES[path]


def numbers(body, key, axes='xyz', other=0.0):
    found = re.search(key + r': \{([^}]*)\}', body)
    got = {a.strip(): float(b) for a, b in (x.split(':') for x in found[1].split(','))} if found else {}
    return [got.get(axis, other) for axis in axes]


def local(body):
    return numbers(body, 'm_LocalPosition'), numbers(body, 'm_LocalRotation', 'xyzw'), numbers(body, 'm_LocalScale', other=1.0)


def turn(q, v):
    (x, y, z, w), (a, b, c) = q, v
    i, j, k = 2 * (y * c - z * b), 2 * (z * a - x * c), 2 * (x * b - y * a)
    return [a + w * i + y * k - z * j, b + w * j + z * i - x * k, c + w * k + x * j - y * i]


def inside_of(outer, inner):
    (p, q, s), (p2, q2, s2) = outer, inner
    moved, (ax, ay, az, aw), (bx, by, bz, bw) = turn(q, [a * b for a, b in zip(p2, s)]), q, q2
    return ([a + b for a, b in zip(p, moved)],
            [aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz],
            [a * b for a, b in zip(s, s2)])


def changes(path, instance):
    """What a placed prefab has different from its original: {object: {property: value}}"""
    if (path, instance) not in MODS:
        out = MODS[path, instance] = {}
        for m in re.finditer(r'- target: \{fileID: (-?\d+), guid: [0-9a-f]+,\s*type: \d\}\n\s+propertyPath: (\S+)\n\s+value: ?(.*)\n\s+objectReference: (\{[^}]*\})', parts(path)[instance][2]):
            out.setdefault(m[1], {})[m[2]] = value(m[4]) if 'guid' in m[4] else m[3].strip()
    return MODS[path, instance]


def moved(place, change):
    p, q, s = (list(x) for x in place)
    for key, number in (change or {}).items():
        hit = re.fullmatch(r'm_Local(Position|Rotation|Scale)\.([xyzw])', key)
        if hit:
            {'Position': p, 'Rotation': q, 'Scale': s}[hit[1]]['xyzw'.index(hit[2])] = float(number)
    return p, q, s


def source(body):
    found = re.search(r'm_SourcePrefab: \{fileID: -?\d+, guid: ([0-9a-f]+)', body)
    return GUID.get(found[1]) if found else None


def root(path):
    """(id of the outermost object, how it is placed, its name) of a prefab; a variant takes them from its original"""
    if path not in ROOTS:
        ROOTS[path] = MODEL_ROOT, ONE, os.path.basename(path or '?').rsplit('.', 1)[0]
        if path and path.endswith('.prefab') and os.path.exists(os.path.join(ROOT, path)):
            things = parts(path)
            for key, (kind, stand_in, body) in things.items():
                if kind in (4, 224) and not stand_in and 'm_Father: {fileID: 0}' in body:
                    owner = things[re.search(r'm_GameObject: \{fileID: (-?\d+)', body)[1]][2]
                    ROOTS[path] = key, local(body), re.search(r'm_Name: (.*)', owner)[1].strip()
                    break
                if kind == 1001 and 'm_TransformParent: {fileID: 0}' in body:
                    first, place, name = root(source(body))
                    change = changes(path, key)
                    ROOTS[path] = str((int(key) ^ int(first)) & MASK), moved(place, change.get(first)), next((c['m_Name'] for c in change.values() if 'm_Name' in c), name)
                    for other, (kind2, stand_in2, body2) in things.items():     # a variant of a model writes the id down
                        if stand_in2 and kind2 == 4 and f'm_CorrespondingSourceObject: {{fileID: {first},' in body2 and f'm_PrefabInstance: {{fileID: {key}}}' in body2:
                            ROOTS[path] = other, *ROOTS[path][1:]
                    break
    return ROOTS[path]


def within(path, key, deep=0):
    """Where an object stands, seen from the outermost object of its file (or in the world, for a scene)."""
    if (path, key) not in INSIDE:
        things, place = parts(path), ONE
        if key == '0' or path.endswith('.prefab') and key == root(path)[0] or deep > 12:
            pass
        elif key in things and not things[key][1]:
            body = things[key][2]
            father = re.search(r'm_Father: \{fileID: (-?\d+)\}', body)[1]
            place = local(body) if father == '0' else inside_of(within(path, father, deep + 1), local(body))
        else:                                                        # an object of a prefab that stands in this file
            if key in things:
                body = things[key][2]
                instance, original = re.search(r'm_PrefabInstance: \{fileID: (-?\d+)', body)[1], re.search(r'm_CorrespondingSourceObject: \{fileID: (-?\d+)', body)[1]
            else:
                instance, original = next(((i, o) for i, (kind, _, body) in things.items() if kind == 1001 and (source(body) or '').endswith('.prefab')
                                           for o in [str((int(i) ^ int(key)) & MASK)] if o in parts(source(body))), (None, None))
            if instance:
                place, origin = placed(path, instance), source(things[instance][2])
                if (origin or '').endswith('.prefab') and original != root(origin)[0]:
                    place = inside_of(place, within(origin, original, deep + 1))
        INSIDE[path, key] = place
    return INSIDE[path, key]


def placed(path, instance):
    body = parts(path)[instance][2]
    first, place, _ = root(source(body))
    place, father = moved(place, changes(path, instance).get(first)), re.search(r'm_TransformParent: \{fileID: (-?\d+)\}', body)[1]
    if father == '0':
        return ONE if path.endswith('.prefab') else place
    return inside_of(within(path, father), place)


def placed_things(path, into, base=ONE, trail=()):
    """(name, prefab, place, what was changed on it, the file and the id it is written under) for every prefab in a scene"""
    for key, (kind, _, body) in parts(path).items():
        if kind == 1001 and source(body):
            prefab, change, spot = source(body), changes(path, key), inside_of(base, placed(path, key))
            name = next((c['m_Name'] for c in change.values() if 'm_Name' in c), root(prefab)[2])
            yield name, prefab, spot, change, (path, key)
            if prefab.endswith('.prefab') and len(trail) < 8 and into.search(prefab):
                yield from placed_things(prefab, into, spot, trail + (prefab,))
