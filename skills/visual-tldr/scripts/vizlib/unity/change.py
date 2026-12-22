"""What a change did to the content of a Unity project: values in assets, prefabs and scenes with the names that the scripts give them, moved files, and what Unity would lose."""
import collections
import json
import re
from pathlib import Path

from ..change import fill, plainly
from ..common import blobs, clip, count, git, listing
from ..settings import blank, differences, entries, ratio
from .assets import CLASSES, OWN, TEXT_FILES, Reader, Unity, curves_in_words, flat, is_ref, known_field, objects, parse, rename, spaced, words_of
from .csharp import CsFile, read_members

SCRIPTED = ('.asset', '.prefab', '.unity', '.mat', '.controller', '.overridecontroller', '.playable', '.preset', '.lighting', '.mixer', '.spriteatlas', '.physicmaterial', '.physicsmaterial2d')
TYPES = {'.prefab': 'Prefab', '.unity': 'Scene', '.mat': 'Material', '.controller': 'Animator', '.overridecontroller': 'Animator', '.anim': 'Animation', '.playable': 'Timeline', '.mixer': 'Sound mixer', '.spriteatlas': 'Sprite atlas', '.uxml': 'Interface', '.uss': 'Styles',
         '.inputactions': 'Controls', '.asmdef': 'Assembly', '.asmref': 'Assembly', '.physicmaterial': 'Physics material', '.physicsmaterial2d': 'Physics material', '.shadergraph': 'Shader', '.vfx': 'Effect', '.meta': 'Import settings'}
NOISE = re.compile(r'(^|\.)(m_(LocalEulerAnglesHint|RootOrder|Component|Children|CorrespondingSourceObject|EditorClassIdentifier|ObjectHideFlags|SerializedVersion|GameObject|Father|ConstrainProportionsScale)|serializedVersion|timeCreated|licenseType)(\.|$)')
GUID = re.compile(rb'^guid: ([0-9a-f]{32})', re.M)


def guid(raw):
    m = GUID.search(raw or b'')
    return m.group(1).decode() if m else None


def same(a, b):
    """BigSnail and "Big Snail" are one name."""
    return a.replace(' ', '').lower() == b.replace(' ', '').lower()


def last_name(path):
    return path.rsplit('/', 1)[-1]


def projects(root, files):
    """The Unity projects that these files belong to, as beginnings of paths: '' or 'client/'. A package that has no project around it counts too."""
    seen = {}
    for f in files:
        for m in re.finditer(r'(?<![^/])(?:Assets|Packages|ProjectSettings)/', f.path):
            folder = root / f.path[:m.start()]
            seen.setdefault(f.path[:m.start()], (folder / 'Assets').is_dir() and ((folder / 'ProjectSettings').is_dir() or (folder / 'Packages/manifest.json').is_file()))
    return [start for start, yes in seen.items() if yes] or ['' for f in files if f.path.endswith('.cs.meta')][:1]


class UnityChange:
    """What change.py asks when the change touches a Unity project."""
    looked = ', values that lose their field in a script, references to deleted files, files without a .meta file'

    def __init__(self, root, s, starts, leave_out):
        self.root, self.s, self.starts, self.u = root, s, sorted(starts, key=len, reverse=True), Unity(root, leave_out)
        self.metas, self.hidden, self.icons, self.inside = [], 0, {}, {}

    # ------------------------------------------------ files

    def pairs(self, listed):
        """{new path: old path} of files that were moved: the id in the .meta file tells that they are the same."""
        gone, born = ({f.path: f for f in listed if f.state == state} for state in ('removed', 'added'))
        metas = [f for f in listed if f.path.endswith('.meta')]
        fill(self.root, metas)
        for m in metas:  # files that are gone are still named in the older values
            if guid(m.old):
                self.u.guids.setdefault(guid(m.old), m.path[:-5])
        where = {guid(f.old): f.path for f in metas if f.state == 'removed' and guid(f.old)}
        out = {f.path: where[guid(f.new)] for f in metas if f.state == 'added' and guid(f.new) in where}
        return {**out, **{new[:-5]: old[:-5] for new, old in out.items() if new[:-5] in born and old[:-5] in gone}}

    def without_metas(self, files):
        """A .meta file says nothing new beside the file it belongs to. One that changed alone holds import settings."""
        known = {f.path for f in files}
        self.metas = [f for f in files if f.path.endswith('.meta')]
        alone = [f for f in self.metas if f.state == 'changed' and f.path[:-5] not in known]
        self.hidden = len(self.metas) - len(alone)
        return [f for f in files if not f.path.endswith('.meta')] + alone

    def within(self, path):
        """The path as the Unity project that holds the file knows it; None outside of any."""
        return next((path[len(x):] for x in self.starts if path.startswith(x)), None)

    def type_of(self, f):
        path = self.within(f.path)
        if path is None:
            return None
        if path.startswith('ProjectSettings/'):
            return 'Project settings'
        if path in ('Packages/manifest.json', 'Packages/packages-lock.json'):
            return 'Packages'
        if f.end == '.asset':
            m = re.search(rb'^  m_Script: \{[^}]*guid: ([0-9a-f]{32})', f.new or f.old or b'', re.M)
            return Path(self.u.guids.get(m.group(1).decode(), '') if m else '').stem or 'Asset'
        return TYPES.get(f.end)

    # ------------------------------------------------ values

    def values(self, files):
        """Every value that is different now, and a few words for each file."""
        out = []
        for f in files:
            yaml = f.end in SCRIPTED and (f.new or f.old or b'')[:5] == b'%YAML' and len(f.new or b'') < 60_000_000
            if f.state == 'added' and yaml and f.end in ('.asset', '.prefab') and len(f.new) < 2_000_000:
                f.say = self.born(f)
            if f.old is None or f.new is None or f.old == f.new:
                continue
            rows, words = [], []
            if yaml:
                rows, words = self.compare(f, f.text('old'), f.text('new'))
            elif f.end == '.meta':
                rows = self.import_settings(f)
            told = [f'{r["label"]} {clip(plainly(r["before"]), 24)} → {clip(plainly(r["after"]), 24)}' for r in rows]
            if rows or words:
                f.say = '; '.join(words + (told if len(told) < 3 else [count(len(rows), 'value')]))
            out += rows
        return out

    def import_settings(self, f):
        a, b = (dict(flat({k: v for k, v in Reader(f.text(side)).mapping(0).items() if k != 'guid'})) for side in ('old', 'new'))
        name = spaced(Path(f.path[:-5]).stem)
        return [{'path': f.path, 'key': p, 'name': name, 'what': 'Import settings', 'label': words_of(p.rsplit('.', 1)[-1]), 'before': self.tidy(x), 'after': self.tidy(y), 'ratio': ratio(x, y)} for p, x, y in differences(a, b) if not NOISE.search(p)]

    @staticmethod
    def names(docs):
        """{file id: name} for the objects of a prefab or a scene; a component has the name of the object it sits on."""
        said = {k: next((m.strip().strip('"\'') for m in re.findall(r'^  m_Name: (.*)$', body, re.M)), '') for k, (_, body) in docs.items()}
        out = {}
        for k, (_, body) in docs.items():
            m = re.search(r'^  m_GameObject: \{fileID: (-?\d+)\}', body, re.M)
            out[k] = said[k] or (said.get(int(m.group(1)), '') if m else '')
        return out

    def part(self, ref):
        """(name, type, script) of an object inside another prefab; at least where it is from."""
        path = self.u.guids.get(ref.get('guid')) or ''
        _, file, key = self.u.inside(path).get(ref.get('fileID'), (0, path, 0))
        if file not in self.inside:
            docs = {k: (n, body) for n, k, body in objects(self.u.raw(file).decode('utf-8', 'replace').replace('\r\n', '\n'))} if file.endswith('.prefab') else {}
            self.inside[file] = docs, self.names(docs)
        docs, names = self.inside[file]
        number, body = docs.get(key, (0, ''))
        name, script = self.u.script(parse(body)[1]) if number == 114 else (CLASSES.get(number, ''), None)
        return names.get(key) or (f'a part of {Path(path).stem}' if path else ''), name, script

    @staticmethod
    def singles(v):
        """[{_Smoothness: 0.5}, {_Metallic: 0}] → {_Smoothness: 0.5, _Metallic: 0}: that is how materials write their values."""
        if isinstance(v, list) and v and all(isinstance(x, dict) and len(x) == 1 and not is_ref(x) for x in v):
            return {k: UnityChange.singles(y) for x in v for k, y in x.items()}
        return {k: UnityChange.singles(x) for k, x in v.items()} if isinstance(v, dict) else v

    def plain(self, number, fields, inside=None):
        """(type name, values by name, script path). `inside` names the objects of the same file that a field may point at."""
        u = self.u
        if inside:
            def told(v):
                if is_ref(v):
                    return v if v.get('guid') or not v['fileID'] else inside(v['fileID']) or v
                return {k: told(x) for k, x in v.items()} if isinstance(v, dict) else [told(x) for x in v] if isinstance(v, list) else v
            fields = {k: v if k in ('m_Script', 'm_GameObject') else told(v) for k, v in fields.items()}
        if number == 1001:
            out = {}
            for m in (fields.get('m_Modification') or {}).get('m_Modifications') or []:
                ref = m.get('objectReference') or {}
                out[f'{(m.get("target") or {}).get("fileID")}|{m.get("propertyPath")}'] = ref if isinstance(ref, str) else u.plain(ref) if ref.get('fileID') else m.get('value')
            return 'Prefab in it', out, None
        name, script = u.script(fields) if number == 114 else (CLASSES.get(number, ''), None)
        known = u.schema.fields(name, u.schema.file(script)) if script and (u.root / script).is_file() else {}
        fields = rename(known, dict(fields))
        return name, {k: curves_in_words(self.singles(u.plain(v, known.get(k))), v) for k, v in fields.items() if not NOISE.search(k) and (not OWN.match(k) or k in ('m_Enabled', 'm_Name'))}, script

    def label(self, name, script, path):
        f = known_field(self.u.schema, name, re.sub(r'\[[^\]]*\]', '', path), script) if script else None
        return ' › '.join(words_of(x.lstrip('_').removeprefix('m_')) for x in re.sub(r'\[([^\]]*)\]', r'.\1', path).split('.') if x), f

    def compare(self, f, old, new):
        """(rows of changed values, a few words about new and deleted objects)"""
        a, b = ({key: (n, body) for n, key, body in objects(t)} for t in (old, new))
        rows, words, silent, stem = [], [], [], spaced(Path(f.path).stem)
        named = {id(side): self.names(side) for side in (a, b)}

        def called(side, key):
            """What an object of this file is called; one that belongs to a nested prefab is looked up there."""
            known = named[id(side)].get(key)
            m = re.search(r'^  m_CorrespondingSourceObject: \{fileID: (-?\d+), guid: (\w+)', side.get(key, (0, ''))[1], re.M) if not known else None
            return known or (self.part({'fileID': int(m.group(1)), 'guid': m.group(2)})[0] if m else '')
        for key in b:
            if key not in a or a[key] == b[key] or a[key][0] != b[key][0]:
                continue
            number, already = b[key][0], len(rows)
            (kind, x), (_, y) = parse(a[key][1]), parse(b[key][1])
            name, before, script = self.plain(number, x, lambda k: called(a, k))
            _, after, _ = self.plain(number, y, lambda k: called(b, k))
            name, source = name or kind, ''
            if number == 1001:
                source = self.u.target(y.get('m_SourcePrefab') or {}) or ''
                on = next((str(v) for k, v in after.items() if k.endswith('|m_Name')), '') or spaced(Path(source).stem)
            else:
                on = called(b, key) if f.end != '.asset' or key != 11400000 else ''
            who = stem if not on or same(on, stem) else f'{stem} › {on}'
            dropped = [k for k in before if k not in after and not blank(before[k])] if script else []
            if len(dropped) > 2:  # fields that the script no longer has: one line for all of them
                rows.append({'path': f.path, 'key': f'{key}.(gone)', 'name': stem, 'what': name, 'label': count(len(dropped), 'field') + ' gone', 'before': clip(', '.join(words_of(k.lstrip('_')).lower() for k in dropped), 150), 'after': None, 'ratio': None})
                before = {k: v for k, v in before.items() if k not in dropped}
            for path, was, now in differences(before, after):
                part, type_, code, target = '', name, script, ''
                if number == 1001:
                    target, _, path = path.partition('|')
                    part, type_, code = self.part({**(y.get('m_SourcePrefab') or {}), 'fileID': int(target) if re.fullmatch(r'-?\d+', target) else 0})
                    if code:
                        path = re.sub(r'\.Array\.data\[(\d+)\]', lambda m: f'[{int(m.group(1)) + 1}]', path).replace('.Array.size', '')
                if NOISE.search(path):
                    continue
                label, field = self.label(type_, code, path)
                if number == 1001:
                    if not code:
                        steps = re.sub(r'\.Array\.data\[(\d+)\]', lambda m: f' {int(m.group(1)) + 1}', path).replace('.Array.size', '.count').split('.')
                        axis = ' ' + steps.pop() if len(steps) > 1 and steps[-1] in 'xyzwrgba' else ''
                        label = ' › '.join(words_of(re.sub(r'^(<)?(m_|_)?(.+?)(>k__BackingField)?$', r'\3', x)) for x in steps) + axis
                    if part and not part.startswith('a part of') and not any(same(part, x) for x in (on, stem, Path(source).stem)):
                        label = f'{part} › {label}'
                rows.append({'path': f.path, 'key': f'{key}.{target}|{path}' if target else f'{key}.{path}', 'name': who, 'what': f.type if type_ in ('', f.type) else type_, 'label': label + (f' ({field.unit})' if field and field.unit else ''),
                             'before': self.tidy(was), 'after': self.tidy(now), 'ratio': ratio(was, now), **self.icon(f, name, script, after)})
            if len(rows) == already:
                silent.append(name)
        for keys, side, word in (([k for k in b if k not in a], b, 'new'), ([k for k in a if k not in b], a, 'gone')):
            told = [called(side, k) for k in keys if side[k][0] == 1]
            told += [f'{spaced(Path(self.u.target((parse(side[k][1])[1].get("m_SourcePrefab") or {})) or "prefab").stem)} (prefab)' for k in keys if side[k][0] == 1001]
            parts = collections.Counter(self.plain(114, parse(side[k][1])[1])[0] for k in keys if side[k][0] == 114)
            if told:
                words.append(f'{word}: ' + listing(told, 4))
            elif parts:
                words.append(f'{word} part: ' + ', '.join(parts))
        if not rows and not words:
            words.append('small differences in ' + ', '.join(dict.fromkeys(silent)) if silent else 'saved again, nothing differs')
        return rows, words

    def born(self, f):
        """A few words about a new asset: the longest text in it, or the scripts that a prefab carries."""
        docs = [(key, parse(body)[1]) for n, key, body in objects(f.text('new')) if n == 114]
        if f.end == '.asset' and docs:
            _, values, _ = self.plain(114, next((x for key, x in docs if key == 11400000), docs[0][1]))
            told = [v for v in values.values() if isinstance(v, str) and ' ' in v.strip() and '/' not in v]
            return clip(max(told, key=len), 160) if told else ''
        parts = list(dict.fromkeys(name for _, x in docs for name in [self.u.script(x)[0]] if name))
        return 'with ' + listing(parts, 5) if parts else ''

    @staticmethod
    def tidy(v):
        if isinstance(v, float):
            return float(f'{v:.6g}')
        if isinstance(v, dict) and v and not is_ref(v):  # a whole new entry: its plain values in words
            told = [f'{words_of(str(k)).lower()} {plainly(UnityChange.tidy(x))}' for k, x in v.items() if not isinstance(x, (dict, list))]
            return clip(', '.join(told[:7]) or entries(len(v)), 160) + (' …' if len(told) > 7 else '')
        if isinstance(v, list) and len(v) > 6 or isinstance(v, (dict, list)) and len(json.dumps(v, ensure_ascii=False)) > 160:
            return entries(len(v))
        return [UnityChange.tidy(x) for x in v] if isinstance(v, list) else clip(v, 160) if isinstance(v, str) else v

    def icon(self, f, name, script, values):
        """The picture of the thing an asset describes, so that a row with a price also shows what it is the price of."""
        if f.end != '.asset' or not script:
            return {}
        if f.path not in self.icons:
            known = self.u.schema.fields(name, self.u.schema.file(script))
            hit = next((k for k, x in known.items() if x.element in ('Sprite', 'Texture2D', 'Texture') and not x.many and re.search(r'icon|portrait|thumb', k, re.I)), None)
            path = values.get(hit) if hit else None
            self.icons[f.path] = {'icon': path} if isinstance(path, str) and path not in ('missing', 'built-in') else {}
        return self.icons[f.path]

    # ------------------------------------------------ what would be lost

    def grep(self, *args):
        """The files of the newer side that hold some text; only Unity's own text files are asked."""
        at = self.s.at
        said = git(self.root, 'grep', '-l', '-I', *args, *(['--cached'] if at == 'index' else [at] if at else ['--untracked']), '--', *('*' + e for e in TEXT_FILES), seconds=60) or ''
        return [l[len(at) + 1 if at not in (None, 'index') else 0:] for l in said.split('\n') if l]

    def read(self, paths):
        """{path: bytes} of files as they are on the newer side."""
        if self.s.at is None:
            return {p: (self.root / p).read_bytes() for p in paths if (self.root / p).is_file()}
        got = blobs(self.root, [self.s.after(p) for p in paths])
        return {p: got.get(self.s.after(p)) or b'' for p in paths}

    def existing(self, paths):
        """Those of these files and folders that the newer side has."""
        if self.s.at is None:
            return {p for p in paths if (self.root / p).exists()}
        told = (git(self.root, 'cat-file', '--batch-check=%(objecttype)', feed='\n'.join(map(self.s.after, paths)).encode() + b'\n') or '').split('\n') if paths else []
        return {p for p, line in zip(paths, told) if line in ('blob', 'tree')}

    def findings(self, files, rows):
        out = []

        def say(level, title, text, places=()):
            out.append({'level': level, 'title': title, 'text': text, 'places': [list(p) for p in places][:10]})
        self.lost_references(say)
        self.meta_files(say, files)
        self.lost_values(say, files)
        return out

    def lost_references(self, say):
        swapped = [m for m in self.metas if m.state == 'changed' and guid(m.old) and guid(m.new) and guid(m.old) != guid(m.new)]
        gone = {guid(m.old): m.path[:-5] for m in self.metas if m.state == 'removed' and guid(m.old)} | {guid(m.old): m.path[:-5] for m in swapped}
        found = collections.defaultdict(set)
        listed = list(gone)[:3000]
        for i in range(0, len(listed), 400):
            for path, data in self.read(self.grep('-F', *[x for g in listed[i:i + 400] for x in ('-e', g)])).items():
                for g in {x.decode() for x in re.findall(rb'guid: ?([0-9a-f]{32})', data)} & gone.keys():
                    found[gone[g]].add(path)
        if found:
            say('high', f'{count(len(found), "deleted file")} still referred to' if not swapped else 'References that lead nowhere now',
                '; '.join(f'{last_name(p)} in {listing(sorted(map(last_name, users)), 3)}' for p, users in sorted(found.items(), key=lambda x: -len(x[1]))[:6]) + '. Unity shows these as missing.', [[p, 1, 1] for users in found.values() for p in sorted(users)])
        if swapped:
            say('high', 'Files got a new id in their .meta file', listing([last_name(m.path[:-5]) for m in swapped]) + '. Everything that referred to the old id loses its reference.')

    def meta_files(self, say, files):
        paths = {m.path[:-5] for m in self.metas}
        born = [f.path for f in files if f.state == 'added' and (self.within(f.path) or '').startswith('Assets/') and f.path not in paths and not any(x.startswith('.') or x.endswith('~') for x in f.path.split('/'))]
        owners = [m.path[:-5] for m in self.metas if m.state == 'added']
        there = self.existing([p + '.meta' for p in born] + owners)
        alone = [p for p in born if p + '.meta' not in there]
        if alone:
            say('high', f'{count(len(alone), "new file")} without a .meta file', listing([last_name(p) for p in alone]) + '. On every computer Unity makes up another id, so references break. Commit the .meta files with them.')
        orphans = [p for p in owners if p not in there and not (self.root / p).is_dir()]
        if orphans:
            say('mid', f'{count(len(orphans), ".meta file")} without the file they belong to', listing([last_name(p) + '.meta' for p in orphans]) + (' (the files themselves are not staged)' if self.s.at == 'index' and any((self.root / p).exists() for p in orphans) else ''))

    def lost_values(self, say, files):
        """Fields that a script no longer has, or has under another name or type, while assets still hold values for them."""
        lost = []
        for f in files:
            if f.end != '.cs' or f.old is None or f.new is None or f.old == f.new or self.within(f.path) is None:
                continue
            old, new = CsFile(self.root, f.was, f.old), CsFile(self.root, f.path, f.new)
            for name in dict.fromkeys(t.name for t in old.types):
                part = next((t for t in new.types if t.name == name), None)
                if not part:
                    continue
                before, after = saved_fields(old, name), saved_fields(new, name)
                kept, place = {x[2] for x in after.values()}, [f.path, new.line(part.at), new.line(part.at)]
                for field, (kind, _, _) in before.items():
                    if field not in after and field not in kept:
                        like = next((n for n in after if n not in before and after[n][0] == kind), None)
                        lost.append((f, name, field, 'renamed' if like else 'gone', like, [f.path, after[like][1], after[like][1]] if like else place))
                    elif field in after and after[field][0] != kind:
                        lost.append((f, name, field, 'retyped', f'{kind} → {after[field][0]}', [f.path, after[field][1], after[field][1]]))
        if not lost:
            return
        names = list(dict.fromkeys(field for _, _, field, *_ in lost))[:40]
        holders = self.read(self.grep('-E', *[x for n in names for x in ('-e', rf'^ +(- )?(<{n}>k__BackingField|{n}):')])[:400])
        for f, type_, field, how, other, place in lost[:12]:
            script = (self.u.guid_of.get(f.path) or '?').encode()
            held = [last_name(p) for p, data in holders.items() if script in data and re.search(rb'^ +(?:- )?(?:<%b>k__BackingField|%b):' % (field.encode(), field.encode()), data, re.M)]
            if not held:
                continue
            many = f'{count(len(held), "file")} {"holds" if len(held) == 1 else "hold"}'
            if how == 'retyped':
                say('mid', f'`{type_}.{field}` has another type now', f'{other}. {many} a value of the old type ({listing(held, 4)}); Unity drops what it cannot convert.', [place])
            elif how == 'renamed':
                say('high', f'`{type_}.{field}` may have been renamed to `{other}`', f'{many} a value under the old name ({listing(held, 4)}). Without `[FormerlySerializedAs("{field}")]` it is lost.', [place])
            else:
                say('low', f'`{type_}.{field}` is gone, but still saved', f'{many} a value for it: {listing(held, 4)}.', [place])


def saved_fields(f, name):
    """{field: (its type, its line, its former name)} for what Unity saves of a type."""
    out = {}
    for part in f.types:
        if part.name != name:
            continue
        for m in read_members(f, part):
            if m.owner != name or m.kind not in ('field', 'property') or {'static', 'const'} & m.modifiers:
                continue
            marks = {a.rsplit('.', 1)[-1] for a in m.attributes}
            if 'NonSerialized' in marks or not ({'SerializeField', 'SerializeReference'} & marks or m.kind == 'field' and 'public' in m.modifiers and 'readonly' not in m.modifiers):
                continue
            head = max(f.code.rfind(c, 0, m.start) for c in ';{}') + 1
            former = re.search(r'FormerlySerializedAs\w*\s*\(\s*"([^"]+)"', f.text[head:m.start + 1])
            kind = re.match(r'(?:(?:public|private|protected|internal|new|readonly|volatile|required)\s+)*(.+?)\s+@?' + re.escape(m.name) + r'\b', f.code[m.start:m.end], re.S)
            out[m.name] = (re.sub(r'\s+', '', kind.group(1)) if kind else '', f.line(m.start), former.group(1) if former else None)
    return out
