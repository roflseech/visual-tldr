"""Compares two versions of source files: which declarations are new, different, gone, or only moved, and which constants have another value."""
import collections
import re

from .common import count
from .hide import HIDDEN, is_secret
from .languages import CALLED, sentence
from .settings import alike, ratio, scalar

SMALL = (*CALLED, 'property', 'value')  # what belongs to a type or a file; everything else is a type of its own
FIELD = re.compile(r'^\s*(?:(?:pub(?:\([^)]*\))?|public|private|protected|internal|readonly|static|const|final|val|var|let|open|override|lazy|required|abstract|declare|async|export)\s+)*(?P<name>["\']?[\w$-]+["\']?)\s*[?!]?\s*(?=[:=(,;\s]|$)')
TYPE_FIRST = re.compile(r'(?P<name>\$?[\w$]+)\s*(?:\[[^\]]*\])?\s*(?:=[^;]*)?[;,]?\s*(?:\{[^}]*\}\s*)?$')
CASE = {  # how a test says its name, where it is no function of its own
    'js': re.compile(r'(?<![\w.$])(?P<off>x)?(?:it|test|specify)(?P<how>(?:\.\w+)*)\s*(?:\([^)]*\))?\s*\(\s*(?P<q>["\'`])'),
    'jvm': re.compile(r'(?<![\w.])(?P<off>x)?(?:it|test|should|scenario)(?P<how>)\s*\(\s*(?P<q>")'),
}
TEST_MARK = {'Test', 'Fact', 'Theory', 'TestMethod', 'TestCase', 'ParameterizedTest', 'RepeatedTest', 'UnityTest', 'test'}


# ---------------------------------------------------------------- the same code, whatever it looks like

def tight(text):
    return re.sub(r'[,;](?=[)\]}]|$)', '', re.sub(r'\s+', '', text).replace("'", '"').replace(';', ''))


def flat(src, a, b):
    """A piece of code without what only concerns its looks: comments, spaces, line breaks, the kind of quotes, a comma or semicolon at an end."""
    text = src.told[a:b]
    if src.language and src.language.blocks == 'indent':  # here the space before a line has a meaning, unless a bracket is open
        lines, open_ = [], 0
        for line, code in zip(text.split('\n'), src.code[a:b].split('\n')):
            if line.strip():
                if open_ and lines:
                    lines[-1] += line.strip()
                else:
                    lines.append(line)
            open_ = max(0, open_ + sum(map(code.count, '([{')) - sum(map(code.count, ')]}')))
        deep = [len(l) - len(l.lstrip()) for l in lines]
        edge = min(deep[1:], default=0)
        return '\n'.join(' ' * (deep[i] - edge if i else 0) + tight(l) for i, l in enumerate(lines))
    return tight(text)


def likeness(a, b):
    """How much two declarations have in common, from 0 to 1, by their words."""
    (x, n), (y, m) = a.bag, b.bag
    return sum((x & y).values()) / max(1, n, m) if min(n, m) * 2 > max(n, m) else 0


class Part:
    """One declaration in one version of a file."""
    __slots__ = ('path', 'src', 'd', 'flat', 'taken', 'words')

    def __init__(self, path, src, d):
        self.path, self.src, self.d, self.taken, self.words = path, src, d, False, None
        self.flat = flat(src, d.start, d.end)

    @property
    def bag(self):
        if self.words is None:
            words = re.findall(r'\w+|[^\w\s]', self.flat)
            self.words = collections.Counter(words), len(words)
        return self.words

    @property
    def lines(self):
        return self.src.line(self.d.start), self.src.line(max(self.d.start, self.d.end - 1))

    @property
    def nameless(self):
        """Its code without its own name, to recognise it under another one."""
        return re.sub(r'(?<![\w$])' + re.escape(self.d.name.rpartition('.')[2]) + r'(?![\w$])', '_', self.src.told[self.d.start:self.d.end], count=1)

    @property
    def signature(self):
        return self.src.signature(self.d)


def own_text(part, inside):
    """A type without its members: how it begins, and the lines that belong to none of them."""
    src, d = part.src, part.d
    spans, at, out = sorted((src.starts[src.line(m.d.start) - 1], m.d.end) for m in inside), d.start, []
    for a, b in spans:
        if a > at:
            out.append(src.told[at:a])
        at = max(at, b)
    out.append(src.told[at:d.end])
    return ''.join(out)


def field_lines(part, inside):
    """{name: line} of the fields that no rule of the language lists as members, such as those of an interface or a struct."""
    src, d = part.src, part.d
    if d.body is None or src.language.blocks != 'braces':
        return {}
    covered = {n for m in inside for n in range(src.line(m.d.start), src.line(m.d.end) + 1)}
    out, deep = {}, 0
    for n in range(src.line(d.body) + 1, src.line(d.end)):
        line, code = (text[src.starts[n - 1]:src.starts[n] - 1] for text in (src.told, src.code))
        if n not in covered and deep == 0 and line.strip() and line.strip() not in ('{', '}', '},', '};'):
            first = src.language.name in ('Java', 'C#', 'C', 'C++') and d.kind != 'enum'
            m = (TYPE_FIRST.search(line.strip()) if first else None) or FIELD.match(line)
            if m:
                out.setdefault(m.group('name').strip('"\''), (re.sub(r'\s+', ' ', line).strip().rstrip(',;'), n))
        deep = max(0, deep + sum(code.count(c) for c in '{([') - sum(code.count(c) for c in '})]'))
    return out


# ---------------------------------------------------------------- pairing old and new

def pair(old, new):
    """[(before, after)] of the declarations of one file; None on one side for what is gone or new. Of several with one name those that look alike belong together."""
    names, out = collections.defaultdict(lambda: ([], [])), []
    for side, parts in enumerate((old, new)):
        for p in parts:
            names[p.d.full, p.d.kind in CALLED, p.d.kind in SMALL][side].append(p)
    for a, b in names.values():
        a, b = list(a), list(b)
        for test in (lambda x, y: x.flat == y.flat, lambda x, y: x.signature == y.signature, lambda x, y: True):
            for x in list(a):
                y = next((y for y in b if test(x, y)), None)
                if y:
                    out.append((x, y))
                    a.remove(x)
                    b.remove(y)
        out += [(x, None) for x in a] + [(None, y) for y in b]
    return out


def find_moved(pairs):
    """Joins what is gone here with what is new there: the same code in another place, or under another name. Returns the pairs with (before, after, how)."""
    gone, born, out = [], [], []
    for a, b in pairs:
        if a and b:
            out.append((a, b, ''))
        elif a:
            gone.append(a)
        else:
            born.append(b)
    size = lambda p: len(p.flat)

    def join(key, how, least):
        table = collections.defaultdict(list)
        for a in gone:
            if not a.taken and size(a) >= least:
                table[key(a)].append(a)
        for b in born:
            hits = [a for a in table.get(key(b), ()) if not a.taken] if not b.taken and size(b) >= least else ()
            if hits:
                a = min(hits, key=lambda a: a.path != b.path)
                a.taken = b.taken = True
                out.append((a, b, how))
    kind = lambda p: (p.d.kind in CALLED, p.d.kind in SMALL)
    join(lambda p: (kind(p), p.d.name, p.flat), 'moved', 0)
    join(lambda p: (kind(p), tight(p.nameless)), 'renamed', 40)
    close = collections.defaultdict(list)
    for a in gone:
        if not a.taken:
            close[kind(a), a.d.name].append(a)
    for b in born:  # moved and edited at once
        hits = [(likeness(a, b), i, a) for i, a in enumerate(close.get((kind(b), b.d.name), ())) if not a.taken] if not b.taken else ()
        best = max(hits, default=None)
        if best and best[0] > .5 and size(b) >= 40:
            best[2].taken = b.taken = True
            out.append((best[2], b, 'moved'))
    here = collections.defaultdict(list)
    for a in gone:
        if not a.taken and size(a) >= 60:
            here[a.path, kind(a)].append(a)
    for b in born:  # renamed and edited at once, only within a file
        hits = [(likeness(a, b), i, a) for i, a in enumerate(here.get((b.path, kind(b)), ())[:60]) if not a.taken] if not b.taken and size(b) >= 60 else ()
        best = max(hits, default=None)
        if best and best[0] > .75:
            best[2].taken = b.taken = True
            out.append((best[2], b, 'renamed'))
    return out + [(a, None, '') for a in gone if not a.taken] + [(None, b, '') for b in born if not b.taken]


# ---------------------------------------------------------------- the declarations of a change

def touched(f, side, a, b):
    """How many lines between a and b of one version were taken away (side 0) or written (side 1)."""
    n = 0
    for h in f.hunks:
        at = h['new'] if side else h['old']
        for mark, _ in h['lines']:
            if mark == ('+' if side else '-'):
                n += a <= at <= b
            if mark != ('-' if side else '+'):
                at += 1
    return n


def literal(text):
    """What stands behind the = of a short constant."""
    m = re.search(r'(?<![=<>!:+\-*/])(?::=|=|=>)(?![=>])\s*(.+?)[;,]?\s*$', re.sub(r'\s+', ' ', text))
    return m.group(1) if m and len(m.group(1)) < 90 else None


def compare_code(files):
    """(what is different, by type or file, for the page; every changed declaration as a flat list, for the checks).
    `files` have .path, .was, .hunks and .before and .after, their two versions as a Source or None."""
    pairs, everything = [], {}
    for f in files:
        sides = []
        for src, path in ((f.before, f.was), (f.after, f.path)):
            parts = [Part(path, src, d) for d in src.decls if d.kind != 'extension' or d.name] if src else []
            sides.append(parts)
        everything[f.path] = sides
        pairs += pair(*sides)
    pairs = find_moved(pairs)
    by_path = {p: f for f in files for p in (f.path, f.was)}
    owners = {(side, p.path, p.d.full): p for sides in everything.values() for side, parts in enumerate(sides) for p in parts if p.d.kind not in SMALL}
    members = [collections.defaultdict(list), collections.defaultdict(list)]
    for sides in everything.values():
        for side, parts in enumerate(sides):
            for p in parts:
                if p.d.owner:
                    members[side][p.path, p.d.owner].append(p)
    groups, flat_list = {}, []

    def group(path, owner, side):
        """The card that a declaration belongs to: its type, or the file for what stands outside of types."""
        key = path, owner
        if key not in groups:
            groups[key] = {'name': owner or path.rsplit('/', 1)[-1], 'path': path, 'kind': 'file' if not owner else 'type', 'state': 'changed', 'places': [], 'members': []}
        return groups[key]
    whole = set()  # types that are new, gone or moved as a whole: their members need no telling one by one
    for a, b, how in pairs:
        if (b or a).d.kind in SMALL:
            continue
        p, state = b or a, 'changed' if a and b else 'added' if b else 'removed'
        if how:
            state = how
        g = group(p.path, p.d.full, 0)
        g['kind'], g['state'] = p.d.kind, state
        g['places'] = [[p.path, *p.lines]] if b else []
        doc = p.src.doc(p.d)
        if doc and state in ('added', 'removed'):
            g['say'] = sentence(doc, 160)
        if state in ('added', 'removed'):
            inside = members[bool(b)][p.path, p.d.full]
            kinds = collections.Counter('method' if m.d.kind in CALLED else 'field' for m in inside)
            fields = len(field_lines(p, inside))
            kinds['field'] += fields
            g['count'] = ', '.join(count(n, k) for k, n in kinds.items() if n) or count(p.lines[1] - p.lines[0] + 1, 'line')
        if how:
            g['was'] = a.d.full if how == 'renamed' else a.path
        if a and b and a.flat == b.flat or not (a and b):
            whole |= {(0, a.path, a.d.full)} if a else set()
            whole |= {(1, b.path, b.d.full)} if b else set()
        if a and b and a.flat != b.flat:
            mine = members[0][a.path, a.d.full], members[1][b.path, b.d.full]
            before, after = (re.sub(r'\s+', ' ', s).strip() for s in (a.signature, b.signature))
            if tight(before) != tight(after):
                g['signature'] = [before[:300], after[:300]]
            old, new = field_lines(a, mine[0]), field_lines(b, mine[1])
            for name in dict.fromkeys((*new, *old)):
                x, y = old.get(name), new.get(name)
                if x and y and tight(x[0]) == tight(y[0]):
                    continue
                g['members'].append({'name': name, 'kind': 'field', 'state': 'changed' if x and y else 'added' if y else 'removed', 'places': [[b.path, y[1], y[1]]] if y else [], 'say': f'{x[0]} → {y[0]}'[:200] if x and y else (y or x)[0][:140]})
            row = change_of(by_path, a, b, how)
            if not any(m for side in mine for m in side) or g.get('signature'):
                flat_list.append(row)
            if not g['members'] and not g.get('signature') and tight(own_text(a, mine[0])) != tight(own_text(b, mine[1])):
                g['say'] = f'{count(row["lines"], "line")} changed'
        elif state in ('added', 'moved', 'renamed'):
            flat_list.append(change_of(by_path, a, b, how))
        elif state == 'removed':
            flat_list.append(change_of(by_path, a, None, ''))
    for a, b, how in pairs:
        p = b or a
        if p.d.kind not in SMALL:
            continue
        if a and b and not how and a.flat == b.flat:
            continue
        if any(side_ is not None and (side, side_.path, side_.d.owner) in whole for side, side_ in enumerate((a, b))) and not (a and b and a.flat != b.flat):
            if b and not a and (1, b.path, b.d.owner) in whole:  # of a new type the outline is worth seeing
                g = groups.get((b.path, b.d.owner))
                if g and g['state'] == 'added' and b.d.kind in CALLED and b.d.public:
                    g['members'].append(told(b, 'added'))
            continue
        row = change_of(by_path, a, b, how)
        owner = p.d.owner if (1 if b else 0, p.path, p.d.owner) in owners or p.d.kind == 'method' else ''
        g = group(p.path, owner, bool(b))
        if g['kind'] == 'type' and not g['places']:
            g['places'] = [[p.path, *p.lines]] if b else []
        shown = told(p, row['state'])
        for k in ('signature', 'was', 'branches', 'lines', 'same'):
            if row.get(k):
                shown[k] = row[k]
        if row['state'] == 'changed' and p.d.kind in ('value', 'property'):
            x, y = (literal(q.src.told[q.d.start:q.d.end]) for q in (a, b))
            shown['say'] = ' → '.join(f'"{HIDDEN}"' if is_secret(p.d.name, z.strip('"\'`'), p.path) else z for z in (x, y)) if x and y and x != y else ''
        g['members'].append(shown)
        flat_list.append(row)
    for f in files:  # a file that is new or gone as a whole
        g = groups.get((f.path, ''))
        if g and f.state in ('added', 'removed'):
            g['state'] = f.state
        if g and f.state != 'removed':
            g['places'] = [[f.path, 1, 1]]
            if f.state == 'added' and f.after and f.after.about:
                g['say'] = sentence(f.after.about, 160)
    for g in groups.values():
        g['members'].sort(key=lambda m: (('changed', 'added', 'renamed', 'moved', 'removed').index(m['state']), m['places'][0][1] if m['places'] else 0))
        if g['state'] == 'added' and g['members'] and g['kind'] == 'file':
            g['count'] = count(len(g['members']), 'declaration')
    rows = [g for g in groups.values() if g['members'] or g['state'] != 'changed' or g.get('signature') or g.get('say')]
    return rows, flat_list


def told(p, state):
    doc = p.src.doc(p.d)
    return {'name': p.d.name, 'kind': p.d.kind, 'state': state, 'places': [[p.path, *p.lines]] if state != 'removed' else [], 'say': sentence(doc, 120) if doc and state == 'added' else ''}


def change_of(by_path, a, b, how):
    """One changed declaration, with what a reviewer wants to know about it."""
    p = b or a
    row = {'path': p.path, 'name': p.d.full, 'short': p.d.name, 'owner': p.d.owner, 'kind': p.d.kind, 'public': p.d.public, 'state': how or ('changed' if a and b else 'added' if b else 'removed'), 'places': [[p.path, *p.lines]] if b else [],
           'size': p.lines[1] - p.lines[0] + 1, 'language': p.src.language.name}
    cut = touched(by_path[a.path], 0, *a.lines) if a and a.path in by_path else 0
    new = touched(by_path[b.path], 1, *b.lines) if b and b.path in by_path else 0
    row['lines'] = 0 if a and b and a.flat == b.flat else cut + new
    row['written'] = new if row['lines'] else 0
    row['old'] = [a.path, *a.lines] if a else None
    if p.d.kind in CALLED:
        row['branches'] = [a.src.branches(a.d) if a else None, b.src.branches(b.d) if b else None]
    if a and b:
        if how:
            row['was'] = (a.d.full if how == 'renamed' else a.path) if a.path != b.path or a.d.full != b.d.full else ''
            row['same'] = a.flat == b.flat or how == 'renamed' and tight(a.nameless) == tight(b.nameless)
        before, after = a.signature, b.signature
        if tight(before) != tight(after) and p.d.kind in CALLED:
            row['signature'] = [before[:300], after[:300]]
    return row


# ---------------------------------------------------------------- tests, by the names they give themselves

def cases(src):
    """{name of a test: (its line, whether it is switched off)}"""
    out, family = {}, src.language.family if src and src.language else ''
    pattern = CASE.get(family)
    for m in pattern.finditer(src.code) if pattern else ():
        q, a = m.group('q'), m.end()
        end = src.code.find(q, a)
        out.setdefault(re.sub(r'\s+', ' ', src.text[a:end if 0 <= end < a + 300 else a + 80]), (src.line(m.start()), bool(m.group('off')) or 'skip' in m.group('how') or 'todo' in m.group('how')))
    for d in src.decls if src and src.language else ():
        if d.kind in CALLED and (re.match(r'(?:test|Test|Benchmark|Fuzz)(?=[A-Z_0-9]|$)', d.name) or TEST_MARK & {x.rpartition('.')[2].rpartition(':')[2] for x in d.marks}):
            off = {'skip', 'skipIf', 'Ignore', 'Disabled', 'Explicit', 'ignore', 'xfail'} & {x.rpartition('.')[2] for x in d.marks}
            out.setdefault(d.full, (src.line(d.start), bool(off)))
    if src and src.language and src.language.family == 'rust':
        code = src.language.blank(src.text)
        for m in re.finditer(r'\#\[(?:\w+::)*test\b[^\]]*\]\s*(?P<more>(?:\#\[[^\]]*\]\s*)*)(?:pub\s+)?(?:async\s+)?fn\s+(?P<name>\w+)', code):
            out.setdefault(m.group('name'), (src.line(m.start('name')), 'ignore' in m.group('more')))
    return out


# ---------------------------------------------------------------- numbers and names in the code

LITERAL = re.compile(r'(?<![\w$.#])[-+]?(?:0[xX][0-9a-fA-F_]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][-+]?\d+)?)(?:[a-zA-Z]{1,3}\b|%)?(?![\w.])|\b(?:true|false|True|False)\b|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|`[^`\n$]*`')
SET = re.compile(r'(?:([\w$.-]+)|["\']([^"\']+)["\'])\s*(?:!?:\s*[\w<>\[\]|.? ]+?\s*)?(?:=>|:=|=|:)\s*$')
TESTED = re.compile(r'([\w$.\])]+)\s*([<>]=?|[=!]==?|[-+*/%]|&&|\|\|)\s*$')
GIVEN = re.compile(r'([\w$.]+)\s*(?:<[^<>()]*>)?\((?:[^()]|\([^()]*\))*$')


def code_values(f):
    """Numbers, switches and short names in the code that are different in a line that is otherwise the same."""
    out = []
    src = f.after
    for h in f.hunks:
        gone, born, n = [], [], h['new']
        for mark, line in [*h['lines'], [' ', '']]:
            if mark == '-':
                gone.append(line)
            elif mark == '+':
                born.append((n, line))
            else:
                out += lines_values(f, src, gone, born)
                gone, born = [], []
            n += mark != '-'
    return out


def lines_values(f, src, gone, born):
    rows, table = [], collections.defaultdict(list)
    if not gone or not born or len(gone) > 400:
        return rows
    bare = lambda line: re.sub(r'\s+', ' ', LITERAL.sub('\0', line)).strip()
    for line in gone:
        table[bare(line)].append(line)
    for n, line in born:
        key = bare(line)
        if '\0' not in key or not table.get(key) or re.match(r'\s*(//|#|\*|/\*|--|import\b|from\b|use\b|require|export .* from)', line):
            continue
        before = table[key].pop(0)
        for x, y in zip(LITERAL.finditer(before), LITERAL.finditer(line)):
            if x.group() == y.group():
                continue
            ahead, text = line[:y.start()], y.group()[0] in '"\'`'
            at = src.starts[n - 1] + y.start() if n <= len(src.starts) else 0
            if not text and not src.code[at:at + 1].strip():
                continue  # inside a text or a comment
            m, cmp_, call = SET.search(ahead), TESTED.search(ahead), GIVEN.search(ahead)
            if text and (not m or max(len(x.group()), len(y.group())) > 62):
                continue
            label = m.group(1) or m.group(2) if m else f'{cmp_.group(1)} {cmp_.group(2)}' if cmp_ else f'{call.group(1)}(…)' if call else None
            if not label or label in ('return', 'case'):
                continue
            home = max((d for d in src.decls if d.start <= at < d.end), key=lambda d: d.start, default=None)
            plain = [scalar(re.sub(r'(?<=\d)_(?=\d)', '', v.strip('"\'`') if text else v)) for v in (x.group(), y.group())]
            if alike(*plain):
                continue
            who = home.full if home else f.path.rsplit('/', 1)[-1]
            rows.append({'path': f.path, 'key': label, 'name': who, 'what': 'In the code', 'label': label if label != who.rpartition('.')[2] else 'Value', 'before': plain[0], 'after': plain[1], 'ratio': ratio(*plain), 'places': [[f.path, n, n]]})
    return rows
