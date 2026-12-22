"""What a change did: staged files, uncommitted work, a commit, a range of commits or a pull request, read from git into changes.json."""
import collections
import difflib
import functools
import json
import math
import os
import re
import shutil
import statistics
import time
from datetime import datetime
from pathlib import Path

from .common import EMPTY_TREE, FOLDER, MADE, OURS, TEST_PATH, blobs, clip, code_host, count, die, from_lfs, git, list_files, listing, only_lines, project_root, read_json, read_own, report_folder, run, shown_names, slug, under, why_aside, without_ours, write_json
from .checks import LOOKED_FOR, check
from .compare import cases, code_values, compare_code
from .hide import SECRET_FILES, hide_all, hide_lines, hide_text, hide_value, mark_secrets, names_and_values
from .languages import CALLED, Source, language_of
from .pictures import size_of
from .project import MANIFESTS, SETUP_NAME, Project, corrections
from .settings import PACKAGE_FILES, RUNS_FILES, differences, packages, ratio, read_values, value, without_packages

DIFF = ('-M', '-l3000', '--no-ext-diff', '--no-textconv', '--no-color', '--src-prefix=a/', '--dst-prefix=b/')
PICTURES = ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.svg', '.bmp', '.avif', '.ico', '.tga', '.psd', '.tif', '.tiff')
KINDS = {end: kind for kind, ends in {
    'Picture': ' '.join(PICTURES), 'Sound': '.wav .ogg .mp3 .flac .m4a .aac .opus', 'Video': '.mp4 .mov .webm .avi .mkv', 'Font': '.ttf .otf .woff .woff2 .eot', 'Model': '.fbx .obj .glb .gltf .blend .stl .dae',
    'Binary': '.dll .exe .so .dylib .a .lib .zip .gz .tar .7z .jar .war .pdb .pyc .wasm .class .aar .apk .nupkg .whl .bin .dat .db .sqlite .onnx .pt .safetensors .pdf .docx .xlsx .pptx',
    'Docs': '.md .mdx .rst .adoc .txt', 'Styles': '.css .scss .sass .less .styl .pcss', 'Templates': '.html .htm .erb .haml .slim .twig .hbs .ejs .pug .jinja .jinja2 .j2 .liquid .cshtml .razor .heex .eex .leex .xaml .storyboard .xib .blade.php',
    'Database': '.sql .prisma', 'Interfaces': '.proto .graphql .gql .thrift .avsc .openapi', 'Scripts': '.sh .bash .zsh .fish .ps1 .bat .cmd .mk .awk', 'Shader': '.glsl .hlsl .wgsl .shader .cginc .vert .frag .compute .metal .gdshader', 'Scene': '.tscn', 'Resource': '.tres',
    'Settings': '.yml .yaml .toml .ini .cfg .conf .properties .editorconfig .plist .tf .tfvars .hcl .nix .cmake .gradle .godot', 'Data': '.json .jsonc .json5 .csv .tsv .jsonl .ndjson .xml .po .strings .arb', 'Notebooks': '.ipynb'}.items() for end in ends.split()}
CLOSED_KINDS = ('Video', 'Model', 'Font', 'Binary', 'Sound')  # files whose contents nobody compares
DEPLOYS = re.compile(r'(^|/)(k8s|kubernetes|helm|charts|terraform|ansible)/|\.(tf|tfvars|hcl)$|(^|/)(docker-)?compose[^/]*\.ya?ml$|(^|/)([^/]*\.)?(Dockerfile|Containerfile)(\.[^/]*)?$|(^|/)(Procfile|vercel\.json|netlify\.toml|fly\.toml|wrangler\.(toml|jsonc?))$')
CI = re.compile(r'(^|/)\.github/(workflows|actions|scripts)/|(^|/)\.github/[^/]+\.(sh|py|js)$|(^|/)\.(gitlab-ci|travis|drone|appveyor)\.ya?ml$|(^|/)\.(circleci|buildkite|husky|azure-pipelines)/|(^|/)(azure-pipelines|bitbucket-pipelines|cloudbuild)[^/]*\.ya?ml$|(^|/)Jenkinsfile$|(^|/)action\.ya?ml$|(^|/)\.pre-commit-config\.ya?ml$|(^|/)CODEOWNERS$')
MIGRATION = re.compile(r'(^|/)(migrations?|db/migrate|alembic/versions|flyway|liquibase)/', re.I)
FIRST = ('Code', 'Templates', 'Interfaces', 'Database', 'Shader', 'Scripts', 'Styles', 'Tests', 'Packages', 'CI', 'Deployment', 'Settings', 'Data', 'Docs')  # whose lines go into the page before the others
AT_END = {'Tests': 'Tests', 'Docs': 'Docs', 'CI': 'CI and deployment', 'Deployment': 'CI and deployment', 'Packages': 'Packages'}  # what is no part of a system
VALUES_EACH, VALUES_ALL, LINES_ALL = 40, 1500, 2_000_000


# ---------------------------------------------------------------- what is compared

class Sides:
    """The two states that are compared. `at` tells from where the newer one is read: a commit, "index", or None for the files as they are."""

    def __init__(self, old, spec, at, name, what, commits=(), loose=False):
        self.old, self.spec, self.at, self.name, self.what, self.commits, self.loose = old, spec, at, name, what, list(commits), loose

    def after(self, path):
        return f'{"" if self.at == "index" else self.at}:{path}'


def said(root, *args):
    return (git(root, *args) or '').strip()


def commits_in(root, *args):
    rows = (git(root, 'log', '--format=%h%x1f%ad%x1f%an%x1f%s%x1f%b%x1e', '--date=short', *args) or '').split('\x1e')
    return [dict(zip(('hash', 'date', 'by', 'title', 'body'), (x.strip() for x in r.strip('\n').split('\x1f')))) for r in rows if r.strip()]


def day(text):
    d = datetime.strptime(text, '%Y-%m-%d')
    return f'{d.day} {d:%b %Y}'


def sides(root, args):
    head = said(root, 'rev-parse', '--verify', '-q', 'HEAD^{commit}') or EMPTY_TREE
    today = datetime.now().strftime('%Y-%m-%d')
    if args.staged:
        return Sides(head, ['--cached', head], 'index', f'staged-{today}', 'staged files')
    if args.working:
        return Sides(head, [head], None, f'uncommitted-{today}', 'uncommitted work', loose=True)
    if args.since:
        old = said(root, 'rev-list', '-1', f'--before={args.since}', 'HEAD') or EMPTY_TREE
        listed = commits_in(root, '--no-merges', f'{old}..HEAD') if old != EMPTY_TREE else commits_in(root, '--no-merges')
        return Sides(old, [old], None, f'since-{slug(args.since)}-{today}', f'everything since {args.since}, {count(len(listed), "commit")} and the uncommitted work', listed, loose=True)
    if args.pr:
        return pull_request(root, args.pr)
    if args.commit:
        rev = said(root, 'rev-parse', '--verify', '-q', args.commit + '^{commit}')
        if not rev:
            die(f'git knows no commit "{args.commit}"')
        old = said(root, 'rev-parse', '--verify', '-q', rev + '^1') or EMPTY_TREE
        c = commits_in(root, '-1', rev)[0]
        return Sides(old, [old, rev], rev, 'commit-' + c['hash'], f"commit {c['hash']}: {c['title']}, {day(c['date'])}", [c])
    a, dots, b = re.fullmatch(r'(.+?)(\.\.\.?)(.*)', args.range).groups() if '..' in args.range else (args.range, '...', 'HEAD')
    return between(root, a, b or 'HEAD', f'{a} to {b or "HEAD"}', dots == '...')


def between(root, a, b, name, merged=True, what=None):
    ends = [said(root, 'rev-parse', '--verify', '-q', x + '^{commit}') for x in (a, b)]
    for x, rev in zip((a, b), ends):
        if not rev:
            die(f'git knows no commit or branch "{x}"')
    old = said(root, 'merge-base', *ends) if merged else ends[0]
    if merged and old == ends[1] != ends[0]:  # already merged: compare with the state just before
        merge = (git(root, 'rev-list', '--merges', '--ancestry-path', '--reverse', '--parents', f'{ends[1]}..{ends[0]}') or '').split('\n')
        first = next((l.split() for l in merge if ends[1] in l.split()[2:]), None)
        old = said(root, 'merge-base', first[1], ends[1]) if first else old
    if not old:
        die(f'{a} and {b} have no common past here' + ('; this clone holds only a part of the history (git fetch --unshallow gets the rest)' if said(root, 'rev-parse', '--is-shallow-repository') == 'true' else ''))
    listed = commits_in(root, '--no-merges', f'{old}..{ends[1]}')
    return Sides(old, [old, ends[1]], ends[1], slug(name), what or f'{name}, {count(len(listed), "commit")}', listed)


def pull_request(root, asked):
    """A pull request on GitHub or a merge request on GitLab. Its commits are fetched if they are missing; nothing that is checked out changes."""
    number = (re.search(r'(?:pull|pulls|merge_requests|pull-requests)/(\d+)', asked) or re.fullmatch(r'[#!]?(\d+)', asked) or die(f'"{asked}" is no number and no address of a pull request')).group(1)
    remotes = said(root, 'remote').split()
    remote = next((r for r in ('upstream', 'origin') if r in remotes), remotes[0] if remotes else die('this repository has no remote, so there are no pull requests to read'))
    url = said(root, 'remote', 'get-url', remote)
    if '://' in asked:  # the address names the repository; of two remotes the one that fits counts
        fits = [r for r in remotes if re.sub(r'^.*?[:/]([^/:]+/[^/]+?)(\.git)?/?$', r'\1', said(root, 'remote', 'get-url', r)).lower() in asked.lower()]
        remote = fits[0] if fits else die(f'{asked} belongs to another repository than this one ({url})')
        url = said(root, 'remote', 'get-url', remote)
    lab, about = 'gitlab' in url, {}
    ask = lambda *command: run(*command, cwd=root, seconds=180)
    known = lambda rev: bool(rev and said(root, 'cat-file', '-t', rev))
    if lab and shutil.which('glab'):
        r = ask('glab', 'mr', 'view', number, '--output', 'json')
        if not r.returncode:
            d = json.loads(r.stdout)
            about = {'title': d.get('title', ''), 'body': d.get('description') or '', 'by': (d.get('author') or {}).get('username', ''), 'base': d.get('target_branch'), 'head': d.get('sha')}
    elif not lab and shutil.which('gh'):
        r = ask('gh', 'pr', 'view', number, '--json', 'title,body,author,baseRefName,headRefOid')
        if not r.returncode:
            d = json.loads(r.stdout)
            about = {'title': d['title'], 'body': d.get('body') or '', 'by': (d.get('author') or {}).get('login', ''), 'base': d.get('baseRefName'), 'head': d.get('headRefOid')}
    ref, head, word = f'merge-requests/{number}/head' if lab else f'pull/{number}/head', about.get('head'), 'merge request !' if lab else 'pull request #'
    if not known(head):
        r = ask('git', 'fetch', '--no-tags', '--no-write-fetch-head', remote, ref)
        if r.returncode:
            die(f'the commits of {word}{number} could not be fetched from {remote}: {r.stderr.strip()[:300]}')
        head = head or ask('git', 'ls-remote', remote, ref).stdout.split('\t')[0]
    base = f'{remote}/{about.get("base") or "HEAD"}'
    if not known(base):
        base = next((f'{remote}/{b}' for b in ('main', 'master', 'develop', 'trunk') if known(f'{remote}/{b}')), None) or die(f'the branch that {word}{number} goes to is not known here; run git fetch {remote}, or use --range')
    s = between(root, base, head, f'{"merge" if lab else "pull"}-request-{number}', what=f'{word}{number}' + (f': {about["title"]}, by {about["by"]}' if about else ''))
    if about.get('body', '').strip():
        s.commits.insert(0, {'hash': f'{"!" if lab else "#"}{number}', 'date': '', 'by': about['by'], 'title': about['title'], 'body': about['body'].strip()})
    return s


class Tree:
    """All files of the project as they are in a commit, in the index, or on the disk."""

    def __init__(self, root, at):
        self.root, self.at, self.hash, self.held = root, at, {}, {}
        if at is None:
            self.paths = list_files(root)
            return
        rows = git(root, 'ls-files', '-s', '-z') if at == 'index' else git(root, 'ls-tree', '-r', '-z', at)
        for row in (rows or '').split('\0'):
            head, _, path = row.partition('\t')
            if head[:3] == '100' and not OURS.match(path):  # no links, no submodules
                self.hash[path] = head.split(' ')[1 if at == 'index' else 2]
        self.paths = sorted(self.hash)

    def fetch(self, paths):
        """Reads many files in one go."""
        some = [p for p in paths if p in self.hash and p not in self.held]
        got = blobs(self.root, [self.hash[p] for p in some])
        self.held.update((p, got.get(self.hash[p])) for p in some)

    def read(self, path):
        if self.at is None:
            return (self.root / path).read_bytes()
        self.fetch([path])
        if self.held.get(path) is None:
            raise FileNotFoundError(path)
        return self.held[path]

    def project(self, decided, known=None):
        needed = [p for p in self.paths if language_of(p) and not why_aside(p) or p.rsplit('/', 1)[-1] in MANIFESTS]
        if self.at is not None:
            self.fetch(needed)
        return Project(self.root, self.paths, self.read, known, decided)


# ---------------------------------------------------------------- the files

class File:
    """One changed file. `a` and `b` are the git hashes before and after; `b` is None for a file that is read from the disk."""

    def __init__(self, path, was, state, a, b):
        self.path, self.was, self.state, self.a, self.b = path, was, state, a, b
        self.added = self.removed = 0
        self.binary, self.type, self.system, self.say, self.hunks, self.aside = False, '', '', '', [], None
        self.first = self.old = self.new = self.size = self.link = self.before = self.after = None
        self.cut = False

    @property
    def end(self):
        return Path(self.path).suffix.lower()

    @property
    def base(self):
        return self.path.rsplit('/', 1)[-1]

    def text(self, side):
        raw = getattr(self, side)
        if raw is None:
            return ''
        return raw.decode('utf-16' if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8-sig', 'replace').replace('\r\n', '\n').replace('\r', '\n')

    def new_lines(self):
        """(line number, text) of every line that was written."""
        for h in self.hunks:
            n = h['new']
            for mark, line in h['lines']:
                if mark == '+':
                    yield n, line
                n += mark != '-'

    def old_lines(self):
        return [line for h in self.hunks for mark, line in h['lines'] if mark == '-']


def changed_files(root, s):
    parts = iter((git(root, 'diff', '--raw', '--numstat', '-z', '--no-abbrev', *DIFF, *s.spec, seconds=120) or '').split('\0'))
    found = {}
    for part in parts:
        if part.startswith(':'):
            _, mode, a, b, state = part[1:].split(' ')
            was = path = next(parts)
            if state[0] in 'RC':
                path = next(parts)
            state = {'A': 'added', 'C': 'added', 'D': 'removed', 'R': 'renamed'}.get(state[0], 'changed')
            f = found[path] = File(path, was, state, None if state == 'added' else a, None if state == 'removed' or not b.strip('0') else b)
            f.link = '160000' in (mode, part[1:7])  # a submodule
        elif '\t' in part:
            added, removed, path = part.split('\t')
            if not path:
                next(parts)
                path = next(parts)
            f = found[path]
            f.binary = added == '-'
            f.added, f.removed = (0, 0) if f.binary else (int(added), int(removed))
    if s.loose:
        for path in (git(root, 'ls-files', '-o', '--exclude-standard', '-z') or '').split('\0'):
            if path:
                found[path] = File(path, path, 'added', None, None)
    return list(found.values())


def pair_up(root, s, files, pairs=None):
    """Files that were moved without git knowing. `pairs` {new path: old path} may come from elsewhere; without it only an exact copy is recognised."""
    gone, born = ({f.path: f for f in files if f.state == state} for state in ('removed', 'added'))
    pairs = {new: old for new, old in (pairs or {}).items() if new in born and old in gone}
    lost = [f for p, f in gone.items() if p not in pairs.values()]
    if s.loose and lost and len(lost) < 4000:
        loose = [p for p, f in born.items() if p not in pairs and f.b is None]
        hashes = (git(root, 'hash-object', '--stdin-paths', feed='\n'.join(loose).encode()) or '').split() if loose else []
        by_hash = {f.a: f.path for f in lost}
        pairs.update((p, by_hash.pop(x)) for p, x in zip(loose, hashes) if x in by_hash)
    for new, old in pairs.items():
        f, was = born[new], gone[old]
        f.was, f.a, f.state = old, was.a, 'renamed'
    taken = set(pairs.values())
    return [f for f in files if not (f.state == 'removed' and f.path in taken)]


def fill(root, files, room=200_000_000):
    """Reads both sides of these files, in one go: small ones first, and huge ones or films and models not at all."""
    closed = {f for f in files if KINDS.get(f.end) in CLOSED_KINDS}
    wanted = [(f, side, getattr(f, h)) for f in files for side, h in (('old', 'a'), ('new', 'b')) if getattr(f, h) and getattr(f, side) is None and not f.link]
    sizes = {}
    for line in (git(root, 'cat-file', '--batch-check=%(objectname) %(objectsize)', feed='\n'.join({h for _, _, h in wanted}).encode()) or '').split('\n') if wanted else ():
        name, _, size = line.partition(' ')
        sizes[name] = int(size) if size.isdigit() else None
    take = []
    for h in sorted({h for f, _, h in wanted if f not in closed}, key=lambda h: sizes.get(h) or 0):
        size = sizes.get(h)
        if size is not None and size < 40_000_000 and room - size > 0:
            room -= size
            take.append(h)
    got = blobs(root, take)
    for f, side, h in wanted:
        setattr(f, side, got.get(h))
        if side == 'new':
            f.size = sizes.get(h)
    for f in files:
        if f.b is None and f.state != 'removed' and f.new is None and not f.link:
            path = root / f.path
            if path.is_file():
                f.size = path.stat().st_size
                f.new = path.read_bytes() if f.size < 40_000_000 and f not in closed else None
    for f in files:
        if f.end in PICTURES:
            f.old, f.new = from_lfs(root, f.old), from_lfs(root, f.new)
            f.size = len(f.new) if f.new else f.size


def type_of(f):
    path, end, name = f.path, f.end, f.base
    if SECRET_FILES.search(path) and not TEST_PATH.search(path):
        return 'Settings'
    if '.github/' in path and end in ('.md', '.yml', '.yaml') and not CI.search(path):
        return 'Settings'
    if TEST_PATH.search(path) and (language_of(path) or end in ('.snap', '.json', '.txt', '.html', '.yml', '.yaml', '.toml', '.xml')):
        return 'Tests'
    if CI.search(path):
        return 'CI'
    if DEPLOYS.search(path):
        return 'Deployment'
    if PACKAGE_FILES.search(path) or name in ('setup.py',) or why_aside(path) == 'lock file':
        return 'Packages'
    if MIGRATION.search(path) and (language_of(path) or end in ('.sql', '.xml', '.yml', '.yaml', '.json')):
        return 'Database'
    if re.match(r'(readme|changelog|licen[cs]e|contributing|authors|notice|security|code_of_conduct|copying)\b', name, re.I):
        return 'Docs'
    if re.match(r'(tsconfig|jsconfig|biome|\.?eslint|\.?prettier|\.?babel|vite\.config|vitest|jest\.config|webpack|rollup|postcss|tailwind|turbo|nx|lerna|\.vscode|\.git(ignore|attributes|modules)$|\.\w+rc)', name, re.I) or name.startswith('.') and not end:
        return 'Settings'
    if language_of(path):
        return 'Code'
    if name in ('Makefile', 'GNUmakefile', 'Justfile', 'justfile', 'Rakefile', 'Taskfile.yml', 'CMakeLists.txt'):
        return 'Scripts'
    return KINDS.get(end) or (end[1:].upper() + ' file' if len(end) > 1 else 'Other')


# ---------------------------------------------------------------- the changed lines

def patches(root, s, files):
    """Reads the changed lines from git's own patch; pairs that only we found are compared here."""
    big = [f for f in files if f.added + f.removed > 4000 or f.binary or f.aside and f.added + f.removed > 400 or f.state == 'removed' and f.removed > 300 and f.type not in ('Code', 'Tests')]
    skip = [f':(exclude,literal){p}' for f in sorted(big, key=lambda f: -(f.added + f.removed))[:150] for p in {f.path, f.was}]
    text = git(root, 'diff', *DIFF, '-U3', *s.spec, '--', '.', *skip, seconds=120) or ''
    known = {f.path: f for f in files}
    for chunk in re.split(r'^diff --git ', text, flags=re.M)[1:]:
        head, _, _ = chunk.partition('\n@@ ')
        names = {k: p.rstrip('\t').strip('"') for k, p in re.findall(r'^(---|\+\+\+|rename to) (.*)$', head, re.M)}
        path = names.get('rename to') or (names.get('+++', '')[2:] if names.get('+++', '/dev/null') != '/dev/null' else names.get('---', '')[2:])
        f = known.get(path)
        if f and (f.was in (f.path, path) or 'rename to' in names):
            f.hunks = [h for h in map(read_hunk, re.split(r'^(?=@@ )', chunk[len(head) + 1:], flags=re.M)) if h]
    for f in files:
        if f.hunks or f.binary or f in big or f.old == f.new or f.new is not None and b'\0' in f.new[:4000]:
            continue
        a, b = f.text('old').split('\n') if f.old else [], f.text('new').split('\n') if f.new else []
        if len(a) + len(b) > 12000:
            f.added, f.removed = len(b), len(a)
            continue
        if a and not a[-1]:
            a.pop()
        if b and not b[-1]:
            b.pop()
        if a == b:
            continue
        f.hunks = own_hunks(a, b)
        f.added, f.removed = (sum(m == sign for h in f.hunks for m, _ in h['lines']) for sign in '+-')


def read_hunk(text):
    m = re.match(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@ ?(.*)', text)
    if not m:
        return None
    lines = [[l[0], l[1:].rstrip('\r')] for l in text.split('\n')[1:] if l and l[0] in ' +-']
    return {'old': int(m.group(1)), 'new': int(m.group(3)), 'head': m.group(5).strip()[:90], 'lines': lines}


def own_hunks(a, b):
    if not a or not b:
        return [{'old': 1 if a else 0, 'new': 1 if b else 0, 'head': '', 'lines': [['-', l] for l in a] + [['+', l] for l in b]}]
    out = []
    for group in difflib.SequenceMatcher(None, a, b, False).get_grouped_opcodes(3):
        lines = []
        for tag, i1, i2, j1, j2 in group:
            if tag == 'equal':
                lines += [[' ', l] for l in a[i1:i2]]
            else:
                lines += [['-', l] for l in a[i1:i2]] + [['+', l] for l in b[j1:j2]]
        out.append({'old': group[0][1] + 1, 'new': group[0][3] + 1, 'head': '', 'lines': lines})
    return out


def first_line(f):
    """The first changed line of the newer file."""
    for h in f.hunks:
        n = h['new']
        for mark, _ in h['lines']:
            if mark != ' ':
                return max(1, n)
            n += 1
    return None


def notes_on_lines(files):
    """Whether a file only changed its white space, and whether its new lines come from another file."""
    gone = collections.defaultdict(set)
    for f in files:
        for line in f.old_lines():
            if len(line.strip()) > 14:
                gone[line.strip()].add(f.was)
    for f in files:
        f.first = first_line(f)
        if not f.hunks:
            continue
        old, new = (re.sub(r'\s+', '', ''.join(l for h in f.hunks for m, l in h['lines'] if m == sign)) for sign in '-+')
        if old == new:
            f.say = 'only spaces or line breaks'
        fresh = [l.strip() for _, l in f.new_lines() if len(l.strip()) > 14]
        moved = collections.Counter(p for l in fresh for p in gone.get(l, ()) if p not in (f.was, f.path))
        if len(fresh) >= 10 and moved and moved.most_common(1)[0][1] > len(fresh) * .6:
            f.say = 'mostly moved from ' + moved.most_common(1)[0][0].rsplit('/', 1)[-1]


def cut_lines(files):
    """Leaves out what is too long to read, so that the page stays small. The most readable files get their room first."""
    room, order = LINES_ALL, {t: i for i, t in enumerate(FIRST)}
    for f in sorted(files, key=lambda f: (bool(f.aside), order.get(f.type, 99), f.added + f.removed)):
        most = 60 if f.aside else 1500 if f.type in FIRST[:7] and f.state != 'removed' else 500 if f.type in order and f.state != 'removed' else 120
        kept, lines = [], 0
        for h in f.hunks:
            if lines >= most:
                break
            if len(h['lines']) > most - lines:
                h = {**h, 'lines': h['lines'][:most - lines]}
            h['lines'] = [[m, l if len(l) < 500 else l[:500] + ' …'] for m, l in h['lines']]
            kept.append(h)
            lines += len(h['lines'])
        size = sum(len(l) + 8 for h in kept for _, l in h['lines'])
        if size > room:
            f.hunks = []
            continue
        room -= size
        f.cut = len(kept) < len(f.hunks) or lines < sum(len(h['lines']) for h in f.hunks)
        f.hunks = kept


# ---------------------------------------------------------------- values, packages, pictures

def compare_values(files, found):
    """Every setting, number and package that is different now, and a few words for each file. `found` collects the secrets among them."""
    out = []
    for f in files:
        if f.aside or f.old is None and not PACKAGE_FILES.search(f.path) or f.new is None or f.old == f.new or f.binary:
            continue
        rows = []
        if PACKAGE_FILES.search(f.path) or RUNS_FILES.search(f.path):
            a, b = packages(f.path, f.text('old')), packages(f.path, f.text('new'))
            what = 'Package' if PACKAGE_FILES.search(f.path) else 'Action or image'
            for k in dict.fromkeys((*b, *a)):
                if a.get(k) != b.get(k) and (f.state != 'added' or f.type != 'Tests'):
                    rows.append({'path': f.path, 'key': k, 'name': k, 'what': what, 'label': 'Version', 'before': a.get(k), 'after': b.get(k), 'ratio': None, 'places': spot(f, k)})
        if SECRET_FILES.search(f.path):  # only which names are different; their values stay in the file
            a, b = names_and_values(f.text('old')), names_and_values(f.text('new'))
            rows += [{'path': f.path, 'key': k, 'name': f.base, 'what': 'Setting', 'label': k, 'before': a.get(k), 'after': b.get(k), 'ratio': None, 'places': spot(f, k)} for k in dict.fromkeys((*b, *a)) if a.get(k) != b.get(k)]
        elif f.old is not None and f.state != 'added' and len(f.new) < 4_000_000 and f.type != 'Tests':
            pair = [read_values(f.path, t) for t in (f.text('old'), f.text('new'))]
            if all(pair):
                lines = pair[1][1]
                for path, was, now in differences(*(mark_secrets(without_packages(f.path, x[0]), f.path, found) for x in pair)):
                    steps = [x for x in re.split(r'\.(?![^\[]*\])|\[|\]', path) if x]
                    if RUNS_FILES.search(f.path) and steps and steps[-1] in ('uses', 'image') or path.endswith('.packageManager'):
                        continue
                    n = lines.get(path) or lines.get(steps[-1] if steps else '')
                    rows.append({'path': f.path, 'key': path, 'name': ' › '.join([f.base, *steps[:-1][-3:]]), 'what': 'Data' if f.type == 'Data' else 'Setting', 'label': steps[-1] if steps else 'Content', 'before': tidy(was), 'after': tidy(now),
                                 'ratio': ratio(was, now), **({'places': [[f.path, n, n]]} if n else {})})
                    if len(rows) > VALUES_EACH * 25:
                        break
        if f.type == 'Code' and f.after and f.state != 'added':
            rows += code_values(f)
        hide_rows(rows, found)
        told = [f'{r["name"] if r["label"] == "Version" else r["label"]} {short(r["before"])} → {short(r["after"])}' for r in rows]
        if rows and not f.say and f.type != 'Code':
            f.say = '; '.join(told) if len(told) < 4 else count(len(rows), 'value')
        out += rows
    return out


def hide_rows(rows, found):
    for r in rows:
        name = r['label'].split(' › ')[-1]
        if name.lower() == 'value':  # what it is the value of
            name = r['key'].rpartition('.')[2]
        r.update({k: hide_text(r[k]) if name == 'Version' and isinstance(r[k], str) else hide_value(name, r[k], r['path'], found) for k in ('before', 'after')})


def spot(f, name):
    n = next((i for i, line in enumerate(f.text('new').split('\n'), 1) if name in line), None)
    return [[f.path, n, n]] if n else []


def tidy(x):
    return clip(re.sub(r'\s+', ' ', x), 160) if isinstance(x, str) else x


def short(x, most=30):
    return clip(plainly(x), most)


def plainly(v):
    return '–' if v is None or v == '' else 'yes' if v is True else 'no' if v is False else ', '.join(map(plainly, v)) if isinstance(v, list) else str(v)


def groups_of_values(rows):
    """The same field changed in many places: one line instead of fifty."""
    sets = collections.defaultdict(list)
    for r in rows:
        sets[r['what'], r.get('field', r['label']), r['label'].split(' › ')[-1]].append(r)
    out = []
    for (what, _, label), rows_ in sets.items():
        part = {'what': what, 'label': label, 'n': len(rows_), 'files': len({r['path'] for r in rows_})}
        both = [r for r in rows_ if value(r['before']) is not None and value(r['after']) is not None and not isinstance(r['after'], bool)]
        if len(both) > len(rows_) * .6 and what not in ('Package', 'Action or image'):
            old, new = ([value(r[side]) for r in both] for side in ('before', 'after'))
            changes = [r['ratio'] for r in both if r['ratio'] is not None]
            part.update({'from': [min(old), max(old)], 'to': [min(new), max(new)]})
            part.update({'typical': round(statistics.median(changes))} if len(changes) > len(both) / 2 else {'shift': float(f'{statistics.median(y - x for x, y in zip(old, new)):.4g}')})
        out.append(part)
    return sorted(out, key=lambda g: -g['n'])


def picture_pairs(s, files, out):
    """The pictures that changed, both versions where there are two, as files that the page can take."""
    listed, found = [f for f in files if f.end in PICTURES], []
    for f in sorted(listed, key=lambda f: ({'changed': 0, 'renamed': 1, 'added': 2, 'removed': 3}[f.state], f.path)):
        sizes = [size_of(getattr(f, side)) for side in ('old', 'new')]
        told = ['×'.join(map(str, x)) for x in sizes if x]
        kb = [len(getattr(f, side)) / 1024 for side in ('old', 'new') if getattr(f, side)]
        f.say = f.say or ' → '.join(dict.fromkeys(told))
        if f.state == 'changed' and len(kb) == 2:
            f.say += (', ' if f.say else '') + f'{kb[0]:,.0f} → {kb[1]:,.0f} KB'
        if len(found) >= 40 or f.old == f.new or f.aside or any(lfs(getattr(f, side)) or len(getattr(f, side) or b'') > 12_000_000 for side in ('old', 'new')):
            continue
        row = {'path': f.path, 'name': re.sub(r'[-_]+', ' ', Path(f.path).stem)}
        for side, folder in (('old', 'before'), ('new', 'after')):
            raw = getattr(f, side)
            if raw is None:
                continue
            if side == 'new' and s.at is None:
                row['after'] = f.path
                continue
            path = out / folder / f'{len(found) + 1}-{f.base}'
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            row[folder] = f'{folder}/{path.name}'
        found.append(row)
    return found


def lfs(raw):
    return bool(raw) and raw.startswith(b'version https://git-lfs')


def other_words(f):
    """A few words for files that nothing else describes."""
    if f.state == 'renamed' and not f.say:
        same = f.base == f.was.rsplit('/', 1)[-1]
        f.say = 'was in ' + (f.was.rpartition('/')[0] or 'the top folder') if same else 'was ' + f.was.rsplit('/', 1)[-1]
    if f.say or f.type != 'Docs' or f.end not in ('.md', '.mdx') or not f.new:
        return
    if f.state != 'changed':
        m = re.search(r'^# (.+)$', f.text('new'), re.M)
        f.say = m.group(1).strip() if m else ''
        return
    text, over = f.text('new').split('\n'), []
    for h in f.hunks:  # the headings above the changed lines
        at = h['new'] + next((i for i, (m, _) in enumerate(h['lines']) if m != ' '), 0)
        head = next((text[n] for n in range(min(at, len(text)) - 1, -1, -1) if re.match(r'#{1,4} \S', text[n])), None)
        over += [re.sub(r'\[([^\]]+)\]\([^)]*\)|[*_`]', r'\1', head.lstrip('# ')).strip()] if head else []
    over = list(dict.fromkeys(over))
    f.say = 'in: ' + listing(over, 3) if over else ''


# ---------------------------------------------------------------- what the change reaches

def added_lines(f):
    """The lines of the newer version that a change wrote."""
    out = set()
    for h in f.hunks or ():
        n = h['new']
        for mark, _ in h['lines']:
            if mark == '+':
                out.add(n)
            n += mark != '-'
    return out


class Reach:
    """Who uses what was changed, without being part of the change, and how the systems lean on each other before and after."""

    def __init__(self, new, old, files, rows):
        self.new, self.old, self.rows = new, old, rows
        self.changed = {f.path for f in files} | {f.was for f in files}
        self.users, self.tests, self.lost = collections.defaultdict(dict), collections.defaultdict(set), []
        self.beside, fresh = collections.defaultdict(dict), {f.path: added_lines(f) for f in files}  # users in files that changed as well, but in other lines
        base, tops = new.base, collections.defaultdict(lambda: collections.defaultdict(list))
        for r in rows:
            if r['state'] != 'removed' and not r.get('same'):
                tops[r['path']][(r['owner'] or r['name']).split('.')[0]].append(r)
        gone = collections.defaultdict(lambda: collections.defaultdict(list))
        for r in rows:
            if r['old'] and (r['state'] == 'removed' or r['state'] in ('moved', 'renamed') and r.get('was')):
                gone[r['old'][0]][(r['was'] if r['state'] == 'renamed' and r.get('was') else r['name']).split('.')[0]].append(r)
        names = {n.rpartition('.')[2] for t in (tops, gone) for some in t.values() for n in some} | {w for p in (*tops, *gone) for w in re.findall(r'\w+', p.rsplit('/', 1)[-1])}
        self.near = [p for p in new.code if names & base.source(p).all_words] if names else []
        for p in self.near:
            if p in self.changed and p not in fresh:
                continue
            f = base.source(p)
            passed = [(i.at, max(i.end, f.starts[f.line(i.at)] if f.line(i.at) < len(f.starts) else i.at)) for i in f.imports]  # where names are only taken in, or handed on
            for u in base.uses(p)[0]:
                for name, some in tops.get(u.path, {}).items():
                    if u.name != name and u.name or p in self.changed and not u.name:
                        continue
                    used = [o for o in u.offsets if not any(a <= o < b for a, b in passed) and f.line(o) not in fresh.get(p, ())]
                    if not used and (u.n <= len(u.offsets) or p in self.changed):
                        continue
                    for r in some:
                        if r['owner']:  # a member: the file must name it as well
                            word = r['short'].lstrip('#')
                            at = re.search(r'(?:\.|->|::)\s*' + re.escape(word) + r'(?![\w$])', f.code) if word in f.words else None
                            if not at:
                                continue
                            line, n = f.line(at.start()), 1
                        else:
                            line, n = f.line((used or u.offsets)[0]), u.n
                        if p in self.changed and (r['owner'] or p == r['path']):
                            continue
                        table = (self.beside if p in self.changed else self.users)[r['path'], r['name']]
                        table[p] = (table.get(p, (line, 0))[0], table.get(p, (line, 0))[1] + n)
        self.read_tests()
        for p in self.near if gone else ():  # names that are gone, and still stand in files that nobody touched
            if p in self.changed:
                continue
            now = {u.name for u in base.uses(p)[0]}
            for u in old.base.uses(p)[0] if p in old.base.known else ():
                if u.name and u.name in gone.get(u.path, ()) and u.name not in now:
                    self.lost.append((p, base.source(p).line(u.offsets[0]), u.name, u.path, gone[u.path][u.name][0]))

    def read_tests(self):
        """Which test files name what was changed. A constructor is meant by the name of its type."""
        words = collections.defaultdict(list)
        for r in self.rows:
            words[self.test_word(r)].append((r['path'], r['name']))
        for p in self.new.code:
            f = self.new.base.source(p)
            said = f.words.keys() if p in self.new.tests else set(re.findall(r'\w+', f.inner_tests)) if f.inner_tests else ()
            for w in words.keys() & said:
                for key in words[w]:
                    self.tests[key].add(p)

    @staticmethod
    def test_word(row):
        short, owner = row['short'].lstrip('#'), row['owner'].rpartition('.')[2]
        return owner if owner and (row['kind'] == 'constructor' or short in ('constructor', '__init__', '__call__', 'initialize', 'new', 'init', owner)) else short

    @functools.cached_property
    def declared(self):
        """How often each name is declared in the code of the project, without its tests."""
        return collections.Counter(d.name for p in self.new.own for d in self.new.base.source(p).decls)

    def users_of(self, row, tests=False):
        """{file outside of the change: (line, how often)}"""
        return {p: x for p, x in self.users.get((row['path'], row['name']), {}).items() if tests or p not in self.new.tests}

    def beside_of(self, row):
        """The same for files that changed too, where the line that uses it did not."""
        return {p: x for p, x in self.beside.get((row['path'], row['name']), {}).items() if p not in self.new.tests}

    def as_type(self, row, path):
        """Whether a file of TypeScript needs only the shape of it: nothing of what it does can break there."""
        f = self.new.base.source(path)
        if not f.language or f.language.family != 'js':
            return False
        taken = [f.code[i.at:i.end] for i in f.imports if any(row['short'] in x for x in i.names)]
        return row['kind'] in ('interface', 'type') or bool(taken) and all(re.match(r'\s*(?:import|export)\s+type\b', t) or re.search(r'\btype\s+' + re.escape(row['short']) + r'\b', t) for t in taken)

    def tested_by(self, row):
        return self.tests.get((row['path'], row['name']), set())


def system_map(new, old, files, reach, name_of):
    """The systems that the change touches, those that use what it changed, and how they lean on each other: new links, links that are gone, and the others."""
    code = [f for f in files if f.type in ('Code', 'Templates') and not f.aside]
    touched = {f.system for f in code}
    base, now, before = new.base, collections.defaultdict(lambda: [0, collections.Counter(), []]), collections.Counter()

    def lean(project, paths, table, name_of):
        for p in paths:
            if p not in project.base.known or p in project.tests:
                continue
            f, a = project.base.source(p), name_of(p)
            for u in project.base.uses(p)[0]:
                b = name_of(u.path)
                if a != b and u.path not in project.tests:
                    row = table[a, b]
                    row[0] += u.n
                    row[1][u.name or u.path.rsplit('/', 1)[-1]] += u.n
                    if len(row[2]) < 4:
                        row[2].append([p, f.line(u.offsets[0])])
    inside = [p for name in sorted(touched) for p in new.systems.get(name, ())]
    lean(new, inside, now, name_of)
    was, is_ = (collections.defaultdict(lambda: [0, collections.Counter(), []]) for _ in range(2))
    lean(old, [f.was for f in code if f.state != 'added'], was, name_of)
    lean(new, [f.path for f in code if f.state != 'removed'], is_, name_of)
    for key in {*now, *was}:
        before[key] = now[key][0] - is_[key][0] + was[key][0] if key in now else was[key][0]
    row = lambda key, state, x: {'from': key[0], 'to': key[1], 'state': state, 'n': x[0], 'names': [n for n, _ in x[1].most_common(8)], 'places': x[2]}
    links = [row(k, 'new' if not before[k] else 'same', x) for k, x in now.items() if x[0]]
    links += [row(k, 'gone', x) for k, x in was.items() if not now.get(k, [0])[0] and before[k] and k[0] in touched]
    hit = collections.defaultdict(lambda: [0, collections.Counter(), []])  # code outside of the change that uses what was changed
    for (path, name), users in reach.users.items():
        for p, (line, n) in users.items():
            a, b = name_of(p), name_of(path)
            if a != b and p not in new.tests:
                x = hit[a, b]
                x[0] += n
                x[1][name] += n
                if len(x[2]) < 4:
                    x[2].append([p, line])
    reached = {a for a, _ in hit} - touched
    beside = collections.defaultdict(lambda: [0, collections.Counter(), []])
    lean(new, [p for name in sorted(reached) for p in new.systems.get(name, ())], beside, name_of)
    links += [row(k, 'same', x) for k, x in beside.items() if k[1] in touched]
    known = {(l['from'], l['to']): l for l in links if l['state'] != 'gone'}
    for k, x in hit.items():
        if k not in known:
            known[k] = row(k, 'same', x)
            links.append(known[k])
        known[k]['hit'] = {key: v for key, v in row(k, '', x).items() if key in ('n', 'names', 'places')}
    met = {x for l in links if l['state'] != 'same' for x in (l['from'], l['to'])}
    rows = []
    for name in dict.fromkeys([*new.systems, *old.systems, *sorted(touched)]):
        some = [f for f in files if f.system == name]
        lines = sum(base.source(p).line_count for p in new.systems.get(name, ()))
        state = 'gone' if name in old.systems and name not in new.systems else 'new' if name in touched and name not in old.systems else 'changed' if name in touched or any(not f.aside for f in some) else 'reached' if name in reached else 'met' if name in met else 'untouched'
        about = '' if state in ('untouched', 'gone') else next((s for s in map(new.about, new.paths_of(name)) if s), '')
        rows.append({'name': name, 'state': state, 'about': clip(about, 120), 'lines': lines, 'files': len(new.systems.get(name, ())), 'changed': len(some), 'added': sum(f.added for f in some if not f.aside), 'removed': sum(f.removed for f in some if not f.aside)})
    return rows, links


def look_first(rows, reach, tests_there):
    """The changed code that deserves the first look: used in many places, long, branchy, with another signature, or without a test that names it."""
    out = []
    for r in rows:
        if r.get('same') or not r['lines'] or r['path'] in reach.new.tests or reach.new.is_extra(r['path']) or r['state'] == 'removed':
            continue
        users, tests = reach.users_of(r), reach.tested_by(r)
        forks = (r.get('branches') or [None, None])[1] or 0
        was = (r.get('branches') or [None, None])[0]
        why, weight = [], math.log2(1 + r['lines'])
        if r.get('signature') and r['state'] != 'added':
            why.append('takes or returns something else now')
            weight *= 1.6 if users else 1.2
        if users:
            systems = {reach.new.system_of(p) for p in users}
            why.append(f'used in {count(len(users), "file")} outside the change' + (f', in {count(len(systems), "system")}' if len(systems) > 1 else ''))
            weight *= 1 + math.log2(1 + len(users)) / 2
        if forks >= 8:
            why.append(f'{was} → {forks} branches' if was is not None and was != forks else f'{forks} branches')
            weight *= 1 + forks / 25 * min(1, .3 + r['lines'] / r['size'])  # a few lines in a big function are no big change
        if tests_there and not tests and r['kind'] in CALLED and r['kind'] != 'constructor' and r['public']:
            why.append('no test names it')
            weight *= 1.3
        if r['lines'] >= 40 or r['state'] == 'changed' and r['size'] >= 40:
            why.append(f'{r["lines"]} lines new' if r['state'] == 'added' else f'{r["written"]} of {r["size"]} lines new or changed' if r['written'] else f'{count(r["lines"], "line")} taken out')
        r.update(users=len(users), tests=len(tests), weight=round(weight, 2))
        out.append((weight, r, why))
    out.sort(key=lambda x: -x[0])
    return [{'name': r['name'], 'path': r['path'], 'state': r['state'], 'places': r['places'], 'why': why, 'lines': r['lines'], 'branches': (r.get('branches') or [None, None])[1], 'users': r['users'], 'tests': r['tests'], 'weight': r['weight']} for _, r, why in out[:40] if why]


def draw_impact(new, rows, reach):
    """The changed declarations and the code outside of the change that names them, as things and links."""
    things, links, kinds = {}, [], {'changed': 'Changed', 'added': 'New', 'removed': 'Gone', 'user': 'Uses it, not part of the change', 'beside': 'Uses it, in a file that changed elsewhere', 'group': 'Several files that use it'}
    users = lambda r: {**reach.beside_of(r), **reach.users_of(r)} if r['state'] != 'added' else reach.users_of(r)
    ranked = sorted((r for r in rows if users(r)), key=lambda r: (-len(reach.users_of(r)), -len(users(r))))[:26]
    crowd = {p for r in ranked for p in users(r)}
    called = shown_names(crowd)
    for r in ranked:
        key = f'{r["path"]}#{r["name"]}'
        things[key] = {'id': key, 'name': r['name'] if len(r['name']) < 40 else r['short'], 'kind': r['state'] if r['state'] in kinds else 'changed', 'system': new.system_of(r['path']), 'users': len(reach.users_of(r)), 'code': [f"{r['places'][0][0]}:{r['places'][0][1]}"] if r['places'] else [], 'file': r['path']}
        by = collections.defaultdict(list)
        for p, (line, n) in users(r).items():
            by[new.system_of(p) if len(crowd) > 34 else p].append((p, line, n))
        for who, some in by.items():
            if who not in things:
                things[who] = {'id': who, 'name': called.get(who, who), 'kind': 'group' if len(crowd) > 34 else 'beside' if some[0][0] in reach.changed else 'user', 'system': new.system_of(some[0][0]), 'code': [f'{some[0][0]}:{some[0][1]}']}
            links.append({'from': who, 'to': key, 'kind': 'uses', 'n': sum(n for _, _, n in some), 'code': [f'{p}:{line}' for p, line, _ in some[:3]], **({'text': 'as a type'} if all(reach.as_type(r, p) for p, _, _ in some) else {})})
    return {'things': list(things.values()), 'links': links, 'kinds': {k: v for k, v in kinds.items() if any(t['kind'] == k for t in things.values())}}


# ---------------------------------------------------------------- the command

def diff(args):
    began = time.time()
    home = root = project_root(args.project)
    if not said(root, 'rev-parse', '--git-dir'):
        die(f'{root} is not a git repository, so there are no two states to compare')
    top = Path(said(root, 'rev-parse', '--show-toplevel') or root).resolve()
    only, without = ([p.replace('\\', '/').rstrip('/') for p in given or []] for given in (args.path, args.without))
    inside = root.relative_to(top).as_posix() if top != root else ''
    if inside:  # one project of several in a repository
        only, without, root = [f'{inside}/{p}' for p in only] or [inside], [f'{inside}/{p}' for p in without], top
    decided = corrections(home, inside)
    s = sides(root, args)
    everything = changed_files(root, s)
    listed = [f for f in everything if (not only or any(under(f.path, p) for p in only)) and not any(under(f.path, p) for p in without)]
    outside, tools = len(everything) - len(listed), 0
    where = ' or '.join(x for x in ('outside of ' + ' and '.join(only) if only else '', 'in ' + ' and '.join(without) if without else '') if x)
    kept = set(without_ours([f.path for f in listed]))
    rest = [f for f in listed if f.path in kept]  # reports, and a freshly installed copy of this skill, would bury the work that this is about
    if rest:
        tools, listed = len(listed) - len(rest), rest
    if not listed:
        if everything:
            die(f'nothing changed in {s.what} but {count(len(everything), "file")} {where}')
        waiting = said(root, 'status', '--porcelain')
        die(f'nothing changed in {s.what}.' + (f' There is uncommitted work in {count(len(waiting.splitlines()), "file")}: use --working.' if args.staged and waiting else ''))
    hook = None
    if any(f.path.endswith('.meta') or re.search(r'(^|/)(Assets|Packages|ProjectSettings)/', f.path) for f in listed):
        from .unity.change import UnityChange, projects
        hook = UnityChange(root, s, projects(root, listed), decided.get('leaveOut', ())) if projects(root, listed) else None
    files = pair_up(root, s, listed, hook.pairs(listed) if hook else None)
    if hook:
        files = hook.without_metas(files)
    fill(root, files)
    new_tree, old_tree = Tree(root, s.at), Tree(root, s.old)
    new = new_tree.project(decided)
    new.base
    moved = {f.path for f in files} | {f.was for f in files}
    same = lambda p: old_tree.hash.get(p) == new_tree.hash[p] if s.at is not None else p in old_tree.hash and p not in moved
    old = old_tree.project(decided, {p: new.base.sources[p] for p in new.code if p not in moved and same(p)})
    old.base

    def system_name(path):
        """The system of a file, also of one that is gone."""
        found = new.system_of(path)
        if path in new.beside or found in new.systems and found != new.name:
            return found
        before_ = old.system_of(path)
        return before_ if before_ not in new.systems else found
    for f in files:
        raw = f.new if f.new is not None else f.old or b''
        f.aside = why_aside(f.path) or new.aside.get(f.path) or old.aside.get(f.was) or ('generated' if MADE.search(raw[:1500].decode('utf-8', 'replace')) else None)
        f.type = (hook.type_of(f) if hook else None) or type_of(f)
        inside = os.path.dirname(f.path)
        f.system = AT_END.get(f.type) or (SETUP_NAME if f.type in ('Settings', 'Other') and ('/' not in f.path or inside.startswith('.')) else system_name(f.path))
        if language_of(f.path) and not f.aside and not f.binary:
            keep = lambda project, path, raw: project.base.sources.get(path) or (Source(path, raw) if raw is not None else None)
            f.before, f.after = keep(old, f.was, f.old) if f.state != 'added' else None, keep(new, f.path, f.new) if f.state != 'removed' else None
            f.before, f.after = (x if x and x.language else None for x in (f.before, f.after))
    patches(root, s, files)
    notes_on_lines(files)

    code = [f for f in files if (f.before or f.after) and f.old != f.new]
    groups, rows = compare_code(code)
    reach = Reach(new, old, code, rows)
    tests_there = bool(new.tests)
    for f in code:
        if f.type == 'Tests':
            was, now = cases(f.before) if f.before else {}, cases(f.after) if f.after else {}
            f.cases = {'added': [n for n in now if n not in was], 'removed': [n for n in was if n not in now], 'off': [n for n in now if now[n][1] and not was.get(n, (0, False))[1]], 'n': len(now), 'lines': {n: x[0] for n, x in now.items()}}
            told = [count(len(f.cases['added']), 'new test')] if f.cases['added'] and f.state != 'added' else []
            told += [f'{len(f.cases["removed"])} gone'] if f.cases['removed'] and f.state != 'removed' else []
            f.say = f.say or ', '.join(told) or (count(f.cases['n'], 'test') if f.state == 'added' and f.cases['n'] else '')
    of_assets, found = hook.values(files) if hook else [], set()
    hide_rows(of_assets, found)
    values = compare_values(files, found) + of_assets
    kept, cut, each = [], 0, collections.Counter()
    for r in values:
        each[r['path']] += 1
        if each[r['path']] <= VALUES_EACH:
            kept.append(r)
        else:
            cut += 1
    order_ = {'Package': 0, 'Action or image': 1, 'Setting': 2, 'In the code': 3}
    values = sorted(kept, key=lambda r: (bool(r.get('aside')), order_.get(r['what'], 4)))
    out = report_folder(args.out, home, s.name)
    earlier = read_own(out / 'changes.json')
    for folder in ('before', 'after'):
        if earlier and (out / folder).is_dir():  # from an earlier run of this command
            shutil.rmtree(out / folder)
    pictures = picture_pairs(s, files, out)
    for f in files:
        other_words(f)
    first = look_first(rows, reach, tests_there)
    judged = {(r['path'], r['name']): {k: r[k] for k in ('users', 'tests', 'weight') if k in r} for r in rows}
    for g in groups:
        g.update(judged.get((g['path'], g['name']), {}) if g['kind'] != 'file' else {})
        for m in g['members']:
            m.update(judged.get((g['path'], m['name'] if g['kind'] == 'file' else f'{g["name"]}.{m["name"]}'), {}))
    systems, links = system_map(new, old, [f for f in files], reach, system_name)
    findings = sorted(check(root, s, new, old, files, rows, reach, values, links) + (hook.findings(files, rows) if hook else []), key=lambda x: ('high', 'mid', 'low').index(x['level']))
    for f in files:  # not before the checks, which have to see what they warn of
        shown_ = iter(hide_lines(f.path, [line for h in f.hunks for _, line in h['lines']], found))
        for h in f.hunks:
            h['lines'] = [[mark, next(shown_)] for mark, _ in h['lines']]
    for g in groups:
        for m in (g, *g['members']):
            m.update({k: hide_lines(g['path'], m[k], found) if isinstance(m[k], list) else hide_lines(g['path'], [m[k]], found)[0] for k in ('say', 'signature') if m.get(k)})
    cut_lines(files)

    weight, rank = collections.Counter(), {}
    for f in files:
        weight[f.system] += (f.added + f.removed) * (not f.aside) + 1
        rank[f.system] = min(rank.get(f.system, 9), 0 if f.type in ('Code', 'Templates', 'Shader', 'Database', 'Interfaces') else 1 if f.system not in AT_END.values() and f.system != SETUP_NAME else 2 + ('Tests', 'Packages', SETUP_NAME, 'CI and deployment', 'Docs').index(f.system))
    order = sorted(weight, key=lambda name: (rank[name], -weight[name], name))
    place = {name: i for i, name in enumerate(order)}
    files.sort(key=lambda f: (place[f.system], bool(f.aside), f.type not in FIRST, -(f.added + f.removed), f.path))
    shown = [{'path': f.path, **({'aside': f.aside} if f.aside else {}), 'type': f.type, 'system': f.system, 'state': f.state, 'added': f.added, 'removed': f.removed, 'say': f.say, 'first': f.first, 'shown': not f.cut,
              **({'was': f.was} if f.was != f.path else {}), **({'size': f'{f.size / 1024:,.0f} KB'} if f.binary and f.size else {}), 'hunks': f.hunks} for f in files]
    left = []
    if hook and hook.hidden:
        left.append(f'{count(hook.hidden, ".meta file")} of these files changed with them and are not listed')
    if outside > 0:
        left.append(f'{count(outside, "more file")} of this change {"lies" if outside == 1 else "lie"} {where} and {"is" if outside == 1 else "are"} not part of this report')
    if tools:
        left.append(f'{count(tools, "more file")} of this change {"belongs" if tools == 1 else "belong"} to the skill that draws this page, or to its reports, and {"is" if tools == 1 else "are"} not listed')
    if cut or len(values) > VALUES_ALL:
        left.append(f'of files with very many changed values only the first {VALUES_EACH} are read ({cut + max(0, len(values) - VALUES_ALL):,} are left out)')
    tests = [{'path': f.path, 'state': f.state, 'n': f.cases['n'], 'added': f.cases['added'][:60], 'removed': f.cases['removed'][:60], 'lines': {n: f.cases['lines'][n] for n in f.cases['added'][:60]}} for f in files if getattr(f, 'cases', None) and (f.cases['added'] or f.cases['removed'])]
    of_code = [g for g in groups if g['path'] not in new.tests and not TEST_PATH.search(g['path'])]
    order_g, called = {f.path: i for i, f in enumerate(files)}, shown_names(f.path for f in files)
    for g in of_code:
        if g['kind'] == 'file':
            g['name'] = called.get(g['path'], g['name'])
    for r in values:
        head, sign, rest = r['name'].partition(' › ')
        if head == r['path'].rsplit('/', 1)[-1]:
            r['name'] = called.get(r['path'], head) + sign + rest
    of_code.sort(key=lambda g: (order_g.get(g['path'], 999), {'file': 1}.get(g['kind'], 0), g['places'][0][1] if g['places'] else 0))
    systems_ = {f.path: f.system for f in files}
    for g in of_code:
        g['system'] = systems_.get(g['path'], '')
    data = {'root': root.as_posix(), 'project': new.name, 'at': s.at, 'from': s.old, 'web': code_host(root, s.at) if s.at not in (None, 'index') else None, 'what': s.what, 'made': datetime.now().strftime('%Y-%m-%d %H:%M'), 'left': '; '.join(left), 'commits': s.commits[:200],
            'files': shown, 'groups': order, 'systems': systems, 'systemLinks': links, 'values': values[:VALUES_ALL], 'valueGroups': [g for g in groups_of_values([r for r in values if not r.get('aside')]) if g['n'] > 1], 'looked': LOOKED_FOR + (hook.looked if hook else ''), 'plain': new.plain(f.path for f in files if f.after),
            'pictures': pictures, 'members': of_code, 'tests': tests, 'first': first, 'impact': draw_impact(new, rows, reach), 'findings': findings}
    data = hide_all(data, found)
    if out.parent.name == FOLDER:
        del data['root']  # the report lies in the project
    write_json(out / 'changes.json', data)
    known = read_json(out / 'request.json') or {}
    asked = {k: (s.at[:12] if k == 'commit' else getattr(args, k)) for k in ('staged', 'working', 'commit', 'range', 'since', 'pr', 'path', 'without') if getattr(args, k)}
    write_json(out / 'request.json', {**known, **({} if out.parent.name == FOLDER else {'project': home.as_posix()}), 'name': known.get('name') if known.get('paths') else data['what'], 'diff': asked})
    digest(root, s, data, rows, reach, out)
    print(f'({len(new.code):,} code files read twice, before and after, in {time.time() - began:.1f} s)')


def digest(root, s, d, rows, reach, out):
    """What the agent reads before it opens a single file."""
    files, values, base = d['files'], d['values'], lambda p: p.rsplit('/', 1)[-1]
    real = [f for f in files if not f.get('aside')]
    print(f"# {d['what'][:1].upper() + d['what'][1:]}: {count(len(real), 'file')}, +{sum(f['added'] for f in real):,} −{sum(f['removed'] for f in real):,}" + (f'; {d["left"]}' if d['left'] else ''))
    aside = [f for f in files if f.get('aside')]
    if aside:
        print(f"Not to be read line by line: {count(len(aside), 'file')}, +{sum(f['added'] for f in aside):,} −{sum(f['removed'] for f in aside):,} (" + ', '.join(f'{k} {n}' for k, n in collections.Counter(f['aside'] for f in aside).most_common()) + ')')
    for c in d['commits'][:30]:
        body = re.sub(r'\n{2,}', '\n', c['body']) if len(d['commits']) < 8 else ''
        said_ = clip(body, 9000 // len(d['commits']))
        print(f"- {c['hash']} {c['date']} {c['title']}" + ('\n  ' + said_.replace('\n', '\n  ') if body else '') + (f"\n  This is not all of it. The rest: git show -s {c['hash']}" if len(said_) < len(body) else ''))
    print('\n## Where')
    for name in d['groups'][:24]:
        inside = [f for f in files if f['system'] == name]
        kinds, states = collections.Counter(f['type'] for f in inside), collections.Counter(f['state'] for f in inside)
        print(f"- {name}: {count(len(inside), 'file')}, +{sum(f['added'] for f in inside):,} −{sum(f['removed'] for f in inside):,} (" + ', '.join(f'{k} {n}' for k, n in kinds.most_common(5)) + ')' + ''.join(f', {states[k]} {w}' for k, w in (('added', 'new'), ('removed', 'deleted'), ('renamed', 'moved')) if states[k]))
    if len(d['groups']) > 24:
        print(f"- and {len(d['groups']) - 24} more")
    fresh, lost, hit = ([l for l in d['systemLinks'] if test(l)] for test in (lambda l: l['state'] == 'new', lambda l: l['state'] == 'gone', lambda l: l.get('hit')))
    tell = lambda l: f"{l['from']} → {l['to']} ({listing(l['names'], 4)}; {l['places'][0][0]}:{l['places'][0][1]})"
    if fresh or lost or hit:
        print('\n## How the systems lean on each other')
        for l in fresh[:14]:
            print('- NEW: ' + tell(l))
        for l in lost[:10]:
            print('- gone: ' + tell(l))
        for l in sorted(hit, key=lambda l: -l['hit']['n'])[:14]:
            print('- uses what was changed: ' + tell({**l, **l['hit']}))
    if d['first']:
        print('\n## Where to look first (changed code by its reach, size, branches and tests)')
        for x in d['first'][:16]:
            print(f"- {x['name']} [{x['places'][0][0]}:{x['places'][0][1]}-{x['places'][0][2]}] {x['state']}: " + ', '.join(x['why']))
    sign = {'added': '+', 'removed': '−', 'changed': '~', 'moved': '→', 'renamed': '→'}
    if d['members']:
        print('\n## Code (~ changed, + new, − gone, → moved or renamed)')
        same = [r for r in rows if r.get('same')]
        if same:
            print(f"Only moved or renamed, with the same code inside: {listing([r['name'] + (' (was ' + base(r['was']) + ')' if r.get('was') else '') for r in same], 12)}")
        for g in d['members'][:60]:
            some = [m for m in g['members'] if not m.get('same')]
            words = [f"{sign[m['state']]}{m['name']}" + (f":{m['places'][0][1]}" if m['places'] else '') + (' (new signature)' if m.get('signature') else f" ({clip(m['say'], 70)})" if m.get('say') and m['kind'] in ('field', 'value', 'property') else '') for m in some[:14]]
            place = f"{g['places'][0][0]}:{g['places'][0][1]}" if g['places'] else g['path']
            head = f"{sign[g['state']] if g['state'] != 'changed' else ''}{g['name']}"
            if words or g['state'] != 'changed' or g.get('say'):
                print(f"- {head} [{place}]" + (f" {g['kind']}, {g['count']}" if g.get('count') else '') + (f" (was {g['was']})" if g.get('was') else '') + (': ' + ', '.join(words) if words else '') + (f' and {len(some) - 14} more' if len(some) > 14 else '') + (f'; {g["say"]}' if g.get('say') else ''))
        if len(d['members']) > 60:
            print(f"- and {len(d['members']) - 60} more, all in changes.json under \"members\"")
    if d['tests']:
        print(f"\n## Tests: +{sum(len(t['added']) for t in d['tests'])} −{sum(len(t['removed']) for t in d['tests'])}")
        for t in d['tests'][:14]:
            print(f"- {t['path']} ({t['state']}, {count(t['n'], 'test')})" + (f": + {listing(t['added'], 6)}" if t['added'] else '') + (f"; − {listing(t['removed'], 6)}" if t['removed'] else ''))
    docs = [f for f in files if f['type'] == 'Docs']
    if docs:
        print('\n## Docs (what was wanted often stands here)')
        for f in sorted(docs, key=lambda f: (f['state'] != 'added', -f['added']))[:12]:
            print(f"- {f['path']}{' (new)' if f['state'] == 'added' else ' (deleted)' if f['state'] == 'removed' else ''} +{f['added']} −{f['removed']}" + (f": {clip(f['say'], 150)}" if f['say'] else ''))
        if len(docs) > 12:
            print(f'- and {len(docs) - 12} more')
    if values:
        print(f'\n## Changed values: {len(values)}')
        for g in [g for g in d['valueGroups'] if g['n'] > 5 and g['what'] not in ('Package', 'Action or image')][:20]:
            print(f"- {g['what']} · {g['label']}: {g['n']} in {count(g['files'], 'file')}" + (f", typically {g['typical']:+}%" if g.get('typical') else ''))
        things = collections.defaultdict(list)
        for r in values:
            things[r['what'], r['path'], r['name'] if r['label'] != 'Version' else ''].append(r)
        tell = lambda r: f"{r['name'] if r['label'] == 'Version' else r['label']} {short(r['before'], 50)} → {short(r['after'], 70)}" + (f" ({r['ratio']:+}%)" if r.get('ratio') is not None else '')
        for (what, path, name), some in list(things.items())[:40]:
            print(f"- {what}, {name or base(path)}: " + '; '.join(tell(r) for r in some[:10]) + (f'; and {len(some) - 10} more' if len(some) > 10 else ''))
        if len(things) > 40:
            print(f'- and {len(things) - 40} more, all in changes.json under "values"')
    if d['pictures']:
        print(f"\n## Pictures: {len(d['pictures'])}: " + ', '.join(f"{p['name']} ({'new' if not p.get('before') else 'deleted' if not p.get('after') else 'changed'})" for p in d['pictures'][:14]))
    by_file, beside = collections.defaultdict(list), collections.defaultdict(list)
    for r in rows:
        for table, users in ((by_file, reach.users_of(r)), (beside, reach.beside_of(r) if r['state'] != 'added' else {})):
            for p, (line, _) in users.items():
                table[p].append((r['name'] + (' (only as a type)' if reach.as_type(r, p) else ''), line))
    for title, table in (('What it reaches: code outside the change that uses what was changed', by_file), ('Unchanged lines in changed files that use it: their behaviour may be different now', beside)):
        if table:
            print('\n## ' + title)
        for path, some in sorted(table.items(), key=lambda x: -sum(not n.endswith('(only as a type)') for n, _ in x[1]))[:20]:
            print(f'- {path}:{some[0][1]}: {listing([n for n, _ in some], 7)}')
        if len(table) > 20:
            print(f'- and {len(table) - 20} more files')
    if d['findings']:
        print('\n## Worth a look (shown on the page by itself; check each before you repeat it)')
        for x in d['findings']:
            print(f"- [{x['level']}] {x['title']}: {x['text']}" + (' ' + ', '.join(f'{p[0]}:{p[1]}' for p in x['places'][:4]) if x['places'] else ''))
    else:
        print(f'\n## Worth a look: nothing found by comparing the files. Looked for: {d["looked"]}')
    if d['plain']:
        print(f"{only_lines(d['plain'])}. Read those lines yourself.")
    print(f'\nSaved: {(out / "changes.json").as_posix()}')
    print('To read the lines themselves: git -C "' + root.as_posix() + '" ' + ('diff --cached' if s.at == 'index' else f'diff {s.old[:10]}' + (f' {s.at[:10]}' if s.at else '')) + ' -- <path>')


def arguments(command):
    p = command('diff', diff, 'Read what a change did (staged files, uncommitted work, a commit, a range, a pull request) into changes.json')
    p.add_argument('--project', default='.', help='a folder of the repository; without it, the folder you are in')
    which = p.add_mutually_exclusive_group(required=True)
    which.add_argument('--staged', action='store_true', help='what the next commit would hold')
    which.add_argument('--working', action='store_true', help='all uncommitted work, new files included')
    which.add_argument('--commit', metavar='REV', help='one commit, e.g. HEAD or 0a591bd2')
    which.add_argument('--range', metavar='A..B', help='everything between two commits or branches; main...feature or just main compares with where they parted')
    which.add_argument('--since', metavar='WHEN', help='everything since a time, commits and uncommitted work together: "yesterday", "8 hours ago", 2026-01-31')
    which.add_argument('--pr', metavar='N', help='a pull request on GitHub or a merge request on GitLab, by its number or address; its commits are fetched if they are missing')
    p.add_argument('--path', action='append', help='only what changed in this folder or file; can be given many times')
    p.add_argument('--without', action='append', metavar='PATH', help='leave out what changed in this folder or file; can be given many times')
    p.add_argument('--out', help='the report folder; without it, one in the project')
