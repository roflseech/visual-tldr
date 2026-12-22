"""From report.json to report.html: gathers the sets, checks every reference, and puts all of it into one page."""
import base64
import collections
import hashlib
import html
import json
import re
import struct
import sys
import traceback
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from . import shoot
from .common import FOLDER, HOME, SKILL, code_host, count, die, git, list_files, listing, only_lines, project_of, project_root, read_json, read_own, run, shown_names, slug, store, under, write_json, write_text
from .hide import hide_all, hide_lines
from .pictures import Pictures, png_of_tga, rows_of_png
from .sets import COLORS, Sets, Wrong, code_overview, near
from .views import MERGE, PICTURE, Cleaner

KEYS = {'title': str, 'subtitle': str, 'summary': str, 'numbers': dict, 'project': str, 'tiles': (list, dict), 'kinds': dict, 'fields': dict, 'linkKinds': dict, 'sets': dict, 'links': (list, str), 'chapters': list, 'modules': list, 'check': list,
        'maps': (bool, list, dict), 'at': str, 'script': (str, list)}  # the parts of a report, and the forms each can have
FORMS = {str: 'a text', bool: 'true or false', list: 'a list […]', dict: 'an object {…}'}
LIBS = [('d3', 'd3.min.js', 'D3, ISC licence, https://d3js.org'), ('echarts', 'echarts.min.js', 'Apache ECharts 6.1.0, Apache License 2.0, https://echarts.apache.org'),
        ('elk', 'elk.bundled.js', 'elkjs 0.12.2, unchanged, Eclipse Public License 2.0, source code: https://github.com/kieler/elkjs/tree/0.12.2')]
SOURCE_ROOM = 3_000_000  # how much source code a page may carry beyond what its chapters point at
SOURCE_LONG = 1_000_000  # of a longer file, such as a scene, a page carries only the lines around the places that it names


# ---------------------------------------------------------------- grids of values

def read_layer(folder, root, wrong, notes, layer, where, pictures):
    """A grid of values for the view "field": from a list of rows, a JSON or CSV file, or a grey picture."""
    values, name = layer.pop('values', None), layer.get('name', '')
    file = layer.pop('file', None)
    if file:
        path = pictures.path(file)
        if not path:
            wrong.say(f'{where}: no file "{file}"')
            return None
        if PICTURE.search(file):
            raw = path.read_bytes()
            values = rows_of_png(png_of_tga(raw) or b'' if path.suffix.lower() == '.tga' else raw)
            if values is None:
                wrong.say(f'{where}: {file} can\'t be read as a grid of values. That takes a PNG with 8 or 16 bits, not interlaced')
                return None
        elif path.suffix == '.csv':
            values = [[float(x) for x in line.replace(';', ',').split(',')] for line in path.read_text().splitlines() if line.strip()]
        else:
            values = json.loads(path.read_text(encoding='utf-8-sig'))
    if not values or not isinstance(values[0], list) or len({len(r) for r in values}) != 1:
        wrong.say(f'{where}: the layer "{name}" needs "values", rows of numbers that are all equally long, or a "file" with them')
        return None
    flat = [x for r in values for x in r]
    known = [x for x in flat if x is not None]
    low, high = min(known, default=0), max(known, default=1)
    span = (high - low) or 1
    if layer.get('legend'):  # classes such as water, sand, rock: each number is a name
        packed = struct.pack(f'<{len(flat)}H', *[65535 if x is None else int(x) for x in flat])
        low, span = 0, 65534
    else:
        packed = struct.pack(f'<{len(flat)}H', *[65535 if x is None else round((x - low) / span * 65534) for x in flat])
    return {**layer, 'w': len(values[0]), 'h': len(values), 'low': low, 'high': high, 'span': span, 'data': base64.b64encode(zlib.compress(packed, 9)).decode()}


# ---------------------------------------------------------------- places in the code

def fingerprint(lines):
    """Enough to recognise some lines of code later, without keeping a copy of them."""
    return [lines[0].strip()[:80], len(lines), hashlib.sha1('\n'.join(lines).encode()).hexdigest()[:12]]


class Places:
    """Turns "shop/cart.ts:10-20" into a place, checks that it exists, and follows code that only moved."""

    def __init__(self, root, near_, anchors, wrong, at=None):
        self.root, self.wrong, self.anchors, self.at = root, wrong, anchors, at
        self.near = list(dict.fromkeys(near_))  # the files that the report is about: the end of a path means one of these first
        self.sources, self.fresh, self.moved, self.stale, self.listed, self.used, self.known = {}, {}, [], [], None, [], set()  # known: the build before had it too

    def read(self, path):
        if self.at:  # the code as it was in a commit, or as it is staged
            raw = git(self.root, 'show', f'{"" if self.at == "index" else self.at}:{path}', raw=True)
        else:
            file = self.root / path
            raw = file.read_bytes() if file.is_file() else None
        if raw is None or b'\0' in raw[:4000] and raw[:2] not in (b'\xff\xfe', b'\xfe\xff'):  # a picture or a program is no code
            return None
        text = raw.decode('utf-16' if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8-sig', 'replace').replace('\r\n', '\n').replace('\r', '\n')
        return '\n'.join(hide_lines(path, text.split('\n')))

    def source(self, path):
        """The text of a file that then also goes into the page."""
        if path not in self.sources:
            text = self.read(path)
            if text is None:
                return None
            self.sources[path] = text
        return self.sources[path]

    def files(self):
        if self.listed is None:
            if self.at:
                listed = git(self.root, *(['ls-files'] if self.at == 'index' else ['ls-tree', '-r', '--name-only', self.at])) or ''
                self.listed = [p for p in listed.split('\n') if p]
            else:
                self.listed = [p for p in list_files(self.root, ['']) if not under(p, FOLDER)]
        return self.listed

    def elsewhere(self, name, mark):
        """The one file that now holds the lines of a file that is gone."""
        said = git(self.root, 'grep', '-l', '-F', '--untracked', '-e', mark[0], '--', '*' + Path(name).suffix) if mark[0] and not self.at else None
        found = []
        for path in (said or '').split('\n'):
            lines = (self.read(path) or '').split('\n') if path and not under(path, FOLDER) else []
            if any(l.strip()[:80] == mark[0] and fingerprint(lines[i:i + mark[1]]) == mark for i, l in enumerate(lines)):
                found.append(path)
        return found if len(found) == 1 else []

    def one(self, ref, where):
        ref = str(ref).strip()
        if not self.root:
            self.wrong.say(f'{where}: "{ref}" points at a file, but the report has no "project"')
            return None
        m = re.fullmatch(r'(.+?)(?::(\d+)(?:-(\d+))?)?', ref.replace('\\', '/'))
        name, a = m.group(1), int(m.group(2) or 1)
        b = int(m.group(3) or a)
        hits = [name] if name in self.near else [p for p in self.near if p.endswith('/' + name)]
        if not hits and not self.at and (self.root / name).is_file():
            hits = [name]
        if not hits:
            hits = [name] if name in self.files() else [p for p in self.files() if p.endswith('/' + name)]
        old = self.anchors.get(ref)
        old = fingerprint(old.split('\n')) if isinstance(old, str) else old
        if old and not hits:  # the file was renamed or deleted since this was written
            hits = self.elsewhere(name, old)
            self.fresh[ref] = old
            if not hits:
                self.stale.append(f'{ref} (the file is gone)')
                return None
        text = self.source(hits[0]) if len(hits) == 1 else None
        if text is None:
            self.wrong.say(f'{where}: {ref}: ' + ('no such file' if not hits else 'several files match, give more of the path: ' + ', '.join(hits[:4]) if len(hits) > 1 else 'the file can\'t be read'))
            return None
        path, lines = hits[0], (text[:-1] if text.endswith('\n') else text).split('\n')
        mark = fingerprint(lines[a - 1:b]) if 1 <= a <= b <= len(lines) else None
        if old and old != mark:  # the code changed since this was written: follow it if it only moved
            found = [i for i, l in enumerate(lines) if l.strip()[:80] == old[0] and fingerprint(lines[i:i + old[1]]) == old]
            if len(found) == 1:
                a, b = found[0] + 1, found[0] + old[1]
                self.moved.append(f'{ref} is now at ' + (f'{a}-{b}' if path.endswith(name) else f'{path}:{a}-{b}'))
                self.known.add((path, a, b))
                self.fresh[ref] = old
                return [path, a, b]
            self.stale.append(ref)
            self.fresh[ref] = old
            return [path, min(a, len(lines)), min(max(a, b), len(lines)), 'changed']
        if mark is None:
            self.wrong.say(f'{where}: {ref}: ' + ('the range runs backwards' if a > b else f'the file has {len(lines)} lines'))
            return None
        self.fresh[ref] = mark
        if old:
            self.known.add((path, a, b))
        return [path, a, b]

    def __call__(self, refs, where, owner=None):
        """owner: the step, row or finding that names it, in a word."""
        out = [p for p in (self.one(r, where) for r in (refs if isinstance(refs, list) else [refs] if refs else [])) if p]
        self.used += [(p, owner or where) for p in out]
        return out


def around(text, spots, margin=150):
    """The parts [first line, text] of a very long file that lie around some places."""
    lines, parts = text.split('\n'), []
    for n in sorted({n for a, b in spots for n in range(max(a - margin, 1), min(b, a + 1000, len(lines)) + margin + 1) if n <= len(lines)}):
        line = lines[n - 1] if len(lines[n - 1]) < 2000 else lines[n - 1][:2000] + ' …'
        if parts and n == parts[-1][0] + len(parts[-1][1]):
            parts[-1][1].append(line)
        else:
            parts.append([n, [line]])
    return {'lines': len(lines), 'parts': [[n, '\n'.join(part)] for n, part in parts]}


# ---------------------------------------------------------------- the page

def load(out):
    """The description of a report, or None."""
    return read_json(out / 'report.json')


class Numbers:
    """Numbers inside texts that the tool looks up, so that they are still true when the project has changed:
    {{search.lines}} is a field of a thing, {{services}} something that "numbers" of the report gives or works out."""

    def __init__(self, spec, sets, cleaner, fields, wrong):
        self.sets, self.fields, self.wrong, self.kinds, self.known = sets, fields, wrong, spec.get('kinds') or {}, {}

        def take(part, above):
            if not isinstance(part, dict):
                wrong.say('"numbers" is an object: {"services": {"count": "systems", "where": {"kind": "service"}}, "days": 90, "load": "measured.json"}')
                return
            for k, x in part.items():
                way = next((w for w in MERGE if w in x), None) if isinstance(x, dict) else None
                if isinstance(x, str) and x.endswith('.json'):  # a file with more of them, as {{load.peak}}
                    path = sets.file(x)
                    take(read_json(path) if path else {}, f'{above}{k}.')
                elif way:
                    unit = x.get('unit', '' if way == 'count' else (fields.get(x[way]) or {}).get('unit', ''))
                    self.known[above + k] = tied(plain(cleaner.figure(x, f'the number "{above + k}"')), unit)
                elif isinstance(x, dict) and 'value' in x:
                    self.known[above + k] = self.say(x['value'], x.get('unit', ''))
                elif isinstance(x, dict):
                    take(x, f'{above}{k}.')
                else:
                    self.known[above + k] = self.say(x)
        take(spec.get('numbers') or {}, '')

    def say(self, x, unit=''):
        if isinstance(x, bool):
            return 'yes' if x else 'no'
        if isinstance(x, (int, float)):
            return tied(plain(x), unit)
        if isinstance(x, list) and len(x) == 2 and all(isinstance(n, (int, float)) for n in x):
            return tied(plain(x[0]) if x[0] == x[1] else f'{plain(x[0])}–{plain(x[1])}', unit)
        if isinstance(x, list):
            return ', '.join(self.say(n) for n in x)
        return self.sets.things[x]['name'] if isinstance(x, str) and x in self.sets.things else str(x)

    def one(self, key, where, above=()):
        if key in self.known:  # its text may hold more of them
            inner = lambda m: self.one(m.group(1).strip(), where, (*above, key)) if m.group(1).strip() in self.known.keys() - {*above, key} else m.group(0)
            return re.sub(r'\{\{([^{}]+)\}\}', inner, self.known[key])
        who, _, field = key.rpartition('.')
        thing = self.sets.things.get(self.sets.find(who.strip())) if who else None
        if not thing:
            self.wrong.say(f'{where}: nothing is called {{{{{key}}}}}. A field of a thing is {{{{search.lines}}}}; any other number needs a name in "numbers" of the report.' + near(key, self.known))
        elif thing.get(field.strip()) is None:
            self.wrong.say(f'{where}: {{{{{key}}}}} asks for the field "{field}", which "{thing["name"]}" does not have.' + near(field, [k for k in thing if k not in ('id', 'icon', 'code', 'places', 'image')]))
        else:
            field = field.strip()
            return str((lambda k: k.get('label') if isinstance(k, dict) else k)(self.kinds.get(thing['kind'])) or thing['kind']) if field == 'kind' else self.say(thing[field], (self.fields.get(field) or {}).get('unit', ''))
        return ''

    def own(self, t):
        """The texts of a thing, where {{price}} is its own price. What nobody knows stays, since texts that come from a project may have places to fill in as well."""
        left = []

        def put(m):
            key = (m.group(1) or '').strip()
            if not key:
                return m.group(0)
            if t.get(key) is not None and '{{' not in str(t[key]):
                return self.say(t[key], (self.fields.get(key) or {}).get('unit', ''))
            if key in self.known or self.sets.find(key.rpartition('.')[0].strip()) in self.sets.things:
                return self.one(key, f'"{t["name"]}"')
            left.append(m.group(0))
            return m.group(0)
        for k, x in t.items():
            if isinstance(x, str) and '{{' in x and k not in ('id', 'icon', 'image', 'code'):
                t[k] = re.sub(r'`[^`]*`|\{\{([^{}]+)\}\}', put, x)
        return left

    def fill(self, node, where):
        """The same with every {{…}} replaced. What stands in `code marks`, and parts that are no text, stay as they are."""
        if isinstance(node, str):
            return re.sub(r'`[^`]*`|\{\{([^{}]+)\}\}', lambda m: m.group(0) if m.group(1) is None else self.one(m.group(1).strip(), where), node) if '{{' in node else node
        if isinstance(node, list):
            return [self.fill(x, where) for x in node]
        if isinstance(node, dict):
            name, kept = node.get('title') or node.get('name'), ('script', 'svg', 'option', 'code', 'formula', 'sets', 'numbers', 'where', 'ids', 'project', *(() if node.get('view') == 'custom' else ('data',)))
            return {k: x if k in kept else self.fill(x, f'"{name}"' if name else where) for k, x in node.items()}
        return node


def plain(x):
    """A number the way the page writes it (num in core.js): 1,200 and 12.5 and 0.04."""
    a = abs(x)
    text = f'{x:,.{0 if a >= 100 or float(x).is_integer() else 1 if a >= 10 else 2 if a >= 1 else 3 if a >= .01 else 5}f}'
    return (text.rstrip('0').rstrip('.') if '.' in text else text).replace('-', '−')


def tied(text, unit):
    """A number with its unit (withUnit in core.js)."""
    if not unit:
        return text
    if text == '1' and re.fullmatch(r'[a-z]{4,}s', unit):
        return f'1\u00a0{unit[:-1]}'
    if unit in ('$', '€', '£', '¥'):
        return '−' + unit + text[1:] if text.startswith('−') else unit + text
    return text + unit if re.match(r'[%‰°×x′″]', unit) else f'{text}\u00a0{unit}'


EVER = ('The systems', 'The parts', 'The big picture', 'Connections', 'Who uses whom', 'Every file as a cloud', 'How strongly they lean on each other', 'Ways in and out', 'Sizes and changes', 'Its files', 'In the whole project', 'Where trouble is likely',
        'Worth a look', 'Files', 'Every file', 'Recent commits', 'What it touches', 'What the change reaches', 'Where to look first', 'Changed values', 'Changed pictures', 'Changed code', 'Changed tests', 'All changed files', 'Where the lines are',
        'The commits in it', 'Found by comparing the files', 'Looked for and not found', 'Found in the code', 'Files of the code')  # what can come by itself; a report has those that fit it


def ready_views(views, sets, wrong):
    """A name among the views is a file with views that a command or a script wrote."""
    out = []
    for v in [views] if isinstance(views, (str, dict)) else views:
        path = sets.file(v) if isinstance(v, str) else None
        try:
            found = json.loads(path.read_text(encoding='utf-8-sig')) if path else v
        except ValueError as e:
            wrong.say(f'{path.name} is not valid JSON: {e}')
            continue
        found = found['views'] if isinstance(found, dict) and 'views' in found else found
        out += found if isinstance(found, list) else [found] if isinstance(found, dict) else []
    return out


def code_chapters(facts):
    """The maps that every report about code gets, unless "maps" says otherwise."""
    parts, files, whole, history, since = facts['modules'], facts['files'], facts['whole'], facts.get('history'), facts.get('since')
    many, name = len(parts) > 1, 'systems' if whole else 'parts'
    cut = [s for s in facts['projectMap'] if s['here'] and s['mine'] < .97 * s['lines']]
    sizes = [{'view': 'treemap', 'of': 'code:files', 'size': 'lines', 'group': 'group', 'color': 'changedShare' if since else 'branches', 'title': 'Its files',
              'text': 'Bigger means more lines, a stronger shade ' + (f"that more of them are new or changed since {since['date']}" if since else 'that its hardest function has more branches') + '. Click a block to open the file.'}]
    if len(facts['projectMap']) > 1:
        sizes.append({'view': 'treemap', 'of': 'code:systems', 'size': 'lines', 'color': 'commits' if history else 'files', 'title': 'In the whole project', 'text': 'Each block is a system of the project' + (f", a stronger shade means more commits in {history['days']} days" if history else '') + '.' + ('' if whole else ' Outlined: what this report is about.')
                      + (' Not all of it: ' + ', '.join(f"{s['mine']:,} of the {s['lines']:,} lines of {s['name']}" for s in cut[:4]) + (' and parts of others.' if len(cut) > 4 else '.') if cut else '')})
    if history and len(files) > 5:
        sizes.append({'view': 'scatter', 'of': 'code:files', 'x': 'commits', 'y': 'branches', 'size': 'lines', 'color': 'group', 'title': 'Where trouble is likely',
                      'text': 'Files at the top right are both hard to follow and changed often, so a mistake there is most likely. Bigger means more lines.'})
    joined = [{'view': 'code-map', 'title': 'Who uses whom', 'text': 'Arrows point to what is used. Point at anything to follow its lines, click it to open its code.'}]
    if len(files) > 5 and facts['links']:
        joined.append({'view': 'cloud', 'of': 'code:files', 'group': 'group', 'color': 'group', 'size': 'lines', 'title': 'Every file as a cloud', **({'top': 300, 'by': 'used'} if len(files) > 300 else {}),
                       'text': 'Files that use each other pull together. Click one to see what it is and what it touches.' + (f' Drawn are the 300 of {len(files):,} that are used most.' if len(files) > 300 else '')})
    if len(parts) > 7 and facts['moduleLinks']:  # the map has these numbers as long as there are few
        joined.append({'view': 'matrix', 'of': 'code:modules', 'links': 'uses', 'title': 'How strongly they lean on each other', 'text': 'A row uses the columns. The number counts the places where it names something from there.'})
    picture = []
    if many and facts['moduleLinks']:
        loose = code_overview(facts)['loose']
        picture.append({'view': 'diagram', 'of': 'code:overview', 'show': ['what', 'text'], 'title': 'The big picture',
                        'text': f'An arrow leads from a {name[:-1]} to one that it uses, a thicker one where it does so in more places. Point at a box to see only its own.' + (f' Without a link to the others: {listing(loose, 8)}.' if loose else '')})
    beside = [x['name'] for x in facts.get('beside') or []]
    first = [{'title': 'The ' + name, 'text': ('The systems of the project, as its folders cut them.' + (f' Not among them: {listing(beside, 8)}.' if beside else '')) if whole else 'The parts of the project that make up this topic.', 'views': [*picture, {'view': 'code-modules'}]}] if many else []
    unread = {'text': only_lines(facts['plain']) + '.'} if facts.get('plain') else {}
    last = [{'title': 'Connections', **unread, 'views': joined}]
    if any(facts[k] for k in ('taken', 'starts', 'packages', 'tests')):
        last.append({'title': 'Ways in and out', 'views': [{'view': 'code-ways'}]})
    last += [{'title': 'Sizes and changes', 'views': sizes}, {'title': 'Worth a look', **unread, 'views': [{'view': 'check'}, {'view': 'code-findings'}]}]
    columns = ['path', *(['group'] if many else []), 'lines', 'used', 'branches', 'longest', *(['commits'] if history else []), *(['changed'] if since else [])]
    last.append({'title': 'Files', 'views': [{'view': 'table', 'of': 'code:files', 'columns': columns, 'sort': 'lines', 'bars': ['lines'], 'title': 'Every file', **({'limit': 20} if len(files) > 26 else {})},
                                             *([{'view': 'code-commits', 'title': 'Recent commits'}] if history else [])]})
    return first, sorted(last, key=lambda c: c['title'] != 'Worth a look')


def chosen(chapters_, wanted, wrong):
    """Which of the chapters that come by themselves stay, and with which words. "maps" is true, false, a list of titles, or {"only": […], "without": […], "texts": {title: text}}."""
    if not isinstance(wanted, (list, dict)):
        return chapters_ if wanted else []
    wanted = {'only': wanted} if isinstance(wanted, list) else wanted
    titles = [x['title'] for c in chapters_ for x in [c, *c['views']] if x.get('title')]
    known = {slug(t) for t in titles}
    for key in wanted:
        if key not in ('only', 'without', 'texts'):
            wrong.say(f'"maps" has no part "{key}". It is true, false, a list of the titles to keep, or an object with "only" and "without" (lists of titles) and "texts" ({{title: text}})')
    only, without, texts = {slug(t) for t in wanted.get('only') or []}, {slug(t) for t in wanted.get('without') or []}, {slug(t): x for t, x in (wanted.get('texts') or {}).items()}
    for name in [*(wanted.get('only') or []), *(wanted.get('without') or []), *(wanted.get('texts') or {})]:
        if slug(name) not in known | {slug(t) for t in EVER}:
            wrong.say(f'"maps" names "{name}", which is no chapter or view that comes by itself.' + near(name, titles))
    out = []
    for c in chapters_:
        if only and slug(c['title']) not in only or slug(c['title']) in without:
            continue
        views = [{**v, **({'text': texts[slug(v['title'])]} if slug(v.get('title') or '') in texts else {})} for v in c['views'] if slug(v.get('title') or '') not in without or not v.get('title')]
        if views:
            out.append({**c, 'views': views, **({'text': texts[slug(c['title'])]} if slug(c['title']) in texts else {})})
    return out


def change_chapters(d, spec):
    """What every report about a change shows by itself."""
    drawn, left = touched(d)
    pictures = []
    if len(drawn) > 1:
        pictures.append({'view': 'diagram', 'title': 'The systems', 'of': 'change:systems', 'ids': ['touched:' + name for name in drawn], 'show': ['what', 'text'], 'text': 'An arrow leads from a system to one that it uses. Click a system to see its changed files.' + (f' Not drawn, because the change does not touch {"it" if len(left) == 1 else "them"}: {listing(left, 8)}.' if left else '')})
    if d['impact']['links'] and len(d['files']) > 1:
        few = len(d['impact']['things']) < 15
        beside = {'width': 'half'} if few and 1 < len(drawn) < 6 else {}  # two small drawings fit side by side
        for v in pictures:
            v.update(beside)
        pictures.append({'view': 'diagram' if few else 'cloud', 'of': 'change:reach', 'links': 'uses', 'color': 'kind', **({'direction': 'right', 'show': 'group'} if few else {'arrows': True, 'labels': 'all'}), **beside, 'title': 'What the change reaches', 'text': 'What was changed, and the files that use it without being part of the change. That is where a side effect would show.'})
    first, last = [{'title': 'What it touches', 'views': pictures}] if pictures else [], []
    if d['first']:
        last.append({'title': 'Where to look first', 'text': 'Changed code that is used in many places, long, full of branches, or without a test that names it. The order is worked out by a script; it says where a mistake would cost most, not that there is one.', 'views': [{'view': 'change-first'}]})
    found = ([{'view': 'check'}] if spec.get('check') else []) + ([{'view': 'change-findings', **({'title': 'Found by comparing the files'} if spec.get('check') else {})}] if d['findings'] or spec.get('check') else [])
    unread = {'text': only_lines(d['plain']) + '.'} if d.get('plain') else {}
    if found:
        last.insert(0, {'title': 'Worth a look', **unread, 'views': found})
    if d['values']:
        last.append({'title': 'Changed values', 'text': 'Settings, versions and numbers that are different now, read from the files.', 'views': [{'view': 'change-values'}]})
    if d['pictures']:
        last.append({'title': 'Changed pictures', 'views': [{'view': 'change-pictures'}]})
    if d['members']:
        last.append({'title': 'Changed code', 'views': [{'view': 'change-members'}]})
    if d['tests']:
        last.append({'title': 'Changed tests', 'views': [{'view': 'change-tests'}]})
    files = [{'view': 'change-files'}]
    if len(d['files']) > 3:
        lists, every = [f for f in d['files'] if f.get('aside')], sum(f['added'] + f['removed'] for f in d['files'])
        long = sum(f['added'] + f['removed'] for f in lists)
        without = len(lists) > 0 and long > every / 5  # a generated file would hide everything else
        if sum(f['added'] + f['removed'] > 0 and not (without and f.get('aside')) for f in d['files']) > 1:
            biggest = max(lists, key=lambda f: f['added'] + f['removed'])['path'].rsplit('/', 1)[-1] if without else ''
            files.insert(0, {'view': 'treemap', 'of': 'change:files', 'where': {'churn': '>0', **({'aside': False} if without else {})}, 'size': 'churn', 'group': 'group', 'color': 'kind', 'title': 'Where the lines are', 'text': 'Each block is a changed file, as big as its changed lines. Click one to see the change.'
                             + (f' Left out: {count(len(lists), "file")} that nobody writes by hand ({long:,} lines), such as {biggest}.' if without else '')})
    last.append({'title': 'All changed files', 'views': files})
    if len(d['commits']) > 1:
        last.append({'title': 'The commits in it', 'views': [{'view': 'table', 'columns': ['Date', 'What', 'By', 'Commit'], 'rows': [[c['date'], c['title'], c['by'], c['hash']] for c in d['commits']]}]})
    if not found:
        last.append({'title': 'Looked for and not found', **unread, 'views': [{'view': 'change-findings'}]})
    return first, last


def touched(d, most=22):
    """(the systems to draw for a change, those that are left out): what it changed, who uses that, and, while there is room, what the changed ones use."""
    core = [s for s in d['systems'] if s['state'] not in ('untouched', 'met')]
    if not core:
        return [], []
    core.sort(key=lambda s: ({'new': 0, 'changed': 0, 'gone': 0}.get(s['state'], 1), -s['added'] - s['removed'], -s['lines']))
    names, beside = [s['name'] for s in core][:most], {}
    for l in d['systemLinks']:
        for a, b in ((l['from'], l['to']), (l['to'], l['from'])):
            if a in names and b not in names:
                fresh, n = beside.get(b, (0, 0))
                beside[b] = fresh + (l['state'] != 'same'), n + l['n']
    for name, (fresh, _) in sorted(beside.items(), key=lambda x: (-x[1][0], -x[1][1])):  # the other end of a new link first, then of the strongest ones
        if len(names) < (most if fresh else 12):
            names.append(name)
    return names, [s['name'] for s in d['systems'] if s['name'] not in names]


def build(out, spec, **how):
    """Checks everything, then writes report.html. Nothing is written while something is wrong."""
    wrong = Wrong()
    try:
        put_together(out, spec, wrong, **how)
    except (TypeError, AttributeError, KeyError, IndexError, ValueError) as e:  # a word where a list belongs, somewhere deep in it
        if not wrong.at:
            raise
        spot = traceback.extract_tb(e.__traceback__)[-1]
        die('fix these first, nothing was written:\n  ' + '\n  '.join([*wrong[:40], f'{wrong.at[0]}: something in it has another form than it should ({e}, {Path(spot.filename).name}:{spot.lineno}). Compare it with {wrong.at[1]}']))


def put_together(out, spec, wrong, newest=None, accept=False, brought=(), quiet=False):
    notes, forms = [], []
    wrong.reading('the report')
    facts, changes, asked = read_own(out / 'facts.json'), read_own(out / 'changes.json'), read_json(out / 'request.json') or {}
    for key, x in spec.items() if isinstance(spec, dict) else [('the report', spec)]:
        fit = KEYS.get(key, dict)
        if isinstance(spec, dict) and key not in KEYS:
            wrong.say(f'the report has no part "{key}".' + near(key, KEYS))
        elif x is not None and not isinstance(x, fit):
            forms.append(f'"{key}" has to be {" or ".join(FORMS[f] for f in (fit if isinstance(fit, tuple) else [fit]))}, not {json.dumps(x, ensure_ascii=False)[:60]}. Compare it with {wrong.at[1]}')
    if forms:
        die('fix these first, nothing was written:\n  ' + '\n  '.join(wrong + forms))
    root = project_of(out, spec.get('project') or asked.get('project') or (facts or changes or {}).get('root'))
    if root and not root.is_dir():
        notes.append(f'the project folder {root} is not there, so code can\'t be checked')
        root = None
    project = root
    if changes and root:  # its paths start at the top of the repository, also where the project is a folder in it
        top = (git(root, 'rev-parse', '--show-toplevel') or '').strip()
        root = Path(top).resolve() if top else Path(changes.get('root') or project)
        if facts and root != project.resolve():
            from_top(facts, project.resolve().relative_to(root).as_posix() + '/')
    stood, ends = ((facts or {}).get('head') or {}).get('hash'), (changes or {}).get('at')
    if stood and ends not in (None, 'index') and not ends.startswith(stood):
        notes.append(f'the code was read at commit {stood}, but the change ends at {ends[:9]}: lines that the scan names may stand elsewhere. For exact ones check out that commit and read both again')
    roles = {m.get('name'): m.get('role') for m in spec.get('modules') or [] if isinstance(m, dict)}
    for m in (facts or {}).get('modules', []):
        m['about'] = roles.get(m['name']) or m['about']  # what the report says of a part counts more than what its README says
    for s in (changes or {}).get('systems', []):
        s['about'] = roles.get(s['name']) or s.get('about', '')
    anchors = read_own(out / 'anchors.json') or {}
    if accept:
        anchors = {}
    places = Places(root, [f['path'] for f in (facts or {}).get('files', [])] + [f['path'] for f in (changes or {}).get('files', []) if f['state'] != 'removed'], anchors, wrong, spec.get('at') or (changes or {}).get('at'))
    pictures = Pictures(out, root, wrong, notes)
    sets = Sets(out, root, facts, changes, wrong, notes)
    for name, source in (spec.get('sets') or {}).items():
        wrong.reading(f'the set "{name}"')
        sets.load(name, source)
    wrong.reading('"links", "linkKinds", or a link in one of the sets')
    links = spec.get('links') or []
    if isinstance(links, str):
        path = sets.file(links)
        links = read_json(path) if path else []
    link_kinds = {k: {'label': v} if isinstance(v, str) else v for k, v in {**sets.link_kinds, **(spec.get('linkKinds') or {})}.items()}
    linking = {x['field']: k for k, x in link_kinds.items() if x.get('field')}  # fields whose value is another thing: "found": "shop"
    for field, kind in linking.items():
        ends = [(t['id'], x, sets.find(x)) for t in sets.things.values() for x in (t.get(field) if isinstance(t.get(field), list) else [t.get(field)]) if isinstance(x, str)]
        links = [*links, *({'from': a, 'to': b, 'kind': kind} for a, _, b in ends if b)]
        lost = sorted({x for _, x, b in ends if not b})
        if not any(b for _, _, b in ends):
            wrong.say(f'"linkKinds": "{kind}" takes its links from the field "{field}", but no "{field}" names another thing')
        elif lost:
            notes.append(f'"{field}" makes links, and {count(len(lost), "value")} of it {"names" if len(lost) == 1 else "name"} no thing: ' + ', '.join(lost[:8]) + (' …' if len(lost) > 8 else ''))
    sets.finish([dict(zip(('from', 'to', 'kind'), l)) if isinstance(l, list) else l for l in links])
    for x in link_kinds.values():
        sets.relations |= {x.get('label'), x.get('back')} - {None}
    said = link_kinds.get('needs') or {}
    if re.match(r'(need|require)', str(said.get('label')), re.I) or re.match(r'(unlock|open|allow)', str(said.get('back')), re.I):
        wrong.say('"linkKinds": the words for "needs" are the wrong way round. "label" is said of the thing that comes first ("Unlocks"), "back" of the one that waits for it ("Needs")')
    if sets.differ:
        notes.append(f'{count(len(sets.differ), "number")} {"differs" if len(sets.differ) == 1 else "differ"} between two sources of a set; the later one counts: ' + '; '.join(sets.differ[:8]) + (' …' if len(sets.differ) > 8 else ''))
    cleaner = Cleaner(sets, wrong, notes, places, pictures, lambda l, where: read_layer(out, root, wrong, notes, l, where, pictures))
    wrong.reading('"fields"')
    own_fields = spec.get('fields') or {}
    fields = field_words({**{k: own_fields[k] for k in own_fields}, **{k: x for k, x in sets.fields.items() if k not in own_fields}}, wrong)
    fields.update({k: {**fields.get(k, {}), 'hide': True} for k in linking if k not in own_fields})  # a card shows the links instead
    cleaner.hidden = {k for k, v in fields.items() if v.get('hide')}

    wrong.reading('"numbers"')
    spec = json.loads(json.dumps(spec))  # the file keeps its {{…}}
    numbers, own = Numbers(spec, sets, cleaner, fields, wrong), spec.get('chapters') or []
    wrong.reading('"chapters"')
    for c in own:
        c['views'] = ready_views(c.get('views') or [], sets, wrong)
    own, newest = numbers.fill(own, 'a chapter'), numbers.fill(newest, 'the new chapter')
    empty = {t['name']: left for t in sets.things.values() for left in [numbers.own(t)] if left}
    if empty:
        notes.append(f'nothing fills these places in the texts of {count(len(empty), "thing")}: ' + ', '.join(f'{left[0]} ("{name}")' for name, left in list(empty.items())[:6]) + (' …' if len(empty) > 6 else ''))
    for l in sets.links:
        if l.get('text'):
            l['text'] = numbers.fill(l['text'], f'the link {l["from"]} → {l["to"]}')
    spec = numbers.fill({k: x for k, x in spec.items() if k != 'chapters'}, 'the report')
    first, last = code_chapters(facts) if facts else ([], [])
    if changes:  # a report about a change; with a scan too, the maps of the code follow
        for c in last:  # a change has chapters of these names too
            c['title'] = {'Worth a look': 'Found in the code', 'Files': 'Files of the code'}.get(c['title'], c['title'])
            c['views'] = [v for v in c['views'] if v['view'] != 'check']
        about = change_chapters(changes, spec)
        first, last = about[0], about[1] + first + last
    before = {c['title'] for c in first}
    kept = chosen(first + last, spec.get('maps', True), wrong)
    placed = {(str(v.get('view')), json.dumps(v.get('of'))) for c in own for v in c['views'] if isinstance(v, dict)}  # what the report shows in a chapter of its own does not come a second time
    kept = [{**c, 'views': [v for v in c['views'] if (v['view'], json.dumps(v.get('of'))) not in placed or v['view'] == 'table'], 'auto': True} for c in kept]
    first, last = ([c for c in kept if c['views'] and (c['title'] in before) is early] for early in (True, False))
    if spec.get('check') and not facts and not changes and ('check', 'null') not in placed:
        last.append({'title': 'Worth a look', 'views': [{'view': 'check'}]})
    shown, seen = [], set()
    for c in own[:1] + first + own[1:] + last:  # the answer first, then the parts it is about
        title = str(c.get('title') or '').strip()
        wrong.reading(f'the chapter "{title}"')
        if not title:
            wrong.say('a chapter has no title')
        for key in c:
            if key not in ('title', 'text', 'views', 'asked', 'added', 'auto', 'check', 'modules'):
                wrong.say(f'the chapter "{title}" has no part "{key}".' + near(key, ('title', 'text', 'views', 'asked')))
        cleaner.text(c, f'the chapter "{title}"')
        views = [v for v in (cleaner.view(v, f'"{title}"') for v in c.get('views') or []) if v]
        key = 'c-' + slug(title, f'{zlib.crc32(title.encode()):x}')
        while key in seen:
            key += '-2'
        seen.add(key)
        shown.append({'title': title, 'id': key, 'asked': c.get('asked'), 'added': c.get('added'), 'new': title == newest, 'text': str(c.get('text') or ''), 'views': views, 'auto': c.get('auto', False)})
    if not shown:
        notes.append('the report has no chapters yet')
    fields.update(field_words({k: x for k, x in sets.fields.items() if k not in fields}, wrong))  # of the sets that the views loaded themselves

    wrong.reading('"summary", "tiles", "modules" or "check"')
    head = {'text': str(spec.get('summary') or '')}
    cleaner.text(head, 'the summary')
    top_tiles = cleaner.tiles(spec['tiles'], 'the tiles at the top') if spec.get('tiles') else []
    roles = [{'name': m.get('name'), 'role': str(m.get('role', '')), 'places': places(m.get('code'), f'the module "{m.get("name")}"')} for m in spec.get('modules') or []]
    known = [m['name'] for m in [*(facts or {}).get('modules', []), *(s for s in (changes or {}).get('systems', []) if s['state'] != 'untouched')]]
    for m in roles:
        if m['name'] not in known:
            notes.append(f'the role of "{m["name"]}" is not shown, because the report has no system of this name (it has {listing(list(dict.fromkeys(known)), 12) or "none"})')
    check = [{'title': c.get('title', ''), 'text': c.get('text', ''), 'level': c.get('level'), 'how': c.get('how'), 'places': places(c.get('code'), f'the check "{c.get("title", "")}"', c.get('title'))} for c in spec.get('check') or []]
    for c in check:
        if c['level'] not in (None, *LEVELS):
            wrong.say(f'the check "{c["title"]}" has the level "{c["level"]}".' + near(c['level'], LEVELS))
    check.sort(key=lambda c: (*LEVELS, None).index(c['level']) if c['level'] in LEVELS else 1)
    for p in (changes or {}).get('pictures') or []:
        for side in ('before', 'after'):
            if p.get(side):
                p[side] = pictures(p[side], 700, 'the changed pictures')
    for v in (changes or {}).get('values') or []:
        if v.get('icon'):
            v['icon'] = pictures(v['icon'], 48, 'the changed values') if pictures.path(v['icon'].partition('#')[0]) else None
    used = list(places.used)

    # Things and links: their own code and icons. Their code is only carried along while there is room.
    room, beside = [SOURCE_ROOM], []

    def light(refs, where):
        if not refs or not root:
            return []
        if changes or not isinstance(refs, (str, list)):
            hits = places(refs, where)
            beside.extend((hit, where) for hit in hits)
            return hits
        out_ = []
        for ref in refs if isinstance(refs, list) else [refs]:
            m = re.fullmatch(r'(.+?)(?::(\d+)(?:-(\d+))?)?', str(ref).replace('\\', '/'))
            if m.group(1) in places.sources or room[0] > 0:
                before = len(places.sources)
                hit = places.one(ref, where)
                if hit:
                    out_.append(hit)
                    beside.append((hit, where))
                    if len(places.sources) > before:
                        size = len(places.sources[hit[0]])
                        room[0] -= size if size <= SOURCE_LONG else 20_000
            else:
                out_.append([m.group(1), int(m.group(2) or 1), int(m.group(3) or m.group(2) or 1)])
        return out_
    said = lambda node: {hit for hit in map(sets.find, named_in(node)) if hit}
    drawn = {i for c in shown for v in c['views'] for i in ids_in(v)} | said([head, top_tiles, roles, check, shown, [l.get('text') for l in sets.links]])
    reach = drawn | {l[a] for l in sets.links for a, b in (('from', 'to'), ('to', 'from')) if l[b] in drawn}
    reach |= {x for i in drawn if i in sets.things for k, f in sets.things[i].items() if k not in ('id', 'name', 'text', 'code') for x in (f if isinstance(f, list) else [f]) if isinstance(x, str) and x in sets.things}
    more = reach
    while more:  # what the texts of all these name has a card too
        more = said([[x for x in sets.things[i].values() if isinstance(x, str)] for i in more if i in sets.things]) - reach
        reach |= more
    for i in list(sets.things):
        t = sets.things[i]
        wrong.reading(f'"{t["name"]}"')
        if i not in reach:
            del sets.things[i]
            continue
        cleaner.text(t, f'"{t["name"]}"')
        if t.get('code'):
            t['places'] = light(t.pop('code'), f'"{t["name"]}"')
        for key, size in (('icon', 128), ('image', 1000)):
            if isinstance(t.get(key), str):
                t[key] = pictures(t[key], size, f'"{t["name"]}"')
    for l in sets.links:
        if l.get('code'):
            l['places'] = light(l.pop('code'), f'the link {l["from"]} → {l["to"]}')
    links = [{k: x for k, x in l.items() if k != 'counted'} for l in sets.links if l['from'] in sets.things and l['to'] in sets.things]

    wrong.reading('"kinds"')
    kinds_ = kinds(spec, sets, wrong, notes, [ids_in(v) for c in shown for v in c['views']])
    if wrong:
        die('fix these first, nothing was written:\n  ' + '\n  '.join(wrong[:40]) + (f'\n  … and {len(wrong) - 40} more' if len(wrong) > 40 else ''))
    wrong.at = None  # what fails from here on is no mistake of the report

    pictures.finish(shoot.remake)
    if facts:
        wanted = [f['path'] for f in sorted(facts['files'], key=lambda f: -f['lines'])] if facts['whole'] else [f['path'] for f in facts['files']]
        wanted += [p[0] for part in (facts['findings'], *([facts['uses'], facts['usedBy'], facts['taken'][:20]] if not facts['whole'] else [])) for x in part for p in x['places'][:2]]
        for path in dict.fromkeys(wanted):  # a whole project would make the page as big as itself: then the rest of its code opens on the web
            if room[0] > 0:
                room[0] -= len(places.source(path) or '')
    name = asked.get('name') or out.name
    page = {
        'title': spec.get('title') or (facts or {}).get('system') or name[:1].upper() + name[1:], 'subtitle': spec.get('subtitle'), 'summary': head['text'] or (facts or {}).get('about', ''),
        'project': (facts or changes or {}).get('project') or (project.name if project else None), 'web': (changes['web'] if changes else (facts or {}).get('web') or (code_host(root) if root and used else None)), 'home': HOME, 'made': datetime.now().strftime('%Y-%m-%d'),
        'tiles': top_tiles, 'kinds': kinds_, 'fields': fields,
        'linkKinds': link_kinds,
        'things': list(sets.things.values()), 'links': links, 'chapters': shown, 'modules': roles, 'check': check, 'images': pictures.made,
        'facts': facts and {k: v for k, v in facts.items() if k not in ('root', 'web')}, 'changes': changes and {k: v for k, v in changes.items() if k not in ('root', 'web', 'impact', 'systemLinks')}, 'sources': {p: t if len(t) <= SOURCE_LONG else around(t, [hit[1:3] for hit, _ in places.used + beside if hit[0] == p]) for p, t in places.sources.items() if t is not None},
    }
    called = shown_names({*places.sources, *(hit[0] for hit, _ in places.used + beside), *paths_in([page['things'], page['links'], shown]), *paths_in([facts, changes], 'path')})  # lib.rs alone says little on a page with four of them
    page['names'] = {p: name for p, name in called.items() if name != p.rsplit('/', 1)[-1]}
    if wrong:
        die('fix these first, nothing was written:\n  ' + '\n  '.join(wrong))
    if out.parent.name == FOLDER:
        store(out.parent.parent, make=True)
    write_page(out / 'report.html', page, cleaner.libs)
    write_json(out / 'anchors.json', places.fresh) if places.fresh else None
    if quiet:
        return
    size = (out / 'report.html').stat().st_size / 1e6
    print(f"Page: {(out / 'report.html').as_posix()} ({size:.1f} MB)")
    if newest:
        print(f"The new chapter: {(out / 'report.html').as_uri()}#{next(c['id'] for c in shown if c['title'] == newest)}")
    owners = {}
    for p, owner in used + beside:
        owners.setdefault(tuple(p[:3]), unmarked(re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', str(owner))))
    listed = list(dict.fromkeys(tuple(p[:3]) for p, _ in used))
    more = [p for p in dict.fromkeys(tuple(p[:3]) for p, _ in beside) if p not in set(listed) and p[0] in places.sources]  # those of things and links
    if listed or more:
        fresh = [p for p in listed + more if p not in places.known]
        print(f'\nAll {len(listed) + len(more)} code references exist' + (f', {len(fresh) or "none"} of them new since the last build' if places.known else '') + '.' + (' Who names each, and its first code line, to see that it is the place you meant:' if fresh else ''))
        alike, told = collections.Counter(), 0
        for path, a, b in fresh:
            lines, owner = [l.strip() for l in places.sources[path].split('\n')[a - 1:b]], owners[(path, a, b)]
            line = first_words('\n'.join(lines)) or lines[0]
            kind = re.match(r'\w*', line).group(), Path(path).suffix, b - a  # fifty places that a script made look all the same
            alike[kind] += 1
            if alike[kind] <= 4 or (path, a, b) in listed[:60] and alike[kind] <= 8:
                told += 1
                print(f"  {called[path]}:{a if a == b else f'{a}-{b}'}  ({owner if len(owner) < 48 else owner[:46].rstrip() + '…'})  {line[:100]}")
        if told < len(fresh):
            print(f'  … and {len(fresh) - told} more that look like one of these')
    if places.moved:
        print(f'\n{count(len(places.moved), "reference")} followed code that moved since the text was written: ' + '; '.join(places.moved[:12]))
    if places.stale:
        print(f'\n{count(len(places.stale), "reference")} to code that changed since the text was written. Read it again and correct the text, then run build with --accept:\n  ' + '\n  '.join(places.stale))
    for n in dict.fromkeys(notes):
        print('note: ' + n)


def unmarked(text):
    """`code` and **bold** as plain words. A single star stays: it may be a part of a pattern."""
    return re.sub(r'`([^`]+)`|\*\*(?=\S)([^*]+)(?<=\S)\*\*(?!\w)', r'\1\2', text)


def first_words(text):
    """The first line of some code that says what it is: not a comment, a decorator or an attribute (also one over several lines), or a lone brace."""
    while text:
        text = text.lstrip(' \t\r\n{')
        if re.match(r"""//|#(?=[\s#!])|--(?=\s|$)|\*(?=[\s/]|$)|@[\w.]+[ \t]*(?:\n|$)""", text):
            text = text.partition('\n')[2]
        elif text.startswith(('/*', '<!--', '"""', "'''")):
            text = text[3:].partition({'/*': '*/', '<!': '-->'}.get(text[:2], text[:3]))[2]
        elif text.startswith(('[', '#[')) or re.match(r'@[\w.]+\s*\(', text):  # up to the bracket that closes it
            depth, end = 0, len(text)
            for m in re.finditer(r'''"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\\n])*'|[\[\]()]''', text):
                depth += {'[': 1, '(': 1, ']': -1, ')': -1}.get(m.group(), 0)
                if not depth and m.group() in '])':
                    end = m.end()
                    break
            text = text[end:]
        else:
            return text.split('\n', 1)[0].strip()
    return ''


def from_top(facts, above):
    """The paths of a scan as they are seen from the top of the repository, like those of a change."""
    def walk(node):
        if isinstance(node, dict):
            for k, x in node.items():
                if k == 'places':
                    node[k] = [[above + p[0], *p[1:]] for p in x]
                elif k == 'path':
                    node[k] = above + x
                else:
                    walk(x)
        elif isinstance(node, list):
            for x in node:
                walk(x)
    walk([facts[k] for k in ('files', 'links', 'moduleLinks', 'uses', 'usedBy', 'taken', 'packages', 'tests', 'findings')])
    facts['starts'] = [[above + p, *rest] for p, *rest in facts['starts']]
    for t in facts['tests']:
        t['files'] = [above + p for p in t['files']]


def ids_in(v):
    """Every thing that a cleaned view draws."""
    found = set(v.get('ids') or []) | set(v.get('up') or {})

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get('thing'), str):
                found.add(node['thing'])
            for k, x in node.items():
                if k not in ('option', 'data', 'values'):
                    walk(x)
        elif isinstance(node, list):
            for x in node:
                walk(x)
    walk(v)
    return found


def named_in(node):
    """The words in [[…]] of all texts in some part of a report, wherever they stand."""
    if isinstance(node, str):
        return {m.strip() for m in re.findall(r'\[\[([^\]|]+)', node)} if '[[' in node else set()
    return {m for x in (node.values() if isinstance(node, dict) else node if isinstance(node, (list, tuple)) else ()) for m in named_in(x)}


def paths_in(node, field=None):
    """The files that some part of a page points at, and those that a field of this name holds."""
    if isinstance(node, dict):
        own = {p[0] for p in node.get('places') or ()} | ({node[field]} if isinstance(node.get(field), str) else set())
        return own.union(*(paths_in(x, field) for k, x in node.items() if k not in ('places', 'hunks', 'data', 'option', 'values') and isinstance(x, (dict, list))))
    return set().union(*(paths_in(x, field) for x in node if isinstance(x, (dict, list)))) if isinstance(node, list) else set()


LEVELS = ('high', 'mid', 'low', 'ask', 'test', 'ok')  # important, worth fixing, minor, a question, still to be tried, checked and fine


def slot(color, wrong, what):
    """The number of a colour in the page: 1 to 8, or 0 for gray."""
    if color not in COLORS + ['gray', 'grey']:
        wrong.say(f'{what} has the color "{color}".' + near(color, COLORS + ['gray']))
    return COLORS.index(color) + 1 if color in COLORS else 0


def field_words(fields, wrong):
    """What the report says about its fields: a name, or false for one that cards leave out, or label, unit, text, signed, values.
    "values" gives the values their order, and colours if wanted: ["built", "decided", "idea"] or {"built": "blue", "idea": "gray"}."""
    out = {}
    for k, v in fields.items():
        v = {'hide': True} if v is False else {'label': v} if isinstance(v, str) else v
        if not isinstance(v, dict):
            wrong.say(f'"fields": "{k}" is a name, false (cards leave it out) or an object with label, unit, text, signed, values')
            continue
        if v.get('values'):
            listed = v['values'].items() if isinstance(v['values'], dict) else [(x, None) for x in v['values']]
            v = {**v, 'values': [[x, slot(c, wrong, f'"{x}" in the field "{k}"') if c else None] for x, c in listed]}
        out[k] = v
    return out


def kinds(spec, sets, wrong, notes, views):
    """The kinds of things with their names and colours. Those the report lists come first, so it decides who gets which colour.
    A kind has one colour in the whole report; two kinds that no view shows together may have the same."""
    out = {}
    given = {**{k: v for k, v in sets.kinds.items()}, **(spec.get('kinds') or {})}
    order = list(spec.get('kinds') or {}) + [k for k in sets.kinds if k not in (spec.get('kinds') or {})]
    seen = {}
    for t in sets.things.values():
        if t.get('kind') is not None:
            t['kind'] = str(t['kind'])
            seen[t['kind']] = seen.get(t['kind'], 0) + 1
    order += [k for k in sorted(seen, key=lambda k: -seen[k]) if k not in order]
    for k, v in (spec.get('kinds') or {}).items():  # one word for two things: "changed" of a list in the report, and "changed" on the map of a change
        homes, (own, ready) = {sets.origin.get((t['id'], 'kind'), '') for t in sets.things.values() if t.get('kind') == k}, (x if isinstance(x, str) else (x or {}).get('label') for x in (v, sets.kinds.get(k)))
        made = sorted(x for x in homes if x.startswith(('code:', 'change:')))
        if own and ready and own != ready and made and len(homes) > len(made):
            notes.append(f'"{k}" is a kind of your things and also one of {listing(made)}, where it means "{ready}". Both are called "{own}" now, so give yours another name')
    for k in order:
        v = given.get(k)
        v = {'label': v} if isinstance(v, str) else dict(v or {})
        c = v.get('color')
        if isinstance(c, str):
            v['color'] = slot(c, wrong, f'the kind "{k}"')
        out[k] = v
    met = [{sets.things[i]['kind'] for i in ids if sets.things.get(i, {}).get('kind') is not None} for ids in views]
    used = {}  # the colours that kinds in the same view already have
    for k in order:
        if out[k].get('color'):
            for group in met:
                if k in group:
                    for other in group:
                        used.setdefault(other, set()).add(out[k]['color'])
    for k in order:
        if out[k].get('color') is None and (k in seen or k in (spec.get('kinds') or {})):
            free = [i for i in range(1, 9) if i not in used.get(k, ())]
            out[k]['color'] = free[0] if free else 0
            for group in met:
                if k in group:
                    for other in group:
                        used.setdefault(other, set()).add(out[k]['color'])
        out[k].setdefault('label', k)
    return out


def without_marks(node, keys=('name', 'label')):
    """Names are drawn as they stand, many of them inside of pictures, so the marks of `code` and **bold** words go."""
    for k, x in node.items() if isinstance(node, dict) else enumerate(node) if isinstance(node, list) else ():
        if k in keys and isinstance(x, str):
            node[k] = unmarked(x)
        elif k not in ('sources', 'option', 'data'):
            without_marks(x)
    return node


def write_page(path, page, libs):
    assets, page = SKILL / 'assets', without_marks(hide_all(page), ('title', 'subtitle'))
    for chapter in page['chapters']:
        without_marks(chapter, ('title',))
    scripts = [f'<!-- {what} -->\n<script>{(assets / "lib" / name).read_text(encoding="utf-8")}</script>' for lib, name, what in LIBS if lib in libs]
    code = '\n'.join(p.read_text(encoding='utf-8') for p in [assets / 'core.js', assets / 'paint.js', *sorted((assets / 'views').glob('*.js')), assets / 'start.js'])
    data = json.dumps(page, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    text = (assets / 'page.html').read_text(encoding='utf-8')
    title = html.escape(f"{page['title']} · {page['project']}" if page['project'] else page['title'])
    for mark, part in (('__TITLE__', title), ('/*__STYLE__*/', (assets / 'style.css').read_text(encoding='utf-8')), ('<!--__LIBS__-->', '\n'.join(scripts)), ('/*__CODE__*/', code), ('__DATA__', data)):
        text = text.replace(mark, part, 1)
    write_text(path, text)


# ---------------------------------------------------------------- the commands

def folder(args):
    given = args.out or getattr(args, 'report', None)
    if not given:
        die('which report? Give its folder; `reports` lists those of a project')
    return Path(given).expanduser().resolve()


def build_command(args):
    out = folder(args)
    spec = load(out)
    if spec is None:
        if not (out / 'facts.json').is_file() and not (out / 'changes.json').is_file():
            die(f'no report.json in {out.as_posix()}. Write it first; `views` lists what it can hold.')
        spec = {}
        print('note: no report.json here, so the page has what the scripts found but no explanation')
    build(out, spec, accept=args.accept)
    if not args.quick:
        shoot.check(out / 'report.html')


def refresh_command(args):
    """Runs again what the tools wrote into a report, says what is different, and builds it. The numbers become those of today, the words stay."""
    out = folder(args)
    spec = load(out) or {}
    viz, commands, script = SKILL / 'scripts' / 'viz.py', [], spec.get('script') or []
    script = [script] if isinstance(script, str) else script
    foreign = [name for name in script if git(out, 'ls-files', '--error-unmatch', '--', name) is not None]  # a script made here is not in git, since the folder of the reports isn't
    if foreign and not args.scripts:
        die(f'{listing(foreign)} came with the repository, so it does not run by itself. Read it first. If it does nothing but what this report needs, run this again with --scripts')
    asked, stood = read_json(out / 'request.json') or {}, (read_json(out / 'facts.json') or {}).get('head') or {}
    home = project_of(out, spec.get('project') or asked.get('project'))
    there = ['--project', home.as_posix()] if home else []
    moved = []  # (thing, field, before, now)
    for path in sorted(out.glob('*.json')):
        old = read_json(path)
        if isinstance(old, dict) and isinstance(old.get('made'), list):
            commands.append((path, old, [*old['made'], *([] if '--project' in old['made'] else there), '--out', path]))
    if asked.get('diff'):
        commands.append((out / 'changes.json', None, ['diff', *there, *(x for k, v in asked['diff'].items() for one in (v if isinstance(v, list) else [v]) for x in ([f'--{k}'] if one is True else [f'--{k}', one])), '--out', out]))
    if asked.get('paths'):
        commands.append((out / 'facts.json', None, ['scan', '--out', out]))
    if not commands and not script:
        die(f'no command wrote a file in {out.as_posix()}, so there is nothing to read again. Change its files and run build.')
    again = lambda line: run(sys.executable, viz, *line)
    with ThreadPoolExecutor(3) as pool:  # each set stands on its own; `diff` and `scan` both keep notes in request.json
        ran = [pool.submit(again, line) if old else None for _, old, line in commands]
    for (path, old, line), r in zip(commands, ran):
        r = r.result() if r else again(line)
        if r.returncode:
            die(f'{path.name} could not be read again, and the page is as it was.\n{(r.stderr or r.stdout).strip()[-800:]}')
        print(f'{path.name}: ' + (news(old, read_json(path)) if old else 'read again'))
        moved += shifts(old, read_json(path)) if old else []
    now = (read_json(out / 'facts.json') or {}).get('head') or {}
    if stood.get('hash') and now.get('hash') != stood['hash']:
        print(f"The code is now at commit {now.get('hash')} ({now.get('date')}). The report was made at {stood['hash']} ({stood['date']}), so its texts may be behind.")
    for name in script:  # makes the files that no command can make
        was, drawn = {p: read_json(p) for p in out.glob('*.json')}, others(out)
        r = run(sys.executable, '-X', 'utf8', name, cwd=out)
        if r.returncode:
            die(f'{name} failed, so the page is as it was.\n{(r.stderr or r.stdout).strip()[-1200:]}')
        new = [f'{p.name}: {news(was[p], now) if things_in(was.get(p)) and things_in(now) else anew(was.get(p), now)}' for p in sorted(out.glob('*.json')) if p.name != 'report.json' for now in [read_json(p)] if now != was.get(p)]
        new += [f'{p}: written anew' for p, mark in others(out).items() if drawn.get(p) != mark]
        said = differing(was.get(out / 'report.json'), read_json(out / 'report.json')) if (out / 'report.json') in was else []
        print(f'{name} ran. ' + ('; '.join(new) or 'No other set' if said else '; '.join(new) or 'Nothing is different'))
        if said:
            print(f'In report.json {count(len(said), "place")} now {"says" if len(said) == 1 else "say"} something else:\n  ' + '\n  '.join(said[:16]) + (f'\n  … and {len(said) - 16} more' if len(said) > 16 else ''))
        moved += [x for p, old in was.items() for now in [read_json(p)] for x in shifts(old, now)]
    read = {path.name for path, _, _ in commands} | {'report.json', 'request.json', 'anchors.json'}
    left = [p.name for p in sorted(out.iterdir()) if p.suffix in ('.json', '.csv') and p.name not in read]
    if left and not script:
        print('Not read again, because no command made them: ' + ', '.join(left) + '. If a script of yours writes them, name it in report.json: "script": "make.py"')
    held = outdated([out / 'report.json', *(out / n for n in left if n.endswith('.json'))], moved)
    if held:
        print('These texts hold a value that is another one now; correct them, then build again:\n  ' + '\n  '.join(held[:20]) + (f'\n  … and {len(held) - 20} more' if len(held) > 20 else ''))
    if moved:
        print('Sums and counts that were typed into a text or a tile can\'t be found like this. A tile can work them out itself: {"sum": "lines", "of": "systems"}.')
    print()
    build_command(args)


def others(out):
    """The files of a report that hold no JSON, such as pictures and tables, each with a sum of its bytes."""
    return {p.relative_to(out).as_posix(): zlib.crc32(p.read_bytes()) for p in sorted(out.rglob('*')) if p.suffix.lower() in ('.svg', '.png', '.jpg', '.webp', '.csv', '.js') and p.stat().st_size < 9_000_000}


def differing(old, new):
    """What stands in one version of a report and not in the other: where, before, now."""
    found = []
    name = lambda x: next((str(x[k]) for k in ('title', 'name', 'id', 'label') if isinstance(x, dict) and isinstance(x.get(k), (str, int))), None)
    short = lambda x: re.sub(r'\s+', ' ', x if isinstance(x, str) else json.dumps(x, ensure_ascii=False))

    def tell(a, b):
        a, b = short(a), short(b)
        same = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))  # start a little before the first difference
        at = max(0, a.rfind(' ', 0, max(0, same - 24)))
        cut = lambda x: ('…' if at else '') + x[at:at + 90].strip() + ('…' if len(x) > at + 90 else '')
        return f'{cut(a)} → {cut(b)}'

    def walk(a, b, where):
        if a == b:
            return
        if isinstance(a, dict) and isinstance(b, dict):
            for k in dict.fromkeys((*a, *b)):
                if k not in a or k not in b:
                    found.append(f'{where}: "{k}" is {"new" if k not in a else "gone"}')
                else:
                    walk(a[k], b[k], where if k in ('chapters', 'views', 'steps', 'text', 'cells', 'rows') else f'{where}, {k}')
        elif isinstance(a, list) and isinstance(b, list) and (len(a) == len(b) or any(name(x) for x in a + b)):
            known = {name(x): x for x in a if name(x)}
            if len(a) != len(b) and known:
                for x in b:
                    if name(x) not in known:
                        found.append(f'{where}: new, "{name(x)}"')
                gone = [n for n in known if n not in {name(x) for x in b}]
                found.extend(f'{where}: gone, "{n}"' for n in gone)
            for i, x in enumerate(b):
                was = known.get(name(x)) if name(x) else a[i] if i < len(a) else None
                if was is None and len(a) == len(b):
                    was = a[i]
                if was is not None:
                    walk(was, x, f'"{name(x)}"' if name(x) else where)
        elif isinstance(a, list) and isinstance(b, list) and len(a) + len(b) > 12:
            found.append(f'{where}: {len(a)} → {len(b)} values')
        else:
            found.append(f'{where}: {tell(a, b)}')
    walk(old, new, 'the report')
    return list(dict.fromkeys(x.replace('the report, ', '') for x in found))


def things_in(data):
    """The things of a set's file by their id. Any other file has none, even if it calls something "things"."""
    things = data.get('things') if isinstance(data, dict) else None
    return {str(t.get('id', i)): t for i, t in enumerate(things) if isinstance(t, dict)} if isinstance(things, list) else {}


def shifts(old, new):
    """Every number that is another one now: (name of the thing, field, before, now)."""
    a, b = things_in(old), things_in(new)
    plain = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    return [(str(b[i].get('name') or i), k, a[i][k], b[i][k]) for i in b if i in a for k in b[i] if plain(a[i].get(k)) and plain(b[i][k]) and a[i][k] != b[i][k]]


def outdated(files, moved):
    """Sentences written by hand that still hold the number from before. A short number counts only beside the name of its thing."""
    found = []

    def walk(node, where):
        if isinstance(node, dict):
            for k, x in node.items():
                if k not in ('view', 'of', 'ids', 'code', 'icon', 'image', 'sets', 'project', 'script', 'where', 'option', 'made'):
                    walk(x, node.get('title') or node.get('name') or where)
        elif isinstance(node, list):
            for x in node:
                walk(x, where)
        elif isinstance(node, str) and re.search(r'\d', node):
            for part in re.split(r'(?<=[.!?])\s+|\n', node):
                for name, field, was, now in moved:
                    told = {f'{was:g}', f'{was:,}', f'{was:,.1f}'} | ({f'{was:.0f}'} if float(was).is_integer() else set())
                    if any(re.search(rf'(?<![\d.,]){re.escape(w)}(?![\d]|[.,]\d)', part) for w in told) and (name.lower() in part.lower() or name.lower() == str(where).lower() or len(f'{abs(was):g}'.replace('.', '')) > 2):
                        found.append(f'{file.name}, "{str(where)[:60]}": "{part.strip()[:160]}" ({name}: {field} {was:g} → {now:g})')
    for file in files:
        if file.is_file() and moved:
            walk(read_json(file), file.stem)
    return list(dict.fromkeys(found))


def anew(old, new):
    """What is different between two versions of a file that is no set: views, numbers."""
    said = [x.replace('the report: ', '') for x in differing(old, new)] if old is not None else []
    return f'{count(len(said), "place")} different: ' + '; '.join(said[:4]) + (' …' if len(said) > 4 else '') if said else 'written anew'


def news(old, new):
    """What is different between two versions of a set, in a few words."""
    a, b = things_in(old), things_in(new)
    name = lambda t: str(t.get('name') or t.get('id'))
    said = [f'{word}: ' + ', '.join(name(t) for t in list_[:8]) + (f' and {len(list_) - 8} more' if len(list_) > 8 else '') for word, list_ in (('new', [b[i] for i in b if i not in a]), ('gone', [a[i] for i in a if i not in b])) if list_]
    values = [f'{name(b[i])}: {k} {a[i].get(k, "–")} → {b[i].get(k, "–")}' for i in b if i in a for k in dict.fromkeys((*a[i], *b[i])) if a[i].get(k) != b[i].get(k)]
    if values:
        said.append(f'{count(len(values), "value")} changed: ' + ', '.join(values[:12]) + (' …' if len(values) > 12 else ''))
    if not said and (old.get('links') != new.get('links') or old.get('views') != new.get('views')):
        said.append('links or drawings changed')
    return '; '.join(said) or 'as before'


def add_command(args):
    """Puts one more chapter into a report. A chapter with the same title is replaced."""
    out = folder(args)
    spec = load(out) or {}
    spec.setdefault('chapters', [])
    try:
        new = json.loads(sys.stdin.read() if args.chapter == '-' else Path(args.chapter).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError) as e:
        die(f'cannot read the chapter: {e}')
    title = str(new.get('title') or '').strip() if isinstance(new, dict) else ''
    if not title:
        die('a chapter is one JSON object with at least a "title"')
    for part in ('sets', 'kinds', 'fields', 'linkKinds', 'numbers'):  # these belong to the whole report
        if new.get(part):
            spec[part] = {**spec.get(part, {}), **new.pop(part)}
    if new.get('links') and isinstance(new['links'], list):
        spec['links'] = (spec.get('links') or []) + [l for l in new.pop('links') if l not in (spec.get('links') or [])]
    brought = set()
    for part, key in (('check', 'title'), ('modules', 'name')):
        extra = new.pop(part, None) or []
        names = {e.get(key) for e in extra}
        brought |= names
        if extra:
            spec[part] = [e for e in spec.get(part, []) if e.get(key) not in names] + extra
    new['added'] = datetime.now().strftime('%Y-%m-%d %H:%M')
    listed = spec['chapters']
    at = next((i for i, c in enumerate(listed) if c.get('title') == title), None)
    if at is None:
        listed.append(new)
    else:
        listed[at] = new
    build(out, spec, newest=title, brought=brought)
    write_json(out / 'report.json', spec)
    if not args.quick:
        shoot.check(out / 'report.html')


def reports_command(args):
    """The reports made so far, for questions that continue an earlier one."""
    root = project_root(args.project)
    changed = lambda path: max(f.stat().st_mtime for f in path.iterdir())
    found = sorted({p.parent for name in ('report.json', 'request.json') for p in store(root).glob('*/' + name)}, key=changed, reverse=True)
    for path in found:
        spec, asked = load(path) or {}, read_json(path / 'request.json') or {}
        print(f"- {spec.get('title') or asked.get('name') or path.name}, {datetime.fromtimestamp(changed(path)):%Y-%m-%d %H:%M}, in {path.as_posix()}; chapters: " + (', '.join(c.get('title', '?') for c in spec.get('chapters') or []) or 'none')
              + ('' if (path / 'report.html').is_file() else '; its page is not made here yet: run refresh'))
    if not found:
        print(f'No reports yet in {store(root).as_posix()}.')


def sections(name):
    """The parts of a reference file, by the name in their heading."""
    text = (SKILL / 'references' / name).read_text(encoding='utf-8')
    return text, {m.group(1): m.group(0).strip() for m in re.finditer(r'^### `([\w-]+)`.*?(?=^##|\Z)', text, re.M | re.S)}


def told_of(text, word):
    """The paragraphs outside of the single parts that speak of a word, such as maps, dials or numbers."""
    general = re.sub(r'^### `.*?(?=^##|\Z)', '', text, flags=re.M | re.S)
    return [b.strip() for b in re.split(r'\n\s*\n', general) if re.search(rf'[`"*]{re.escape(word)}\b', b, re.I) and not b.lstrip().startswith(('```', '#'))]


def lookup(files, what, args):
    """Some parts of the reference files {name: what its parts are about}, or one line for each."""
    parts = {}
    for file, about in files.items():
        text, some = sections(file)
        parts.update({**{name: '\n\n'.join(told_of(text, name)) for name in args.names if name not in some and told_of(text, name)}, **some})
        if getattr(args, 'all', False):
            print(re.sub(r'\n## [^\n]*\s*$', '', text.split('\n### ', 1)[0]).strip() + '\n')
        if not args.names:
            print((f'{about}:\n' if about else '') + '\n'.join(('  ' if about else '') + f'{name}: ' + re.sub(r'^###.*?\n+', '', body).split('\n')[0] for name, body in some.items()))
    lost = [name for name in args.names if name not in parts]
    for name in args.names:
        if name in parts:
            print(parts[name] + '\n')
    if lost:
        die('; '.join(f'there is no {what} "{name}".' + near(name, parts) for name in lost))


def views_command(args):
    lookup({'views.md': ''}, 'view', args)


def recipes_command(args):
    lookup({'recipes.md': 'For software, plans and anything else', 'games.md': 'For games'}, 'recipe', args)


def arguments(command):
    p = command('views', views_command, 'What can be drawn: the list of views, or how to write the ones that are named')
    p.add_argument('names', nargs='*', metavar='view')
    p.add_argument('--all', action='store_true', help='first how a report file is built up')

    p = command('recipes', recipes_command, 'What to gather and draw for common wishes: the list, or the ones that are named')
    p.add_argument('names', nargs='*', metavar='recipe')

    for name, act, text in (('build', build_command, 'Checks report.json with everything it refers to, and makes report.html from it'),
                            ('refresh', refresh_command, 'Reads again whatever the commands wrote into a report, says what is different, and builds it')):
        p = command(name, act, text)
        p.add_argument('report', nargs='?', metavar='folder', help='the report folder, the same as --out')
        p.add_argument('--out', help='the report folder')
        p.add_argument('--accept', action='store_true', help='the texts fit the changed code again')
        p.add_argument('--quick', action='store_true', help='do not draw the page in a hidden browser afterwards')
    p.add_argument('--scripts', action='store_true', help='also run the scripts of the report if they came with the repository; read them first')

    p = command('add', add_command, 'Adds a chapter to a report, or replaces the one with the same title')
    p.add_argument('chapter', help='a JSON file with the chapter, or - to read it from the input')
    p.add_argument('--out', required=True, help='the report folder')
    p.add_argument('--quick', action='store_true', help='do not draw the page in a hidden browser afterwards')

    p = command('reports', reports_command, 'The reports that a project has, the newest first')
    p.add_argument('--project', default='.', help='the folder of the project; without it, the folder you are in')
