"""The views: what each one accepts, and the checks that catch a mistake before the page is built.

The descriptions for people and agents are in references/views.md. A view that is added here needs a drawing in
assets/views and a section there; the tests compare the three.
"""
import itertools
import json
import re

from .common import count
from .sets import COLORS, near, planned, value

ALWAYS = {'view', 'title', 'text', 'width', 'height', 'note', 'dials', 'cases'}
THINGS = {'of', 'ids', 'where', 'top', 'by'}
VIEWS = {
    # things and how they relate
    'grid': THINGS | {'group', 'groups', 'badge', 'show', 'bars', 'sort', 'size', 'links', 'color'},
    'table': THINGS | {'columns', 'rows', 'sort', 'bars', 'heat', 'total', 'group', 'groups', 'limit'},
    'compare': THINGS | {'fields', 'start', 'color'},
    'scatter': THINGS | {'x', 'y', 'size', 'label', 'log', 'line', 'quadrants', 'color'},
    'cloud': THINGS | {'group', 'size', 'labels', 'focus', 'depth', 'arrows', 'links', 'color'},
    'progression': THINGS | {'stages', 'stage', 'lane', 'lanes', 'key', 'show', 'sum', 'sort', 'fold', 'links', 'color'},
    'tree': THINGS | {'parent', 'open', 'show', 'links', 'color'},
    'diagram': THINGS | {'nodes', 'edges', 'groups', 'direction', 'links', 'color', 'show'},
    'matrix': THINGS | {'rows', 'columns', 'values', 'links', 'row', 'column', 'value', 'merge', 'scale', 'center', 'max', 'unit', 'totals', 'sort', 'rowLabel', 'columnLabel', 'colors'},
    # shares, places and samples
    'treemap': THINGS | {'size', 'group', 'color', 'shape', 'max'},
    'field': {'layers', 'extent', 'unit', 'same', 'side'},
    'map': THINGS | {'image', 'ground', 'extent', 'points', 'areas', 'paths', 'heat', 'unit', 'flip', 'color', 'labels', 'axes'},
    'gallery': THINGS | {'images', 'size'},
    # how something runs
    'steps': {'steps', 'start'},
    'sequence': {'lanes', 'arrows'},
    'layers': {'layers'},
    'loop': {'loops', 'steps'},
    'timeline': {'rows', 'from', 'to', 'unit', 'marks'},
    'beats': THINGS | {'stages', 'stage', 'lane', 'lanes', 'rows', 'curve', 'curveName', 'new', 'show'},
    # numbers
    'tiles': {'tiles'},
    'chart': THINGS | {'type', 'x', 'y', 'series', 'split', 'merge', 'stack', 'horizontal', 'sort', 'unit', 'log', 'line', 'bins', 'fields', 'option', 'color', 'zero'},
    'curve': {'formulas', 'x', 'params', 'lines', 'points', 'unit', 'log', 'marks', 'y'},
    'odds': {'tables', 'entries', 'along', 'tries', 'cost', 'unit'},
    'sankey': THINGS | {'flows', 'unit', 'links'},
    # words, code and what fits nowhere else
    'text': set(),
    'code': {'code', 'lines'},
    'diff': {'files', 'code', 'lines'},
    'svg': {'svg', 'file'},
    'custom': THINGS | {'script', 'data', 'libs'},
    # drawn from what a scan or a diff found
    'code-modules': set(), 'code-map': {'level'}, 'code-ways': set(), 'code-findings': {'kinds'}, 'code-commits': set(),
    'change-first': set(), 'change-values': set(), 'change-pictures': set(), 'change-members': set(), 'change-tests': set(), 'change-files': set(), 'change-findings': set(), 'check': set(),
}
WANT_THINGS = {'grid', 'compare', 'scatter', 'cloud', 'progression', 'tree', 'treemap'}
LIBS = {'cloud': ['d3'], 'treemap': ['d3'], 'scatter': ['d3'], 'map': ['d3'], 'field': ['d3'], 'curve': ['d3'], 'timeline': ['d3'], 'odds': ['d3'], 'beats': ['d3'],
        'diagram': ['elk'], 'chart': ['echarts'], 'sankey': ['echarts']}
PICTURE = re.compile(r'\.(png|jpe?g|webp|gif|svg|tga|psd|bmp|tiff?|exr)(#.*)?$', re.I)
WIDTHS = (None, 'full', 'half', 'third', 'two-thirds')
MANY_LINES = 24  # more than this between boxes, and nobody can follow one of them
MERGE = {'sum': sum, 'mean': lambda x: sum(x) / len(x), 'max': max, 'min': min, 'count': len}
GROUNDS = ('earth', 'depth', 'heat', 'grey', 'sides')
CHARTS = {'bar', 'line', 'area', 'pie', 'histogram', 'box', 'radar'}


def strongest(links, ids):
    """Of more lines than anyone can follow those that carry the most: together 95 % of all places, and at least one for every box. Then what is left out, the strongest first. That can only be links that a command counted, never one that the report itself names."""
    counted = sorted((l for l in links if l.get('counted')), key=lambda l: -l['n'])
    if len(links) <= MANY_LINES:
        return links, []
    alone = set(ids) - {l[end] for l in links if not l.get('counted') for end in ('from', 'to')}
    seen, whole, left = 0, sum(l['n'] for l in counted), []
    for l in counted:
        if seen < .95 * whole or alone & {l['from'], l['to']}:
            alone -= {l['from'], l['to']}
        else:
            left.append(l)
        seen += l['n']
    gone = {id(l) for l in left}
    return [l for l in links if id(l) not in gone], left


class Cleaner:
    """Checks one view after the other and fills in what the page needs: ids, places in the code, pictures."""

    def __init__(self, sets, wrong, notes, places, image, layer):
        self.sets, self.wrong, self.notes = sets, wrong, notes
        self.places, self.image, self.layer = places, image, layer
        self.libs, self.n, self.hidden = set(), 0, set()

    def view(self, v, chapter):
        self.n += 1
        if not isinstance(v, dict) or not v.get('view'):
            self.wrong.say(f'{chapter}: a view is an object with "view", e.g. {{"view": "grid", "of": "items"}}; got {str(v)[:80]}')
            return None
        v = json.loads(json.dumps(v))
        self.wrong.reading(f'{chapter}, view {self.n}')
        dials, cases = v.pop('dials', None), v.pop('cases', None)
        return self.turned(v, dials, cases, chapter) if dials or cases else self.clean(v, chapter)

    def turned(self, base, dials, cases, chapter):
        """A view with sliders or buttons above it: "cases" hold what is different for each position of the "dials"."""
        where, dials = f'{chapter}, view {self.n} ({base["view"]}{": " + str(base["title"]) if base.get("title") else ""})', [dials] if isinstance(dials, dict) else dials or []
        for d in dials:
            if not isinstance(d, dict) or not d.get('name') or not isinstance(d.get('at'), list) or len(d['at']) < 2 or set(d) - {'name', 'at', 'unit', 'now'}:
                self.wrong.say(f'{where}: a dial is {{"name": "A day lasts", "at": [4, 5, 6], "unit": "min", "now": 5}}; got {json.dumps(d, ensure_ascii=False)[:90]}')
                return None
            if d.setdefault('now', d['at'][0]) not in d['at']:
                self.wrong.say(f'{where}: the dial "{d["name"]}" starts at {d["now"]}, which is not in its "at"')
                return None
        if not dials or not isinstance(cases, list):
            self.wrong.say(f'{where}: "dials" and "cases" belong together: a dial lists its positions in "at", and each of the "cases" names its position in "at" and gives what is different there')
            return None
        made = {}
        for c in cases:
            at = c.pop('at', None) if isinstance(c, dict) else None
            at = at if isinstance(at, list) else [at]
            if len(at) != len(dials) or any(x not in d['at'] for x, d in zip(at, dials)):
                self.wrong.say(f'{where}: a case has "at": {json.dumps(at, ensure_ascii=False)}, which is no position of ' + ', '.join(f'"{d["name"]}" ({", ".join(map(str, d["at"][:8]))})' for d in dials))
                return None
            made[tuple(d['at'].index(x) for x, d in zip(at, dials))] = c
        every = list(itertools.product(*(range(len(d['at'])) for d in dials)))
        gone = [e for e in every if e not in made]
        if gone:
            self.wrong.say(f'{where}: {count(len(gone), "position")} of the dials {"has" if len(gone) == 1 else "have"} no case, e.g. "at": {json.dumps([d["at"][k] for d, k in zip(dials, gone[0])], ensure_ascii=False)}')
            return None
        done = {k: self.clean({**json.loads(json.dumps(base)), **c}, chapter) for k, c in made.items()}
        if not all(done.values()):
            return None
        for d in dials:
            d['now'] = d['at'].index(d['now'])
        v = done[tuple(d['now'] for d in dials)]
        cases = {','.join(map(str, k)): {**{x: None for x in v if x not in c}, **{x: y for x, y in c.items() if v.get(x) != y}} for k, c in done.items()}
        return {**v, 'dials': dials, 'cases': cases}

    def clean(self, v, chapter):
        name = str(v['view'])
        where = f'{chapter}, view {self.n} ({name}{": " + str(v["title"]) if v.get("title") else ""})'
        if name not in VIEWS:
            self.wrong.say(f'{where}: there is no view "{name}".' + near(name, VIEWS))
            return None
        self.wrong.reading(where, f'the example that `viz views {name}` shows')
        for key in v:
            if key == 'id':
                self.wrong.say(f'{where}: views get their ids from the tool: v1, v2, … as they follow each other on the page. "picture" and links into the page take these, or the title')
            elif key not in VIEWS[name] | ALWAYS:
                self.wrong.say(f'{where}: the view {name} has no option "{key}".' + near(key, VIEWS[name] | ALWAYS))
        if v.get('width') not in WIDTHS:
            self.wrong.say(f'{where}: "width" is half, third, two-thirds or full, not "{v["width"]}"')
        v['id'] = f'v{self.n}'
        self.libs.update(LIBS.get(name, []))
        self.text(v, where)
        if name in WANT_THINGS or v.get('of') or v.get('ids') and 'ids' in VIEWS[name]:
            v['ids'] = self.sets.pick(v, where)
            if not v['ids'] and not self.wrong:
                self.wrong.say(f'{where}: there is nothing to draw')
        act = getattr(self, 'on_' + name.replace('-', '_'), None)
        if act:
            act(v, where)
        if 'color' in v and name not in ('treemap',) and v.get('ids') and v['color']:
            self.sets.check_field(v['ids'], v['color'], where)
        self.deep(v, where)
        return v

    # ------------------------------------------------ parts that can stand anywhere in a view

    def text(self, v, where):
        """[[crowbar]] in a text becomes a link to that thing, so it has to exist."""
        for key in ('text', 'title', 'note'):
            if isinstance(v.get(key), str):
                for m in re.finditer(r'\[\[([^\]|]+)(?:\|[^\]]*)?\]\]', v[key]):
                    if self.sets.find(m.group(1).strip()) is None:
                        self.wrong.say(f'{where}: the text links to [[{m.group(1)}]], which is not a thing in any set.' + near(m.group(1), self.sets.things))

    def deep(self, node, where):
        """Every "code" becomes places in the code, every "icon", "image", "before" and "after" a picture inside the page."""
        if isinstance(node, list):
            for part in node:
                self.deep(part, where)
        elif isinstance(node, dict):
            if 'code' in node:
                cell = next((c for c in node.get('cells') or [] if isinstance(c, str) and c), None)  # a row of a table goes by its first words, an arrow by what it says
                node['places'] = self.places(node.pop('code'), where, node.get('title') or node.get('name') or cell or (node.get('text') if 'to' in node else None))
            for key, size in (('icon', 128), ('image', 1600), ('before', 1200), ('after', 1200)):
                if isinstance(node.get(key), str) and (key == 'icon' or PICTURE.search(node[key])):
                    node[key] = self.image(node[key], size, where)
            for key, part in node.items():
                if key not in ('places', 'option', 'data', 'ids'):
                    self.deep(part, where)
            if node.get('text') and 'view' not in node:
                self.text(node, where)

    def node(self, n, view):
        """A box of a diagram, a chip or a point: either a thing that exists or one that lives in this view only."""
        if isinstance(n, str):
            n = {'id': n}
        key = str(n.get('id') or n.get('name'))
        known = self.sets.find(key)
        if known and not (set(n) - {'id', 'shape', 'group', 'x', 'y', 'r'}):
            return known
        full = known if known else f'{view["id"]}/{key}'
        base = self.sets.things.setdefault(full, {'id': full, 'name': str(n.get('name') or key), 'inline': view['id']})
        base.update({k: x for k, x in n.items() if k not in ('id', 'shape', 'group', 'x', 'y', 'r')})
        if not known:
            self.deep(base, view['id'])
        return full

    def chips(self, cell, view):
        """A cell of a beat chart or a layer: words that name a thing become a chip with its icon."""
        out = []
        for part in cell if isinstance(cell, list) else [cell] if cell not in (None, '') else []:
            if part == '=':
                out.append({'same': True})
            elif isinstance(part, dict):
                out.append({'thing': self.node(part, view), **({'new': part['new']} if 'new' in part else {})})
            else:
                hit = self.sets.find(part)
                out.append({'thing': hit} if hit else {'text': str(part)})
        return out

    def fields(self, v, where, *keys, numeric=False):
        for key in keys:
            names = v.get(key)
            for name in names if isinstance(names, list) else [names] if isinstance(names, (str, dict)) else []:
                name = name.get('id') or name.get('name') if isinstance(name, dict) else name
                self.sets.check_field(v.get('ids', []), name, where, numeric)

    @staticmethod
    def sorting(v):
        """"-price" sorts down, "+price" sorts up."""
        if isinstance(v.get('sort'), str) and v['sort'][:1] in '+-':
            v['sort'], v['down'] = v['sort'][1:], v['sort'][0] == '-'

    def need(self, v, where, *keys):
        for key in keys:
            if not v.get(key):
                self.wrong.say(f'{where}: "{key}" is missing')
                return False
        return True

    # ------------------------------------------------ things

    def on_grid(self, v, where):
        self.sorting(v)
        self.fields(v, where, 'group', 'badge', 'show', 'sort')
        self.fields(v, where, 'bars', numeric=True)
        if v.get('size') not in (None, 'small', 'card', 'wide'):
            self.wrong.say(f'{where}: "size" is small, card or wide')

    def on_compare(self, v, where):
        self.need(v, where, 'fields')
        self.fields(v, where, 'fields', numeric=True)
        v['start'] = [i for i in map(self.sets.find, v.get('start') or v['ids'][:4]) if i]

    def on_table(self, v, where):
        self.sorting(v)
        if 'rows' in v:
            columns = v.get('columns') or []
            rows = [r if isinstance(r, dict) else {'cells': r} for r in v['rows']]
            for i, r in enumerate(rows):
                if len(r.get('cells', [])) != len(columns):
                    self.wrong.say(f'{where}: row {i + 1} has {count(len(r.get("cells", [])), "cell")}, but there are {count(len(columns), "column")}')
                r['cells'] = [self.cell(c) for c in r.get('cells', [])]
            v['rows'] = rows
            return
        if not v.get('ids'):
            self.wrong.say(f'{where}: a table needs "of" (a set) or "columns" and "rows"')
            return
        known = self.sets.field_names(v['ids'])
        plain = [f for f in known if f not in self.hidden | {'name', 'text', 'inline', 'parent', 'stage', 'image', 'planned'}]
        v['columns'] = v.get('columns') or ['name', *plain]
        self.fields(v, where, 'columns', 'group', 'sort')
        self.fields(v, where, 'bars', 'heat', *([] if v.get('total') is True else ['total']), numeric=True)

    def cell(self, c):
        hit = self.sets.find(c) if isinstance(c, str) and len(c) < 60 else None
        plain = hit == c and re.fullmatch(r'[a-z ]+', c) and self.sets.things[hit]['name'].lower() != c  # an ordinary word that some id happens to be as well
        return {'thing': hit} if hit and not plain else c

    def on_scatter(self, v, where):
        if self.need(v, where, 'x', 'y'):
            self.fields(v, where, 'x', 'y', 'size', numeric=True)

    def on_cloud(self, v, where):
        self.fields(v, where, 'group')
        self.fields(v, where, 'size', numeric=True)
        if v.get('focus'):
            hit = self.sets.find(v['focus'])
            if not hit:
                self.wrong.say(f'{where}: "focus" names "{v["focus"]}", which is not a thing.' + near(v['focus'], self.sets.things))
            v['focus'] = hit
        inside = set(v['ids'])
        linked = {x for l in self.links(v) for x in (l['from'], l['to'])} & inside
        if len(v['ids']) > 4 and len(linked) < len(v['ids']) * .3:
            self.notes.append(f'{where}: only {len(linked)} of {len(v["ids"])} things have links, so this cloud says little. Add links, or use a grid or a treemap.')
        if len(v['ids']) > 2500:
            self.notes.append(f'{where}: {len(v["ids"]):,} things are too many to read. Narrow it with "where" or "top".')

    def links(self, v):
        """The links between the things of a view, of the kinds it asks for."""
        inside, kinds = set(v.get('ids') or []), v.get('links')
        if kinds is False:
            return []
        kinds = [kinds] if isinstance(kinds, str) else kinds if isinstance(kinds, list) else None
        known = {l['kind'] for l in self.sets.links}
        for k in kinds or []:
            if k not in known:
                self.wrong.say(f'{v["view"]}: "links" asks for the kind "{k}", which no link has.' + near(k, known))
        return [l for l in self.sets.links if l['from'] in inside and l['to'] in inside and (not kinds or l['kind'] in kinds)]

    def on_progression(self, v, where):
        ids, things = v['ids'], self.sets.things
        field = v.setdefault('stage', 'stage')
        lane = v.get('lane', 'kind')
        v['lane'] = lane if lane and any(things[i].get(lane) is not None for i in ids) else None
        if v.get('lane') and 'lane' in v and lane != 'kind':
            self.fields(v, where, 'lane')
        self.sorting(v)
        self.fields(v, where, 'show', 'sort')
        self.fields(v, where, 'sum', numeric=True)
        links = self.links(v)
        if any(l['kind'] == 'needs' for l in links):  # links of other kinds help, but nothing waits for them
            links = [l for l in links if l['kind'] == 'needs']
        before, ways = {i: [] for i in ids}, {i: {} for i in ids}  # what a thing can't do without, and groups of which one is enough
        for l in links:
            (ways[l['to']].setdefault(str(l['any']), []) if l.get('any') else before[l['to']]).append(l['from'])
        loop = cycle(before)
        if loop:
            self.wrong.say(f'{where}: these need each other in a circle: ' + ' → '.join(things[i]['name'] for i in loop) + '. A progression has to have a beginning; give the way back another view, or leave its kind out with "links"')
            return
        can, more = {}, True  # after how many steps a thing can be had
        while more:
            new = [i for i in ids if i not in can and all(b in can for b in before[i]) and all(any(b in can for b in w) for w in ways[i].values())]
            step = max(can.values(), default=0) + 1
            can.update({i: step for i in new})
            more = bool(new)
        shut = [things[i]['name'] for i in ids if i not in can]
        if shut:
            self.wrong.say(f'{where}: nothing ever leads to {", ".join(shut[:8])}{" …" if len(shut) > 8 else ""}, because every way there starts behind it')
            return
        if v.get('stages'):
            v['stages'] = [{'id': s, 'name': s} if isinstance(s, str) else {**s, 'id': str(s.get('id') or s.get('name')), 'name': str(s.get('name') or s.get('id'))} for s in v['stages']]
            order = {s['id']: n for n, s in enumerate(v['stages'])}
            at, guessed = {}, []

            def place(i):
                if i not in at:
                    stage = things[i].get(field)
                    if stage is not None and str(stage) not in order:
                        self.wrong.say(f'{where}: "{things[i]["name"]}" is in the stage "{stage}", which is not in "stages".' + near(stage, order))
                    at[i] = order[str(stage)] if str(stage) in order else None
                    if at[i] is None:
                        guessed.append(things[i]['name'])
                        at[i] = 0  # until it is known: two ways may lead through each other
                        at[i] = max([0, *(place(b) for b in before[i]), *(min(place(b) for b in w) for w in ways[i].values())])
                return at[i]
            v['at'] = {i: place(i) for i in ids}
            if guessed:
                self.notes.append(f'{where}: no "{field}" given for {", ".join(guessed[:8])}{" …" if len(guessed) > 8 else ""}; placed by what they need')
            for i in ids:
                for late in [b for b in before[i] if at[b] > at[i]] + [min(w, key=at.get) for w in ways[i].values() if min(at[b] for b in w) > at[i]]:
                    self.notes.append(f'{where}: "{things[i]["name"]}" stands before "{things[late]["name"]}", which it needs. Check the stages.')
        self.spine(where, ids, before, ways, can)
        if v.get('lanes'):
            v['lanes'] = [{'id': l, 'name': None} if isinstance(l, str) else l for l in v['lanes']]
        if not (v.get('fold') is None or v['fold'] is False or type(v['fold']) is int and v['fold'] > 0):
            self.wrong.say(f'{where}: "fold" is a number (from how many things without links on they share a box) or false')
        key = v.get('key')
        if isinstance(key, dict):
            v['key'] = [i for i in ids if all(self.sets.fits(things[i], k, x) for k, x in key.items())]
        elif key:
            v['key'] = [i for i in map(self.sets.find, key) if i]

    def spine(self, where, ids, before, ways, can):
        """What the links say about a progression, for the one who writes the text: its longest way, what most hangs on, and what leads nowhere yet."""
        name, after, said = lambda i: self.sets.things[i]['name'], {i: set() for i in ids}, []
        for i in ids:
            for b in [*before[i], *(b for w in ways[i].values() for b in w)]:
                after[b].add(i)
        last = max(ids, key=lambda i: can[i], default=None)
        if last is None or can[last] < 2:
            return
        way = [last]
        while can[way[0]] > 1:
            way.insert(0, max([*before[way[0]], *(min(w, key=can.get) for w in ways[way[0]].values())], key=can.get))
        said.append(f'the longest way has {len(way)} steps: ' + ' → '.join(map(name, way)))

        def without(i):  # everything that can't be had any more if this one is missing
            lost, todo = {i}, [i]
            while todo:
                for x in after[todo.pop()]:
                    if x not in lost and (lost & set(before[x]) or any(set(w) <= lost for w in ways[x].values())):
                        lost.add(x)
                        todo.append(x)
            return len(lost) - 1
        weight = sorted(((without(i), i) for i in ids if after[i]), key=lambda x: -x[0])[:4]
        if weight[0][0] > 1:
            said.append('most hangs on ' + ', '.join(f'{name(i)} ({n})' for n, i in weight if n > 1))
        if any(planned(self.sets.things[i]) for i in ids):
            def beyond(i, seen):
                for x in after[i] - seen:
                    seen.add(x)
                    beyond(x, seen)
                return seen
            idle = [name(i) for i in ids if after[i] and not planned(self.sets.things[i]) and all(planned(self.sets.things[x]) for x in beyond(i, set()))]
            if idle:
                said.append('there already, but opening only what is planned: ' + ', '.join(idle[:8]) + (' …' if len(idle) > 8 else ''))
        self.notes.append(f'{where}: ' + '; '.join(said))

    def on_tree(self, v, where):
        field, ids, things = v.setdefault('parent', 'parent'), v['ids'], self.sets.things
        up = {}
        for i in ids:
            p = things[i].get(field)
            if p is not None:
                up[i] = self.sets.find(p)
                if up[i] is None:
                    self.wrong.say(f'{where}: "{things[i]["name"]}" has the parent "{p}", which is not a thing.' + near(p, things))
        if not up:
            for l in self.links(v):
                up.setdefault(l['to'], l['from'])
        if not up:
            self.wrong.say(f'{where}: a tree needs things with a "{field}", or links between them')
        loop = cycle({i: [p] if p else [] for i, p in up.items()})
        if loop:
            self.wrong.say(f'{where}: these are each other\'s parents: ' + ' → '.join(things[i]['name'] for i in loop))
        v['up'] = up
        self.fields(v, where, 'show')

    def on_diagram(self, v, where):
        if not v.get('nodes') and not v.get('ids'):
            self.wrong.say(f'{where}: a diagram needs "nodes" and "edges", or "of" with a set whose things are linked')
            return
        nodes, names = [], {}
        for n in v.get('nodes') or v['ids']:
            n = {'id': n} if isinstance(n, str) else n
            key = str(n.get('id') or n.get('name'))
            if key in names:
                self.wrong.say(f'{where}: two nodes are called "{key}"')
            names[key] = self.node(n, v)
            nodes.append({'thing': names[key], 'shape': n.get('shape'), 'group': n.get('group')})
        if v.get('nodes') is None:
            v['ids'] = [n['thing'] for n in nodes]
        edges = []
        given = v.get('edges')
        if given is None and v.get('ids'):
            given = self.links(v)
            if v.get('links') is None:
                given, left = strongest(given, v['ids'])
                if left:
                    first, more = left[0], len(left) > 1
                    v['left'] = f'Left out: {count(len(left), "weaker link")} ({"at most " if more else ""}{count(first["n"], "place")}{" each" if more else ""})'
                    self.notes.append(f'{where}: {count(len(left), "weaker link")} not drawn, the strongest of them {self.sets.things[first["from"]]["name"]} → {self.sets.things[first["to"]]["name"]} with {count(first["n"], "place")}. "links": "uses" draws them all')
            given = [{**{k: x for k, x in l.items() if k != 'counted'}, 'text': l.get('text') if l.get('kind') in (None, 'link', 'uses', 'needs') else l.get('text') or l['kind']} for l in given]
        for e in given or []:
            if isinstance(e, list):
                e = dict(zip(('from', 'to', 'text'), e))
            ends = [names.get(str(e.get(k))) or (self.sets.find(e.get(k)) if self.sets.find(e.get(k)) in names.values() else None) for k in ('from', 'to')]
            for k, hit in zip(('from', 'to'), ends):
                if hit is None:
                    self.wrong.say(f'{where}: an edge goes {k} "{e.get(k)}", which is not one of the nodes.' + near(e.get(k), names))
            if e.get('color') is not None and e['color'] not in [*COLORS, 'gray', 'grey']:
                self.wrong.say(f'{where}: the edge {e.get("from")} → {e.get("to")} has the color "{e["color"]}".' + near(e['color'], [*COLORS, 'gray']))
            if None not in ends:
                edges.append({**e, 'from': ends[0], 'to': ends[1]})
        groups = {}
        for g in v.get('groups') or []:
            g = {'id': g} if isinstance(g, str) else g
            groups[str(g.get('id') or g.get('name'))] = {**g, 'id': str(g.get('id') or g.get('name')), 'name': str(g.get('name') or g.get('id'))}
        for n in nodes:
            if n['group'] and n['group'] not in groups:
                groups[n['group']] = {'id': n['group'], 'name': n['group']}
        for g in groups.values():
            if g.get('parent') and g['parent'] not in groups:
                self.wrong.say(f'{where}: the group "{g["id"]}" lies in "{g["parent"]}", which is not a group.' + near(g['parent'], groups))
        shapes = {'box', 'round', 'pill', 'diamond', 'start', 'end', 'note', 'store'}
        for n in nodes:
            if n['shape'] and n['shape'] not in shapes:
                self.wrong.say(f'{where}: there is no shape "{n["shape"]}".' + near(n['shape'], shapes))
        if v.get('direction') not in (None, 'right', 'down'):
            self.wrong.say(f'{where}: "direction" is right or down')
        if v.get('ids'):
            self.fields(v, where, 'show')
        v['nodes'], v['edges'], v['groups'] = nodes, edges, list(groups.values())
        if len(nodes) > 60:
            self.notes.append(f'{where}: {len(nodes)} boxes are more than anyone reads in one diagram. Group them, split it, or use a cloud.')

    def on_matrix(self, v, where):
        things = self.sets.things
        head = lambda i: {'thing': i} if i in things else {'name': str(i)}
        if v.get('row') or v.get('column'):  # a long list turned into a grid: one thing per cell
            if not (self.need(v, where, 'row', 'column') and v.get('ids')):
                self.wrong.say(f'{where}: turning a list into a grid needs "of", "row" and "column"')
                return
            self.fields(v, where, 'row', 'column')
            if v.get('value'):
                self.fields(v, where, 'value', numeric=True)
            rows, columns, cells = [], [], {}
            for i in v['ids']:
                t = things[i]
                rs, cs = ([x if isinstance(x, list) else [x] for x in (t.get(v['row']), t.get(v['column']))])
                for r in rs:
                    for c in cs:
                        if r is None or c is None:
                            continue
                        rows += [r] if r not in rows else []
                        columns += [c] if c not in columns else []
                        cells.setdefault((str(r), str(c)), []).append(value(t.get(v['value'])) if v.get('value') else 1)
            how = MERGE[v.get('merge', 'sum')]
            find = lambda r, c: (lambda x: how(x) if x else None)([n for n in cells.get((str(r), str(c)), []) if n is not None])
            v['values'] = [[find(r, c) for c in columns] for r in rows]
            v['rows'], v['columns'] = [head(self.sets.find(r) or r) for r in rows], [head(self.sets.find(c) or c) for c in columns]
        else:
            def axis(key):
                a = v.get(key)
                if isinstance(a, dict):
                    return self.sets.pick(dict(a), f'{where}, {key}')
                return [self.sets.find(x) or x for x in a] if a else list(v.get('ids') or [])
            rows, columns = axis('rows'), axis('columns')
            if not rows or not columns:
                self.wrong.say(f'{where}: a matrix needs "rows" and "columns", or "of" with links between its things')
                return
            if v.get('values') is None:
                kinds = v.get('links')
                kinds = [kinds] if isinstance(kinds, str) else kinds if isinstance(kinds, list) else None
                n = {}
                for l in self.sets.links:
                    if not kinds or l['kind'] in kinds:
                        n[(l['from'], l['to'])] = l.get('n', 1)
                v['values'] = [[n.get((r, c)) for c in columns] for r in rows]
                v['square'] = rows == columns
                if not any(x is not None for r in v['values'] for x in r):
                    self.wrong.say(f'{where}: no link goes from a row to a column, so every cell is empty')
            v['rows'], v['columns'] = [head(r) for r in rows], [head(c) for c in columns]
            if len(v['values']) != len(rows) or any(len(r) != len(columns) for r in v['values']):
                self.wrong.say(f'{where}: "values" is {len(v["values"])} × {len(v["values"][0]) if v["values"] else 0}, but there are {len(rows)} rows and {len(columns)} columns')
        if v.get('sort') not in (None, False, 'given', 'total', 'alike'):
            self.wrong.say(f'{where}: "sort" is given, total (biggest first), alike (what looks alike stands together) or false (no buttons for it)')
        if v.get('scale') not in (None, 'more', 'sides', 'words'):
            self.wrong.say(f'{where}: "scale" is more (one colour, darker is more), sides (two colours around "center") or words')
        if v.get('colors'):
            said = {str(x) for r in v['values'] for x in r if isinstance(x, str)}
            for word, c in v['colors'].items():
                if c not in [*COLORS, 'gray', 'grey']:
                    self.wrong.say(f'{where}: "{word}" has the color "{c}".' + near(c, [*COLORS, 'gray']))
                elif word not in said:
                    self.wrong.say(f'{where}: "colors" names "{word}", which is in none of its cells.' + near(word, said))
            v['colors'] = {w: COLORS.index(c) + 1 if c in COLORS else 0 for w, c in v['colors'].items()}

    # ------------------------------------------------ shares, places, samples

    def on_treemap(self, v, where):
        self.fields(v, where, 'group')
        if self.need(v, where, 'size'):
            self.fields(v, where, 'size', numeric=True)
        if v.get('color'):
            self.fields(v, where, 'color')
        if v.get('shape') not in (None, 'blocks', 'circles', 'rings'):
            self.wrong.say(f'{where}: "shape" is blocks, circles or rings')

    def on_field(self, v, where):
        if self.need(v, where, 'layers'):
            v['layers'] = [x for x in (self.sampled(l, where) for l in v['layers']) if x]

    def sampled(self, layer, where):
        if layer.get('scale') not in (None, *GROUNDS):
            self.wrong.say(f'{where}: there is no "scale" named "{layer["scale"]}".' + near(layer['scale'], GROUNDS) + ' Without one it goes from light to dark')
        return self.layer(layer, where)

    def on_map(self, v, where):
        points = []
        for p in v.pop('points', None) or []:
            label = p.pop('label', None)
            i = self.node(p, v)
            t = self.sets.things.get(i) or {}
            points.append({'thing': i, **{k: p.get(k, t.get(k)) for k in ('x', 'y', 'r')}, **({} if label is None else {'label': label})})
        for i in v.get('ids') or []:
            t = self.sets.things[i]
            points.append({'thing': i, 'x': t.get('x'), 'y': t.get('y'), 'r': t.get('r')})
        lost = [self.sets.things[p['thing']]['name'] for p in points if not isinstance(p['x'], (int, float)) or not isinstance(p['y'], (int, float))]
        if lost:
            self.wrong.say(f'{where}: no "x" and "y" for {", ".join(lost[:6])}{" …" if len(lost) > 6 else ""}. They stand on the point or on the thing itself; "of" and "where" take all things of a set that have them')
        v['points'] = points
        if not points and not v.get('areas') and not v.get('paths') and not v.get('heat') and not v.get('image') and not v.get('ground'):
            self.wrong.say(f'{where}: a map needs "points" (or a set whose things have x and y), "areas", "paths", "heat", "ground" or an "image"')
        if (v.get('image') or v.get('ground')) and not v.get('extent'):
            self.wrong.say(f'{where}: {"an" if v.get("image") else "a"} "{"image" if v.get("image") else "ground"}" needs "extent": [left, top, right, bottom], in the units of the points')
        if v.get('ground'):
            v['ground'] = self.sampled(v['ground'] if isinstance(v['ground'], dict) else {'file': v['ground']}, where)

    def on_gallery(self, v, where):
        if v.get('ids'):
            v['images'] = [{'thing': i, 'image': self.sets.things[i].get('image')} for i in v['ids'] if self.sets.things[i].get('image')]
        self.need(v, where, 'images')

    # ------------------------------------------------ how something runs

    def on_steps(self, v, where):
        if self.need(v, where, 'steps'):
            v['steps'] = [{'text': s} if isinstance(s, str) else s for s in v['steps']]

    def on_sequence(self, v, where):
        if not self.need(v, where, 'lanes', 'arrows'):
            return
        v['lanes'] = [{'name': l} if isinstance(l, str) else l for l in v['lanes']]
        names = [l['name'] for l in v['lanes']]
        v['arrows'] = [dict(zip(('from', 'to', 'text'), a)) if isinstance(a, list) else a for a in v['arrows']]
        for a in v['arrows']:
            if a.get('group'):
                continue
            for end in ('from', 'to'):
                if a.get(end) not in names:
                    self.wrong.say(f'{where}: an arrow goes {end} "{a.get(end)}", which is not one of the lanes ({", ".join(names)})')

    def on_layers(self, v, where):
        if self.need(v, where, 'layers'):
            for l in v['layers']:
                l['items'] = self.chips(l.get('items'), v)

    def on_loop(self, v, where):
        if v.get('steps') and not v.get('loops'):
            v['loops'] = [{'steps': v.pop('steps')}]
        if self.need(v, where, 'loops'):
            for l in v['loops']:
                l['steps'] = [{'name': s} if isinstance(s, str) else s for s in l.get('steps', [])]
                if not 2 <= len(l['steps']) <= 9:
                    self.wrong.say(f'{where}: a loop has 2 to 9 steps; "{l.get("name", "")}" has {len(l["steps"])}')

    def on_timeline(self, v, where):
        if self.need(v, where, 'rows'):
            fits = lambda x: isinstance(x, (int, float)) or re.fullmatch(r'\d{4}-\d\d(-\d\d([ T]\d\d:\d\d(:\d\d)?)?)?', str(x))
            times = 'as numbers, or as dates like 2026-12-21 or 2026-12-21 18:30'
            for r in v['rows']:
                for b in r.get('bars') or []:
                    if not fits(b.get('from')) or not fits(b.get('to')):
                        self.wrong.say(f'{where}: a bar in "{r.get("name")}" needs "from" and "to", {times}')
            for m in [m for r in [v, *v['rows']] for m in r.get('marks') or []]:
                if not fits(m.get('at')):
                    self.wrong.say(f'{where}: the mark "{m.get("name")}" needs "at", {times}')

    def on_beats(self, v, where):
        own = self.board(v, where) if v.get('ids') else []
        if v.get('show'):
            v['show'] = [v['show']] if isinstance(v['show'], str) else v['show']
            self.fields(v, where, 'show')
        if not self.need(v, where, 'stages') or not own and not self.need(v, where, 'rows'):
            return
        v['stages'] = [{'name': s} if isinstance(s, str) else s for s in v['stages']]
        v['rows'] = own + (v.get('rows') or [])
        for r in v['rows']:
            if len(r.get('cells', [])) != len(v['stages']):
                self.wrong.say(f'{where}: the row "{r.get("name")}" has {count(len(r.get("cells", [])), "cell")}, but there are {count(len(v["stages"]), "stage")}')
            r['cells'] = [self.chips(c, v) for c in r.get('cells', [])]
        if v.get('curve') and (isinstance(v['curve'], str) or len(v['curve']) != len(v['stages'])):
            self.wrong.say(f'{where}: "curve" needs one number per stage' + (', or with "of" the name of a field to add up, or "count"' if v.get('ids') else ''))

    def board(self, v, where):
        """The rows of a beat chart from a set: every thing in the column of its stage and the row of its lane."""
        things, stage, lane = self.sets.things, v.get('stage', 'stage'), v.get('lane', 'kind')
        self.fields({'ids': v['ids'], 'stage': stage, 'lane': None if lane == 'kind' else lane}, where, 'stage', 'lane')
        several = lambda i, field: [str(x) for x in (lambda x: x if isinstance(x, list) else [] if x is None else [x])(things[i].get(field))]

        def listed(key, field):
            given = [{'id': str(x)} if not isinstance(x, dict) else {**x, 'id': str(x.get('id') or x.get('name'))} for x in v.get(key) or []]
            found = list(dict.fromkeys(x for i in v['ids'] for x in several(i, field)))
            for x in found if given else []:
                if x not in {g['id'] for g in given}:
                    self.wrong.say(f'{where}: "{key}" leaves out "{x}", which things have as their "{field}".' + near(x, {g['id'] for g in given}))
            numbers = [x for x in found if re.fullmatch(r'-?\d+(\.\d+)?', x)]
            return given or [{'id': x} for x in (sorted(found, key=float) if len(numbers) == len(found) else found)]
        columns, rows = listed('stages', stage), listed('lanes', lane)
        lost = [things[i]['name'] for i in v['ids'] if not several(i, stage) or not several(i, lane)]
        if lost:
            self.notes.append(f'{where}: not on the board, because they have no "{stage}" or no "{lane}": {", ".join(lost[:8])}{" …" if len(lost) > 8 else ""}')
        v['stages'] = [{**c, 'name': c.get('name') or c['id'], **({} if c.get('name') else {'field': stage})} for c in columns]
        at = [[i for i in v['ids'] if c['id'] in several(i, stage)] for c in columns]
        if isinstance(v.get('curve'), str):
            field = v['curve']
            if field != 'count':
                self.sets.check_field(v['ids'], field, where, numeric=True)
                v.update({} if v.get('curveName') else {'curveField': field})  # the page then writes the name of the field
            v['curve'] = [len(c) if field == 'count' else round(sum(value(things[i].get(field)) or 0 for i in c), 4) for c in at]
            v.setdefault('curveName', 'How many' if field == 'count' else field)
        return [{'name': r.get('name') or r['id'], **({} if r.get('name') else {'field': lane}), 'cells': [[i for i in c if r['id'] in several(i, lane)] for c in at]} for r in rows]

    # ------------------------------------------------ numbers

    def on_tiles(self, v, where):
        if self.need(v, where, 'tiles'):
            v['tiles'] = self.tiles(v['tiles'], where)

    def tiles(self, given, where):
        """A few big numbers. One of them can be worked out from a set, so that it is still true tomorrow: {"sum": "price", "of": "items", "where": {…}}."""
        out = []
        for t in [{'label': k, 'value': x} for k, x in given.items()] if isinstance(given, dict) else given:
            if isinstance(t, list) and len(t) == 2:
                t = {'value': t[0], 'label': t[1]}
            if not isinstance(t, dict) or 'value' not in t or set(t) - {'value', 'label', 'unit', 'text'}:
                self.wrong.say(f'{where}: a tile is ["2 h", "to the end"], or with more to it {{"value": 74, "unit": "%", "label": "reach the end", "text": "of 500 tries"}}; got {json.dumps(t, ensure_ascii=False)[:90]}')
                continue
            out.append({**t, 'value': self.figure(t['value'], where)} if isinstance(t['value'], dict) else t)
        return out

    def figure(self, how, where):
        way = next((k for k in MERGE if k in how), None)
        if not way:
            self.wrong.say(f'{where}: a number of a tile is worked out with one of {", ".join(MERGE)}, e.g. {{"sum": "price", "of": "items"}} or {{"count": "items", "where": {{"kind": "tool"}}}}; got {json.dumps(how, ensure_ascii=False)[:80]}')
            return 0
        ids = self.sets.pick({'of': how.get('of', how['count'] if way == 'count' else None), **{k: how[k] for k in ('ids', 'where') if k in how}}, where)
        if way == 'count':
            return len(ids)
        self.sets.check_field(ids, how[way], where, numeric=True)
        found = [value(self.sets.things[i].get(how[way])) for i in ids]
        found = [x for x in found if x is not None]
        return round(MERGE[way](found), 4) if found else 0

    def on_chart(self, v, where):
        if v.get('option'):
            return
        for s in v.get('series') or []:
            if isinstance(s, dict) and s.get('color') not in (None, 'gray', 'grey', *COLORS):
                self.wrong.say(f'{where}: the series "{s.get("name")}" has the color "{s["color"]}".' + near(s['color'], COLORS + ['gray']))
        kind = v.setdefault('type', 'bar')
        if kind not in CHARTS:
            self.wrong.say(f'{where}: there is no chart type "{kind}".' + near(kind, CHARTS) + ' Any other chart: give an ECharts "option"')
            return
        things = [self.sets.things[i] for i in v.get('ids') or []]
        if v.get('ids'):
            if kind == 'histogram':
                self.fields(v, where, 'x', numeric=True)
                v['numbers'] = [value(t.get(v['x'])) for t in things if value(t.get(v['x'])) is not None]
            elif kind == 'radar':
                self.fields(v, where, 'fields', numeric=True)
                v['x'] = v.get('fields')
                v['series'] = [{'name': t['name'], 'values': [value(t.get(f)) for f in v.get('fields') or []]} for t in things]
            else:
                x, y = v.setdefault('x', 'name'), v.get('y', 'count')
                self.fields(v, where, 'x', 'split')
                ys = y if isinstance(y, list) else [y]
                if y != 'count':
                    v['y'] = ys
                    self.fields(v, where, 'y', numeric=True)
                labels = list(dict.fromkeys(str(t.get(x)) for t in things if t.get(x) is not None))
                how = MERGE[v.get('merge', 'sum')]
                if kind == 'box':
                    v['groups'] = [{'name': l, 'values': [value(t.get(ys[0])) for t in things if str(t.get(x)) == l and value(t.get(ys[0])) is not None]} for l in labels]
                else:
                    def column(pick, field):
                        out = []
                        for l in labels:
                            hits = [t for t in things if str(t.get(x)) == l and pick(t)]
                            nums = [value(t.get(field)) for t in hits if value(t.get(field)) is not None] if y != 'count' else hits
                            out.append((len(hits) if y == 'count' else how(nums)) if nums else None)
                        return out
                    if v.get('split'):
                        parts = list(dict.fromkeys(str(t.get(v['split'])) for t in things if t.get(v['split']) is not None))
                        v['series'] = [{'name': p, 'values': column(lambda t, p=p: str(t.get(v['split'])) == p, ys[0]), 'field': v['split']} for p in parts]
                        v.setdefault('stack', True)
                    else:
                        v['series'] = [{'name': f, 'values': column(lambda t: True, f)} for f in ys]
                    if v.pop('sort', None):
                        order = sorted(range(len(labels)), key=lambda i: -sum(abs(s['values'][i] or 0) for s in v['series']))
                        labels = [labels[i] for i in order]
                        for s in v['series']:
                            s['values'] = [s['values'][i] for i in order]
                    v['x'] = labels
                    v['at'] = [[{'thing': t['id']} for t in things if str(t.get(x)) == l][:12] for l in labels]  # what a click on a bar opens
            v.pop('ids', None)
        elif kind == 'histogram':
            self.need(v, where, 'x')
            v['numbers'] = v.get('x')
        elif kind == 'box':
            self.need(v, where, 'series')
            v['groups'] = v.get('series')
        elif self.need(v, where, 'x', 'series'):
            for s in v['series']:
                if len(s.get('values', [])) != len(v['x']):
                    self.wrong.say(f'{where}: the series "{s.get("name")}" has {count(len(s.get("values", [])), "value")}, but "x" has {len(v["x"])}')

    def on_curve(self, v, where):
        if self.need(v, where, 'x') and not v.get('lines') and not v.get('points'):
            self.wrong.say(f'{where}: a curve needs "lines" (with a "formula") or "points"')
        for name, p in (v.get('params') or {}).items():
            if not isinstance(p, dict):
                v['params'][name] = {'value': p}
            if not re.fullmatch(r'[a-zA-Z_]\w*', name):
                self.wrong.say(f'{where}: "{name}" can\'t be the name of a parameter; use letters, digits and _')

    def on_odds(self, v, where):
        if v.get('entries') and not v.get('tables'):
            v['tables'] = [{'entries': v.pop('entries')}]
        if not self.need(v, where, 'tables'):
            return
        steps = len(v['along']['at']) if v.get('along') else 1
        for t in v['tables']:
            if not isinstance(t.get('cost', v.get('cost', 0)), (int, float)):
                self.wrong.say(f'{where}: "cost" is what one try costs, a number')
            for e in t.get('entries', []):
                w = e.get('weight')
                if isinstance(w, list) and len(w) != steps or not isinstance(w, (list, int, float)):
                    self.wrong.say(f'{where}: the weight of "{e.get("name") or e.get("id")}" has to be a number' + (f' or a list of {steps} (one per point of "along")' if v.get('along') else ''))
                e['thing'] = self.node({k: x for k, x in e.items() if k not in ('weight', 'value')}, v)

    def on_sankey(self, v, where):
        if v.get('ids'):
            v['flows'] = [{'from': self.sets.things[l['from']]['name'], 'to': self.sets.things[l['to']]['name'], 'n': l.get('n', 1)} for l in self.links(v)]
        if not self.need(v, where, 'flows'):
            return
        v['flows'] = [dict(zip(('from', 'to', 'n'), f)) if isinstance(f, list) else f for f in v['flows']]
        before = {}
        for f in v['flows']:
            before.setdefault(f['to'], []).append(f['from'])
            before.setdefault(f['from'], [])
            if not isinstance(f.get('n'), (int, float)) or f['n'] <= 0:
                self.wrong.say(f'{where}: the flow {f.get("from")} → {f.get("to")} needs an amount above 0')
        loop = cycle(before)
        if loop:
            self.wrong.say(f'{where}: a flow can\'t run in a circle: ' + ' → '.join(loop) + '. Name the second visit differently ("Coins again"), or draw a loop or a diagram')

    # ------------------------------------------------ the rest

    def on_code(self, v, where):
        if self.need(v, where, 'code'):
            v['places'] = self.places(v.pop('code'), where, v.get('title'))
            self.notes_in(v, where, [range(p[1], p[2] + 1) for p in v['places']])

    def notes_in(self, v, where, shown):
        """A note stands under a line, so the line has to be on the page."""
        for l in v.get('lines') or []:
            at = l[0] if isinstance(l, list) else l.get('at')
            if shown and not any(at in r for r in shown):
                self.wrong.say(f'{where}: the note for line {at} has no place, because the view shows ' + ', '.join(f'{r.start}-{r.stop - 1}' for r in shown[:4]))

    def on_diff(self, v, where):
        known = [f['path'] for f in (self.sets.changes or {}).get('files', [])]
        if not known:
            self.wrong.say(f'{where} shows changed lines, but this report has no changes.json (run diff)')
            return
        if not v.get('code') and not v.get('files'):
            self.wrong.say(f'{where}: "code" or "files" is missing')
            return
        v['places'] = self.places(v.pop('code'), where, v.get('title')) if v.get('code') else []
        names = v.pop('files', None) or []
        for name in names if isinstance(names, list) else [names]:
            hits = [p for p in known if p == name or p.endswith('/' + str(name).lstrip('/'))]
            if len(hits) == 1:
                v['places'].append([hits[0], 1, 1])
            else:
                self.wrong.say(f'{where}: ' + (f'"{name}" fits several changed files, give more of the path: ' + ', '.join(hits[:4]) if hits else f'"{name}" is not in this change.' + near(name, [p.rsplit('/', 1)[-1] for p in known])))
        shown, v['born'] = [], []
        for n, (path, a, b, *_) in enumerate(v['places']):
            if path not in known:
                self.wrong.say(f'{where}: {path} is not in this change; show it with the view "code"')
                continue
            hunks = next(f for f in self.sets.changes['files'] if f['path'] == path).get('hunks') or []
            ends = [range(h['new'], h['new'] + max(1, sum(l[0] != '-' for l in h['lines']))) for h in hunks]
            if a == b == 1:
                shown += ends
            elif self.born(path, a, b, hunks):  # git mixes the lines of a new function with those of an old one that stood there
                v['born'].append(n)
                shown.append(range(a, b + 1))
            elif not any(r.start <= b and r.stop > a for r in ends):
                self.wrong.say(f'{where}: nothing changed in {path.rsplit("/", 1)[-1]}:{a}-{b}. ' + ('Changed lines: ' + ', '.join(f'{r.start}-{r.stop - 1}' for r in ends[:8]) if ends else 'It has no changed lines to show') + '. For lines that stayed as they were use the view "code"')
            else:
                shown.append(range(a - 2, b + 3))
        self.notes_in(v, where, shown)

    def born(self, path, a, b, hunks):
        """Whether these lines are new functions or types with their comments, and nothing else."""
        added = {}  # the lines that the change wrote
        for h in hunks:
            n = h['new']
            for mark, text in h['lines']:
                if mark == '+':
                    added[n] = text
                n += mark != '-'
        own = set()
        for group in self.sets.changes.get('members') or []:
            for m in [group, *(group.get('members') or [])] if group['path'] == path else ():
                for p in m.get('places') or [] if m['state'] == 'added' else []:
                    top = p[1]
                    while added.get(top - 1, '').strip():
                        top -= 1
                    own |= set(range(top, p[2] + 1))
        return bool(own) and all(n in own or not added.get(n, 'x').strip() for n in range(a, b + 1))

    def on_svg(self, v, where):
        if v.get('file'):
            path = self.sets.file(v.pop('file'))
            v['svg'] = path.read_text(encoding='utf-8') if path else ''
        if self.need(v, where, 'svg') and '<svg' not in v['svg']:
            self.wrong.say(f'{where}: "svg" has to be a whole <svg …>…</svg>')
        if re.search(r'<script|\son\w+\s*=|href\s*=\s*["\'](?!#)', v.get('svg') or '', re.I):
            self.wrong.say(f'{where}: a drawing can\'t have scripts or outside links in it')

    def on_custom(self, v, where):
        if self.need(v, where, 'script'):
            paths = [self.sets.file(x) for x in ([v['script']] if isinstance(v['script'], str) else v['script'])]  # several stand one after the other, as if they were one
            v['script'] = '\n'.join(p.read_text(encoding='utf-8') for p in paths if p)
        for lib in v.pop('libs', None) or []:
            if lib not in ('d3', 'echarts', 'elk'):
                self.wrong.say(f'{where}: "libs" can name d3, echarts and elk')
            self.libs.add(lib)


def cycle(before):
    """One circle in a graph of who needs whom, or None."""
    state, path = {}, []

    def visit(i):
        state[i] = 1
        path.append(i)
        for b in before.get(i, []):
            if state.get(b) == 1:
                return path[path.index(b):] + [b]
            if b not in state:
                hit = visit(b)
                if hit:
                    return hit
        path.pop()
        state[i] = 2
        return None
    import sys
    sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))
    for i in list(before):
        if i not in state:
            hit = visit(i)
            if hit:
                return hit
    return None
