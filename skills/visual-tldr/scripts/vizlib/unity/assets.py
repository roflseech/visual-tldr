"""Reading Unity's text files: assets, prefabs, scenes and animators, with the names and types that the scripts give their values."""
import ast
import collections
import concurrent.futures
import fnmatch
import functools
import json
import operator
import os
import re
import struct
import tempfile
import time
from pathlib import Path

from ..common import clip, count, die, git, list_files, project_root, read_json, store, this_command, under, write_json, write_text
from ..sets import near
from .csharp import CsFile, clean_doc, read_members, read_types, sentence

DOC = re.compile(r'^--- !u!(\d+) &(-?\d+)( stripped)?[^\n]*\n', re.M)
KEY = re.compile(r'''("[^"]*"|'[^']*'|[^\s"'{\[][^:]*?)\s*:(?: (.*)|$)''')
NUMBER = re.compile(r'-?(?:0|[1-9]\d{0,18})(?:\.\d+)?(?:e[+-]\d+)?', re.I)  # Unity writes the sign of an exponent; 0e000000 is a packed list
GUID = re.compile(rb'guid: ?([0-9a-f]{32})')
BACKING = '>k__BackingField'
HOLDS_SCRIPTS = ('.asset', '.prefab', '.unity')
TEXT_FILES = HOLDS_SCRIPTS + ('.mat', '.controller', '.overridecontroller', '.anim', '.playable', '.spriteatlas', '.shadergraph', '.vfx', '.mask', '.guiskin', '.terrainlayer', '.lighting', '.preset')
KINDS = {'.prefab': 'Prefab', '.unity': 'Scene', '.mat': 'Material', '.controller': 'Animator', '.overridecontroller': 'Animator', '.anim': 'Animation', '.playable': 'Timeline', '.shader': 'Shader', '.shadergraph': 'Shader', '.hlsl': 'Shader',
         '.compute': 'Shader', '.fbx': 'Model', '.obj': 'Model', '.blend': 'Model', '.glb': 'Model', '.gltf': 'Model', '.wav': 'Sound', '.ogg': 'Sound', '.mp3': 'Sound', '.aif': 'Sound', '.aiff': 'Sound', '.flac': 'Sound', '.mixer': 'Sound mixer',
         '.png': 'Picture', '.jpg': 'Picture', '.jpeg': 'Picture', '.tga': 'Picture', '.psd': 'Picture', '.exr': 'Picture', '.hdr': 'Picture', '.tif': 'Picture', '.tiff': 'Picture', '.bmp': 'Picture', '.webp': 'Picture', '.svg': 'Picture',
         '.ttf': 'Font', '.otf': 'Font', '.uxml': 'Interface', '.uss': 'Interface', '.spriteatlas': 'Sprite atlas', '.inputactions': 'Controls', '.mp4': 'Video', '.webm': 'Video', '.mov': 'Video', '.json': 'Data', '.csv': 'Data', '.xml': 'Data', '.txt': 'Data', '.bytes': 'Data', '.asset': 'Asset'}
PICTURES = tuple(e for e, k in KINDS.items() if k == 'Picture')
CLASSES = {1: 'GameObject', 4: 'Transform', 20: 'Camera', 21: 'Material', 23: 'MeshRenderer', 33: 'MeshFilter', 54: 'Rigidbody', 64: 'MeshCollider', 65: 'BoxCollider', 81: 'AudioListener', 82: 'AudioSource', 95: 'Animator', 96: 'TrailRenderer', 108: 'Light', 111: 'Animation', 114: 'MonoBehaviour',
           120: 'LineRenderer', 135: 'SphereCollider', 136: 'CapsuleCollider', 137: 'SkinnedMeshRenderer', 143: 'CharacterController', 146: 'WheelCollider', 198: 'ParticleSystem', 199: 'ParticleSystemRenderer', 205: 'LODGroup', 212: 'SpriteRenderer', 222: 'CanvasRenderer', 223: 'Canvas', 224: 'RectTransform', 225: 'CanvasGroup',
           50: 'Rigidbody2D', 58: 'CircleCollider2D', 60: 'PolygonCollider2D', 61: 'BoxCollider2D', 66: 'CompositeCollider2D', 70: 'CapsuleCollider2D', 218: 'Terrain', 154: 'TerrainCollider', 195: 'NavMeshAgent', 208: 'NavMeshObstacle', 320: 'PlayableDirector', 328: 'VideoPlayer', 1839735485: 'Tilemap', 483693784: 'TilemapRenderer', 1001: 'PrefabInstance', 1183024399: 'LookAtConstraint'}
UNIT = re.compile(r'\((kg|g|t|m/s²|m/s2|m/s|km/h|m|cm|mm|km|s|sec|secs|seconds|ms|min|minutes|h|hours|°/s|°|deg|degrees|%|percent|‰|Hz|kHz|dB|W|kW|N|Nm|J|bar|atm|litres|l|coins|gold|px|fps)\s*[;,:)]')
UNIT_NAMES = {'seconds': 's', 'secs': 's', 'sec': 's', 'minutes': 'min', 'hours': 'h', 'metres': 'm', 'meters': 'm', 'degrees': '°', 'percent': '%', 'permille': '‰', 'kilograms': 'kg', 'hertz': 'Hz', 'decibels': 'dB', 'cm': 'cm', 'mm': 'mm', 'km': 'km', 'ms': 'ms', 'kg': 'kg', 'hz': 'Hz', 'db': 'dB', 'deg': '°'}
SAME_UNIT = {'sec': 's', 'secs': 's', 'seconds': 's', 'minutes': 'min', 'hours': 'h', 'deg': '°', 'degrees': '°', 'percent': '%', 'm/s2': 'm/s²', 'litres': 'l'}
ENGINE_TYPES = {'MonoBehaviour', 'ScriptableObject', 'StateMachineBehaviour', 'NetworkBehaviour', 'UIBehaviour', 'Object', 'object', 'ValueType'}
SPACE = {'Vector3', 'Vector4', 'Quaternion', 'Vector3Int', 'Rect', 'RectInt', 'Bounds', 'Matrix4x4', 'LayerMask', 'AnimationCurve', 'Gradient'}
NUMBERS = {'float', 'double', 'decimal', 'int', 'uint', 'short', 'ushort', 'byte', 'long', 'Vector2', 'Vector2Int'}
WHOLE = {'int': ('i', 4), 'uint': ('I', 4), 'short': ('h', 2), 'ushort': ('H', 2), 'byte': ('B', 1), 'sbyte': ('b', 1), 'bool': ('B', 1), 'long': ('q', 8), 'ulong': ('Q', 8)}


# ---------------------------------------------------------------- the text format

def scalar(s):
    if NUMBER.fullmatch(s):
        x = float(s) if any(c in s for c in '.eE') else int(s)
        return int(x) if isinstance(x, float) and x.is_integer() and abs(x) < 1e15 else x
    return s


def unquote(s):
    if s[:1] == "'":
        return s[1:-1].replace("''", "'")
    if s[:1] == '"':
        body = re.sub(r'\\(x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|U[0-9a-fA-F]{8}|.)', lambda m: {'n': '\n', 't': '\t', 'r': '', '0': '', 'e': '', 'a': '', 'b': ''}.get(m.group(1), m.group(1)) if len(m.group(1)) == 1 else chr(int(m.group(1)[1:], 16)), s[1:-1])
        return body.encode('utf-16', 'surrogatepass').decode('utf-16', 'replace')  # an emoji is written as two halves
    return s


def flow(s):
    """{x: 1, y: 2} and [1, 2], one inside the other."""
    if s[0] == '{' and not re.search(r'[\[\]"\']|\{.*\{', s):
        return {k.strip(): scalar(v.strip()) for k, _, v in (part.partition(':') for part in s[1:-1].split(',') if part.strip())}
    at = 0

    def item(stop):
        nonlocal at
        while s[at] == ' ':
            at += 1
        if s[at] in '{[':
            opening, out = s[at], {} if s[at] == '{' else []
            closing = '}' if opening == '{' else ']'
            at += 1
            while True:
                while at < len(s) and s[at] in ' ,':
                    at += 1
                if at >= len(s) or s[at] == closing:
                    at += 1
                    return out
                if opening == '{':
                    end = s.index(':', at)
                    key, at = unquote(s[at:end].strip()), end + 1
                    out[key] = item(',}')
                else:
                    out.append(item(',]'))
        m = re.compile(r'''"(?:\\.|[^"\\])*"|'(?:[^']|'')*'|[^%s]*''' % re.escape(stop)).match(s, at)
        at = m.end()
        text = m.group().strip()
        return unquote(text) if text[:1] in ('"', "'") else scalar(text)
    try:
        return item('')
    except (IndexError, ValueError):
        return s


class Reader:
    """The part of YAML that Unity writes. Lists stand at the indent of their key, and long texts run over several lines."""

    def __init__(self, text):
        self.lines, self.i = text.split('\n'), 0

    def lead(self):
        """The indent of the next line that holds something, or -1 at the end."""
        while self.i < len(self.lines) and not self.lines[self.i].strip():
            self.i += 1
        if self.i >= len(self.lines):
            return -1
        line = self.lines[self.i]
        return len(line) - len(line.lstrip(' '))

    def mapping(self, indent):
        out = {}
        while self.lead() == indent:
            line = self.lines[self.i].rstrip('\r')
            if line.startswith('- ', indent) or line[indent:] == '-':
                break
            m = KEY.match(line, indent)
            self.i += 1
            if not m:
                continue
            key = unquote(m.group(1))
            if key.endswith(BACKING):
                key = key[1:-len(BACKING)]
            out[key] = self.value((m.group(2) or '').strip(), indent)
        return out

    def sequence(self, indent):
        out = []
        while self.lead() == indent and self.lines[self.i].startswith('-', indent):
            rest = self.lines[self.i][indent + 1:].strip()
            if rest and (rest.startswith('- ') or rest[0] not in '{["\'' and KEY.fullmatch(rest)):
                self.lines[self.i] = ' ' * (indent + 2) + rest
                out.append(self.sequence(indent + 2) if rest.startswith('- ') else self.mapping(indent + 2))
            else:
                self.i += 1
                out.append(self.value(rest, indent, True))
        return out

    def value(self, rest, indent, inside=False):
        if not rest:
            lead = self.lead()
            if lead > indent:
                return self.sequence(lead) if self.lines[self.i].startswith('- ', lead) else self.mapping(lead)
            if lead == indent and not inside and self.lines[self.i].startswith('-', indent):
                return self.sequence(indent)
            return ''
        first = rest[0]
        if first in '{[':
            while rest.count('{') + rest.count('[') > rest.count('}') + rest.count(']') and self.i < len(self.lines):
                rest += ' ' + self.lines[self.i].strip()
                self.i += 1
            return flow(rest)
        if first in '"\'':
            return self.quoted(rest, first)
        if re.fullmatch(r'[|>][+-]?\d?', rest):
            block = []
            while self.i < len(self.lines) and (not self.lines[self.i].strip() or len(self.lines[self.i]) - len(self.lines[self.i].lstrip(' ')) > indent):
                block.append(self.lines[self.i].strip() if first == '>' else self.lines[self.i])
                self.i += 1
            cut = min((len(l) - len(l.lstrip(' ')) for l in block if l.strip()), default=0)
            return (' ' if first == '>' else '\n').join(l[cut:] if first == '|' else l for l in block).strip()
        text, gap = rest, 0
        while self.i < len(self.lines):  # a long plain text goes on in deeper lines; an empty line is a line break
            line = self.lines[self.i]
            if not line.strip():
                gap += 1
            elif len(line) - len(line.lstrip(' ')) > indent:
                text += ('\n' * gap if gap else ' ') + line.strip()
                gap = 0
            else:
                break
            self.i += 1
        return scalar(text)

    def quoted(self, rest, mark):
        closed = re.compile(r"'(?:[^']|'')*'" if mark == "'" else r'"(?:\\.|[^"\\])*"', re.S)
        gap = 0
        while not closed.fullmatch(rest) and self.i < len(self.lines):
            line = self.lines[self.i].strip()
            self.i += 1
            if not line:
                gap += 1
                continue
            if mark == '"' and rest.endswith('\\') and not rest.endswith('\\\\'):
                rest = rest[:-1] + (line[1:] if line.startswith('\\ ') else line)
            else:
                rest += ('\n' * gap if gap else ' ') + line
            gap = 0
        return unquote(rest)


def parse(body):
    """One object of a file: its class name in the file and its fields."""
    data = Reader(body).mapping(0)
    name = next(iter(data), '')
    fields = data.get(name) if isinstance(data.get(name), dict) else {}
    known = {r.get('rid'): r for r in (fields.get('references') or {}).get('RefIds') or [] if isinstance(r, dict)} if isinstance(fields.get('references'), dict) else {}
    if known:  # [SerializeReference]: the values stand at the end of the object
        def put(v, depth=0):
            if isinstance(v, dict):
                if set(v) == {'rid'}:
                    r = known.get(v['rid'])
                    return {'(type)': (r.get('type') or {}).get('class', ''), **put(r.get('data') or {}, depth + 1)} if r and depth < 8 else None
                return {k: put(x, depth) for k, x in v.items()}
            return [put(x, depth) for x in v] if isinstance(v, list) else v
        fields = {k: put(v) for k, v in fields.items() if k != 'references'}
    return name, fields


def objects(text):
    """(class number, file id, text) of every object in a file."""
    marks = list(DOC.finditer(text))
    for m, after in zip(marks, marks[1:] + [None]):
        yield int(m.group(1)), int(m.group(2)), text[m.end():after.start() if after else len(text)]


def is_ref(v):
    return isinstance(v, dict) and 'fileID' in v


SOURCE = re.compile(r'^  m_SourcePrefab: \{[^}]*guid: ([0-9a-f]{32})', re.M)


# ---------------------------------------------------------------- what the scripts say

Field = collections.namedtuple('Field', 'name type element many tip header unit file old')
STRINGS = re.compile(r'@"((?:[^"]|"")*)"|"((?:\\.|[^"\\])*)"')


class Schema:
    """C# types of serialized fields, names of enum values, tooltips; read from the source when somebody asks."""

    def __init__(self, root):
        self.root, self.files, self.done, self.enums, self.found = root, {}, {}, {}, {}

    def file(self, path):
        if path not in self.files:
            self.files[path] = CsFile(self.root, path)
        return self.files[path]

    @functools.cached_property
    def where(self):
        """The files that declare each type, all found in one search. A word from a comment can slip in; `parts` looks closer."""
        out = {}
        said = git(self.root, 'grep', '-o', '-I', '--untracked', '-E', '-e', r'(enum|struct|class|record)[[:space:]]+[A-Za-z_][A-Za-z0-9_]*', '--', '*.cs', seconds=60)
        if said:
            rows = (line.partition(':')[::2] for line in said.replace('\r', '').split('\n') if line)
        else:
            rule = re.compile(r'\b(?:enum|struct|class|record)\s+\w+')
            rows = ((path, found) for path in list_files(self.root, ['.cs']) for found in rule.findall((self.root / path).read_text(encoding='utf-8', errors='replace')))
        for path, found in rows:
            listed = out.setdefault(found.split()[-1], [])
            if path not in listed:
                listed.append(path)
        return out

    def parts(self, name, near_file=None):
        """The declarations of a type: one, or several of a partial class. Of two types with the same name the visible one."""
        key = (name, near_file.path if near_file else '')
        if key not in self.found:
            self.found[key] = self.declared(name, near_file)
        return self.found[key]

    def declared(self, name, near_file):
        found = []
        for path in self.where.get(name, []):
            f = self.file(path)
            for m in re.finditer(r'\b(?:enum|struct|class|record)\s+(?:struct\s+|class\s+)?' + name + r'\b', f.code):
                part = next(read_types(f, 1 + max(f.code.rfind(c, 0, m.start()) for c in ';{}'), len(f.code)), None)  # from its attributes and modifiers on
                if part and part.name == name:
                    found.append(part)
        if len(found) > 1 and near_file:
            best = [p for p in found if p.file is near_file] or [p for p in found if p.space in near_file.visible] or found
            alike = [p for p in found if p.space == best[0].space and p.kind == best[0].kind]
            found = [p for p in alike if p in best] + [p for p in alike if p not in best and 'partial' in p.modifiers & best[0].modifiers]
        return found

    def fields(self, name, near_file=None):
        """The serialized fields of a type in the order of the source, with those of its bases first."""
        parts = self.parts(name, near_file)
        if not parts:
            return {}
        key = (name, parts[0].file.path)
        if key in self.done:
            return self.done[key]
        out = self.done[key] = {}
        for part in parts:
            for base in part.bases[:1]:
                if base != name and base in self.where:
                    out.update(self.fields(base, part.file))
        for part in parts:
            f, header = part.file, ''
            for m in read_members(f, part):
                if m.owner != part.name or m.kind not in ('field', 'property') or {'static', 'const'} & m.modifiers:
                    continue
                marks = {a.rsplit('.', 1)[-1].removesuffix('Attribute') for a in m.attributes}
                saved = 'SerializeField' in marks or 'SerializeReference' in marks or m.kind == 'field' and 'public' in m.modifiers and 'readonly' not in m.modifiers
                before = max(f.code.rfind(c, 0, m.start) for c in ';{}') + 1
                said = self.said(f, before, m.start)
                header = said.get('Header', header)
                if not saved or 'NonSerialized' in marks:
                    continue
                m_type = re.match(r'(?:(?:public|private|protected|internal|new|readonly|volatile|unsafe|required)\s+)*(.+?)\s+@?' + re.escape(m.name) + r'\b', f.code[m.start:m.end], re.S)
                kind = re.sub(r'\s+', '', m_type.group(1)) if m_type else ''
                many = re.fullmatch(r'(?:System\.Collections\.Generic\.)?List<(.+)>|(.+)\[\]', kind)
                element = (many.group(1) or many.group(2) if many else kind).rstrip('?')
                tip = said.get('Tooltip') or clean_doc(f.text[before:m.start]) or trailing(f, m.end)
                element = element.rsplit('.', 1)[-1]
                out[m.name] = Field(m.name, kind, element, bool(many), tip, header, unit_of(m.name, element, tip), f, said.get('FormerlySerializedAs'))
        return out

    def whole(self, name, near_file=None):
        """Whether every field of a type can be known: its source and that of all its bases lies in the project."""
        parts = self.parts(name, near_file)
        bases = [(b.rsplit('.', 1)[-1].split('<')[0], p.file) for p in parts for b in p.bases[:1]]
        return bool(parts) and all(b in ENGINE_TYPES or re.match(r'I[A-Z]', b) or b != name and b in self.where and self.whole(b, f) for b, f in bases)

    @staticmethod
    def said(f, start, stop):
        """The texts in attributes such as [Tooltip("…" + "…")]."""
        out = {}
        for m in re.compile(r'\b(Tooltip|Header|FormerlySerializedAs)\s*\(').finditer(f.code, start, stop):
            text = f.text[m.end() - 1:f.parens.get(m.end() - 1, stop)]
            out[m.group(1)] = ''.join(a.replace('""', '"') or re.sub(r'\\(.)', lambda e: {'n': '\n', 't': ' '}.get(e.group(1), e.group(1)), b) for a, b in STRINGS.findall(text))
        return out

    def enum(self, name, near_file=None):
        """{number: name} for an enum, and whether its values can be combined; None if it is none."""
        key = (name, near_file.path if near_file else '')
        if key not in self.enums:
            part = next((p for p in self.parts(name, near_file) if p.kind == 'enum'), None)
            self.enums[key] = self.members(part) if part else None
        return self.enums[key]

    def unpack(self, v, field):
        """A list of whole numbers or enum values, which Unity saves as one long word; None if it is none."""
        text = str(v) if isinstance(v, (str, int)) and not isinstance(v, bool) else '-'
        if len(text) % 2 or not re.fullmatch(r'[0-9a-f]*', text) or field.element in ('float', 'double', 'string'):
            return None
        form = WHOLE.get(field.element)
        if not form:
            part = next((p for p in self.parts(field.element, field.file) if p.kind == 'enum'), None)
            if not part:
                return None
            base = re.search(r':\s*(?:System\.)?(\w+)\s*$', part.file.code[part.at:part.body])
            form = WHOLE.get({'Byte': 'byte', 'SByte': 'sbyte', 'Int16': 'short', 'UInt16': 'ushort', 'UInt32': 'uint', 'Int64': 'long'}.get(base.group(1), base.group(1))) if base else None
        letter, size = form or ('i', 4)
        data = bytes.fromhex(text)
        return list(struct.unpack(f'<{len(data) // size}{letter}', data[:len(data) // size * size]))

    @staticmethod
    def members(part):
        names, values, now = {}, {}, -1
        for piece in re.sub(r'\[[^\]]*\]', ' ', part.file.code[part.body + 1:part.end]).split(','):
            m = re.match(r'\s*(\w+)\s*(?:=\s*(.+?))?\s*$', piece, re.S)
            if not m:
                continue
            if m.group(2):
                sum_ = re.sub(r'[A-Za-z_][\w.]*', lambda w: str(values.get(w.group().rsplit('.', 1)[-1], w.group())) if not re.match(r'0[xX]', w.group()) else w.group(), re.sub(r'(?<=\d)[uUlL]+\b|\(\s*\w+\s*\)', '', m.group(2)))
                now_ = comes_to(sum_.strip())
                if now_ is None:
                    continue
                now = now_
            else:
                now += 1
            values[m.group(1)] = now
            names.setdefault(now, m.group(1))
        return names, 'Flags' in {a.rsplit('.', 1)[-1] for a in part.attributes}


SIGNS = {ast.BitOr: operator.or_, ast.BitAnd: operator.and_, ast.BitXor: operator.xor, ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.LShift: lambda a, b: a << (b & 63), ast.RShift: lambda a, b: a >> (b & 63), ast.Invert: operator.invert, ast.USub: operator.neg, ast.UAdd: operator.pos}


def comes_to(text):
    """The number that a constant such as 1 << 3 | 4 comes to; None for what is no sum of whole numbers."""
    def work(n):
        if isinstance(n, ast.BinOp):
            return SIGNS[type(n.op)](work(n.left), work(n.right))
        return SIGNS[type(n.op)](work(n.operand)) if isinstance(n, ast.UnaryOp) else {int: n.value}[type(n.value)]
    try:
        return work(ast.parse(text, mode='eval').body)
    except (SyntaxError, ValueError, KeyError, AttributeError, RecursionError):
        return None


def unit_of(name, element, tip):
    """The unit of a number: from the name of its field, else from its tooltip, as long as that speaks of one unit only."""
    if element not in NUMBERS:
        return ''
    for word in reversed(re.findall(r'[A-Z]?[a-z]+', name)):
        if word.lower() in UNIT_NAMES:
            return UNIT_NAMES[word.lower()]
    found = {SAME_UNIT.get(u, u) for u in UNIT.findall(tip)}
    unit = found.pop() if len(found) == 1 else ''
    return '' if element in WHOLE and unit in ('s', 'min', 'h', 'm', 'm/s') else unit  # a count, in a sentence that also names a time


def trailing(f, end):
    """A comment behind a field: public float weight; // kg"""
    m = re.match(r'[;\s]*?//+\s*([^\n]+)', f.text[end:end + 300])
    return m.group(1).strip() if m and '\n' not in f.text[end:end + m.start(1)] else ''


# ---------------------------------------------------------------- the project's files

class Unity:
    def __init__(self, root, exclude=()):
        self.root, self.exclude, self.schema, self.cache, self.within = root, exclude, Schema(root), {}, {}

    @functools.cached_property
    def guids(self):
        """guid → path, from every .meta file."""
        said = git(self.root, 'grep', '-I', '--untracked', '-E', '-e', '^guid: [0-9a-f]{32}', '--', '*.meta', seconds=60)
        if said:
            rows = (l.rpartition(':guid: ') for l in said.replace('\r', '').split('\n'))
            return {g.strip(): p[:-5] for p, _, g in rows if p}
        listed = list_files(self.root, ['.meta'])
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            return {m.group(1).decode(): p[:-5] for p, m in zip(listed, pool.map(lambda p: GUID.search((self.root / p).read_bytes()[:400]), listed, chunksize=64)) if m}

    @functools.cached_property
    def guid_of(self):
        return {p: g for g, p in self.guids.items()}

    @functools.cached_property
    def package_ids(self):
        """The guids of all files in Unity's packages, which git does not know. A package never changes, so its list is kept for the next time."""
        kept = Path(tempfile.gettempdir()) / 'viz-package-ids.json'
        try:
            known = json.loads(kept.read_text(encoding='utf-8'))
        except (OSError, ValueError):  # not there yet, or another run is writing it at this moment
            known = {}
        found, news, deadline = set(), False, time.time() + 25
        for package in sorted(p for home in (self.root / 'Library' / 'PackageCache', self.root / 'Packages') if home.is_dir() for p in home.iterdir() if p.is_dir()):
            fixed = package.parent.name == 'PackageCache'  # name@version; a folder in Packages may be worked on
            if fixed and package.name in known:
                found.update(known[package.name])
                continue
            if time.time() > deadline:
                self.unread_packages = True
                continue
            listed = [os.path.join(base, n) for base, _, names in os.walk(package) for n in names if n.endswith('.meta')]
            with concurrent.futures.ThreadPoolExecutor(16) as pool:
                ids = [m.group(1).decode() for m in pool.map(head_guid, listed, chunksize=32) if m]
            found.update(ids)
            if fixed:
                known[package.name], news = ids, True
        if news:
            fresh = kept.with_suffix(f'.{os.getpid()}')
            write_json(fresh, known)
            try:
                os.replace(fresh, kept)
            except OSError:  # another run holds it; the next one will keep the list
                fresh.unlink(missing_ok=True)
        return found

    def files(self, extensions=HOLDS_SCRIPTS, folder=None):
        return [p for p in list_files(self.root, extensions) if not any(under(p, e) for e in self.exclude) and (not folder or under(p, folder))]

    @functools.lru_cache(maxsize=None)
    def raw(self, path):
        """The bytes of a text file; nothing for baked data that no person wrote."""
        file = self.root / path
        try:
            data = file.read_bytes() if file.stat().st_size < 60_000_000 else b''
        except OSError:
            return b''
        return data if data[:5] == b'%YAML' or path.lower().endswith('.shadergraph') else b''

    def read_all(self, paths):
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            return dict(zip(paths, pool.map(self.raw, paths, chunksize=32)))

    def docs(self, path, wanted=None):
        """The objects of a file as (class number, file id, name, fields). `wanted`: only those that mention one of these guids."""
        text = self.raw(path).decode('utf-8', 'replace').replace('\r\n', '\n')
        for number, key, body in objects(text):
            if wanted is not None and not any(g in wanted for g in re.findall(r'guid: ?([0-9a-f]{32})', body)):
                continue
            yield (number, key, *parse(body))

    def inside(self, path):
        """{file id: (class number, the file that holds it, its file id there)} of all parts of a prefab. The parts of a nested prefab have the
        id that both ids give together. The parts of a model are not in it: no text file lists them."""
        if path not in self.within:
            out = self.within[path] = {}  # a prefab can't hold itself
            for number, key, body in objects(self.raw(path).decode('utf-8', 'replace').replace('\r\n', '\n')) if path.endswith('.prefab') else ():
                out.setdefault(key, (number, path, key))
                source = SOURCE.search(body) if number == 1001 else None
                for k, part in self.inside(self.guids.get(source.group(1)) or '').items() if source else ():
                    out[(key ^ k) & 0x7fffffffffffffff] = part
        return self.within[path]

    def script(self, fields):
        """The name and the source file of the script that an object's fields belong to."""
        ref = fields.get('m_Script')
        path = self.guids.get(ref.get('guid')) if is_ref(ref) else None
        if path and path.endswith('.cs'):
            return Path(path).stem, path
        known = str(fields.get('m_EditorClassIdentifier') or '')
        return (known.rsplit('.', 1)[-1].rsplit(':', 1)[-1] or 'missing script'), None

    @functools.cached_property
    def stems(self):
        """How many files of one kind share a name, so that an id can stay as short as possible."""
        return collections.Counter((Path(p).stem, Path(p).suffix.lower()) for p in self.guid_of)

    def id_of(self, path):
        p = Path(path)
        return p.stem if self.stems[(p.stem, p.suffix.lower())] < 2 else f'{p.parent.name}/{p.stem}'

    # ------------------------------------------------ assets and components of one type

    def of_type(self, name, folder=None):
        """Every asset of a ScriptableObject type and every prefab with a component of this type: (path, file id, fields)."""
        scripts = [p for p in self.guid_of if p.endswith(f'/{name}.cs') or p == f'{name}.cs']
        if not scripts:
            known = [Path(p).stem for p in self.guid_of if p.endswith('.cs')]
            die(f'no script "{name}.cs" in the project.' + near(name, known))
        scripts = [p for p in scripts if not any(under(p, e) for e in self.exclude)] or scripts
        guids = {self.guid_of[p] for p in scripts}
        listed = self.files(('.asset', '.prefab'))
        raw = self.read_all(listed)
        out = []
        marks = [g.encode() for g in guids]
        for path in listed:
            if any(m in raw[path] for m in marks):
                for number, key, _, fields in self.docs(path, guids):
                    if number == 114 and is_ref(fields.get('m_Script')) and fields['m_Script'].get('guid') in guids:
                        out.append((path, key, fields))
        out += self.variants(raw, out)
        return scripts[0], [r for r in out if not folder or under(r[0], folder)]

    def variants(self, raw, bases):
        """Prefab variants keep only what differs from their base: puts both together."""
        held = {}
        for path, key, fields in bases:
            if path.endswith('.prefab'):
                held.setdefault(self.guid_of.get(path), []).append((key, fields))
        out, done = [], set()
        while True:
            fresh = {}
            for path, data in raw.items():
                if path in done or not path.endswith('.prefab') or b'm_SourcePrefab' not in data or not any(g and g.encode() in data for g in held):
                    continue
                docs = list(self.docs(path))
                father = {f.get('m_GameObject', {}).get('fileID') for n, _, _, f in docs if n in (4, 224)}
                for number, key, _, inst in docs:
                    source = inst.get('m_SourcePrefab') if number == 1001 else None
                    if not source or source.get('guid') not in held or (inst.get('m_Modification') or {}).get('m_TransformParent', {}).get('fileID') and father:
                        continue
                    done.add(path)
                    for base_key, fields in held[source['guid']]:
                        mine = json.loads(json.dumps(fields))
                        for change in inst['m_Modification'].get('m_Modifications') or []:
                            if change.get('target', {}).get('fileID') == base_key:
                                change_at(mine, str(change.get('propertyPath')), change['objectReference'] if (change.get('objectReference') or {}).get('fileID') else change.get('value'))
                        out.append((path, (key ^ base_key) & 0x7fffffffffffffff, mine))
                        fresh.setdefault(self.guid_of.get(path), []).append(((key ^ base_key) & 0x7fffffffffffffff, mine))
            if not fresh:
                return out
            held = fresh

    # ------------------------------------------------ values the way a person writes them

    @functools.lru_cache(maxsize=None)
    def names_in(self, path):
        return {key: str(f.get('m_Name') or '') for _, key, _, f in self.docs(path)}

    def target(self, ref):
        """What a reference points at: a path, or path#part for one sprite or one object inside a file; None for nothing."""
        guid, key = ref.get('guid'), ref.get('fileID')
        if not guid or not key:
            return None
        path = self.guids.get(guid)
        if not path:
            return 'built-in' if str(guid).startswith('0000000000000000') or guid in self.package_ids else 'missing'
        if path.lower().endswith(PICTURES) and key not in (2800000, 21300000, 8900000):
            return f'{path}#{key}'
        return path

    def plain(self, v, field=None, prefer=None):
        """A saved value with the names from the script: enum and yes/no as words, a Vector2 as a range, a reference as the id of what it points at."""
        if field and field.many:
            one = field._replace(many=False, type=field.element)
            v = v if isinstance(v, list) else self.schema.unpack(v, field)
            return [self.plain(x, one, prefer) for x in v or []]
        if isinstance(v, list):
            return [self.plain(x, None, prefer) for x in v]
        if is_ref(v):
            path = self.target(v)
            if path and prefer and path.endswith('.prefab'):
                path = prefer.get(self.guid_of.get(path), path)
            if path is None or path in ('built-in', 'missing') or path.split('#')[0].lower().endswith(PICTURES):
                return path
            many = self.names_in(path) if path.endswith('.asset') and v['fileID'] != 11400000 else {}
            return many.get(v['fileID']) or self.id_of(path)
        if isinstance(v, dict):
            keys = set(v)
            if keys == {'x', 'y'}:
                return [v['x'], v['y']]
            if keys in ({'x', 'y', 'z'}, {'x', 'y', 'z', 'w'}):
                return list(v.values())
            if keys == {'r', 'g', 'b', 'a'}:
                return '#' + ''.join(f'{max(0, min(255, round(float(v[c]) * 255))):02x}' for c in 'rgb') + ('' if v['a'] == 1 else f' {round(float(v["a"]) * 100)}%')
            if keys == {'serializedVersion', 'rgba'}:
                n = int(v['rgba'])
                return f'#{n & 255:02x}{n >> 8 & 255:02x}{n >> 16 & 255:02x}'
            if 'm_Curve' in keys:
                return curve_points(v)
            if 'm_AssetGUID' in keys:
                path = self.guids.get(v['m_AssetGUID'])
                return self.id_of(path) if path else None
            if keys == {'serializedVersion', 'm_Bits'}:
                return v['m_Bits']
            inner = self.schema.fields(v.get('(type)') or field.element, field.file) if field else {}
            return {k: self.plain(x, inner.get(k), prefer) for k, x in v.items() if k != 'serializedVersion'}
        if field and field.type == 'bool':
            return bool(v)
        if field and isinstance(v, int) and field.element not in WHOLE and field.element not in ('float', 'double', 'string'):
            known = self.schema.enum(field.element, field.file)
            if known:
                names, flags = known
                if v in names:
                    return names[v]
                if flags and v:
                    return 'all' if v == -1 else ' + '.join(n for b, n in names.items() if b and b & (b - 1) == 0 and v & b) or v
        if field and field.type == 'string' and v != '':
            return str(v)
        return v

    @functools.lru_cache(maxsize=None)
    def content(self, path, key=None):
        """The values of one asset, or of the object with this file id in it."""
        for number, found, _, fields in self.docs(path):
            if number == 114 and (key is None or found == key):
                name, script = self.script(fields)
                known = self.schema.fields(name, self.schema.file(script)) if script else {}
                return {k: self.plain(v, known.get(k)) for k, v in rename(known, fields).items()}
        return {}

    def holders(self, types):
        """For each prefab: the asset of one of these types that its components hold, so that a reference to the prefab can stand for the asset."""
        wanted = {}
        for name in types:
            for path, key, _ in self.of_type(name)[1]:
                if path.endswith('.asset'):
                    wanted[self.guid_of.get(path)] = path
        out = {}
        for path, data in self.read_all(self.files(('.prefab',))).items():
            hits = {g.decode() for g in GUID.findall(data)} & wanted.keys()
            if not hits:
                continue
            best = None
            for number, key, _, fields in self.docs(path, hits):
                for where, ref in refs_in(fields):
                    if ref.get('guid') in hits:
                        depth = (0 if number == 1001 else where.count('.') + where.count('['), len(where))
                        if best is None or depth < best[0]:
                            best = (depth, wanted[ref['guid']])
            if best:
                out[self.guid_of.get(path)] = best[1]
        return out


def head_guid(path):
    try:
        with open(path, 'rb') as f:
            return GUID.search(f.read(400))
    except OSError:
        return None


def change_at(data, path, value):
    """Sets the value at a path the way prefab variants write it: attack.damage, offers.Array.data[2].price"""
    steps = [int(x) if x.isdigit() else x[1:-len(BACKING)] if x.endswith(BACKING) else x for x in re.sub(r'\.Array\.data\[(\d+)\]', r'.\1', path).split('.')]
    if steps[-2:] == ['Array', 'size']:
        return
    at = data
    for step, after in zip(steps, steps[1:]):
        try:
            at = at[step]
        except (KeyError, IndexError, TypeError):
            return
    if isinstance(at, dict) or isinstance(at, list) and isinstance(steps[-1], int) and steps[-1] < len(at):
        at[steps[-1]] = scalar(value) if isinstance(value, str) else value


def refs_in(v, path='', share=False, never=False):
    """(field path, reference) for every reference to another file inside some fields. Unity's own fields are left out.
    With `share` also whether it stands in a row whose weight, chance or count is 0."""
    if is_ref(v):
        if v.get('guid'):
            yield (path, v, never) if share else (path, v)
    elif isinstance(v, dict):
        if share and path.endswith('[]'):
            never = never or any(x == 0 and not isinstance(x, (bool, str)) and SHARE.search(str(k)) for k, x in v.items())
        for k, x in v.items():
            if k not in ('m_Script', 'm_PrefabAsset', 'm_PrefabInstance', 'm_CorrespondingSourceObject'):
                yield from refs_in(x, f'{path}.{k}' if path else k, share, never)
    elif isinstance(v, list):
        for x in v:
            yield from refs_in(x, path + '[]', share, never)


def curve_points(v, n=40):
    """An AnimationCurve as points: the way Unity draws it between its keys."""
    keys = [k for k in v.get('m_Curve') or [] if isinstance(k, dict)]
    if len(keys) < 2:
        return [[k.get('time', 0), k.get('value', 0)] for k in keys]
    number = lambda x: float(x) if isinstance(x, (int, float)) else None
    out, start, span = [], keys[0]['time'], (keys[-1]['time'] - keys[0]['time']) or 1
    for a, b in zip(keys, keys[1:]):
        width = b['time'] - a['time']
        m0, m1 = number(a.get('outSlope')), number(b.get('inSlope'))
        steps = max(1, round(n * width / span))
        for i in range(steps):
            t = i / steps
            if m0 is None or m1 is None:  # a step: it keeps its value up to the next key
                y = a['value']
            else:
                y = (2 * t ** 3 - 3 * t ** 2 + 1) * a['value'] + (t ** 3 - 2 * t ** 2 + t) * width * m0 + (3 * t ** 2 - 2 * t ** 3) * b['value'] + (t ** 3 - t ** 2) * width * m1
            out.append([round(a['time'] + t * width, 4), round(y, 4)])
        if m0 is None or m1 is None:
            out.append([b['time'], a['value']])
    return out + [[keys[-1]['time'], keys[-1]['value']]]


# ---------------------------------------------------------------- fields across many assets

OWN = re.compile(r'm_(ObjectHideFlags|CorrespondingSourceObject|PrefabInstance|PrefabAsset|GameObject|Enabled|EditorHideFlags|Script|Name|EditorClassIdentifier)$')


def flat(values, prefix=''):
    """attack.damage: 6 for a value inside a struct; a list of structs stays one value."""
    for k, v in values.items():
        if isinstance(v, dict) and v:
            yield from flat(v, f'{prefix}{k}.')
        else:
            yield prefix + k, v


def known_field(schema, name, path, script):
    """The C# field behind a path such as attack.damage."""
    f, fields = None, schema.fields(name, schema.file(script) if script else None)
    for step in path.replace('[]', '').split('.'):
        f = fields.get(step)
        if not f:
            return None
        fields = schema.fields(f.element, f.file) if f.element not in WHOLE and f.element not in ('float', 'double', 'string') else {}
    return f


def gone(schema, name, path, script, exact=False):
    """Whether a saved value belongs to a field that its script no longer has. Unity keeps such values, but nothing reads them any more.
    `exact`: the path marks every list with [], so a value from before a field became a list, or stopped being one, counts as well."""
    near_file = schema.file(script) if script else None
    if not near_file or OWN.match(path) or path.startswith('managedReferences[') or not schema.whole(name, near_file):  # an instance names a [SerializeReference] by its number
        return False
    fields = schema.fields(name, near_file)
    for step in path.split('.'):
        f = fields.get(step.replace('[]', ''))
        if f is None or exact and f.many != step.endswith('[]'):
            return True
        if f.element in WHOLE or f.element in ('float', 'double', 'string') or not schema.whole(f.element, f.file):
            return False
        fields = schema.fields(f.element, f.file)
    return False


def dig(values, path):
    """The value at attack.damage, price.y, or offers[].item (a list of them)."""
    step, _, rest = path.partition('.')
    many = step.endswith('[]')
    step = step.removesuffix('[]')
    if isinstance(values, list):
        v = values['xyzw'.index(step)] if step in 'xyzw' and len(step) == 1 and len(values) > 'xyzw'.index(step) else None
    else:
        v = values.get(step) if isinstance(values, dict) else None
    if many:
        return [dig(x, rest) if rest else x for x in v] if isinstance(v, list) else []
    return dig(v, rest) if rest and v is not None else v


def rename(fields, saved):
    """Values that are still saved under the old name of a renamed field."""
    for f in fields.values():
        if f.old and f.old in saved and f.name not in saved:
            saved[f.name] = saved.pop(f.old)
    return saved


def short(v, room=60):
    s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
    return s if len(s) <= room else s[:room - 1] + '…'


def spread(values, field):
    """What a field holds across all assets, in a few words."""
    known = [v for v in values if v not in (None, '', [])]
    if not known:
        return 'empty in all'
    if all(isinstance(v, bool) for v in known):
        return f'yes {sum(known)}, no {len(known) - sum(known)}'
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in known):
        zero = sum(v == 0 for v in known)
        return f'{min(known):g} to {max(known):g}' + (f' ({zero} {"is" if zero == 1 else "are"} 0)' if zero and max(known) else '')
    if all(isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) for x in v) for v in known) and not (field and field.many):
        filled = [v for v in known if v != [0, 0]]
        return (f'{short(min(filled))} to {short(max(filled))}' if filled else '[0, 0]') + (f' ({len(known) - len(filled)} are [0, 0])' if filled and len(filled) < len(known) else '')
    if all(isinstance(v, list) for v in known):
        sizes = [len(v) for v in known]
        return (f'{sizes[0]} rows' if len(known) == 1 else f'lists of {min(sizes)} to {max(sizes)}') + (f', e.g. {short(known[0][0], 110)}' if known[0] else '')
    seen = collections.Counter(short(v) for v in known)
    if len(seen) <= 9:
        return ', '.join(f'{v} {n}' for v, n in seen.most_common())
    return f'{len(seen)} different, e.g. ' + ', '.join(f'"{v}"' for v in list(seen)[:3])


def digest_type(u, name, script, rows, args):
    schema = u.schema
    fields = schema.fields(name, schema.file(script))
    values = [dict(flat({k: u.plain(v, fields.get(k)) for k, v in rename(fields, saved).items() if not OWN.match(k)})) for _, _, saved in rows]
    folders = collections.Counter(p.rsplit('/', 1)[0] for p, _, _ in rows)
    prefabs = sum(p.endswith('.prefab') for p, _, _ in rows)
    print(f'# {name}: {count(len(rows) - prefabs, "asset")}' + (f' and {count(prefabs, "prefab")} with this component' if prefabs else ''))
    print('in ' + ', '.join(f'{f} ({n})' for f, n in folders.most_common(6)) + (f' and {len(folders) - 6} more folders' if len(folders) > 6 else ''))
    part = next(iter(schema.parts(name, schema.file(script))), None)
    print(f'script: {script}' + (f'\n{sentence(part.doc, 300)}' if part and part.doc else ''))
    if not rows:
        print('No asset and no prefab holds it. It may only be made in code, or lie in a scene.')
        return
    print('names: ' + ', '.join(sorted(u.id_of(p) for p, _, _ in rows)[:60]) + (', …' if len(rows) > 60 else ''))
    listed, same, space, old = list(dict.fromkeys(k for v in values for k in v)), [], [], []
    wanted = [p for p in listed if asked_for(args, p, known_field(schema, name, p, script))]
    print(('\n## Fields: what they hold in all of them' if len(rows) > 1 else '\n## Values')
          + (f' ({len(wanted)} of {len(listed)} fit --match)' if len(wanted) < len(listed) else f' ({len(listed)} fields; --match "<word>,<word>" shows only some)' if len(listed) > 60 else ''))
    typed, header = [p.removesuffix('.(type)') for p in listed if p.endswith('(type)')], ''
    for path in wanted:
        f = known_field(schema, name, path, script)
        have = [v.get(path) for v in values]
        if not f and not any(path.startswith(t) for t in typed) and gone(schema, name, path, script):
            old.append(path)
            continue
        if len(rows) > 1 and f and f.element in SPACE:
            space.append(path)
            continue
        first = json.dumps(have[0], sort_keys=True)
        if len(rows) > 3 and all(json.dumps(x, sort_keys=True) == first for x in have):
            same.append(f'{path}={short(have[0], 24)}')
            continue
        if f and '.' not in path and f.header != header:
            header = f.header
            print(f'[{header}]' if header else '')
        inside = next((x[0] for x in have if isinstance(x, list) and x and isinstance(x[0], dict)), None)  # a list of rows, such as the offers of a shop
        said = spread(have, f) if len(rows) > 1 or inside else short(have[0], 400)
        if inside:
            said += f'. Its rows hold {", ".join(k for k, _ in flat(inside))}: get them with --rows {path}'
        print(f'- {path}' + (f' ({f.type}{", " + f.unit if f.unit else ""})' if f else '') + f': {said}' + (' — ' + clip(re.sub(r'\s+', ' ', f.tip), 240) if f and f.tip else ''))
    if old:
        print('- saved, but the script has no such field any more, so Unity ignores it: ' + ', '.join(old))
    if same:
        print('- the same in all: ' + ', '.join(same))
    if space:
        print('- places, shapes and curves: ' + ', '.join(space))
    if not args.match:
        print_users(u, name, rows)


def asked_for(args, path, field):
    """Whether --match names this field, its heading or something in its tooltip."""
    words = [w.strip().lower() for w in ','.join(args.match or []).split(',') if w.strip()]
    said = ' '.join([path, *([field.header, field.tip] if field else [])]).lower()
    return not words or any(w in said for w in words)


def changed_in(u, instance):
    """((file, object, field), reference) of every value that a prefab instance changes in its prefab."""
    for c in (instance.get('m_Modification') or {}).get('m_Modifications') or []:
        on, where = c.get('target') or {}, re.sub(r'\.Array\.data\[\d+\]', '[]', str(c.get('propertyPath')))
        yield (*u.inside(u.guids.get(on.get('guid')) or '').get(on.get('fileID'), (0, '', 0))[1:], where), c.get('objectReference') or {}


def overrides(u, instance):
    """What a prefab instance refers to: its source, and the references that it changes, as refs_in tells them."""
    yield 'm_SourcePrefab', instance.get('m_SourcePrefab') or {}, False
    for (_, _, where), ref in changed_in(u, instance):
        if ref.get('guid'):
            yield where, ref, False


SHARE = re.compile(r'(weight|chance|probability|odds|share|percent|permille)$', re.I)


def print_users(u, name, rows):
    """Which other assets point at these, directly or through the prefab that holds one: there are the prices, chances and recipes.
    Then what nothing really uses: a catalog that lists them all, a leftover field and a chance of 0 don't count. A prefab counts
    once something holds it: nobody finds what lies in a chest that stands nowhere."""
    assets = {u.guid_of.get(p): p for p, _, _ in rows}
    through = {}
    for path, data in u.read_all(u.files(('.prefab',))).items():
        hits = {g.decode() for g in GUID.findall(data)} & assets.keys()
        if hits and path not in assets.values():
            through[u.guid_of.get(path)] = hits
    wanted = assets.keys() | through.keys()
    found, inside = {}, {}

    @functools.lru_cache(None)
    def spots(prefab):
        """{thing: every (file, object, field) of a prefab that names it}"""
        out, path = {}, u.guids[prefab]
        for number, key, _, fields in u.docs(path, assets):
            for at, ref in changed_in(u, fields) if number == 1001 else (((path, key, where), ref) for where, ref in refs_in(fields)):
                out.setdefault(ref.get('guid'), set()).add(at)
        return out

    def left_in(prefab, instance):
        """What the prefab still brings along where it is placed: an enemy that gets another reward there does not drop its usual one."""
        new = {at for at, _ in changed_in(u, instance) if '[]' not in at[2]}
        return {g for g in through[prefab] if not spots(prefab).get(g) or spots(prefab)[g] - new}

    for path, data in u.read_all(u.files()).items():
        me = u.guid_of.get(path)
        if not {g.decode() for g in GUID.findall(data)} & wanted - {me}:
            continue
        for number, _, _, fields in u.docs(path, wanted):
            if number not in (114, 1001):
                continue
            holder, script = u.script(fields) if number == 114 else ('prefab instances', None)
            for where, ref, never in refs_in(fields, share=True) if number == 114 else overrides(u, fields):
                g, placed = ref.get('guid'), where == 'm_SourcePrefab'
                if g not in wanted or g == me or path in assets.values() and through.get(g, {g}) == {me}:
                    continue  # an item and the prefab that carries it name each other; that hands it to nobody
                if me in through and g in assets:
                    inside.setdefault(g, set()).add((holder, where, path))
                things = left_in(g, fields) if placed and g in through else through.get(g) or {g}
                if not things or me in through and len(through[me]) == 1 and '[]' not in where and not placed:
                    continue  # the prefab that carries it. A list or several of them are something else: what a chest holds, what a manager knows
                row = found.setdefault((holder, where, 'prefab' if g in through else ''), {'things': set(), 'never': set(), 'in': collections.Counter(), 'script': script, 'carried': True})
                row['carried'] &= me in through and not placed
                row['never' if never else 'things'] |= things
                row['in'][path] += 1
    if not found:
        return
    label = lambda row: ', in ' + ', '.join(u.id_of(p) for p, _ in row['in'].most_common(5)) + (f' and {len(row["in"]) - 5} more' if len(row['in']) > 5 else '')
    print(f'\n## Where they are used ("through the prefab": the field holds a prefab; --as {name} turns it into the {name} it carries)')
    names = lambda ids, most=24: ', '.join(sorted(u.id_of(assets[g]) for g in ids)[:most]) + (f' and {len(ids) - most} more' if len(ids) > most else '')
    used, held, lists, stale, idle_fields = set(), set(), [], {}, set()
    times = collections.Counter(g for row in found.values() for g in row['things'] | row['never'])
    for (holder, where, via), row in sorted(found.items(), key=lambda r: -len(r[1]['things'] | r[1]['never'])):
        row['things'] -= set() if row['things'] else row['never']
        row['never'] -= row['things']
        n = len(row['things'] | row['never'])
        old = bool(row['script']) and gone(u.schema, holder, where, row['script'], exact=True)
        lists_all = len(assets) > 7 and n >= .9 * len(assets) and where.endswith('[]')  # nothing but names: a register, no shop
        if old:
            stale.update({g: f'{holder}.{where}' for g in row['things'] | row['never']})
        elif lists_all:
            lists.append(f'{holder}.{where}')
        elif row['carried']:
            held |= row['things']
        else:
            used |= row['things']
        if old or lists_all:
            idle_fields.add((holder, where))
        row['line'] = f'- {holder}.{where}: {n} of them' + (' through the prefab' if via else '') + (f' ({len(row["never"])} with a share of 0: {names(row["never"], 6)})' if row['never'] else '') + label(row) + alone_in(row, times, names, n) + (' (a leftover: the script has no such field any more)' if old else ' (a list of nearly everything)' if lists_all else '')
    shown = sorted(found.values(), key=lambda r: -len(r['things'] | r['never']))
    alive, left = ([r for r in shown if ('a leftover' in r['line']) is old] for old in (False, True))
    print('\n'.join([row['line'] for row in alive[:24]] + ([f'- and {len(alive) - 24} more fields that name one or two'] if len(alive) > 24 else []) + [row['line'] for row in left[:5]]
                    + ([f'- and {len(left) - 5} more leftover fields: ' + ', '.join(r['line'][2:].split(':')[0] for r in left[5:17]) + (' …' if len(left) > 17 else '')] if len(left) > 5 else [])))
    zero = {g for r in found.values() for g in r['never']}
    idle = assets.keys() - used
    alone, never = idle - zero, idle & zero
    if len(alone - held) > .6 * len(assets):
        print(f'- nothing else names {len(alone - held)} of the {len(assets)}. Most likely code hands them out by name or number.')
        return

    def listed(things):
        """Their names, each with the prefabs that name it."""
        rows = []
        for g in things:
            me, prefabs = u.id_of(assets[g]), sorted({u.id_of(p) for holder, where, p in inside.get(g, ()) if (holder, where) not in idle_fields})
            rows.append(me + (f' (in the prefab{"s" * (len(prefabs) > 1)} {", ".join(prefabs[:3])}{" …" if len(prefabs) > 3 else ""})' if prefabs and prefabs != [me] else ''))
        return ', '.join(sorted(rows)[:60]) + (f' and {len(rows) - 60} more' if len(rows) > 60 else '')

    lost, boxed = alone - held, alone & held
    if lost:
        old, text = [g for g in lost if g in stale], listed(lost)
        print(f'\n## Nothing seems to hand these out ({len(lost)})\n{text}\n' + ('Nothing places a prefab in brackets as it is. ' if '(in the prefab' in text else '') + (f'They are only named by {" and ".join(lists)}, which lists nearly everything. ' if lists else '')
              + (f'{names(old)} {"stands" if len(old) == 1 else "stand"} in a leftover field ({", ".join(sorted({stale[g] for g in old}))}). ' if old else '') + 'Code may still make them by name or number, so search for a name before you call it unobtainable.')
    if boxed:
        print(f'\n## Only in prefabs that nothing seems to place ({len(boxed)})\n{listed(boxed)}\nNo asset or scene that was read holds these prefabs, or it puts something else there. A scene may be missing here, and code may load a prefab, so look for its name before you call a thing unobtainable.')
    if len(assets) > 3 and any('nothing else names' in row['line'] for row in shown):
        print('\nTo name a thing is not to hand it out: the move of a tool, a sound or a picture names it too. So look at the fields above that say "nothing else names".')
    if never:
        print(f'\n## Named only with a share of 0 ({len(never)})\n{names(never, 60)}\nLook whether the shares come from somewhere else: a second list in the same order, or numbers typed into the code.')


def alone_in(row, times, names, n):
    """Which of its things no other field names."""
    only = [g for g in row['things'] if times[g] == 1]
    return '' if not only else ' (nothing else names them)' if len(only) == n else f' (nothing else names {names(only) if len(only) < 7 else f"{len(only)} of them"})'


# ---------------------------------------------------------------- the commands

NAMES, TEXTS = ('displayName', 'title', 'itemName', 'fullName', 'label', 'name', 'Name', 'Title', 'DisplayName'), ('description', 'desc', 'summary', 'flavour', 'flavor', 'info', 'Description', 'text')


def choose_fields(u, name, script, values):
    """What a person would want to see first: the name, the picture, the text, and every simple value that differs."""
    picked, rest, left = {}, [], []
    for path in sorted(dict.fromkeys(k for v in values for k in v), key=lambda p: p.count('.')):  # what stands at the top says more about the thing than what lies inside a part of it
        f, have = known_field(u.schema, name, path, script), [v.get(path) for v in values]
        known = [x for x in have if x not in (None, '', [])]
        last = path.rsplit('.', 1)[-1].lstrip('_').removeprefix('m_')
        if not known:
            continue
        if last in NAMES and 'name' not in picked and all(isinstance(x, str) for x in known) and ('.' not in path or len(set(known)) > .8 * len(have)):
            picked['name'] = path
        elif last in TEXTS and 'text' not in picked and all(isinstance(x, str) for x in known):
            picked['text'] = path
        elif 'icon' not in picked and f and f.element in ('Sprite', 'Texture2D', 'Texture') and re.search(r'icon|picture|portrait|sprite|image|thumb', last, re.I):
            picked['icon'] = path
        elif f and (f.element in SPACE or f.many) or any(isinstance(x, list) and (len(x) != 2 or not all(isinstance(y, (int, float)) for y in x)) for x in known):
            left.append(path)
        elif len({json.dumps(x) for x in have}) > 1:
            rest.append(path + ('?' if sum(map(blank, have)) > len(have) / 2 else ''))
    return {**picked, **{plain_name(path): path for path in rest}}, left


def plain_name(path):
    """_price? → price"""
    return '.'.join(x.lstrip('_').removeprefix('m_') for x in path.rstrip('?').replace('[]', '').split('.'))


def blank(v):
    return v in (None, '', 0, False, 'None', 'none', []) or isinstance(v, list) and all(x == 0 for x in v)


def export(u, name, script, rows, args):
    """Writes the assets, or the rows of a list inside them, as a set."""
    schema, prefer = u.schema, u.holders(args.as_type) if args.as_type else None
    fields = schema.fields(name, schema.file(script))
    prefer = {g: p for g, p in prefer.items()} if prefer else None
    entries, notes, raw = [], [], {}  # raw: the same entries as Unity saved them, with their references
    for path, key, saved in rows:
        plain = {k: u.plain(v, fields.get(k), prefer) for k, v in rename(fields, saved).items() if not OWN.match(k)}
        ident = u.id_of(path) if path.endswith('.prefab') or key == 11400000 or len([1 for p, _, _ in rows if p == path]) == 1 else str(saved.get('m_Name') or f'{u.id_of(path)} {key}')
        if args.rows:
            listed = dig(plain, args.rows)
            if not isinstance(listed, list):
                die(f'"{args.rows}" is not a list in {name}.' + near(args.rows, [k for k, v in plain.items() if isinstance(v, list)]))
            more = [(f'{ident} {i + 1}' if len(rows) > 1 else str(i + 1), row if isinstance(row, dict) else {'value': row}, path, ident) for i, row in enumerate(listed)]
            raw.update({id(e[1]): x for e, x in zip(more, dig(saved, args.rows) or [])})
            entries += more
        else:
            entries.append((ident, plain, path, None))
            raw[id(plain)] = saved
    asked = [x.strip() for x in ','.join(args.fields or []).split(',') if x.strip()]
    if asked:
        wanted = {}
        for a in asked:
            out, sign, path = a.partition('=')
            path = path.strip() if sign else out.strip()
            wanted[out.strip().rstrip('?') if sign else plain_name(path)] = path
    elif args.rows:
        wanted = {k: k for _, row, _, _ in entries for k in row}
    else:
        wanted, left = choose_fields(u, name, script, [dict(flat(plain)) for _, plain, _, _ in entries])
        print('Fields chosen without --fields: ' + ', '.join(p if k == p.rstrip('?') else f'{k}={p}' for k, p in wanted.items()))
        if left:
            print('Not taken, because they are lists, places or curves: ' + ', '.join(left[:30]) + (' …' if len(left) > 30 else '') + '. Name them with --fields if the page needs them.')
    known = sorted({k for _, plain, _, _ in entries for k, _ in flat(plain)})
    things, links, labels, broken = [], [], {}, []
    base = Path(os.path.commonpath([p.rsplit('/', 1)[0] for _, _, p, _ in entries])).as_posix() if entries else ''
    folders = {p.rsplit('/', 1)[0] for _, _, p, _ in entries}
    optional = {out for out, path in wanted.items() if path.endswith('?')}
    wanted = {out: path.rstrip('?') for out, path in wanted.items()}
    far = {}  # values that lie in what a field refers to
    for out, path in wanted.items():
        full = f'{args.rows}.{path}' if args.rows else path
        f = known_field(schema, name, re.sub(r'\.[xyzw]$', '', full), script)
        if '.' in path:
            for _, plain, _, _ in entries:
                hit = reached(u, raw.get(id(plain)), path, prefer) if dig(plain, path) is None else None
                if hit is not None:
                    far[(id(plain), path)] = hit
        if entries and all(dig(plain, path) is None for _, plain, _, _ in entries) and path.split('.')[0].removesuffix('[]') not in {k.split('.')[0] for k in known}:
            die(f'{name}{"." + args.rows + "[]" if args.rows else ""} has no field "{path}".' + near(path, known))
        if f and out not in ('id', 'name', 'icon', 'image', 'text', 'kind', 'group', 'needs', 'unlocks', 'stage', 'parent'):
            labels[out] = {'label': words_of(out), **({'unit': f.unit} if f.unit else {}), **({'text': clip(re.sub(r'\s+', ' ', f.tip), 300)} if f.tip and args.tips else {})}
    for ident, plain, path, owner in entries:
        thing = {'id': ident}
        for out, inner in wanted.items():
            v = far.get((id(plain), inner), dig(plain, inner))
            if v in (None, '') or v == [] and out in ('needs', 'unlocks') or out in optional and blank(v):
                continue
            if out in ('icon', 'image') and v in ('built-in', 'missing'):
                continue
            if 'missing' in (v if isinstance(v, list) else [v]):
                broken.append(f'{ident} ({out})')
                if out in ('needs', 'unlocks', 'parent'):
                    v = [x for x in v if x != 'missing'] if isinstance(v, list) else None
                    if not v:
                        continue
            thing[out] = v
        if owner and len(rows) > 1:
            thing.setdefault('group', owner)
        elif 'group' not in wanted and len(folders) > 1:
            thing['group'] = path.rsplit('/', 1)[0][len(base):].strip('/') or Path(base).name
        thing['id'] = str(thing['id'])
        if 'id' not in wanted:
            thing.setdefault('name', spaced(ident.rsplit('/', 1)[-1]))
            thing['asset'] = path
        things.append(thing)
    if args.rows and 'id' in wanted:  # one thing in several rows of the list
        times, once, differ = collections.Counter(t['id'] for t in things), {}, set()
        for t in things:
            known = once.setdefault(t['id'], t)
            differ |= {k for k in t if k in known and known[k] != t[k]}
            known.update({k: v for k, v in t.items() if k not in known})
        if len(once) < len(things):
            field = next(k for k in ('count', 'rows', 'timesInList') if k not in wanted)
            for t in once.values():
                t[field] = times[t['id']]
            labels[field] = {'label': f'Times in {words_of(args.rows).lower()}'}
            notes.append(f'{count(len(things), "row")} for {count(len(once), "thing")}: "{field}" says how many rows each has' + (f'. The rows differ in {", ".join(sorted(differ))}; the first one counts' if differ else ''))
        things = list(once.values())
    first = collections.Counter(str(t.get('name', '')).split(' ')[0].lower() for t in things)
    if first and first.most_common(1)[0][0] in ('the', 'a', 'an') and first.most_common(1)[0][1] > len(things) * .6:
        for t in things:  # "the alarm clock" → "Alarm clock"
            name = re.sub(r'^(the|an?) ', '', str(t['name']), flags=re.I)
            t['name'] = name[:1].upper() + name[1:]
    for rule in args.link or []:
        kind, _, path = rule.partition('=')
        for ident, plain, _, _ in entries:
            v = dig(plain, path)
            links += [{'from': ident, 'to': x, 'kind': kind} for x in (v if isinstance(v, list) else [v]) if x and x not in ('missing', 'built-in')]
    save_set(args.out, {'things': things, 'links': links, 'fields': labels})
    if args.rows and 'id' not in wanted:
        notes.append(f'the rows have numbers as ids. If a row stands for a thing of another set, name that field as the id: --fields "id=<field>,…"')
    for t in things[:3] if args.out else ():
        print('  ' + short({k: v for k, v in t.items() if k != 'asset'}, 260))
    if broken:
        notes.append(f'{count(len(broken), "reference")} to something that was deleted: ' + ', '.join(broken[:8]) + (' …' if len(broken) > 8 else ''))
    empty = [out for out in wanted if not any(out in t for t in things)]
    if empty:
        notes.append('nothing is filled in for: ' + ', '.join(empty))
    ids = collections.Counter(t['id'] for t in things)
    twice = [i for i, n in ids.items() if n > 1]
    left = [f'{out} ({path})' for out, path in wanted.items() if not any(k[1] == path for k in far) and gone(schema, name, f'{args.rows}.{path}' if args.rows else path, script)]
    if left:
        notes.append('the script no longer has these fields, so Unity ignores their values: ' + ', '.join(left))
    if twice:
        notes.append(f'{count(len(twice), "id")} appear more than once and become one thing: ' + ', '.join(twice[:6]))
    for n in notes:
        print('note: ' + n)


def reached(u, saved, path, prefer):
    """The value at item.displayName where "item" points at another asset: the one there."""
    steps = path.split('.')
    for n in range(1, len(steps)):
        ref = dig(saved, '.'.join(steps[:n])) if isinstance(saved, dict) else None
        if is_ref(ref):
            file = u.target(ref)
            other = prefer.get(u.guid_of.get(file)) if prefer and file else None
            return dig(u.content(other or file, None if other else ref.get('fileID')), '.'.join(steps[n:])) if (other or file or '').endswith(('.asset', '.prefab')) else None
    return None


def words_of(name):
    """maxHP → Max HP, openAtNight → Open at night"""
    s = re.sub(r'([a-z0-9])([A-Z])|([A-Z])(?=[A-Z][a-z])', lambda m: f'{m.group(1)} {m.group(2)}' if m.group(1) else m.group(3) + ' ', name.replace('_', ' ').replace('.', ' '))
    s = ' '.join(w if w.isupper() else w.lower() for w in s.split())
    return s[:1].upper() + s[1:]


def spaced(name):
    """WateringCan → Watering Can"""
    return re.sub(r'(?<=[a-z])(?=[A-Z])|(?<=[A-Za-z])(?=\d)|_', ' ', name).replace('  ', ' ').strip()


def save(out, parts):
    """Writes a file with one entry of a list per line, which is easy to read and to compare."""
    if not out:
        for part in ('things', 'views'):
            for x in (parts.get(part) or [])[:14]:
                print('  ' + short({k: v for k, v in x.items() if k != 'asset'}, 260))
        return None
    path = Path(out).expanduser().resolve()
    if path.suffix != '.json':
        die('--out is the file to write, for example <report folder>/items.json')
    rows = lambda listed: ',\n'.join('  ' + json.dumps(x, ensure_ascii=False) for x in listed)
    write_text(path, '{\n' + ',\n'.join(f'"{k}": [\n{rows(v)}\n]' if isinstance(v, list) and k != 'made' else f'"{k}": {json.dumps(v, ensure_ascii=False)}' for k, v in {**parts, 'made': this_command(path)}.items() if v) + '\n}\n')
    return path.as_posix()


NOT_SAVED = 'Nothing was written. Add --out <report folder>/<name>.json to keep '


def save_set(out, data):
    path = save(out, data)
    said = count(len(data.get('things', [])), 'thing') + (f' and {count(len(data["links"]), "link")}' if data.get('links') else '')
    print(f'Saved {said} in {path}' if path else f'{NOT_SAVED}{said}.')


def save_views(out, views):
    path = save(out, {'views': views})
    print(f'Saved {count(len(views), "ready view")} in {path}. A chapter takes them by the name of the file: "views": ["{Path(path).name}"]' if path else f'{NOT_SAVED}{count(len(views), "ready view")}.')


def overview(u, args):
    """Which kinds of content a project has: the list to choose from."""
    listed = u.files(HOLDS_SCRIPTS, args.folder)
    raw = u.read_all(listed)
    head = re.compile(rb'^--- !u!114 &[^\n]*\n(?:[^\n]*\n){1,12}?  m_Script: \{[^}]*guid: ([0-9a-f]{32})', re.M)
    assets, parts = {}, {}
    for path, data in raw.items():
        for g in head.findall(data)[:1 if path.endswith('.asset') else None]:
            (assets if path.endswith('.asset') else parts).setdefault(g.decode(), collections.Counter())[path] += 1
    own = lambda g: u.guids.get(g, '').endswith('.cs') and not any(under(u.guids[g], e) for e in u.exclude)
    kinds = collections.Counter(Path(p).suffix for p in listed)
    print(f'# Content of {u.root.name}: ' + ', '.join(f'{n} {k}' for k, n in kinds.most_common()))
    print('\n## ScriptableObjects, by type')
    mine = sorted((g for g in assets if own(g)), key=lambda g: (-len(assets[g]), u.guids[g]))
    for g in [g for g in mine if len(assets[g]) > 1]:
        paths = list(assets[g])
        folder = Path(os.path.commonpath([p.rsplit('/', 1)[0] for p in paths])).as_posix()
        print(f'- {Path(u.guids[g]).stem}: {len(paths)} in {folder}, e.g. ' + ', '.join(Path(p).stem for p in sorted(paths)[:5]))
    single = [g for g in mine if len(assets[g]) == 1]
    if single:
        print(f'- one asset each ({len(single)}; settings and tables): ' + ', '.join(Path(u.guids[g]).stem for g in single))
    counted = sorted((g for g in parts if own(g)), key=lambda g: (-len(parts[g]), u.guids[g]))
    if counted:
        print('\n## Own components on prefabs and in scenes (how many files have one)')
        print('- ' + ', '.join(f'{Path(u.guids[g]).stem} {len(parts[g])}' for g in counted[:70]) + (f' and {len(counted) - 70} more' if len(counted) > 70 else ''))
    tables = [p for p in u.files(('.json', '.csv', '.tsv')) if under(p, args.folder or 'Assets') and (u.root / p).stat().st_size > 60]
    if tables:
        print('\n## Data files a set can read as they are\n- ' + ', '.join(tables[:14]) + (f' and {len(tables) - 14} more' if len(tables) > 14 else ''))
    print('\nNext: unity --type <name> shows its fields, what they hold, and who points at them.')


def one_file(u, path):
    """A file by its path, or by its name alone."""
    path = path.replace('\\', '/')
    if (u.root / path).is_file():
        return path
    hits = [p for p in u.guid_of if p.endswith('/' + path)] or [p for p in u.guid_of if Path(p).stem == path and p.endswith(TEXT_FILES)]
    if len(hits) != 1:
        die(f'no file {path}' if not hits else 'several files match: ' + ', '.join(hits[:8]))
    return hits[0]


def curves_in_words(plain, saved):
    """The curves among the fields of an object, in words: their keys tell more than the points along the line."""
    if isinstance(saved, dict) and 'm_Curve' in saved:
        keys = [k for k in saved['m_Curve'] or [] if isinstance(k, dict)]
        said = [f'{k.get("value", 0):g} at {k.get("time", 0):g}' for k in keys if all(isinstance(k.get(x, 0), (int, float)) for x in ('value', 'time'))]
        return ', '.join(said[:5]) + (f' … ({len(said)} keys)' if len(said) > 5 else '') if said else None
    if isinstance(saved, dict) and isinstance(plain, dict):
        return {k: curves_in_words(v, saved.get(k)) for k, v in plain.items()}
    return plain


def lines_of(path, v):
    """A value as lines to read: a struct one line for each of its fields, a list of rows one for each row."""
    if isinstance(v, dict) and v:
        for k, x in v.items():
            yield from lines_of(f'{path}.{k}', x)
    elif isinstance(v, list) and len(v) > 1 and any(isinstance(x, dict) for x in v):
        yield path, f'{path}: {len(v)} rows'
        for i, x in enumerate(v):
            yield path, f'  {i + 1}. ' + (', '.join(f'{k} {short(y, 60)}' for k, y in flat(x)) if isinstance(x, dict) else short(x, 200))
    else:
        yield path, f'{path}: {short(v, 600)}'


def show(u, path, args):
    """One file in readable form."""
    path = one_file(u, path)
    docs = list(u.docs(path))
    if not docs:
        die(f'{path} is not one of Unity\'s text files')
    if args.out:
        to, found = Path(args.out).expanduser().resolve(), {}
        if to.suffix != '.json':
            die('--out is the file to write, for example <report folder>/data/settings.json')
        for number, _, kind, fields in docs:
            name, script = u.script(fields) if number == 114 else (kind, None)
            if number not in (1, 4, 224) and (script or path.endswith('.asset')):
                known = u.schema.fields(name, u.schema.file(script)) if script else {}
                key = name if name not in found else f'{name} {sum(k.split(" ")[0] == name for k in found) + 1}'
                found[key] = {k: u.plain(v, known.get(k)) for k, v in rename(known, fields).items() if not OWN.match(k) and asked_for(args, k, known.get(k))}
        write_json(to, {'asset': path, 'values': next(iter(found.values())) if len(found) == 1 else found, 'made': this_command(to)})
        print(f'Saved {count(sum(map(len, found.values())), "field")} of {", ".join(found)} in {to.as_posix()}, under "values"')
        return
    objects_ = {key: f.get('m_Name') for n, key, _, f in docs if n == 1}
    room, hidden, told = [600], 0, []
    for number, _, kind, fields in docs:
        if number in (1, 4, 224):
            continue
        name, script = u.script(fields) if number == 114 else (kind, None)
        known = u.schema.fields(name, u.schema.file(script)) if script else {}
        on = objects_.get((fields.get('m_GameObject') or {}).get('fileID'))
        out = []
        for k, v in rename(known, fields).items():
            if not OWN.match(k):
                for where, line in lines_of(k, curves_in_words(u.plain(v, known.get(k)), v)):
                    f = known_field(u.schema, name, where, script) if script else None
                    if not asked_for(args, where, f):
                        hidden += 1
                    else:
                        out.append(line + (f' {f.unit}' if f and f.unit and re.fullmatch(r'.*: -?[\d.]+', line) else '') + (' (a leftover: the script has no such field any more)' if script and not f and '(type)' not in str(v) and gone(u.schema, name, where, script) else ''))
        if out or not args.match:
            told += [f'\n## {name}' + (f' on "{on}"' if on else ''), *out[:max(0, room[0])]]
            hidden += max(0, len(out) - max(0, room[0]))
            room[0] -= len(out)
    print(f'# {path}' + (f' ({len(told)} lines; --match "<word>,<word>" shows only some)' if len(told) > 80 and not args.match else ''))
    print('\n'.join(told))
    if hidden:
        print(f'\n({count(hidden, "line")} not shown' + ('' if args.match else '; --match "<word>,<word>" picks the ones you want') + ')')


def tree(u, args):
    """The objects of a prefab or scene with their components, as things with a parent, in the order of Unity's own window."""
    path = args.tree.replace('\\', '/')
    docs = {key: (number, kind, f) for number, key, kind, f in u.docs(path)}
    if not docs:
        die(f'{path} is not a prefab or a scene in Unity\'s text form')
    body = {f['m_GameObject']['fileID']: key for key, (n, _, f) in docs.items() if n in (4, 224) and is_ref(f.get('m_GameObject'))}

    def holder(ref):
        """The object that a transform belongs to; one inside a nested prefab counts as that prefab."""
        f = docs.get((ref or {}).get('fileID'), (0, '', {}))[2]
        key = (f.get('m_GameObject') or {}).get('fileID') or (f.get('m_PrefabInstance') or {}).get('fileID')
        return str(key) if key else None
    things, order = {}, {}
    for key, (number, _, f) in docs.items():
        if number == 1 and key in body:
            place = docs[body[key]][2]
            own = [docs.get((c.get('component') or {}).get('fileID')) for c in f.get('m_Component') or []]
            named = [(*u.script(c[2]), True) if c[0] == 114 else (CLASSES.get(c[0], c[1]), None, False) for c in own if c and c[0] not in (4, 224, 222)]
            names = [n for n, _, _ in named]
            kind = 'script' if any(source for _, source, _ in named) else 'drawn' if {'MeshRenderer', 'SkinnedMeshRenderer', 'SpriteRenderer', 'ParticleSystem', 'Canvas'} & set(names) else 'collider' if any('Collider' in n for n in names) else 'object'
            things[str(key)] = {'id': str(key), 'name': str(f.get('m_Name')), 'kind': kind if f.get('m_IsActive', 1) else 'switched off', 'components': names, 'parent': holder(place.get('m_Father'))}
            order[str(key)] = [holder(c) for c in place.get('m_Children') or []]
        elif number == 1001:
            source, change = u.target(f.get('m_SourcePrefab') or {}) or '', f.get('m_Modification') or {}
            changes = change.get('m_Modifications') or []
            name = next((c.get('value') for c in changes if c.get('propertyPath') == 'm_Name'), None) or Path(source).stem
            things[str(key)] = {'id': str(key), 'name': str(name), 'kind': 'prefab', 'prefab': source, 'changes': len(changes), 'parent': holder(change.get('m_TransformParent'))}
    for t in things.values():
        if t['parent'] not in things:
            del t['parent']
    children, listed = collections.defaultdict(list), []
    for key, t in things.items():
        children[t.get('parent')].append(key)

    def walk(keys, up):
        rank = {k: i for i, k in enumerate(order.get(up, []))}
        for k in sorted(keys, key=lambda k: rank.get(k, 1e9)):
            listed.append(things[k])
            walk(children[k], k)
    walk(children[None], None)
    save_set(args.out, {'things': listed, 'fields': {'components': {'label': 'Components'}, 'prefab': {'label': 'Prefab'}, 'changes': {'label': 'Values changed here'}}})
    print(f"Tops: {', '.join(things[k]['name'] for k in children[None][:8])}. Draw it with {{\"view\": \"tree\", \"of\": \"<set>\", \"show\": \"components\"}}")


MODES = {1: '{0}', 2: 'not {0}', 3: '{0} > {1:g}', 4: '{0} < {1:g}', 6: '{0} = {1:g}', 7: '{0} ≠ {1:g}'}


def animator(u, args):
    """The states and transitions of an animator controller, as ready diagrams: one per layer."""
    docs = {key: (number, f) for number, key, _, f in u.docs(args.animator.replace('\\', '/'))}
    control = next((f for n, f in docs.values() if n == 91), None)
    if not control:
        die(f'{args.animator} is not an animator controller')
    views = []
    for layer in control.get('m_AnimatorLayers') or []:
        nodes, edges, groups = [], [], []

        def arrows(refs, start):
            for r in refs or []:
                t = docs.get(r.get('fileID'), (0, {}))[1]
                goal = (t.get('m_DstState') or {}).get('fileID') or (t.get('m_DstStateMachine') or {}).get('fileID')
                said = [MODES.get(c.get('m_ConditionMode'), '{0}').format(c.get('m_ConditionEvent'), float(c.get('m_EventTreshold') or 0)) for c in t.get('m_Conditions') or []]
                if t.get('m_HasExitTime') and not said:
                    said = ['when it ends' if (t.get('m_ExitTime') or 0) > .5 else f'after {t.get("m_ExitTime") or 0:g} of it']
                if goal or t.get('m_IsExit'):
                    edges.append({'from': start, 'to': str(goal) if goal else 'exit', **({'text': ' and '.join(said)} if said else {}), **({'dash': True} if t.get('m_Mute') else {})})
                    if not goal and not any(n['id'] == 'exit' for n in nodes):
                        nodes.append({'id': 'exit', 'shape': 'end'})

        def machine(key, parent):
            m = docs.get(key, (0, {}))[1]
            for child in m.get('m_ChildStates') or []:
                state_key = child['m_State']['fileID']
                state = docs.get(state_key, (0, {}))[1]
                motion = u.target(state.get('m_Motion') or {})
                nodes.append({'id': str(state_key), 'name': str(state.get('m_Name')), **({'text': Path(motion.split('#')[0]).stem} if motion and Path(motion).stem != state.get('m_Name') else {}), **({'group': parent} if parent else {})})
                arrows(state.get('m_Transitions'), str(state_key))
            for child in m.get('m_ChildStateMachines') or []:
                inner = child['m_StateMachine']['fileID']
                groups.append({'id': str(inner), 'name': str(docs.get(inner, (0, {}))[1].get('m_Name')), **({'parent': parent} if parent else {})})
                machine(inner, str(inner))
            if m.get('m_AnyStateTransitions'):
                nodes.append({'id': f'any{key}', 'name': 'Any state', 'shape': 'pill', **({'group': parent} if parent else {})})
                arrows(m['m_AnyStateTransitions'], f'any{key}')
            if not parent and (m.get('m_DefaultState') or {}).get('fileID'):
                nodes.insert(0, {'id': 'start', 'shape': 'start'})
                edges.insert(0, {'from': 'start', 'to': str(m['m_DefaultState']['fileID'])})
        machine((layer.get('m_StateMachine') or {}).get('fileID'), None)
        inside = {n['id'] for n in nodes}
        entry = {g['id']: str((docs[int(g['id'])][1].get('m_DefaultState') or {}).get('fileID')) for g in groups}
        for e in edges:
            e['to'] = entry.get(e['to'], e['to'])  # an arrow into a group goes to the state it starts with
        views.append({'view': 'diagram', 'title': str(layer.get('m_Name')), 'nodes': nodes, 'edges': [e for e in edges if e['to'] in inside], **({'groups': groups} if groups else {})})
    save_views(args.out, views)
    params = {1: 'number', 3: 'whole number', 4: 'yes/no', 9: 'trigger'}
    for v in views:
        print(f"- {v['title']}: {count(sum('name' in n for n in v['nodes']), 'state')}, {count(len(v['edges']), 'transition')}")
    print('Parameters: ' + (', '.join(f"{p['m_Name']} ({params.get(p.get('m_Type'), '?')})" for p in control.get('m_AnimatorParameters') or []) or 'none'))


def curves(u, name, script, rows, args):
    """Every AnimationCurve of these assets as one ready view."""
    fields, found = u.schema.fields(name, u.schema.file(script)), {}
    for path, _, saved in rows:
        for where, v in flat({k: u.plain(v, fields.get(k)) for k, v in saved.items() if not OWN.match(k)}):
            if isinstance(v, list) and len(v) > 1 and all(isinstance(x, list) and len(x) == 2 for x in v):
                f = known_field(u.schema, name, where, script)
                if f and f.element == 'AnimationCurve':
                    found.setdefault(where, []).append({'name': spaced(u.id_of(path)), 'points': v})
    if not found:
        die(f'no curves in {name}')
    views = []
    for where, lines in found.items():
        f, xs = known_field(u.schema, name, where, script), [p[0] for l in lines for p in l['points']]
        views.append({'view': 'curve', 'title': words_of(where), **({'text': sentence(f.tip, 240)} if f.tip else {}), 'x': {'id': 'x', 'name': '', 'from': min(xs), 'to': max(xs)}, 'lines': lines[:8]})
    save_views(args.out, views)
    print('Curves: ' + ', '.join(f"{v['title']} ({count(len(v['lines']), 'line')})" for v in views))


def graph(u, args):
    """All content as things and who refers to whom as links: for a cloud, for sizes, and for what nothing uses."""
    listed = [p for p in u.guid_of if Path(p).suffix.lower() in KINDS and not any(under(p, e) for e in u.exclude) and (not args.folder or under(p, args.folder)) and (u.root / p).is_file()]
    raw = u.read_all([p for p in listed if p.lower().endswith(TEXT_FILES)])
    script = re.compile(rb'^  m_Script: \{[^}]*guid: ([0-9a-f]{32})', re.M)
    things, links = {}, collections.Counter()
    top = Path(os.path.commonpath([p.rpartition('/')[0] for p in listed])).parts if listed else ()  # the folders that all of them share
    for path in listed:
        kind = KINDS[Path(path).suffix.lower()]
        if path.endswith('.asset') and raw.get(path):
            first = script.search(raw[path])
            kind = Path(u.guids.get(first.group(1).decode(), 'Asset') if first else 'Asset').stem
        things[path] = {'id': path, 'name': Path(path).stem, 'kind': kind, 'group': '/'.join(path.split('/')[len(top):-1][:2]) or (top[-1] if top else '(top)'), 'kb': round((u.root / path).stat().st_size / 1024, 1)}
    wanted = {t for t in args.type or []}
    if wanted:
        things = {p: t for p, t in things.items() if t['kind'] in wanted}
    outside = collections.Counter()
    for path in listed:
        data = raw.get(path) or b''
        if path.lower().endswith(('.fbx', '.obj', '.blend')):
            meta = u.root / (path + '.meta')
            data = meta.read_bytes() if meta.is_file() else b''
        for g in GUID.findall(data):
            goal = u.guids.get(g.decode())
            if goal and goal != path and goal in things:
                links[(path, goal)] += 1
                outside[goal] += 1
    by_kind = collections.Counter(t['kind'] for t in things.values())
    reach = collections.defaultdict(collections.Counter)
    for a, b in links:
        reach[a][things[b]['kind']] += 1
    lists = {(a, k) for a, kinds in reach.items() for k, n in kinds.items() if by_kind[k] > 7 and n >= .9 * by_kind[k] and a.endswith('.asset')}  # it names (nearly) all of a kind: a register, not a use
    for t in things.values():
        t['usedBy'] = 0
    for (a, b), n in links.items():
        things[b]['usedBy'] += (a, things[b]['kind']) not in lists
    kept = [{'from': a, 'to': b, 'kind': 'lists' if (a, things[b]['kind']) in lists else 'refers to', **({'n': n} if n > 1 else {})} for (a, b), n in links.items() if a in things]
    lonely = [t for t in things.values() if not t['usedBy'] and t['kind'] != 'Scene' and '/Resources/' not in t['id'] and '/StreamingAssets/' not in t['id']]
    save_set(args.out, {'things': list(things.values()), 'links': kept, 'linkKinds': {'refers to': {'label': 'Refers to', 'back': 'Used by'}, **({'lists': {'label': 'Lists', 'back': 'Listed in'}} if lists else {})}, 'fields': {'kb': {'label': 'Size', 'unit': 'KB'}, 'usedBy': {'label': 'Files that refer to it'}}})
    print('Kinds: ' + ', '.join(f'{k} {n}' for k, n in by_kind.most_common(24)))
    print('Most used: ' + ', '.join(f"{t['name']} ({t['usedBy']})" for t in sorted(things.values(), key=lambda t: -t['usedBy'])[:10]))
    print('Biggest: ' + ', '.join(f"{t['name']} ({t['kb'] / 1024:.1f} MB)" for t in sorted(things.values(), key=lambda t: -t['kb'])[:8]))
    print(f'No file refers to {len(lonely)} of them ({sum(t["kb"] for t in lonely) / 1024:.0f} MB). Code can still load them by name, address or a generated list, so look before you call them unused: ' + ', '.join(t['name'] for t in sorted(lonely, key=lambda t: -t['kb'])[:12]))
    if lists:
        print('Registers, which name (nearly) all of a kind and do not count as a use: ' + ', '.join(f'{Path(a).stem} ({k})' for a, k in sorted(lists)) + '. Their links are of the kind "lists"; {"links": "refers to"} in a view leaves them out.')
    if len(things) > 800:
        print(f'note: {len(things)} things are too many for one cloud; narrow it with --folder or --type, or draw a treemap')


def missing(u, args):
    """Every reference to a file that is gone, in all of the content: what it was, who still names it, and whether that field still exists."""
    listed = u.files(TEXT_FILES, args.folder)
    raw = u.read_all(listed)
    lost = {g.decode() for data in raw.values() for g in set(GUID.findall(data)) if not g.startswith(b'0' * 16) and g.decode() not in u.guids}
    lost -= u.package_ids if lost else set()
    was, rows = deleted(u.root) if lost else {}, []
    for path, data in raw.items():
        if not {g.decode() for g in GUID.findall(data)} & lost:
            continue
        for number, _, kind, fields in u.docs(path, lost):
            name, script = u.script(fields) if number == 114 else (kind, None)
            if (fields.get('m_Script') or {}).get('guid') in lost:
                rows.append({'path': path, 'field': 'the script itself', 'guid': fields['m_Script']['guid'], 'old': False})
                continue
            if number == 1001:
                if (fields.get('m_SourcePrefab') or {}).get('guid') in lost:
                    rows.append({'path': path, 'field': 'the prefab it is made from', 'guid': fields['m_SourcePrefab']['guid'], 'old': False})
                for c in (fields.get('m_Modification') or {}).get('m_Modifications') or []:
                    ref = c.get('objectReference')
                    if is_ref(ref) and ref.get('guid') in lost:
                        where, on = re.sub(r'\.Array\.data\[\d+\]', '[]', str(c.get('propertyPath'))), c.get('target') or {}
                        parts = u.inside(u.guids.get(on.get('guid'), ''))
                        number_, file, key = parts.get(on.get('fileID'), (0, '', 0))
                        name, script = next((u.script(f) for n, k, _, f in u.docs(file) if k == key), ('', None)) if number_ == 114 else (CLASSES.get(number_, ''), None)
                        lone = bool(parts) and not number_ and not where.startswith('m_')  # the component is gone; Unity's own fields may be those of a model in it
                        rows.append({'path': path, 'field': f'{name}.{where}' if name else where + ' of a component that is gone' * lone, 'guid': ref['guid'], 'old': lone or bool(script) and gone(u.schema, name, where, script, exact=True)})
                continue
            for where, ref in refs_in(fields):
                if ref.get('guid') in lost:
                    rows.append({'path': path, 'field': f'{name}.{where}', 'guid': ref['guid'], 'old': bool(script) and gone(u.schema, name, where, script, exact=True)})
    alive = [r for r in rows if not r['old']]
    print(f'# References to files that are gone: {len(rows)} in {count(len({r["path"] for r in rows}), "file")} ({len(listed)} read' + (f' in {args.folder}' if args.folder else '') + ')')
    if not rows:
        return
    if len(alive) < len(rows):
        print(f'{len(rows) - len(alive)} of them stand in fields that the script no longer has, so nothing ever reads them.')
    if not (u.root / 'Library' / 'PackageCache').is_dir() or getattr(u, 'unread_packages', False):
        print('Not all packages of the project could be looked through on this computer, so an unknown file may belong to one of them.')
    what = lambda g: was[g][0] if g in was else f'an unknown file ({g[:8]}…)'
    for title, some in (('In fields that still exist: Unity shows them as "Missing"', alive), ('Leftovers, harmless', [r for r in rows if r['old']])):
        by_file, by_asset = collections.defaultdict(list), collections.defaultdict(list)
        for r in some:
            by_file[r['guid']].append(r)
            by_asset[r['path']].append(r)
        if some:
            print(f'\n## {title} ({len(some)})')
        listed_, lines = by_asset if len(by_asset) < len(by_file) else by_file, []
        for key, held in sorted(listed_.items(), key=lambda x: -len(x[1])):
            if listed_ is by_file:
                each, head = [f'{u.id_of(r["path"])} ({r["field"]})' for r in held], what(key) + (f', deleted {was[key][1]} in {was[key][2]}' if key in was else '')
            else:
                each, head = [f'{r["field"]} ({Path(what(r["guid"])).name if r["guid"] in was else what(r["guid"])})' for r in held], key
            each = list(dict.fromkeys(each))
            lines.append(f'- {head}: {", ".join(each[:10])}' + (f' and {len(each) - 10} more' if len(each) > 10 else ''))
        print('\n'.join(lines[:40]) + (f'\n- and {len(lines) - 40} more' if len(lines) > 40 else '')) if lines else None
    when = collections.Counter((was[r['guid']][1], was[r['guid']][2]) for r in rows if r['guid'] in was)
    if when:
        print('\nDeleted in: ' + ', '.join(f'{c} on {d} ({n})' for (d, c), n in when.most_common(6)))
    if args.out:
        files = collections.defaultdict(list)
        for r in rows:
            files[r['path']].append(r)
        save_set(args.out, {'things': [{'id': p, 'name': Path(p).stem, 'kind': KINDS.get(Path(p).suffix.lower(), 'Asset'), 'missing': len([r for r in l if not r['old']]), 'leftover': len([r for r in l if r['old']]), 'fields': list(dict.fromkeys(r['field'] for r in l)),
                                        'was': list(dict.fromkeys(Path(was[r['guid']][0]).name if r['guid'] in was else 'unknown' for r in l)), 'code': p} for p, l in files.items()],
                            'fields': {'missing': {'label': 'References to nothing'}, 'leftover': {'label': 'In fields that are gone'}, 'fields': {'label': 'Where'}, 'was': {'label': 'What it was'}}})


def deleted(root):
    """guid → (path, date, commit) of every file that git saw being deleted, the last time first."""
    out, commit, path = {}, ('', ''), None
    for line in (git(root, 'log', '--diff-filter=D', '--no-renames', '-p', '--format=%x01%h%x09%cs', '--', '*.meta', seconds=30) or '').split('\n'):
        if line.startswith('\x01'):
            commit = tuple(line[1:].split('\t'))
        elif line.startswith('--- a/'):
            path = line[6:].rstrip('\r\t')[:-5]
        elif line.startswith('-guid: ') and path:
            out.setdefault(line[7:39], (path, commit[1], commit[0]))
    return out


def assets(args):
    began = time.time()
    root = project_root(args.project)
    if not (root / 'Assets').is_dir():
        die(f'{root} has no Assets folder, so it is no Unity project')
    u = Unity(root, (read_json(store(root) / 'project.json') or {}).get('leaveOut', ()))
    if args.show:
        show(u, args.show, args)
    elif args.history:
        from . import history
        history.history(u, args)
    elif args.plan:
        from . import plan
        plan.plan(u, args)
    elif args.tree:
        tree(u, args)
    elif args.animator:
        animator(u, args)
    elif args.graph:
        graph(u, args)
    elif args.missing:
        missing(u, args)
    elif args.type:
        for name in args.type:
            script, rows = u.of_type(name, args.folder)
            rows = sorted((r for r in rows if not any(fnmatch.fnmatch(x, s) for s in args.skip or [] for x in (Path(r[0]).stem, r[0]))), key=lambda r: r[0])
            if args.curves:
                curves(u, name, script, rows, args)
            elif args.out or args.rows or args.fields:
                export(u, name, script, rows, args)
            else:
                digest_type(u, name, script, rows, args)
    else:
        overview(u, args)
    print(f'({time.time() - began:.1f} s)')


def arguments(command):
    p = command('unity', assets, 'Read the content of a Unity project: which kinds there are, their fields and values, and write them as a set')
    p.add_argument('--project', default='.', help='the folder that holds Assets; without it, the folder you are in')
    p.add_argument('--type', action='append', help='a ScriptableObject or component type, e.g. ItemDefinition. Alone: its fields, values and who points at it')
    p.add_argument('--folder', help='only content in this folder')
    p.add_argument('--out', help='write a set (or, with --animator and --curves, ready views) into this .json file')
    p.add_argument('--fields', action='append', help='what to write, "name=displayName,icon,damage=attack.damage,food?"; "?" leaves out zero, no and none; without it, all that differs')
    p.add_argument('--rows', help='write the rows of this list instead of the assets, e.g. offers; "id=item" in --fields says which thing a row is about')
    p.add_argument('--as', dest='as_type', action='append', metavar='TYPE', help='where a field holds a prefab, take the asset of this type that the prefab carries')
    p.add_argument('--link', action='append', metavar='KIND=FIELD', help='also write links of this kind to what the field refers to')
    p.add_argument('--match', action='append', metavar='WORDS', help='with --type, --show or --history: only fields whose name, heading or tooltip has one of these words, e.g. loot,chance')
    p.add_argument('--skip', action='append', metavar='NAME', help='leave this asset out, such as a template; patterns like "Test*" work')
    p.add_argument('--tips', action='store_true', help='also write the tooltips of the fields, which the page then shows as their explanation')
    p.add_argument('--curves', action='store_true', help='the AnimationCurves of --type as ready views')
    p.add_argument('--show', metavar='FILE', help='one asset, prefab or scene in readable form; with --out all its values as JSON, for a script')
    p.add_argument('--history', metavar='FILE', help='how the values of one asset changed from commit to commit, as a ready table')
    p.add_argument('--commits', type=int, default=40, help='with --history: how many commits to look back')
    p.add_argument('--tree', metavar='FILE', help='the objects of a prefab or a scene as a tree')
    p.add_argument('--plan', metavar='FILE', help='a prefab or a scene from above, as a ready map: its boxes and objects at their real places')
    p.add_argument('--floor', metavar='FROM..TO', help='with --plan: only what stands at this height, e.g. 0..3, or --floor=-2..0 below zero; can be given many times, each becomes a map', action='append')
    p.add_argument('--animator', metavar='FILE', help='the states of an animator controller as ready diagrams')
    p.add_argument('--missing', action='store_true', help='references to files that are gone, in all content or in --folder, with what the file was and when it was deleted')
    p.add_argument('--graph', action='store_true', help='all content and who refers to whom: a cloud, sizes, what nothing uses')
