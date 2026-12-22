"""How the values of one asset changed from commit to commit: the story behind a number."""
import json
from datetime import datetime
from pathlib import Path

from ..common import blobs, count, die, from_lfs, git
from .assets import OWN, asked_for, flat, known_field, objects, one_file, parse, rename, save_views, short, spaced, words_of

ROWS, COLUMNS = 40, 8  # what still fits into a table


def values(u, data):
    """{field path: (value, script name, script file)} of an asset, a prefab or a scene, as it was saved at some time."""
    out, names = {}, {}
    docs = [(number, key, *parse(body)) for number, key, body in objects(data.decode('utf-8', 'replace').replace('\r\n', '\n'))]
    on = {key: str(f.get('m_Name') or '') for number, key, _, f in docs if number == 1}
    own = [d for d in docs if d[0] == 114]
    for _, _, _, fields in own:
        name, script = u.script(fields)
        holder = on.get((fields.get('m_GameObject') or {}).get('fileID')) or (fields.get('m_Name') if len(own) > 1 else '')
        known = u.schema.fields(name, u.schema.file(script)) if script else {}
        start = f'{holder}: ' if len(own) > 1 and holder else ''
        names[start] = names.get(start, 0) + 1
        for path, v in flat({k: u.plain(v, known.get(k)) for k, v in rename(known, fields).items() if not OWN.match(k)}):
            out[f'{start}{path}' if names[start] < 2 else f'{start}{name}.{path}'] = (v, path, name, script)
    return out


def history(u, args):
    path = one_file(u, args.history)
    log = git(u.root, 'log', f'-{args.commits}', '--follow', '--format=%x01%h%x09%cs%x09%s', '--name-only', '--', path)
    if not log:
        die(f'git knows no commit of {path}')
    steps = []
    for part in log.split('\x01')[1:]:
        head, *names = [line for line in part.split('\n') if line]
        steps.append(dict(zip(('hash', 'date', 'title'), head.split('\t', 2)), path=names[0] if names else path))
    steps.reverse()  # the oldest first
    found = blobs(u.root, [f"{s['hash']}:{s['path']}" for s in steps])
    versions = [{**s, 'data': from_lfs(u.root, found[f"{s['hash']}:{s['path']}"])} for s in steps if found.get(f"{s['hash']}:{s['path']}")]
    if any(v['data'].startswith(b'version https://git-lfs') for v in versions):
        die(f'{path} lies in Git LFS, and its earlier versions have not been fetched')
    today = (u.root / path).read_bytes()
    if not versions or today.replace(b'\r\n', b'\n') != versions[-1]['data'].replace(b'\r\n', b'\n'):
        versions.append({'hash': '', 'date': datetime.now().strftime('%Y-%m-%d'), 'title': 'not committed', 'data': today})
    if not versions[0]['data'].startswith(b'%YAML'):
        die(f'{path} is not one of Unity\'s text files')
    for v in versions:
        v['values'] = values(u, v['data'])
    rows, added, removed = {}, set(), set()  # field: [(version, value), …], only where it changed
    for i, v in enumerate(versions):
        for name, (value, inner, kind, script) in v['values'].items():
            if name not in rows:
                rows[name] = {'steps': [(i, value)], 'about': (inner, kind, script)}
                if i:
                    added.add(name)
            elif rows[name]['steps'][-1][1] != value:
                rows[name]['steps'].append((i, value))
        removed |= {n for n in rows if n not in v['values'] and i} if i == len(versions) - 1 else set()
    field = lambda r: known_field(u.schema, r['about'][1], r['about'][0], r['about'][2])
    changed = {n: r for n, r in rows.items() if len(r['steps']) > 1 and asked_for(args, n, field(r))}
    day = lambda v: f"{int(v['date'][8:])} {datetime.strptime(v['date'], '%Y-%m-%d').strftime('%b')}"
    print(f'# {path}: {count(len(steps), "commit")}, {steps[0]["date"]} to {steps[-1]["date"]}' + (', and changes that are not committed' if not versions[-1]['hash'] else ''))
    order = sorted(changed, key=lambda n: (-len(changed[n]['steps']), list(rows).index(n)))
    for n in order[:80]:
        r, f = changed[n], field(changed[n])
        first = r['steps'][0]
        print(f"- {n}{f' ({f.unit})' if f and f.unit else ''}: {short(first[1])}" + (f" ({day(versions[first[0]])}, new)" if first[0] else '')
              + ''.join(f" → {short(value)} ({day(versions[i])}{', ' + versions[i]['hash'] if versions[i]['hash'] else ', not committed'})" for i, value in r['steps'][1:]))
    if len(order) > 80:
        print(f'- and {len(order) - 80} more; --match "<word>" picks some')
    if not order:
        print('- none of its values' + (' that fit --match' if args.match else '') + ' changed in these commits')
        return
    if added and not args.match:
        print(f'{count(len(added), "field")} came later' + (f', {len(removed)} are gone: {", ".join(sorted(removed)[:8])}' if removed else ''))
    met = sorted({i for n in order for i, _ in changed[n]['steps'][1:]})
    print('\n'.join(['', '## The commits behind them'] + [f"- {versions[i]['date']} {versions[i]['hash']} {versions[i]['title'][:110]}" for i in met]))

    # As a ready view: a column for each time something changed, the oldest ones folded into the first
    some = [n for n in order if all(not isinstance(v, (list, dict)) or len(json.dumps(v)) < 24 for _, v in changed[n]['steps'])][:ROWS]
    if not some:
        return
    met = sorted({i for n in some for i, _ in changed[n]['steps'][1:]})
    shown, heads = met[-COLUMNS:], []
    for i in shown:
        head = day(versions[i]) if versions[i]['hash'] else 'now'
        heads.append(head if head not in heads else f"{head}, {versions[i]['hash']}")

    def cells(n):
        steps_, f = changed[n]['steps'], field(changed[n])
        before = [v for i, v in steps_ if i < shown[0]]
        at = dict(steps_)
        inner = changed[n]['about'][0]
        return [words_of(inner.rsplit('.', 1)[-1]) + (f' ({f.unit})' if f and f.unit else '') + (f' · {words_of(inner.rsplit(".", 1)[0])}' if '.' in inner else ''), before[-1] if before else 'not there yet', *(at.get(i, '') for i in shown)]
    save_views(args.out, [{'view': 'table', 'title': f'How {spaced(Path(path).stem)} was tuned', 'text': 'Only what changed is filled in. ' + '; '.join(f"{h}: {versions[i]['title'][:60]}" for h, i in zip(heads, shown)),
                           'columns': ['Value', 'Before', *heads], 'rows': [cells(n) for n in some]}])
