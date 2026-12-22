"""Opens a finished page in a hidden browser: to check it, and to make a picture of a part of it."""
import argparse
import base64
import html
import json
import os
import re
import shutil
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

from .common import count, die, run, slug
from .pictures import as_text, size_of
from .sets import near

REDRAW = '''<!doctype html><meta charset="utf-8"><pre id="result"></pre><script>
const sources = %s, jobs = %s, out = [];
(async () => {
  for (const [source, box, most] of jobs) {
    try {
      const im = new Image();
      await new Promise((good, bad) => { im.onload = good; im.onerror = bad; im.src = sources[source]; }); // the clock of a hidden browser waits for this, but not for im.decode()
      const [left, top, right, bottom] = box || [0, 0, im.naturalWidth, im.naturalHeight], wide = right - left, high = bottom - top, k = most ? Math.min(1, most / Math.max(wide, high)) : 1;
      const canvas = document.createElement('canvas'), pen = canvas.getContext('2d');
      canvas.width = Math.max(1, Math.round(wide * k)); canvas.height = Math.max(1, Math.round(high * k));
      pen.imageSmoothingQuality = 'high';
      pen.drawImage(im, left, top, wide, high, 0, 0, canvas.width, canvas.height);
      out.push(canvas.toDataURL('%s', .88));
    } catch (e) { out.push(null); }
  }
  document.getElementById('result').textContent = JSON.stringify(out);
})();
</script>'''


def browser():
    for name in (os.environ.get('CHROME_PATH') or 'msedge', 'msedge', 'google-chrome', 'google-chrome-stable', 'microsoft-edge', 'chromium', 'chromium-browser', 'chrome'):
        if shutil.which(name):
            return shutil.which(name)
    places = [os.path.join(os.environ.get(v, ''), tail) for v in ('ProgramFiles(x86)', 'ProgramFiles', 'LocalAppData')
              for tail in (r'Microsoft\Edge\Application\msedge.exe', r'Google\Chrome\Application\chrome.exe')]
    places += ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge']
    places += sorted(map(str, Path(os.environ.get('PLAYWRIGHT_BROWSERS_PATH') or Path.home() / '.cache' / 'ms-playwright').glob('chromium-*/chrome-linux*/chrome')), reverse=True)  # what a sandbox in the cloud often has
    return next((p for p in places if os.path.isfile(p)), None)


@contextmanager
def for_now():
    """A folder that is gone afterwards, except for a file that the browser still holds."""
    folder = tempfile.mkdtemp(prefix='viz-')
    try:
        yield folder
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def load(exe, url, *options, size='1440,1000', seconds=90):
    """Opens an address in the hidden browser. Gives what it printed and the errors that the page did not catch, or None if it took too long."""
    with for_now() as profile:
        r = run(exe, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run', '--mute-audio', '--enable-logging=stderr', '--disable-extensions', '--force-color-profile=srgb', f'--user-data-dir={profile}',
                *(['--no-sandbox'] if hasattr(os, 'geteuid') and not os.geteuid() else []),  # as root, which is usual in a container, Chrome does not start without it
                f'--window-size={size}', '--virtual-time-budget=20000', *options, url, seconds=seconds)
    if r.returncode in (124, 127):
        return None
    said = re.findall(r'"(Uncaught[^"]*)"', r.stderr)
    return r.stdout + ''.join(f'\n<!--said:{line}-->' for line in dict.fromkeys(said))


def remake(jobs, kind='image/webp', most=25_000_000):
    """Draws pictures anew, smaller or only a part of them: [(data address, (left, top, right, bottom) or None, most pixels or None)] → [data address or None]. None if there is no browser."""
    exe = browser()
    if not exe:
        return None
    out, at = [], 0
    while at < len(jobs):
        sources, some = {}, []
        while at < len(jobs) and (not some or jobs[at][0] in sources or sum(map(len, sources)) + len(jobs[at][0]) < most):
            data, box, size = jobs[at]
            some.append([sources.setdefault(data, len(sources)), box, size])
            at += 1
        with for_now() as folder:
            page = Path(folder) / 'redraw.html'
            page.write_text(REDRAW % (json.dumps(list(sources)), json.dumps(some), kind), encoding='utf-8')
            m = re.search(r'<pre id="result">(\[.*?\])</pre>', load(exe, page.as_uri(), '--dump-dom') or '', re.S)
        out += json.loads(m.group(1)) if m else [None] * len(some)
    return out


def look(exe, page, mark, size='1440,1000'):
    """What the page says about itself after it has drawn everything."""
    out = load(exe, page.as_uri() + '#' + mark, '--dump-dom', size=size)
    m = re.search(r'<pre id="result">(\{.*?)</pre>', out or '', re.S)
    try:
        return json.loads(html.unescape(m.group(1)))
    except (AttributeError, ValueError):  # the page broke before it could say anything
        for line in re.findall(r'<!--said:(.*?)-->', out or ''):
            print('The page says: ' + line)
        return None


def check(page):
    """Errors, empty views, labels that are cut off: said right after a build, while they are cheap to mend."""
    exe = browser()
    if not exe:
        print('note: no Edge or Chrome found, so the page was not checked in a browser. Look at it yourself')
        return True
    result = look(exe, page, 'check')
    if result is None:
        print('PROBLEM: the page did not finish drawing in a browser.')
        return False
    if result['problems']:
        print(f'\nPROBLEMS on the page ({len(result["problems"])}), found by drawing it in a browser:\n  ' + '\n  '.join(result['problems'][:30]))
    else:
        print(f'\nDrawn in a browser without errors: {count(len(result["parts"]), "view")}: ' + ', '.join(f"{p['id']} {p.get('title') or ''}".strip() for p in result['parts']) + f'.\nLook at the important ones yourself with: picture --out "{page.parent.as_posix()}" v1 "<title of a chapter or view>"')
    for hint in dict.fromkeys(result.get('hints') or []):
        print('could be better: ' + hint)
    return not result['problems']


def named(known, part):
    """The id of a chapter (by title), a view (by title or id), or the head of the page."""
    if part == 'top':
        return 'top'
    views = [v for c in known['chapters'] for v in c['views']]
    for hit in ([c['id'] for c in known['chapters'] if part in (c['id'], c['title']) or slug(c['title']) == slug(part)], [v['id'] for v in views if part in (v['id'], v.get('title')) or slug(v.get('title') or '') == slug(part)], [v['id'] for v in views if part == v['view']]):
        if hit:
            return hit[0]
    raise LookupError(f'there is no chapter or view "{part}". Chapters: ' + ', '.join(c['title'] for c in known['chapters']) + '. Views: ' + ', '.join(f"{v['id']} {v.get('title') or ''}".strip() for v in views))


def page_data(page):
    return json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', page.read_text(encoding='utf-8'), re.S).group(1))


def openable(known, part):
    """Says when "thing=…" or "code=…" names something that the page can't open, since the picture would silently show the page without it."""
    what, _, rest = part.partition('=')
    if what == 'thing':
        hits = [t for t in known['things'] if rest in (t['id'], t['name'])] or [t for t in known['things'] if t.get('inline') and t['id'] == f'{t["inline"]}/{rest}']
        if not hits:
            raise LookupError(f'there is no thing "{rest}" on this page.' + near(rest, [t['id'] for t in known['things']]))
        t = hits[0]
        if not (set(t) - {'id', 'name', 'kind', 'icon', 'inline', 'places', 'x', 'y', 'r'}) and not any(t['id'] in (l['from'], l['to']) for l in known['links']):
            raise LookupError(f'"{t["name"]}" has no card, because nothing is known about it beyond its name' + (f'. A click on it opens its code: picture "code={t["places"][0][0].rsplit("/", 1)[-1]}:{t["places"][0][1]}"' if t.get('places') else ''))
    elif what == 'code':
        have = [*known['sources'], *(f['path'] for f in (known.get('changes') or {}).get('files', []))]
        for place in rest.split(','):
            name = re.sub(r':\d+(-\d+)?$', '', place)
            if not any(p == name or p.endswith('/' + name) for p in have):
                raise LookupError(f'the page does not hold the file "{name}".' + near(name, [p.rsplit('/', 1)[-1] for p in have]))


def picture_command(args):
    """Any number of parts costs three starts of the browser: one to measure, one to take them all, one to cut them apart."""
    if args.dark and args.light:
        for name in ('light', 'dark'):
            file = Path(args.file) if args.file else None
            file = file.with_name(f'{file.stem}-{name}{file.suffix}') if file and file.suffix and len(args.parts) < 2 else file
            picture_command(argparse.Namespace(**{**vars(args), 'light': name == 'light', 'dark': name == 'dark', 'file': file, 'show': False}))
        return
    out = Path(args.out).expanduser().resolve()
    page = out if out.suffix == '.html' else out / 'report.html'
    if not page.is_file():
        die(f'no page yet: run build first ({page.as_posix()})')
    exe = browser()
    if not exe:
        die('no Edge or Chrome found, so no picture. The page itself still works: ' + page.as_posix())
    given = Path(args.file).expanduser().resolve() if args.file else None
    folder = given if given and not given.suffix else given.parent if given else Path(tempfile.gettempdir()) / 'viz-pictures' / slug(page.parent.name)  # pictures for a quick look don't belong into the report
    folder.mkdir(parents=True, exist_ok=True)
    look_ = 'dark' if args.dark else 'light' if args.light else ''  # without either, the page looks as it does on this computer
    width, theme = args.width or 1400, f'&theme={look_}' * bool(look_) + f'&width={args.width or 1400}'  # while the page draws, the hidden window is narrower than its picture will be
    start = given.stem + '-' if given and given.suffix else ''  # several pictures can't have one name, so it becomes the beginning of theirs
    file = lambda part: given if start and len(args.parts) < 2 else folder / f'{start}{slug(part)}{look_ and "-" + look_}.png'
    made, screens, wanted, lost, known = [], [], {}, [], page_data(page)
    for part in dict.fromkeys(args.parts or ['page']):
        try:  # one wrong name does not stop the others
            if part == 'page' or part.startswith(('thing=', 'code=')):
                openable(known, part)
                screens.append(part)
            else:
                wanted[named(known, part)] = file(part)
        except LookupError as e:
            lost.append(str(e.args[0]))
    if lost and not screens and not wanted:
        die('; '.join(lost))
    if args.height and wanted:
        print('note: --height counts for "page", "thing=…" and "code=…" only; a chapter or a view is as high as it is')
    if args.click and screens:
        print('note: --click counts for chapters and views only')
    for part in screens:  # the first screen, with a card or some code open
        made.append(file(part))
        made[-1].unlink(missing_ok=True)
        load(exe, page.as_uri() + '#' + ('' if part == 'page' else quote(part, safe='=:,/')) + theme, f'--screenshot={made[-1]}', size=f'{width},{args.height or 1000}')
    if wanted:
        theme += ''.join('&click=' + quote(x, safe='') for x in args.click or ())
        for old in wanted.values():
            old.unlink(missing_ok=True)
        for batch in batches(exe, page, list(wanted), theme, width):
            mark, height = 'alone=' + quote(','.join(b['id'] for b in batch), safe=',') + theme, max(b['top'] + b['height'] for b in batch) + 8
            shot = folder / f'.shot-{os.getpid()}.png'
            load(exe, page.as_uri() + '#' + mark, f'--screenshot={shot}', size=f'{width},{height}')
            made += [wanted[b['id']] for b in batch]
            if shot.is_file():
                raw, boxes = shot.read_bytes(), []
                wide, high = size_of(raw)
                shot.unlink()
                for b in batch:  # a view is cut out at its own width with its shadow, a chapter keeps the width of the page and ends where the next one begins
                    view = re.fullmatch(r'v\d+', b['id'])
                    left, right, rim = (max(0, b['left']), min(wide, b['left'] + b['width']), 2) if view else (0, wide, 0)
                    boxes.append((left, max(0, b['top'] - rim), right, min(high, b['top'] + b['height'] + rim)))
                for b, data in zip(batch, remake([(as_text('image/png', raw), box, None) for box in boxes], 'image/png')):
                    if data:
                        wanted[b['id']].write_bytes(base64.b64decode(data.partition(',')[2]))
    missing = [p for p in made if not p.is_file()]
    if missing:
        die('the browser made no picture. The page itself still works: ' + page.as_posix())
    if os.environ.get('CLAUDECODE') and args.show and len(made) == 1 and not lost:
        # Claude Code shows a command's output as a picture when the output is one image data URI. Other tools would print it as text.
        sys.stdout.write('data:image/png;base64,' + base64.b64encode(made[0].read_bytes()).decode())
    else:
        print('\n'.join(f'Picture: {p.as_posix()}' for p in made) + ('' if look_ else '\n(in the colours this computer is set to; --light or --dark choose)'))
    if lost:
        die('; '.join(lost))


def batches(exe, page, ids, theme, width):
    """What fits below each other into one picture; browsers can't make one taller than about 16,000 pixels."""
    def measure(some):
        found = look(exe, page, 'alone=' + quote(','.join(some), safe=',') + theme + '&measure', f'{width},1000')
        for problem in dict.fromkeys((found or {}).get('problems') or ()):
            print('PROBLEM: ' + problem)
        return found['parts'] if found else die('the page did not finish drawing in a browser')
    parts, out, start = measure(ids), [], 0
    for p in parts:
        if out and p['top'] + p['height'] - start < 14000:
            out[-1].append(p['id'])
        else:
            out.append([p['id']])
            start = p['top']
    return [parts] if len(out) == 1 else [measure(b) for b in out]  # with other parts gone, the page is laid out anew


def arguments(command):
    p = command('picture', picture_command, 'Makes pictures of chapters, of views or of the whole page')
    p.add_argument('parts', nargs='*', help='titles of chapters or views (or ids such as v3), "top" for the title with the summary and the tiles, "page" for the first screen, "thing=<id>" or "code=<file:lines>" for a card or a code window; several at once are quicker than one by one')
    p.add_argument('--out', required=True, help='the report folder')
    p.add_argument('--dark', action='store_true', help='in dark colours; with --light as well, one picture of each; without both, as the page looks on this computer')
    p.add_argument('--light', action='store_true', help='in light colours')
    p.add_argument('--width', type=int, help='of the page; 1400 without it')
    p.add_argument('--height', type=int, help='of the screen, for "page", "thing=…" and "code=…"')
    p.add_argument('--click', action='append', metavar='TEXT', help='first click the button, tab or box with this text in it, to see a view in another state; can be given many times')
    p.add_argument('--file', help='where to put the picture, or a folder for several (with a file name, their names begin with it); a temporary folder without it')
    p.add_argument('--show', action='store_true', help='print the picture itself, which Claude Code shows in the chat')
