"""Sets: the things a report is about (items, systems, files, …) and the links between them, read once and drawn by any view."""
import csv
import difflib
import io
import json
import re

from .common import count, listing, shown_names, slug

COLORS = ['blue', 'orange', 'aqua', 'yellow', 'magenta', 'green', 'violet', 'red']


class Wrong(list):
    """Collects everything that is wrong, so that one run shows all of it. `at` is what is being read: (its name, where its form is told)."""
    at = None

    def reading(self, what, form='"How a report is built" in references/views.md'):
        self.at = what, form

    def say(self, text):
        if text not in self:
            self.append(text)


def near(word, known):
    """"… Did you mean price?" for a word that is close to a known one."""
    known = [str(k) for k in known]
    hit = difflib.get_close_matches(str(word), known, 1, .6)
    return f' Did you mean "{hit[0]}"?' if hit else (' There is: ' + ', '.join(known[:14]) + (', …' if len(known) > 14 else '') if known else '')


def number(text):
    """A cell of a CSV file as a number where it is one."""
    s = text.strip()
    if re.fullmatch(r'-?\d{1,15}', s):
        return int(s)
    if re.fullmatch(r'-?\d*\.\d+(e-?\d+)?', s, re.I):
        return float(s)
    return {'true': True, 'false': False, '': None}.get(s.lower(), s)


def read_csv(text, tabs):
    rows = csv.DictReader(io.StringIO(text), delimiter='\t' if tabs else ';' if text.split('\n', 1)[0].count(';') > text.split('\n', 1)[0].count(',') else ',')
    return [{k.strip(): number(v or '') for k, v in row.items() if k and number(v or '') is not None} for row in rows]


class Sets:
    """All things of a report by id. The same id in two sources is the same thing: the later source adds to it."""

    def __init__(self, folder, root, facts, changes, wrong, notes):
        self.folder, self.root, self.facts, self.changes, self.wrong, self.notes = folder, root, facts, changes, wrong, notes
        self.things, self.named, self.links, self.fields, self.kinds, self.link_kinds = {}, {}, [], {}, {}, {}
        self.relations = set()  # names that stand for linked things and can be used like a field: needs, unlocks, uses, …
        self.origin, self.differ, self.known = {}, [], ()  # which source gave a number, and where a later one gives another

    def file(self, name):
        for base in (self.folder, self.root):
            if base and (base / name).is_file():
                return base / name
        self.wrong.say(f'no file "{name}" in {self.folder.as_posix()}')
        return None

    def load(self, name, source, gently=False):
        """gently: what is known of a thing already stays, because the report said it."""
        ids, self.known = [], set(self.things) if gently else ()
        self.add(name, source, ids)
        self.named[name] = list(dict.fromkeys(ids))
        if not ids:
            self.wrong.say(f'the set "{name}" is empty')

    def add(self, name, source, ids):
        label = source if isinstance(source, str) else name
        if isinstance(source, str):
            if source.startswith(('code:', 'change:')):
                source = self.made(name, source)
            else:
                path = self.file(source)
                if not path:
                    return
                text = path.read_text(encoding='utf-8-sig')
                if path.suffix in ('.csv', '.tsv'):
                    source = read_csv(text, path.suffix == '.tsv')
                else:
                    try:
                        source = json.loads(text)
                    except ValueError as e:
                        self.wrong.say(f'{path.name} is not valid JSON: {e}')
                        return
        if isinstance(source, dict):
            if 'things' not in source:
                self.wrong.say(f'the set "{name}" is an object without "things"; give a list of things, a file name, or {{"things": […], "links": […]}}')
                return
            self.fields = {**source.get('fields', {}), **self.fields}
            self.kinds = {**source.get('kinds', {}), **self.kinds}
            self.link_kinds = {**source.get('linkKinds', {}), **self.link_kinds}
            self.links += source.get('links', [])
            source = source['things']
        for thing in source or []:
            if isinstance(thing, (str, list)) or isinstance(thing, dict) and 'things' in thing and 'id' not in thing:
                self.add(name, thing, ids)  # another source: a file, a list, or things with their links
                continue
            if not isinstance(thing, dict) or not (thing.get('id') or thing.get('name')):
                self.wrong.say(f'the set "{name}" has an entry without an "id" or a "name": {str(thing)[:80]}')
                continue
            key = str(thing.get('id') or slug(thing['name']))
            known = self.things.setdefault(key, {'id': key, 'name': str(thing.get('name') or key)})
            for k, v in thing.items():
                if key in self.known and k in known:
                    continue
                if v is None and k != 'name':
                    known.pop(k, None)  # null takes away what an earlier source said
                elif v is not None and k != 'id':
                    if isinstance(v, (int, float)) and isinstance(known.get(k), (int, float)) and v != known[k] and self.origin.get((key, k)) != label:
                        self.differ.append(f'{known["name"]} {k} {known[k]:g} ({self.origin.get((key, k), name)}) → {v:g} ({label})')
                    known[k], self.origin[(key, k)] = v, label
            ids.append(key)

    def made(self, name, source):
        """A set that the tools already know: code:overview, code:modules, code:files, code:systems of a scan, change:systems, change:files, change:code, change:values, change:reach of a diff."""
        base, _, part = source.partition(':')
        facts = self.facts if base == 'code' else self.changes
        if not facts:
            self.wrong.say(f'the set "{name}" wants {source}, but this report has no ' + ('facts.json (run scan)' if base == 'code' else 'changes.json (run diff)'))
            return []
        makers = CODE if base == 'code' else CHANGE
        if part not in makers:
            self.wrong.say(f'the set "{name}" wants {source}, which does not exist.' + near(part, makers))
            return []
        return makers[part](facts)

    def finish(self, links):
        """Turns "needs" and "unlocks" into links and checks that both ends of every link exist."""
        self.links += links
        for t in self.things.values():
            for key, forward in (('needs', False), ('unlocks', True)):
                other = t.pop(key, None)
                for n, o in enumerate(other if isinstance(other, list) else [other] if other else []):
                    ways, shared = [o], {}
                    if isinstance(o, list) or isinstance(o, dict) and 'any' in o:  # one of these is enough
                        ways, shared = (o, {}) if isinstance(o, list) else (o['any'], {k: x for k, x in o.items() if k != 'any'})
                        if len(ways) > 1 and not forward:
                            shared['any'] = n + 1
                    for way in ways:
                        more = {**shared, **(way if isinstance(way, dict) else {'id': way})}
                        end = str(more.pop('id', ''))
                        self.links.append({'from': t['id'] if forward else end, 'to': end if forward else t['id'], 'kind': 'needs', **more})
        good, seen = [], {}
        for link in self.links:
            ends = [self.find(link.get(end)) for end in ('from', 'to')]
            for end, hit in zip(('from', 'to'), ends):
                if hit is None:
                    self.wrong.say(f'a link goes {end} "{link.get(end)}" ({link.get("from")} → {link.get("to")}), which is not a thing in any set.' + near(link.get(end), self.things))
            if None in ends or ends[0] == ends[1] and not link.get('self'):
                continue
            key = (*ends, link.get('kind', 'link'))
            if key in seen:
                sure = 'any' not in seen[key] or 'any' not in link  # what is needed anyway is no choice
                seen[key].update({k: v for k, v in link.items() if k not in ('from', 'to')})
                if sure:
                    seen[key].pop('any', None)
                if not link.get('counted'):
                    seen[key].pop('counted', None)  # the report itself names this one, so it is always drawn
                continue
            seen[key] = {**link, 'from': ends[0], 'to': ends[1], 'kind': link.get('kind', 'link')}
            good.append(seen[key])
        self.links = good
        kinds = {l['kind'] for l in good}
        self.relations |= kinds | ({'unlocks'} if 'needs' in kinds else set())

    def find(self, word):
        """A thing by its id, or by its name where only one has it."""
        word = str(word)
        if word in self.things:
            return word
        hits = [t['id'] for t in self.things.values() if t['name'] == word]
        return hits[0] if len(hits) == 1 else None

    def pick(self, view, where):
        """The ids a view asks for with "of", "ids", "where", "top" and "by"."""
        of = view.pop('of', None)
        if of is None:
            of = list(self.named)[:1] if len(self.named) == 1 else None
            if of is None and not view.get('ids'):
                self.wrong.say(f'{where} does not say which set it draws: add "of" with one of: {", ".join(self.named) or "(this report has no sets yet)"}')
                return []
        ids = []
        for name in of if isinstance(of, list) else [of] if of else []:
            if name in self.named:
                ids += self.named[name]
            elif isinstance(name, str) and name.startswith(('code:', 'change:')):
                self.load(name, name, gently=True)
                self.finish([])
                ids += self.named[name]
            else:
                self.wrong.say(f'{where} wants the set "{name}", which does not exist.' + near(name, self.named))
        if view.get('ids'):
            wanted = view.pop('ids')
            ids = [self.find(i) for i in wanted]
            for i, hit in zip(wanted, ids):
                if hit is None:
                    self.wrong.say(f'{where} names "{i}", which is not a thing in any set.' + near(i, self.things))
            ids = [i for i in ids if i]
        ids = list(dict.fromkeys(ids))
        test = view.pop('where', None)
        if test:
            before = ids
            ids = [i for i in ids if all(self.fits(self.things[i], k, v) for k, v in test.items())]
            for k in test:
                if not any(k in self.things[i] for i in before):
                    self.wrong.say(f'{where}: "where" asks for "{k}", which none of its things has.' + near(k, self.field_names(before)))
            if not ids and before:
                self.wrong.say(f'{where}: nothing in the set fits "where" {json.dumps(test, ensure_ascii=False)}')
        top, by = view.pop('top', None), view.pop('by', None)
        if top:
            if not by:
                self.wrong.say(f'{where}: "top" also needs "by", the field to rank by')
            else:
                ids = sorted(ids, key=lambda i: -(value(self.things[i].get(by)) or 0))[:top]
        return ids

    @staticmethod
    def fits(thing, key, want):
        have = thing.get(key)
        if isinstance(want, bool):  # does it say anything there? A 0 does
            return not (have is None or have is False or have in ('', 'no') or have == []) is want
        if isinstance(want, list):
            return have in want or isinstance(have, list) and bool(set(map(str, have)) & set(map(str, want)))
        m = re.fullmatch(r'(>=|<=|>|<|!)\s*(.+)', str(want))
        if m:
            if m.group(1) == '!':
                return str(have) != m.group(2)
            a, b = value(have), float(m.group(2))
            return a is not None and {'>': a > b, '<': a < b, '>=': a >= b, '<=': a <= b}[m.group(1)]
        return str(have) == str(want) or isinstance(have, list) and str(want) in map(str, have)

    def field_names(self, ids):
        names = {}
        for i in ids:
            for k in self.things[i]:
                if k not in ('id', 'icon', 'code', 'places', 'image', 'squares'):
                    names[k] = names.get(k, 0) + 1
        return sorted(names, key=lambda k: -names[k])

    def check_field(self, ids, name, where, numeric=False):
        """Complains when none of the things has this field, or when it holds no numbers where numbers are drawn."""
        have = [self.things[i][name] for i in ids if self.things[i].get(name) is not None] or name == 'code' and [i for i in ids if self.things[i].get('places')]
        if not have and not numeric and (name in self.relations or name == 'text'):
            return
        if ids and not have:
            self.wrong.say(f'{where}: none of its {count(len(ids), "thing")} has the field "{name}".' + near(name, self.field_names(ids)))
        elif numeric and have and not any(value(v) is not None for v in have):
            self.wrong.say(f'{where}: the field "{name}" holds no numbers (e.g. {str(have[0])[:40]!r})')


def planned(thing):
    """Only meant, not there yet: "planned" is true, or says in a word how sure it is ("idea", "decided")."""
    mark = thing.get('planned')
    return mark is True or isinstance(mark, str) and mark not in ('', 'no')


def value(v):
    """The number to draw for a value: a range [10, 20] counts as its middle."""
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) for x in v):
        return (v[0] + v[1]) / 2
    return None


# ---------------------------------------------------------------- sets made from facts.json (the code)

def code_files(d):
    """Every file of the scan, and which uses which."""
    into = dict.fromkeys((f['id'] for f in d['files']), 0)
    for link in d['links']:
        into[link['to']] += link['n']
    for group in d['usedBy']:
        for link in group['links']:
            into[link['file']] += link['n']
    many = len(d['languages']) > 1
    key = {f['id']: 'file:' + f['short'] for f in d['files']}
    return {'things': [{'id': key[f['id']], 'name': f['name'], 'kind': 'file', 'group': f['folder'] or 'top folder', 'text': f['doc'], 'lines': f['lines'], 'used': into[f['id']], 'changed': f['changed'],
                        'changedShare': round(100 * f['changed'] / max(1, f['lines'])), 'commits': f['commits'], 'functions': f['functions'], 'branches': (f['hardest'] or {}).get('branches', 0), 'longest': (f['longest'] or {}).get('lines', 0),
                        **({'language': f['kind']} if many else {}), 'path': f['short'], 'places': [[f['path'], 1, 1]]} for f in d['files']],
            'links': [{'from': key[link['from']], 'to': key[link['to']], 'kind': 'uses', 'n': link['n'], 'text': listing(link['names'], 5), 'places': link['places'][:2]} for link in d['links']],
            'kinds': {'file': {'label': 'File'}},
            'fields': {'group': {'label': 'Part' if len(d['modules']) > 1 else 'Folder'}, 'lines': {'label': 'Lines'}, 'used': {'label': 'Places that use it'}, 'changed': {'label': 'Changed lines'}, 'changedShare': {'label': 'Changed', 'unit': '%'}, 'commits': {'label': 'Commits'},
                       'functions': {'label': 'Functions'}, 'branches': {'label': 'Branches in its hardest function'}, 'longest': {'label': 'Lines in its longest function'}, 'language': {'label': 'Language'}, 'path': {'label': 'File'}}}


def code_modules(d):
    """The parts that the scan was given, or the systems of a project that was scanned as a whole."""
    names = [m['name'] for m in d['modules']]
    return {'things': [{'id': 'module:' + m['name'], 'name': m['name'], 'kind': 'part', 'group': m['name'], 'text': m.get('about', ''), 'files': m['files'], 'lines': m['lines'], 'changed': m['changed'], 'commits': m.get('commits', 0)} for m in d['modules']],
            'links': [{'from': 'module:' + names[l['from']], 'to': 'module:' + names[l['to']], 'kind': 'uses', 'n': l['n'], 'text': listing(l['names'], 5), 'places': l['places'][:3]} for l in d['moduleLinks']],
            'kinds': {'part': {'label': 'System' if d['whole'] else 'Part'}},
            'fields': {'files': {'label': 'Files'}, 'lines': {'label': 'Lines'}, 'changed': {'label': 'Changed lines'}, 'commits': {'label': 'Commits'}}}


def code_systems(d):
    """Every system of the project, with a mark on those that the report is about."""
    days = (d.get('history') or {}).get('days', 90)
    return {'things': [{'id': 'system:' + s['name'], 'name': s['name'], 'kind': 'in this report' if s['here'] else 'other system', 'files': s['files'], 'lines': s['lines'], 'changed': s['changed'], 'commits': s['commits'],
                        'mark': s['here'], **({'mine': s['mine']} if s['here'] and s['mine'] != s['lines'] else {})} for s in d['projectMap']],
            'fields': {'files': {'label': 'Files'}, 'lines': {'label': 'Lines'}, 'mine': {'label': 'Lines in this report'}, 'changed': {'label': 'Changed lines'}, 'commits': {'label': f'Commits in {days} days'}}}


def code_overview(d):
    """The big picture: which parts lean on which. Of many parts, sisters that nobody uses become one box; two that use each other share one line; parts without any link are left out where there are many ("loose" names them)."""
    parts, used, sisters = d['modules'], {l['to'] for l in d['moduleLinks']}, {}
    for i, m in enumerate(parts if len(parts) > 12 else ()):
        if i not in used and len(m['paths']) == 1 and '/' in m['paths'][0].strip('/'):
            sisters.setdefault(m['paths'][0].strip('/').rpartition('/')[0], []).append(i)
    pile = {i: folder for folder, some in sisters.items() if len(some) > 2 for i in some}
    names, boxes = {m['name'] for m in parts}, {}
    for i, m in enumerate(parts):
        boxes.setdefault(pile.get(i, i), []).append(m)
    called = {k: (some[0]['name'] if isinstance(k, int) else k if k.rpartition('/')[2] in names else k.rpartition('/')[2]) for k, some in boxes.items()}
    things = [{'id': 'part:' + called[k], 'name': called[k], 'kind': 'part', 'what': (f'{count(len(some), "system")}, ' if len(some) > 1 else f'{count(some[0]["files"], "file")}, ') + count(sum(m['lines'] for m in some), 'line'),
               'text': some[0].get('about', '') if len(some) < 2 else listing([m['name'] for m in some], 12), 'files': sum(m['files'] for m in some), 'lines': sum(m['lines'] for m in some)} for k, some in boxes.items()]
    ways = {}
    for l in d['moduleLinks']:
        a, b = (pile.get(l[x], l[x]) for x in ('from', 'to'))
        if a != b:
            way = ways.setdefault((called[a], called[b]), {'n': 0, 'names': [], 'places': []})
            way.update(n=way['n'] + l['n'], names=list(dict.fromkeys(way['names'] + l['names'])), places=way['places'] + l['places'][:2])
    links, alone = [], set(called.values())
    for (a, b), way in sorted(ways.items(), key=lambda x: (-x[1]['n'] - ways.get(x[0][::-1], {'n': 0})['n'], -x[1]['n'], x[0])):
        back = ways.get((b, a))
        if back and any(l['from'] == 'part:' + b and l['to'] == 'part:' + a for l in links) or back and (back['n'], b) > (way['n'], a):
            continue  # its line starts at the one that uses the other more
        say = f'{count(way["n"])}: {listing(way["names"], 5)}' + (f'. The other way {count(back["n"])}: {listing(back["names"], 5)}' if back else '')
        links.append({'from': 'part:' + a, 'to': 'part:' + b, 'kind': 'uses', 'n': way['n'] + (back['n'] if back else 0), 'counted': True, 'about': say, 'places': way['places'][:2] + (back['places'][:1] if back else []),
                      **({'both': True, 'state': 'both', 'color': 'red'} if back else {})})
        alone -= {a, b}
    loose = sorted(alone) if len(things) > 12 else []
    things = [x for x in things if x['name'] not in loose]
    return {'things': things, 'links': links, 'loose': loose, 'kinds': {'part': {'label': 'System' if d['whole'] else 'Part'}},
            'fields': {'what': False, 'files': {'label': 'Files'}, 'lines': {'label': 'Lines'}}}


CODE = {'files': code_files, 'modules': code_modules, 'overview': code_overview, 'systems': code_systems}


# ---------------------------------------------------------------- sets made from changes.json (a diff)

SYSTEM_STATES = {'new': ('New', 'green'), 'changed': ('Changed', 'orange'), 'gone': ('Gone', 'red'), 'reached': ('Uses what was changed', 'blue'), 'met': ('Not changed', 'gray'), 'untouched': ('Not changed', 'gray')}


def change_systems(d):
    """The systems of the project, what the change did to each, and how they lean on each other: new links are green, those that are gone red and dashed, and orange ones lead to code that was changed."""
    held = {}
    for f in d['files']:
        held.setdefault(f['system'], []).append(f)
    things = []
    for s in d['systems']:
        state = 'untouched' if s['state'] == 'met' else s['state']
        files = sorted((f for f in held.get(s['name'], []) if not f.get('aside')), key=lambda f: -f['added'] - f['removed'])
        what = 'deleted' if state == 'gone' else count(s['files'], 'new file') if state == 'new' else f'{s["changed"]} of {count(s["files"], "file")}' if s['changed'] else count(s['files'], 'file')
        things.append({'id': 'touched:' + s['name'], 'name': s['name'], 'kind': state, 'what': what + (f', +{s["added"]:,} −{s["removed"]:,}' if s['added'] or s['removed'] else ''), **({'text': s['about']} if s.get('about') else {}), 'files': s['files'], 'lines': s['lines'], 'changedFiles': s['changed'], 'added': s['added'], 'removed': s['removed'],
                       'churn': s['added'] + s['removed'], 'squares': file_squares(files, s), 'places': [[f['path'], f.get('first') or 1, f.get('first') or 1] for f in files if f.get('shown')][:12]})
    links = []
    for l in d['systemLinks']:
        hit = l.get('hit')
        said = {'new': f'new: {listing(l["names"], 3)}', 'gone': f'gone: {listing(l["names"], 3)}'}.get(l['state']) or (listing(hit['names'], 3) if hit else None)
        links.append({'from': 'touched:' + l['from'], 'to': 'touched:' + l['to'], 'kind': 'uses', 'n': l['n'], 'state': l['state'] if l['state'] != 'same' or not hit else 'hit', **({'text': said} if said else {'about': listing(l['names'], 6)}),
                      'places': (hit or l)['places'][:3] if l['state'] != 'gone' else [], **({'color': 'green'} if l['state'] == 'new' else {'color': 'red', 'dash': True} if l['state'] == 'gone' else {'color': 'orange'} if hit else {})})
    return {'things': things, 'links': links, 'kinds': {k: {'label': label, 'color': color} for k, (label, color) in SYSTEM_STATES.items() if k != 'met'},
            'fields': {'what': False, 'files': {'label': 'Files'}, 'lines': {'label': 'Lines'}, 'changedFiles': {'label': 'Files changed'}, 'added': {'label': 'Lines added'}, 'removed': {'label': 'Lines removed'}, 'churn': {'label': 'Lines changed'}}}


def file_squares(files, system, most=48):
    """One square for each file of a system, those that the change touched first and in colour."""
    colors = {'added': 'green', 'removed': 'red'}
    drawn = [{'color': colors.get(f['state'], 'orange'), 'text': f'{STATES.get(f["state"], "changed")}, +{f["added"]:,} −{f["removed"]:,}', 'path': f['path']} for f in files[:most]]
    return drawn + [{'color': 'gray'}] * min(most - len(drawn), max(0, system['files'] - sum(f['state'] != 'removed' for f in files)))


def change_files(d):
    """Every file of the change."""
    called = shown_names(f['path'] for f in d['files'])
    return {'things': [{'id': 'change:' + f['path'], 'name': called[f['path']], 'kind': f['type'], 'group': f['system'], 'state': STATES.get(f['state'], f['state']), 'added': f['added'], 'removed': f['removed'],
                        'churn': f['added'] + f['removed'], **({'aside': f['aside']} if f.get('aside') else {}), 'path': f['path'], 'text': f.get('say', ''), 'places': [[f['path'], (f.get('first') or 1), (f.get('first') or 1)]] if f.get('shown') else []} for f in d['files']],
            'fields': {'added': {'label': 'Lines added'}, 'removed': {'label': 'Lines removed'}, 'churn': {'label': 'Lines changed'}, 'state': {'label': 'What happened'}, 'path': {'label': 'File'}, 'aside': {'label': 'Not read line by line'}}}


STATES = {'added': 'new', 'removed': 'deleted', 'renamed': 'moved'}


def change_code(d):
    """Every function, value and field that the change touched, and every type that is new or gone as a whole, with what it takes to judge it."""
    things = {}
    for group in d['members']:
        whole = group['state'] in ('added', 'removed') and group['kind'] != 'file' or not group['members']
        for m in [group] if whole else group['members']:
            if m.get('same'):
                continue
            name = m['name'] if whole or group['kind'] == 'file' else f'{group["name"]}.{m["name"]}'
            at, branches = (m.get('places') or [None])[0], m.get('branches') or [None, None]
            things.setdefault(f'code:{group["path"]}#{name}', {
                'name': name, 'kind': m['kind'], 'group': group['system'], 'state': STATES.get(m['state'], m['state']), 'text': m.get('say') or '', 'churn': m.get('lines') or (at[2] - at[1] + 1 if at and whole else 0),
                **{k: x for k, x in (('branches', branches[1]), ('branchesBefore', branches[0]), ('users', m.get('users')), ('tests', m.get('tests'))) if x is not None}, 'path': group['path'], 'places': m.get('places') or []})
    return {'things': [{'id': key, **t} for key, t in things.items()],
            'fields': {'state': {'label': 'What happened'}, 'churn': {'label': 'Lines changed'}, 'branches': {'label': 'Branches'}, 'branchesBefore': {'label': 'Branches before'}, 'users': {'label': 'Files outside of the change that use it'},
                       'tests': {'label': 'Test files that name it'}, 'path': {'label': 'File'}}}


def change_values(d):
    """Every value that is another one now: settings, versions, numbers in data files and constants in the code."""
    apart = lambda v: {'difference': float(f'{value(v["after"]) - value(v["before"]):.6g}')} if all(isinstance(v[k], (int, float)) and not isinstance(v[k], bool) for k in ('before', 'after')) else {}
    return {'things': [{'id': f'value:{v["path"]}:{v["key"]}', 'name': v['name'], 'kind': v['what'], 'group': v['what'], 'field': v['label'], 'before': v['before'], 'after': v['after'], 'ratio': v.get('ratio'), **apart(v), 'path': v['path']} for v in d['values']],
            'fields': {'field': {'label': 'Value'}, 'before': {'label': 'Before'}, 'after': {'label': 'After'}, 'ratio': {'label': 'Change', 'unit': '%', 'signed': True}, 'difference': {'label': 'Difference', 'signed': True}, 'path': {'label': 'File'}}}


def change_reach(d):
    """What was changed and is used elsewhere, with the files outside of the change that use it."""
    return {'things': [{**t, 'group': t['system']} for t in d['impact']['things']], 'links': d['impact']['links'], 'kinds': d['impact'].get('kinds', {}),
            'fields': {'system': False, 'group': {'label': 'System'}, 'users': {'label': 'Files that use it'}, 'file': {'label': 'File'}}}


CHANGE = {'systems': change_systems, 'files': change_files, 'code': change_code, 'values': change_values, 'reach': change_reach}
