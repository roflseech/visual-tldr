"""A prefab or a scene from above: its boxes and objects at the places that their transforms give them."""
import collections
import math
from pathlib import Path

from ..common import count, die
from .assets import is_ref, one_file, save_views, spaced

ID = 0x7fffffffffffffff
SAME = ((1, 0, 0), (0, 1, 0), (0, 0, 1)), (0, 0, 0)
SHAPES = {10202: 'cube', 10206: 'cylinder', 10207: 'sphere', 10208: 'capsule', 10209: 'plane', 10210: 'quad'}  # Unity's built-in meshes
MOST_AREAS, MOST_POINTS = 500, 160
COLORS = 7


def number(v, key, other):
    try:
        return float((v or {}).get(key, other))
    except (TypeError, ValueError):
        return other


def turned(p, q, s):
    """The matrix of a position, a rotation and a scale, in the order Unity applies them."""
    x, y, z, w = q
    r = ((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)), (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)), (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)))
    return tuple(tuple(r[i][k] * s[k] for k in range(3)) for i in range(3)), tuple(p)


def put(m, p):
    """A point through a matrix."""
    return tuple(sum(m[0][i][k] * p[k] for k in range(3)) + m[1][i] for i in range(3))


def chain(a, b):
    return tuple(tuple(sum(a[0][i][n] * b[0][n][k] for n in range(3)) for k in range(3)) for i in range(3)), put(a, b[1])


def box(size, center):
    return [tuple(center[k] + size[k] * d[k] / 2 for k in range(3)) for d in ((x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1))]


def ring(r, half, center, axis=1):
    """Points on the outline of something round: enough for its shadow and its height."""
    a, b = [k for k in range(3) if k != axis]
    out = []
    for i in range(16):
        for h in (-half, half):
            p = [0, 0, 0]
            p[a], p[b], p[axis] = r * math.cos(i * math.pi / 8), r * math.sin(i * math.pi / 8), h
            out.append(tuple(center[k] + p[k] for k in range(3)))
    return out


class Planner:
    """Works out where everything in a file stands, also inside nested prefabs. Each prefab is read once."""

    def __init__(self, u):
        self.u, self.models, self.flat = u, {}, collections.Counter()

    def trs(self, f, change=None):
        change = change or {}
        pick = lambda field, key, other: number(change, f'{field}.{key}', number(f.get(field), key, other))
        return turned([pick('m_LocalPosition', k, 0) for k in 'xyz'], [pick('m_LocalRotation', k, 1 if k == 'w' else 0) for k in 'xyzw'], [pick('m_LocalScale', k, 1) for k in 'xyz'])

    def model(self, path, deep=0):
        """{'root': id of the topmost transform, 'own': its values, 'at': matrices by id, 'parts': shapes and objects}, all seen from the root."""
        if path in self.models:
            return self.models[path]
        self.models[path] = None  # a prefab can't hold itself
        docs = {key: (n, f) for n, key, _, f in self.u.docs(path)}
        scene = path.endswith('.unity')
        moves = {k: f for k, (n, f) in docs.items() if n in (4, 224)}
        objects = {k: f for k, (n, f) in docs.items() if n == 1}
        nested = {k: f for k, (n, f) in docs.items() if n == 1001}
        by_object = {(f.get('m_GameObject') or {}).get('fileID'): k for k, f in moves.items() if is_ref(f.get('m_GameObject')) and f['m_GameObject'].get('fileID')}
        at, names, off, parts, inner = {}, {}, set(), [], {}

        def source(k):
            """What a nested prefab brings along: its model and where it stands here."""
            if k in inner:
                return inner[k]
            inner[k] = None
            f = nested[k]
            file = self.u.target(f.get('m_SourcePrefab') or {}) or ''
            change = collections.defaultdict(dict)
            for c in (f.get('m_Modification') or {}).get('m_Modifications') or []:
                change[(c.get('target') or {}).get('fileID')][str(c.get('propertyPath'))] = c.get('value')
            model = self.model(file, deep + 1) if file.endswith('.prefab') and deep < 12 else None
            root = model['root'] if model else next((t for t, c in change.items() if 'm_RootOrder' in c or 'm_LocalPosition.x' in c), None)
            up = ((f.get('m_Modification') or {}).get('m_TransformParent') or {}).get('fileID')
            here = self.trs(model['own'] if model else {}, change.get(root))
            where = chain(place(up), here) if up else here if scene else SAME
            name = next((str(c['m_Name']) for c in change.values() if 'm_Name' in c), Path(file).stem)
            inner[k] = {'model': model, 'where': where, 'name': name, 'file': file, 'up': up, 'own': here, 'root': root, 'values': {**(model['own'] if model else {})}, 'change': change.get(root) or {},
                        'off': any(str(c.get('m_IsActive')) == '0' for t, c in change.items() if model and t == model['top'])}
            return inner[k]

        def place(k):
            if k in at:
                return at[k]
            at[k] = SAME
            f = moves.get(k) or {}
            if f.get('m_PrefabInstance', {}).get('fileID') in nested and not is_ref(f.get('m_Father')):  # it belongs to a nested prefab
                s = source(f['m_PrefabInstance']['fileID'])
                into = s['model']['at'].get((f.get('m_CorrespondingSourceObject') or {}).get('fileID'), SAME) if s and s['model'] else SAME
                at[k] = chain(s['where'], into) if s else SAME
                return at[k]
            up = (f.get('m_Father') or {}).get('fileID')
            at[k] = chain(place(up), self.trs(f)) if up else self.trs(f) if scene else SAME
            return at[k]

        def line(k):
            """The names from the root down to an object, and whether something on the way is switched off."""
            if k in names:
                return names[k]
            names[k] = ()
            f = moves.get(k) or {}
            owner = f.get('m_PrefabInstance', {}).get('fileID')
            if owner in nested and not is_ref(f.get('m_Father')):
                s = source(owner)
                names[k] = (line(s['up']) if s and s['up'] else ()) + (s['name'] if s else '?',)
                if s and (s['off'] or s['up'] in off):
                    off.add(k)
                return names[k]
            g = objects.get((f.get('m_GameObject') or {}).get('fileID')) or {}
            up = (f.get('m_Father') or {}).get('fileID')
            names[k] = (line(up) if up else ()) + (str(g.get('m_Name') or ''),)
            if not g.get('m_IsActive', 1) or up in off:
                off.add(k)
            return names[k]

        for k in moves:
            place(k), line(k)
        for key, (n, f) in docs.items():
            k = by_object.get((f.get('m_GameObject') or {}).get('fileID')) if n != 1 else None
            if k is None or k in off or not f.get('m_Enabled', 1):
                continue
            if n in (50, 58, 60, 61, 66, 70, 212, 1839735485):
                self.flat['2D'] += 1
            center = [number(f.get('m_Center') or f.get('m_Offset'), a, 0) for a in 'xyz']
            shape, what = None, 'trigger' if f.get('m_IsTrigger') else 'solid'
            if n in (65, 61):
                shape = box([number(f.get('m_Size'), a, 0 if n == 61 else 1) for a in 'xyz'], center)
            elif n in (135, 58):
                r = float(f.get('m_Radius') or 0)
                shape = ring(r, r if n == 135 else 0, center, 1 if n == 135 else 2)
            elif n == 136:
                shape = ring(float(f.get('m_Radius') or 0), float(f.get('m_Height') or 0) / 2, center, int(f.get('m_Direction', 1)))
            elif n == 33 and self.u.target(f.get('m_Mesh') or {}) == 'built-in':
                kind, what = SHAPES.get(f['m_Mesh']['fileID']), 'drawn'
                shape = {'cube': lambda: box((1, 1, 1), (0, 0, 0)), 'plane': lambda: box((10, 0, 10), (0, 0, 0)), 'quad': lambda: box((1, 1, 0), (0, 0, 0)), 'sphere': lambda: ring(.5, .5, (0, 0, 0)), 'cylinder': lambda: ring(.5, 1, (0, 0, 0)), 'capsule': lambda: ring(.5, 1, (0, 0, 0))}.get(kind, lambda: None)()
            if shape:
                parts.append({'names': names[k], 'what': what, 'points': [put(at[k], p) for p in shape]})
            elif n == 114:
                name, script = self.u.script(f)
                if script and not any(script.startswith(e + '/') for e in self.u.exclude):
                    parts.append({'names': names[k], 'what': name, 'at': at[k][1]})
        for k in nested:
            s = source(k)
            above = line(s['up']) if s['up'] else ()
            if s['off'] or s['up'] in off:
                continue
            parts.append({'names': above + (s['name'],), 'what': Path(s['file']).stem or 'missing prefab', 'prefab': True, 'at': s['where'][1]})
            for p in (s['model'] or {}).get('parts', []):
                parts.append({**p, 'names': above + (s['name'],) + p['names'][1:], 'inside': True, **({'points': [put(s['where'], q) for q in p['points']]} if 'points' in p else {'at': put(s['where'], p['at'])})})
        tops = [k for k, f in moves.items() if is_ref(f.get('m_Father')) and not f['m_Father'].get('fileID')]
        whole = next((k for k, s in inner.items() if s and not s['up']), None)
        if scene or tops or whole is None:
            root = tops[0] if tops else None
            own, top = moves.get(root, {}), (moves.get(root, {}).get('m_GameObject') or {}).get('fileID')
        else:  # a variant: its root is that of its base, under a number of its own
            s = inner[whole]
            root, own, top = (whole ^ (s['root'] or 0)) & ID, dict(s['values']), (whole ^ (s['model'] or {}).get('top', 0)) & ID
            for name, value in s['change'].items():
                field, _, axis = name.partition('.')
                if field in ('m_LocalPosition', 'm_LocalRotation', 'm_LocalScale') and axis:
                    own[field] = {**(own.get(field) or {}), axis: value}
        for k, s in inner.items():  # what other files may name inside the nested prefabs
            for i, m in (s['model']['at'].items() if s and s['model'] else ()):
                at.setdefault((k ^ i) & ID, chain(s['where'], m))
        self.models[path] = {'root': root, 'own': own, 'top': top, 'at': at, 'parts': parts}
        return self.models[path]


def hull(points):
    """The outline around some points."""
    points = sorted(set(points))
    if len(points) < 3:
        return points

    def half(some):
        out = []
        for p in some:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 1e-9:
                out.pop()
            out.append(p)
        return out[:-1]
    return half(points) + half(points[::-1])


def size_of(outline):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))) / 2


def plan(u, args):
    path = one_file(u, args.plan)
    if not path.endswith(('.prefab', '.unity')) or not u.raw(path):
        die(f'{path} is not a prefab or a scene in Unity\'s text form')
    planner = Planner(u)
    parts = planner.model(path)['parts']
    upright = planner.flat['2D'] > sum('points' in p for p in parts) / 2  # a 2D game is seen from the front
    a, b, up = (0, 1, 2) if upright else (0, 2, 1)
    shapes, things = [], []
    for p in parts:
        if 'points' in p:
            line = hull([(round(q[a], 3), round(q[b], 3)) for q in p['points']])
            if len(line) > 2 and size_of(line) > 1e-4:
                shapes.append({**p, 'line': line, 'area': size_of(line), 'low': min(q[up] for q in p['points']), 'high': max(q[up] for q in p['points'])})
        elif not p.get('inside'):
            things.append({**p, 'low': p['at'][up], 'high': p['at'][up]})
    solid = [s for s in shapes if s['what'] != 'drawn'] or shapes  # where there are colliders, they say best what stands where
    if not solid and not things:
        die(f'{path} has no colliders, no simple shapes and no objects with scripts of the project')
    floors = []
    for f in args.floor or []:
        low, sign, high = f.partition('..')
        try:
            floors.append((float(low), float(high)))
        except ValueError:
            die(f'--floor is two heights, such as 0..3; got "{f}"')
    print(f'# {path} from {"the front" if upright else "above"}: ' + ', '.join(count(n, k) for k, n in (('solid part', sum(s['what'] == 'solid' for s in solid)), ('trigger', sum(s['what'] == 'trigger' for s in solid)), ('drawn shape', sum(s['what'] == 'drawn' for s in solid)), ('object', len(things))) if n))
    if solid and not upright:
        print(f'heights: {min(s["low"] for s in solid):.1f} to {max(s["high"] for s in solid):.1f}')
        tops = collections.Counter()
        for s in solid:
            if s['high'] - s['low'] < 1 and s['area'] > .02 * max(x['area'] for x in solid):
                tops[round(s['high'] * 4) / 4] += s['area']
        if len(tops) > 1 and not floors:
            print('Most of the floor lies at ' + ', '.join(f'{h:g} ({n:.0f} m²)' for h, n in tops.most_common(6)) + '. A map for each storey: --floor 0..3 --floor 3..6')
    middle = [t for t in things if not any(abs(x) > 1e-3 for x in t['at'])]
    if len(middle) > 2:  # empty parents that keep the rest in order
        things = [t for t in things if t not in middle]
        print(f'{count(len(middle), "object")} at the origin are left out, since they only hold others or scripts: ' + ', '.join(t['names'][-1] for t in middle[:8]) + (' …' if len(middle) > 8 else ''))
    views = [one_map(u, path, solid, things, f, upright) for f in floors or [None]]
    save_views(args.out, [v for v in views if v])


def one_map(u, path, shapes, things, floor, upright):
    """One storey as a view of the kind "map"."""
    inside = lambda x: not floor or x['high'] > floor[0] + 1e-3 and x['low'] < floor[1] - 1e-3 or x['low'] == x['high'] and floor[0] <= x['low'] < floor[1]
    shapes, things = sorted((s for s in shapes if inside(s)), key=lambda s: -s['area']), [t for t in things if inside(t)]
    if not shapes and not things:
        print(f'note: nothing stands between {floor[0]:g} and {floor[1]:g}')
        return None
    whole, big, group = sum(s['area'] for s in shapes) or 1, [], lambda s: ''
    for depth in range(1, 5):  # the parents that tell the parts apart: the first level on which no single one holds nearly everything
        named, room = lambda s, d=depth: s['names'][d] if len(s['names']) > d + 1 else '', collections.Counter()
        for s in shapes:
            room[named(s)] += s['area']
        top = [g for g, _ in room.most_common(COLORS) if g]
        if len(top) > 1 and sum(room[g] for g in top) > .6 * whole and room[top[0]] < .85 * whole:
            big, group = top, named
            break
    kind = lambda s: spaced(group(s)) if group(s) in big else 'Others' if big else {'trigger': 'Trigger', 'drawn': 'Shape'}.get(s['what'], 'Solid')
    # The page is wider than high: something long lies on its side, with z to the right and x downwards
    flat = [p for s in shapes for p in s['line']] + [(t['at'][0], t['at'][1 if upright else 2]) for t in things]
    wide, tall = (max(p[i] for p in flat) - min(p[i] for p in flat) for i in (0, 1))
    lying = not upright and tall > 1.25 * wide
    seen, areas, own = set(), [], collections.Counter(s['names'][-1] for s in shapes)
    for i, s in enumerate(shapes[:MOST_AREAS]):
        first = group(s) in big and group(s) not in seen or not big and i < 12 and own[s['names'][-1]] == 1 and s['area'] > .01 * wide * tall
        seen.add(group(s))
        areas.append({'name': spaced(s['names'][-1]), 'kind': kind(s), 'points': [[p[1], p[0]] if lying else list(p) for p in s['line']], 'label': (kind(s) if big else spaced(s['names'][-1])) if first else False, 'text': f'{"trigger, " if s["what"] == "trigger" else ""}{" / ".join(s["names"][1:-1][-3:])}{", " if len(s["names"]) > 2 else ""}height {s["low"]:.1f} to {s["high"]:.1f}', **({'dash': True} if s['what'] == 'trigger' else {})})
    a, b = (0, 1) if upright else (2, 0) if lying else (0, 2)
    often = collections.Counter(t['what'] for t in things)
    points = [{'name': spaced(t['names'][-1]), 'kind': spaced(t['what']), 'x': round(t['at'][a], 2), 'y': round(t['at'][b], 2)} for t in sorted(things, key=lambda t: (often[t['what']], t['what']))[:MOST_POINTS]]
    for what, some, most in (('boxes', shapes, MOST_AREAS), ('objects', things, MOST_POINTS)):
        if len(some) > most:
            print(f'note: only {most} of {len(some)} {what} are drawn')
    where = f', {floor[0]:g} to {floor[1]:g} m' if floor else ''
    return {'view': 'map', 'title': f'{spaced(Path(path).stem)} from {"the front" if upright else "above"}{where}', **({'text': 'It lies on its side: forward (z) is to the right.'} if lying else {}), 'unit': 'm', 'flip': not lying, 'areas': areas, **({'points': points, 'labels': len(points) < 40} if points else {})}
