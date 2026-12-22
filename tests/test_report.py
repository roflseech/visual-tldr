"""From report.json to the page: sets, numbers in texts, mistakes, reading everything again, and every view as references/views.md shows it."""
import json
import re
import shutil
import unittest
from pathlib import Path

from helpers import SKILL, Case

from vizlib.pictures import size_of

SAMPLES = Path(__file__).resolve().parent / 'samples' / 'page'
CART = '''import { priceOf } from './price'

export type Line = { id: string; price: number }

/** What the whole cart costs. */
export function total(lines: Line[]): number {
  let sum = 0
  for (const line of lines) {
    sum += line.price
  }
  return sum
}

export const empty = (lines: Line[]) => lines.length === 0
'''
SHOP = {
    'package.json': '{"name": "shop", "description": "Sells books to people who read.", "main": "src/pages/main.ts"}\n',
    'src/cart/cart.ts': CART,
    'src/cart/price.ts': "export function priceOf(id: string): number {\n  return id.length * 2\n}\n",
    'src/pages/checkout.ts': "import { total, empty, Line } from '../cart/cart'\n\nexport function checkout(lines: Line[]) {\n  if (empty(lines)) return 'nothing to pay'\n  return 'pay ' + total(lines)\n}\n",
    'src/pages/main.ts': "import { checkout } from './checkout'\n\nconsole.log(checkout([]))\n",
    'settings.json': '{"timeout": 30, "retries": 2}\n',
}
NEW_CART = CART.replace('    sum += line.price\n', '    sum += priceOf(line.id)\n')


def page_of(folder):
    """What a finished page holds."""
    text = (folder / 'report.html').read_text(encoding='utf-8')
    return json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', text, re.S).group(1))


def documented():
    """The examples in references/views.md, as chapters, and the names of all views that have a section."""
    text, chapters, names = (SKILL / 'references' / 'views.md').read_text(encoding='utf-8'), [], []
    for part in re.split(r'^## ', text, flags=re.M)[1:]:
        views = []
        for m in re.finditer(r'^### `([\w-]+)`(.*?)(?=^### |\Z)', part, re.M | re.S):
            names.append(m.group(1))
            views += [(m.group(1), json.loads(code)) for code in re.findall(r'```json\n(.*?)```', m.group(2), re.S)]
        if views:
            chapters.append({'title': part.split('\n', 1)[0].strip(), 'views': views})
    return chapters, names


class Pieces(unittest.TestCase):
    """Sets, choices and texts, which need no project."""

    def sets(self, **given):
        from vizlib.sets import Sets, Wrong
        sets = Sets(Path('.'), None, None, None, Wrong(), [])
        for name, source in given.items():
            sets.load(name, source)
        sets.finish([])
        self.assertFalse(sets.wrong)
        return sets

    def test_two_sources(self):
        """A later source changes a number, says so, and takes a field away."""
        sets = self.sets(first=[{'id': 'a', 'price': 3, 'weight': 1}], second=[{'id': 'a', 'price': 5, 'weight': None}])
        self.assertEqual(sets.things['a'], {'id': 'a', 'name': 'a', 'price': 5})
        self.assertEqual(len(sets.differ), 1)

    def test_one_of_several(self):
        sets = self.sets(plan=[{'id': 'a'}, {'id': 'b', 'needs': ['a', {'any': ['c', 'd'], 'text': 'some way to pay'}]}, {'id': 'c'}, {'id': 'd'}])
        ways = {l['from']: l.get('any') for l in sets.links}
        self.assertIsNone(ways['a'])
        self.assertIsNotNone(ways['c'])
        self.assertEqual(ways['c'], ways['d'])

    def test_where(self):
        """0 is an answer too."""
        sets = self.sets(prices=[{'id': 'free', 'cost': 0}, {'id': 'dear', 'cost': 9}, {'id': 'unknown'}, {'id': 'not sold', 'cost': False}])
        self.assertEqual([sets.pick({'of': 'prices', 'where': {'cost': x}}, 'a test') for x in (True, False, '>0')], [['free', 'dear'], ['unknown', 'not sold'], ['dear']])

    def test_which_maps(self):
        from vizlib.report import chosen
        from vizlib.sets import Wrong
        wrong = Wrong()
        maps = [{'title': 'Connections', 'views': [{'view': 'code-map', 'title': 'Who'}, {'view': 'cloud', 'title': 'Cloud'}]}, {'title': 'Files', 'views': [{'view': 'code-commits'}]}]
        self.assertEqual([(c['title'], [v.get('text') for v in c['views']]) for c in chosen(maps, {'without': ['Files', 'Cloud'], 'texts': {'Who': 'All of them.'}}, wrong)], [('Connections', ['All of them.'])])
        self.assertEqual([c['title'] for c in chosen(maps, ['Files'], wrong)], ['Files'])
        self.assertEqual(chosen(maps, False, wrong), [])
        self.assertEqual(len(chosen(maps, {'without': ['The big picture']}, wrong)), 2)  # a chapter that this report happens not to have
        self.assertFalse(wrong)

    def test_the_line_that_says_what_it_is(self):
        from vizlib.report import first_words
        self.assertEqual([first_words(x) for x in ('/// <summary>Sells.</summary>\n[Tooltip("One ] of\\"\n them.")]\n[SerializeField] private int price;', '{\n  // how\n  return 3;\n}', '@app.get("/", tags=["a"])\ndef home():', '[Header("x")]')],
                         ['private int price;', 'return 3;', 'def home():', ''])


class Documented(Case):
    """What is documented is what gets tested."""

    def test_every_view_has_a_section(self):
        from vizlib.views import VIEWS
        chapters, names = documented()
        self.assertEqual(sorted(names), sorted(VIEWS))
        for name, view in (x for c in chapters for x in c['views']):
            self.assertEqual(name, view.get('view'))

    def test_every_example_draws(self):
        self.commit({**{p: x for p, x in SHOP.items() if p != 'src/cart/cart.ts'}, 'src/cart/cart.ts': CART}, 'a shop')
        self.commit({'src/cart/cart.ts': NEW_CART}, 'Prices are read again')
        out = self.root / 'visual-briefs' / 'every-view'
        self.viz('diff', '--commit', 'HEAD', '--out', out)
        for file in [*SAMPLES.iterdir(), SKILL / 'references' / 'drawing.js']:
            shutil.copy(file, out / file.name)
        chapters = [{**c, 'views': [v for _, v in c['views']]} for c in documented()[0]]
        self.write({'visual-briefs/every-view/report.json': json.dumps({
            'title': 'Every view, once', 'chapters': chapters, 'maps': False, 'sets': {'systems': 'systems.json', 'endpoints': 'endpoints.csv', 'tasks': 'tasks.json', 'providers': 'providers.csv', 'items': 'items.json'},
            'linkKinds': {'uses': {'label': 'uses', 'back': 'is used by'}}, 'fields': {'price': {'label': 'Price', 'unit': 'coins'}, 'ms': {'label': 'Answers after', 'unit': 'ms'}, 'status': {'values': {'done': 'green', 'in work': 'blue', 'open': 'gray'}}}})})
        told = self.viz('build', out)
        self.assertNotIn('PROBLEM', told)
        self.assertEqual(sum(len(c['views']) for c in page_of(out)['chapters']), sum(len(c['views']) for c in chapters))
        self.assertNotIn('was not checked', told, 'this test needs Edge or Chrome')


SMALL = {
    'title': 'Keys', 'script': 'make.py', 'summary': 'The stick costs 2 coins.', 'numbers': {'finds': {'count': 'things', 'where': {'kind': 'find'}}, 'all': {'sum': 'price', 'of': 'things'}, 'made': 'count.json'},
    'tiles': [[{'sum': 'price', 'of': 'things'}, 'coins for everything'], [{'count': 'things', 'where': {'kind': 'find'}}, 'finds'], ['2 h', 'to the end']],
    'fields': {'price': {'label': 'Price', 'unit': 'coins'}, 'secret': False, 'state': {'values': {'done': 'green', 'open': 'gray'}}}, 'linkKinds': {'helps': {'label': 'helps with', 'back': 'easier with'}, 'lies': {'label': 'lies in', 'back': 'holds', 'field': 'found'}}, 'links': [['stick', 'chest', 'helps']],
    'sets': {'things': ['made.json', [{'id': 'stone', 'price': 7, 'state': 'done', 'secret': 1, 'text': 'Costs {{price}}, the stick {{stick.price}}, all {{all}}. Hits for {{damage}}.'}, {'id': 'hours', 'name': 'Length of a night', 'found': 'chest'}, {'id': 'key', 'text': 'for hours', 'unit': 'hours', 'price': None, 'needs': [['stick', 'stone']]}, {'id': 'chest', 'name': 'Chest', 'needs': ['key'], 'planned': 'idea', 'state': 'open'}]]},
    'chapters': [{'title': 'All', 'text': '{{finds}} finds cost {{all}}, the stick {{stick.price}} or `{{x}}`, {{made.told}} in all, {{made.loop}}.', 'views': [
        {'view': 'progression', 'of': 'things', 'sum': 'price', 'sort': 'price'}, {'view': 'table', 'of': 'things', 'group': 'kind', 'groups': ['tool', 'find'], 'total': True, 'width': 'two-thirds'},
        {'view': 'cloud', 'of': 'things', 'color': 'state'}, {'view': 'beats', 'of': 'things', 'stage': 'state', 'show': 'price'}, {'view': 'custom', 'script': ['pieces.js', 'words.js']}]}]}
MAKE = '''import json
from pathlib import Path
price = int(Path('price.txt').read_text())
Path('made.json').write_text(json.dumps({'things': [{'id': 'stick', 'kind': 'find', 'price': price}, {'id': 'stone', 'kind': 'find', 'price': 9}, {'id': 'key', 'kind': 'tool', 'price': 4}], 'links': []}))
Path('count.json').write_text(json.dumps({'things': price * 1000, 'told': '{{made.things}} coins', 'loop': '{{made.loop}}'}))  # this "things" is no set
Path('stick.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{price}" height="9"/>')
'''
WORDS = '''const told = [['hours', 'unit'], ['chest', 'found'], ['hours']].map(x => viz.say(...x)).join(', '); // a unit is a word, even if a thing has that id
if (told !== right) throw new Error('said ' + told);
root.append(told);
'''


class Small(Case):
    def test_made_by_a_script_and_read_again(self):
        self.write({'report.json': json.dumps(SMALL), 'make.py': MAKE, 'words.js': WORDS, 'pieces.js': "const right = 'hours, Chest, Length of a night';", 'price.txt': '2'})
        told = self.viz('refresh', self.root)
        for words in ('make.py ran', 'stone price 9 (made.json) → 7', 'without errors', '{{damage}} ("stone")'):
            self.assertIn(words, told)
        page = page_of(self.root)
        self.assertEqual([x['value'] for x in page['tiles']], [9, 2, '2 h'])
        self.assertEqual(page['chapters'][0]['text'], '2 finds cost 9\u00a0coins, the stick 2\u00a0coins or `{{x}}`, 2,000 coins in all, {{made.loop}}.')
        self.assertEqual(next(x['text'] for x in page['things'] if x['id'] == 'stone'), 'Costs 7\u00a0coins, the stick 2\u00a0coins, all 9\u00a0coins. Hits for {{damage}}.')
        self.assertIn(['hours', 'chest', 'lies'], [[x['from'], x['to'], x['kind']] for x in page['links']])
        self.assertTrue(page['fields']['secret']['hide'])

        self.write({'price.txt': '3'})
        told = self.viz('refresh', '--out', self.root, '--quick')
        for words in ('stick: price 2 → 3', 'stick.svg: written anew', 'count.json: 1 place different', 'hold a value that is another one now', 'The stick costs 2 coins.'):
            self.assertIn(words, told)
        self.assertTrue(page_of(self.root)['chapters'][0]['text'].startswith('2 finds cost 10\u00a0coins, the stick 3\u00a0coins'))
        self.assertIn('nobody', self.viz('picture', 'thing=nobody', '--out', self.root, fails=True))

    def test_what_texts_name(self):
        """A thing that only a text names keeps its card, and so does what that card names. A plain word in a cell stays a word, even where it is an id as well."""
        self.write({'take.js': "if (viz.ids.join() !== 'key' || data.sum !== '3') throw new Error(viz.ids + ' ' + data.sum); root.append('fine');", 'report.json': json.dumps({
            'title': 'Plans', 'summary': 'It all hangs on [[gate]].', 'sets': {'all': [{'id': 'gate', 'name': 'The gate', 'text': 'Opened by the [[key]].'}, {'id': 'key', 'name': 'Key', 'price': 3, 'text': 'Cut by hand.'}, {'id': 'lost', 'name': 'Lost'}, {'id': 'more', 'name': 'Not named'}]},
            'chapters': [{'title': 'All', 'views': [{'view': 'table', 'columns': ['What', 'State'], 'rows': [['gate', 'open'], ['Key', 'shut']]}, {'view': 'custom', 'script': 'take.js', 'of': 'all', 'where': {'price': '>1'}, 'data': {'sum': '{{key.price}}'}}]}],
            'check': [{'title': 'Who has it', 'text': 'Nobody looked for the [[lost|lost one]].', 'level': 'ask'}]})})
        self.assertIn('without errors', self.viz('build', self.root))
        page = page_of(self.root)
        self.assertEqual({t['id'] for t in page['things']}, {'gate', 'key', 'lost'})
        self.assertEqual([r['cells'] for r in page['chapters'][0]['views'][0]['rows']], [['gate', 'open'], [{'thing': 'key'}, 'shut']])

    def test_marks_in_names(self):
        """Names stand in pictures too, where `code` can't be drawn."""
        name = '`total` of **all**, 2 ** 3 ** 4'
        self.write({'report.json': json.dumps({'title': 'The `cart`', 'sets': {'all': [{'id': 'a', 'name': name, 'text': 'It is `total`.'}]}, 'chapters': [{'title': 'How `total` works', 'text': f'See [[{name}]].', 'views': [{'view': 'table', 'of': 'all', 'title': 'The `total`'}]}]})})
        self.assertIn('without errors', self.viz('build', self.root))
        page = page_of(self.root)
        self.assertEqual([page['title'], page['chapters'][0]['title'], page['things'][0]['name']], ['The cart', 'How total works', 'total of all, 2 ** 3 ** 4'])
        self.assertEqual([page['things'][0]['text'], page['chapters'][0]['views'][0]['title']], ['It is `total`.', 'The `total`'])

    def test_what_a_finger_or_a_mouse_can_reach(self):
        """Links into the web, and places in a drawing made by hand. A script in the page itself looks whether they work."""
        look = """const web = [...document.querySelectorAll('a.web')].map(a => a.href + ' ' + a.textContent), dead = [...document.querySelectorAll('.drawn .hit')].filter(e => getComputedStyle(e).pointerEvents === 'none');
if (web.join() !== 'https://example.com/a_(b) the source,https://example.com/c whole') throw new Error('links: ' + web); if (dead.length || !document.querySelector('.drawn .hit')) throw new Error('clicks: ' + dead.length); root.append('fine');"""
        draw = "const pic = viz.draw.scene(400, 120); pic.add(viz.draw.plate('a', 100, 40, 120)); root.append(pic); if (data.shut) root.style.pointerEvents = 'none';"
        page = lambda shut: {'title': 'A tea shop', 'subtitle': 'from [the source](https://example.com/a_(b))', 'sets': {'all': [{'id': 'a', 'name': 'Tea', 'text': 'It is hot.'}]}, 'chapters': [
            {'title': 'Drawn', 'text': 'Read the [whole](https://example.com/c), not [this](javascript:alert(1)).', 'views': [{'view': 'custom', 'title': 'By hand', 'script': 'draw.js', 'of': 'all', 'data': {'shut': shut}}]}, {'title': 'Looked at', 'views': [{'view': 'custom', 'script': 'look.js'}]}]}
        self.write({'draw.js': draw, 'look.js': look, 'report.json': json.dumps(page(False))})
        self.assertIn('without errors', self.viz('build', self.root))
        self.write({'report.json': json.dumps(page(True))})
        self.assertIn("1 place to click that the mouse can't reach", self.viz('build', self.root))

    def test_a_script_that_came_with_the_repository(self):
        """Whoever clones a project must not run its code by asking for fresh numbers."""
        self.commit({'visual-briefs/keys/report.json': json.dumps(SMALL), 'visual-briefs/keys/make.py': MAKE, 'visual-briefs/keys/words.js': WORDS, 'visual-briefs/keys/pieces.js': "const right = 'hours, Chest, Length of a night';", 'visual-briefs/keys/price.txt': '2'})
        keys = self.root / 'visual-briefs' / 'keys'
        self.assertIn('make.py came with the repository', self.viz('refresh', keys, '--quick', fails=True))
        self.assertFalse((keys / 'made.json').exists())
        self.assertIn('make.py ran', self.viz('refresh', keys, '--quick', '--scripts'))


MISTAKES = {
    'title': 'Wrong', 'check': [{'title': 'How bad', 'level': 'awful'}], 'tiles': [[{'biggest': 'price', 'of': 'things'}, 'coins'], ['2 h', 'to the end', 'about']], 'summary': '{{c.prise}} and {{many}}', 'linkKinds': {'needs': {'label': 'needs', 'back': 'unlocks'}}, 'maps': {'only': [], 'texst': {}},
    'sets': {'things': [{'id': 'a', 'needs': 'b'}, {'id': 'b', 'needs': [['a', 'c']]}, {'id': 'c', 'needs': 'a', 'price': 'x'}]},
    'chapters': [{'title': 'All', 'views': [
        {'view': 'progression', 'of': 'things'}, {'view': 'grid', 'of': 'things', 'width': 'haf', 'bars': 'price', 'shwo': 'price'}, {'view': 'text', 'text': 'See [[nobody]].'},
        {'view': 'matrix', 'rows': ['x'], 'columns': ['y'], 'values': [['shut']], 'colors': {'shut': 'purple', 'open': 'red'}},
        {'view': 'chart', 'x': ['a'], 'series': [{'name': 'n', 'values': [1]}], 'dials': {'name': 'Pace', 'at': ['slow', 'fast']}, 'cases': [{'at': 'slow'}]}, {'view': 'map', 'of': 'things'}, {'view': 'steps', 'steps': [{'text': 'x', 'code': 'a.ts:4'}]}]}]}


class Mistakes(Case):
    def test_all_at_once(self):
        self.write({'report.json': json.dumps(MISTAKES)})
        told = self.viz('build', self.root, fails=True)
        for words in ('has the color "purple"', 'in none of its cells', 'wrong way round', '"width" is half', 'no option "shwo"', 'holds no numbers', '[[nobody]]', 'nothing ever leads to', 'the level "awful"', 'is worked out with one of', 'a tile is ["2 h"',
                      'the field "prise"', 'nothing is called {{many}}', '1 position of the dials has no case', '"of" and "where" take all things of a set', 'the report has no "project"', 'no part "texst"'):
            self.assertIn(words, told)
        self.assertFalse((self.root / 'report.html').exists())

    def test_other_forms(self):
        """A list where an object belongs, or a word where a list does: at the top, in a set, in a view."""
        for spec, said in ((['x'], '"the report" has to be an object'), ({'sets': [], 'chapters': {}}, '"chapters" has to be a list'), ({'sets': {'a': [{'id': 'x', 'needs': [{'any': 5}]}]}}, 'or a link in one of the sets: something in it has another form'),
                           ({'chapters': [{'title': 'A', 'views': [{'view': 'chart', 'title': 'Load', 'type': 'bar', 'x': ['a'], 'series': 'x'}]}]}, '"A", view 1 (chart: Load): something in it has another form than it should')):
            self.write({'report.json': json.dumps(spec)})
            self.assertIn(said, self.viz('build', self.root, '--quick', fails=True))

    def test_a_very_long_file(self):
        """One place in a scene of many megabytes must not bring the whole scene into the page."""
        self.commit({'big.unity': '\n'.join(f'line {n} of a scene, as long as such lines are' for n in range(1, 40001)), 'small.py': 'x = 1\n' * 400})
        steps = {'view': 'steps', 'steps': [{'text': 'The first', 'code': 'big.unity:20000-20002'}, {'text': 'The second', 'code': 'big.unity:20100'}, {'text': 'The third', 'code': ['big.unity:1', 'small.py:3']}]}
        self.write({'visual-briefs/scene/report.json': json.dumps({'title': 'A scene', 'chapters': [{'title': 'Where', 'views': [steps]}]})})
        self.assertIn('without errors', self.viz('build', 'visual-briefs/scene'))
        held = page_of(self.root / 'visual-briefs/scene')['sources']
        self.assertEqual((held['big.unity']['lines'], [[first, text.count('\n') + 1] for first, text in held['big.unity']['parts']]), (40000, [[1, 151], [19850, 401]]))
        self.assertEqual(held['small.py'].count('x = 1'), 400)

    def test_names_that_are_taken(self):
        """Own data in a file that the tool would write over: it says so, and leaves the file and the folders beside it alone."""
        self.commit({'src/a.py': 'x = 1\n', '.gitignore': 'out/\n'})
        self.write({'out/report.json': json.dumps({'title': 'T', 'chapters': []}), 'out/before/mine.txt': 'mine'})
        for name, command in (('facts.json', ['scan', '--name', 'n', '--path', 'src', '--project', '.', '--out', 'out']), ('changes.json', ['diff', '--project', '.', '--commit', 'HEAD', '--out', 'out']), ('anchors.json', ['build', 'out', '--accept'])):
            self.write({f'out/{name}': '{"islands": 3}'})
            for asked in (command, ['build', 'out', '--quick']):
                self.assertIn(f'out/{name} is not from this tool', self.viz(*asked, fails=True))
            self.assertEqual((self.json(f'out/{name}'), (self.root / 'out/before/mine.txt').is_file()), ({'islands': 3}, True))
            self.write({f'out/{name}': None})

    def test_times(self):
        """A timeline takes numbers, dates and times of day, and says which bar it can't place."""
        page = lambda start: json.dumps({'title': 'A night', 'chapters': [{'title': 'Hours', 'views': [{'view': 'timeline', 'rows': [{'name': 'Site', 'bars': [{'name': 'offline', 'from': start, 'to': '2026-12-22 04:30'}], 'marks': [{'name': 'the call', 'at': '2026-12-21 23:10'}]}]}]}]})
        self.write({'report.json': page('2026-12-21 18:30')})
        self.assertIn('without errors', self.viz('build', self.root))
        self.write({'report.json': page('half past six')})
        self.assertIn('a bar in "Site" needs "from" and "to", as numbers, or as dates like', self.viz('build', self.root, '--quick', fails=True))

    def test_a_picture_at_any_width(self):
        """The hidden window is a bit narrower while it measures. At a width close to 1100, where the page puts everything into one column, that must not matter."""
        side = {'view': 'steps', 'width': 'half', 'steps': [f'Step {i}' for i in range(20)]}
        self.write({'report.json': json.dumps({'title': 'Two beside each other', 'chapters': [{'title': 'First', 'views': [side, side]}, {'title': 'Second', 'views': [{'view': 'text', 'text': 'Short.'}]}]})})
        self.viz('build', self.root, '--quick')
        high = {}
        for width in (1090, 1110, 1200):
            self.viz('picture', 'First', 'Second', '--out', self.root, '--file', self.root / str(width), '--light', '--width', str(width))
            high[width] = [size_of((self.root / str(width) / f'{name}-light.png').read_bytes()) for name in ('first', 'second')]
        self.assertEqual([[w for w, _ in x] for x in high.values()], [[1090] * 2, [1110] * 2, [1200] * 2])
        self.assertLess(abs(high[1110][0][1] - high[1200][0][1]), 60)
        self.assertGreater(high[1090][0][1], 1.6 * high[1200][0][1])
        self.assertEqual(high[1090][1][1], high[1200][1][1])

    def test_too_wide(self):
        """A drawing that nobody can read at first sight is mentioned, though it is no mistake."""
        names = [f'a step with a long name {i}' for i in range(16)]
        self.write({'report.json': json.dumps({'title': 'Wide', 'chapters': [{'title': 'All', 'views': [{'view': 'diagram', 'title': 'A long row', 'direction': 'right', 'nodes': names, 'edges': [[a, b, 'and then'] for a, b in zip(names, names[1:])]}]}]})})
        told = self.viz('build', self.root)
        self.assertIn('could be better', told)
        self.assertIn('A long row', told)

    def test_help_for_the_parts_of_a_report(self):
        self.assertIn('`without` leaves these out', self.viz('views', 'maps'))
        self.assertIn('every combination needs its case', self.viz('views', 'dials'))
        self.assertIn('there is no view "wobble"', self.viz('views', 'wobble', fails=True))

    def test_no_report(self):
        self.assertIn('no report.json', self.viz('build', self.root / 'nothing', fails=True))
        self.assertIn('not valid', self.viz('build', self.broken(), fails=True))

    def broken(self):
        self.write({'broken/report.json': '{"title": "x",}'})
        return self.root / 'broken'


CODE = {
    'title': 'How the shop works', 'summary': 'The pages ask the cart.', 'modules': [{'name': 'cart', 'role': 'Adds up what things cost.', 'code': 'cart.ts:6-12'}, {'name': 'pages', 'role': 'What people see.'}],
    'maps': {'without': ['Files'], 'texts': {'Who uses whom': 'The pages ask, the cart answers.'}},
    'chapters': [{'title': 'Paying', 'views': [{'view': 'steps', 'steps': [{'title': 'The sum', 'text': 'Every line counts once.', 'code': 'cart.ts:8-10'}, {'title': 'The page', 'code': ['checkout.ts:5']}]}, {'view': 'code', 'code': 'cart.ts:6-12', 'lines': [[9, 'the price comes from the page']]}]}],
    'check': [{'title': 'Prices can be old', 'text': 'They are never read again.', 'level': 'high', 'code': 'cart.ts:9'}]}


class Code(Case):
    def test_a_report_that_follows_the_code(self):
        self.commit(SHOP, 'a shop')
        out = self.root / 'visual-briefs' / 'shop'
        self.viz('scan', '--name', 'Shop', '--all')
        self.write({'visual-briefs/shop/report.json': json.dumps(CODE)})
        told = self.viz('build', out)
        self.assertIn('All 4 code references exist. Who names each', told)
        self.assertNotIn('PROBLEM', told)
        self.assertIn('All 4 code references exist, none of them new since the last build.\n', self.viz('build', out, '--quick'))
        page = page_of(out)
        self.assertEqual([c['title'] for c in page['chapters']], ['Paying', 'The systems', 'Worth a look', 'Connections', 'Ways in and out', 'Sizes and changes'])
        boxes = {t['name']: t.get('text') for t in page['things'] if t['id'].startswith('part:')}
        self.assertEqual(boxes, {'cart': 'Adds up what things cost.', 'pages': 'What people see.'})
        self.assertIn('The pages ask, the cart answers.', json.dumps(page['chapters']))
        self.no_local_paths(out)

        self.commit({'src/cart/cart.ts': '// Prices in cents.\n\n' + CART}, 'a comment on top')  # the code only moved
        told = self.viz('refresh', out, '--quick')
        self.assertIn('The report was made at', told)
        self.assertIn('references followed code that moved', told)
        self.assertEqual(page_of(out)['chapters'][0]['views'][0]['steps'][0]['places'], [['src/cart/cart.ts', 10, 12]])

        self.commit({'src/cart/cart.ts': NEW_CART}, 'prices are read again')  # now it says something else
        told = self.viz('refresh', out, '--quick')
        self.assertIn('to code that changed since the text was written', told)
        self.assertIn('cart.ts:9', told)
        self.assertNotIn('changed since', self.viz('build', out, '--accept', '--quick'))

    def test_names_and_words_that_stay(self):
        """Two files called index.ts are told apart. What a report says of a system stays when a view takes the same set by its name."""
        self.commit({**SHOP, 'src/mail/index.ts': 'export const mail = 1\n', 'src/bill/index.ts': 'export const bill = 2\n'}, 'a shop')
        out = self.root / 'visual-briefs' / 'shop'
        self.viz('scan', '--name', 'Shop', '--all')
        self.assertNotIn('root', self.json('visual-briefs/shop/facts.json'))  # the report lies in the project, so nothing has to say where that is
        report = {'title': 'Shop', 'maps': False, 'sets': {'mine': ['code:overview', [{'id': 'part:cart', 'text': 'Adds up.', 'kind': 'heart'}]]}, 'kinds': {'heart': {'label': 'The heart'}},
                  'chapters': [{'title': 'All', 'views': [{'view': 'grid', 'of': 'mine'}, {'view': 'table', 'of': 'code:overview'}, {'view': 'steps', 'steps': [{'title': 'One', 'code': 'mail/index.ts:1'}, {'title': 'Two **times** `.*`', 'code': 'bill/index.ts:1'}]}]}]}
        self.write({'visual-briefs/shop/report.json': json.dumps(report)})
        told = self.viz('build', out, '--quick')
        self.assertIn('mail/index.ts:1  (One)', told)
        self.assertIn('bill/index.ts:1  (Two times .*)', told)
        page = page_of(out)
        self.assertEqual({p: page['names'].get(p) for p in ('src/mail/index.ts', 'src/bill/index.ts', 'src/cart/cart.ts')}, {'src/mail/index.ts': 'mail/index.ts', 'src/bill/index.ts': 'bill/index.ts', 'src/cart/cart.ts': None})
        self.assertEqual([(t['text'], t['kind']) for t in page['things'] if t['id'] == 'part:cart'], [('Adds up.', 'heart')])
        report['chapters'][0]['views'][2]['steps'][0]['code'] = 'mail/index.ts:2'
        self.write({'visual-briefs/shop/report.json': json.dumps(report)})
        self.assertIn('mail/index.ts:2: the file has 1 line', self.viz('build', out, '--quick', fails=True))

    def no_local_paths(self, out):
        """A page that is shared must not tell where it was made."""
        text = (out / 'report.html').read_text(encoding='utf-8')
        for path in {str(self.root), self.root.as_posix(), str(self.root).replace('\\', '\\\\'), str(Path.home()), Path.home().as_posix()}:
            self.assertNotIn(path.lower(), text.lower())

    def test_one_more_chapter(self):
        self.commit(SHOP, 'a shop')
        out = self.root / 'visual-briefs' / 'shop'
        self.viz('scan', '--name', 'Shop', '--path', 'src/cart')
        self.write({'visual-briefs/shop/report.json': json.dumps({**CODE, 'modules': [], 'maps': False})})
        chapter = {'title': 'Who pays', 'asked': 'and who pays?', 'views': [{'view': 'grid', 'of': 'people'}], 'sets': {'people': [{'name': 'Ada'}, {'name': 'Bo'}]}, 'check': [{'title': 'Bo never pays', 'level': 'ask'}]}
        self.write({'chapter.json': json.dumps(chapter)})
        self.assertIn('#c-who-pays', self.viz('add', 'chapter.json', '--out', out, '--quick'))
        self.write({'chapter.json': json.dumps({**chapter, 'text': 'Told again.'})})
        self.viz('add', 'chapter.json', '--out', out, '--quick')
        page = page_of(out)
        self.assertEqual([(c['title'], c['new'], c['text']) for c in page['chapters']][:2], [('Paying', False, ''), ('Who pays', True, 'Told again.')])
        self.assertEqual([c['title'] for c in page['check']], ['Prices can be old', 'Bo never pays'])
        self.assertIn('How the shop works', self.viz('reports'))
        self.assertIn('chapters: Paying, Who pays', self.viz('reports'))
        self.assertEqual(self.git('status', '--porcelain'), '?? chapter.json')  # reports stay out of git


class Changed(Case):
    def test_a_new_function_among_old_lines(self):
        """git takes the brackets of a new function for those of an old one that stood there. The page shows the new one as new, without lines of the other."""
        old = 'export function first(list: number[]) {\n  let n = 0\n  for (const x of list) {\n    n += x\n  }\n  return n\n}\n'
        new = "export function sendMail(to: string, words: string) {\n  const mail = { to, words }\n  if (!to.includes('@')) {\n    throw new Error('no address')\n  }\n  return mail\n}\n"
        self.commit({'src/sum.ts': old + '\nexport const end = 1\n'}, 'one')
        self.commit({'src/sum.ts': new + '\nexport const end = 1\n'}, 'two')
        out = self.root / 'visual-briefs' / 'sum'
        self.viz('diff', '--commit', 'HEAD', '--out', out)
        self.write({'visual-briefs/sum/report.json': json.dumps({'title': 'Sum', 'maps': False, 'chapters': [{'title': 'New', 'views': [{'view': 'diff', 'code': 'sum.ts:1-7'}, {'view': 'diff', 'code': 'sum.ts:1-9'}]}]})})
        self.viz('build', out, '--quick')
        self.assertEqual([v.get('born') for v in page_of(out)['chapters'][0]['views']], [[0], []])

    def test_a_report_about_a_change(self):
        """The project is a folder of a larger repository. Its report shows the change and, from a scan, the code around it."""
        self.commit({f'shop/{p}': x for p, x in SHOP.items()}, 'a shop')
        self.commit({'shop/src/cart/cart.ts': NEW_CART, 'shop/settings.json': '{"timeout": 60, "retries": 2}\n', 'other/readme.md': 'x\n'}, 'Prices are read again')
        shop = self.root / 'shop'
        out = shop / 'visual-briefs' / 'prices'
        self.viz('diff', '--project', shop, '--commit', 'HEAD', '--out', out)
        self.viz('scan', '--project', shop, '--name', 'Prices', '--path', 'src/cart', '--out', out)
        self.write({'shop/visual-briefs/prices/report.json': json.dumps({
            'title': 'Prices are read again', 'summary': 'An old cart no longer buys at an old price.', 'modules': [{'name': 'cart', 'role': 'Adds up.'}],
            'chapters': [{'title': 'The new sum', 'views': [{'view': 'diff', 'code': 'cart.ts:8-10', 'lines': [[9, 'read again']]}, {'view': 'chart', 'of': 'change:values', 'x': 'name', 'y': 'difference'}]}],
            'check': [{'title': 'Lines keep an old price', 'level': 'low', 'code': 'cart.ts:3'}]})})
        told = self.viz('build', out)
        self.assertNotIn('PROBLEM', told)
        page = page_of(out)
        titles = [c['title'] for c in page['chapters']]
        self.assertEqual(titles[0], 'The new sum')
        for title in ('Worth a look', 'Changed values', 'All changed files', 'Connections'):
            self.assertIn(title, titles)
        self.assertEqual({f['path'] for f in page['changes']['files']}, {'shop/src/cart/cart.ts', 'shop/settings.json'})
        self.assertEqual(page['chapters'][0]['views'][0]['places'], [['shop/src/cart/cart.ts', 8, 10]])
        Code.no_local_paths(self, out)

        self.write({'shop/visual-briefs/prices/report.json': json.dumps({'title': 'Prices', 'sets': {'rules': [{'id': 'old carts', 'kind': 'changed'}]}, 'kinds': {'changed': 'Stricter now'}, 'chapters': [{'title': 'Rules', 'views': [{'view': 'grid', 'of': 'rules'}]}]})})
        self.assertIn('"changed" is a kind of your things and also one of change:reach, change:systems, where it means "Changed"', self.viz('build', out, '--quick'))


if __name__ == '__main__':
    unittest.main()
