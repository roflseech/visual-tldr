"""Builds the example pages into the folder `site`: python examples/build.py [name …] [--pictures]

Each folder beside this file holds what an agent wrote for one page: report.json, the sets it made, and in request.json what
to read. The projects are public repositories, fetched here at a fixed commit, so a page comes out the same every time.
--pictures also takes the pictures for the README anew (needs Edge, Chrome or Chromium).
"""
import argparse
import html
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
VIZ = ROOT / 'skills' / 'visual-tldr' / 'scripts' / 'viz.py'
SITE, CLONES = ROOT / 'site', ROOT / 'dist' / 'projects'
EXAMPLES = json.loads((HERE / 'examples.json').read_text(encoding='utf-8'))


def run(*args, cwd=None):
    r = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace', env={**os.environ, 'PYTHONUTF8': '1'})
    if r.returncode:
        sys.exit(f'{" ".join(map(str, args))}\n{r.stdout[-3000:]}{r.stderr[-3000:]}')
    return r.stdout


def fetch(source):
    """A clone of the project at its commit. Files come when they are needed, and with `only` just those that the page needs."""
    home = CLONES / source['repository']
    if not (home / '.git').is_dir():
        run('git', 'clone', '--quiet', '--filter=blob:none', '--no-checkout', '-c', 'core.autocrlf=false', '-c', 'core.longpaths=true', f'https://github.com/{source["repository"]}', home)
    if source.get('only'):
        run('git', '-C', home, 'sparse-checkout', 'set', '--no-cone', *source['only'])
    run('git', '-C', home, '-c', 'advice.detachedHead=false', 'checkout', '--quiet', '--force', source['commit'])
    return home / source.get('folder', '')


def build(name, example):
    source = example.get('source') or {}
    home = fetch(source) if source.get('repository') else None
    out = home / 'visual-briefs' / name if home else ROOT / 'dist' / 'loose' / name
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(HERE / name, out)
    (out.parent / '.gitignore').write_text('*\n', encoding='utf-8')
    if home and (out / 'request.json').is_file():  # the scripts of a page read from there where the project is
        asked = json.loads((out / 'request.json').read_text(encoding='utf-8'))
        (out / 'request.json').write_text(json.dumps({**asked, 'project': home.as_posix()}), encoding='utf-8')
    again = (out / 'request.json').is_file() or json.loads((out / 'report.json').read_text(encoding='utf-8')).get('script')
    told = run(sys.executable, VIZ, 'refresh' if again else 'build', out, *(['--scripts'] if again else []))
    wrong = [line for line in told.split('\n') if 'PROBLEM' in line or 'hold a value that is another one' in line]
    print(f'{name}: ' + (told.strip() if wrong else 'built'))
    (SITE / name).mkdir(parents=True, exist_ok=True)
    shutil.copy(out / 'report.html', SITE / name / 'index.html')
    return out, bool(wrong)


def take(name, out, shots):
    """The pictures for the README, each in a light and a dark one."""
    for file, options in shots.items():
        for look in ('light', 'dark'):
            run(sys.executable, VIZ, 'picture', *options, f'--{look}', '--out', out, '--file', ROOT / 'docs' / f'{file}-{look}.png')
    print(f'{name}: {2 * len(shots)} pictures')


def front():
    """The first page of the site, with a card for each example that is built."""
    cards = []
    for name, x in EXAMPLES.items():
        if not (SITE / name / 'index.html').is_file():
            continue
        shot = next((s for s in x.get('pictures', {}) if all((ROOT / 'docs' / f'{s}-{look}.png').is_file() for look in ('light', 'dark'))), None)
        if shot:
            for look in ('light', 'dark'):
                shutil.copy(ROOT / 'docs' / f'{shot}-{look}.png', SITE / f'{shot}-{look}.png')
        picture = f'<picture><source media="(prefers-color-scheme: dark)" srcset="{shot}-dark.png"><img src="{shot}-light.png" alt="" loading="lazy"></picture>' if shot else ''
        cards.append(f'<a class="card" href="{name}/index.html">{picture}<h2>{html.escape(x["title"])}</h2><p>{html.escape(x["text"])}</p><small>{html.escape(x["from"])}</small></a>')
    page = (HERE / 'index.html').read_text(encoding='utf-8').replace('<!--cards-->', '\n'.join(cards))
    (SITE / 'index.html').write_bytes(page.encode('utf-8'))
    shutil.copy(ROOT / 'assets' / 'icon.png', SITE / 'icon.png')


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('names', nargs='*', metavar='name', help='only these examples')
    p.add_argument('--pictures', action='store_true', help='take the pictures for the README anew')
    args = p.parse_args()
    bad = False
    for name in args.names or EXAMPLES:
        out, wrong = build(name, EXAMPLES[name])
        bad |= wrong
        if args.pictures:
            take(name, out, EXAMPLES[name].get('pictures', {}))
    front()
    sys.exit(bad)


if __name__ == '__main__':
    main()
