"""Reading a project: its systems, corrections to them, one system in depth, the search for words, and Godot scenes in a change."""
import unittest

from helpers import Case, Shared

HEAVY = 'export function checkout(cart: string[]) {\n' + ''.join(f"  if (cart[{i}] === 'a{i}' && cart.length > {i}) return {i}\n" for i in range(30)) + ''.join(f'  cart.push(String({i}))\n' for i in range(40)) + '  return -1\n}\n'
PROJECT = {
    'package.json': '{"name": "garden", "description": "Sells tools for the garden.", "main": "src/server/main.ts"}\n',
    'README.md': '# Garden\n\nThe checkout takes coins only.\n',
    'src/server/main.ts': "import { sell } from '../shop/shop'\nimport express from 'express'\n\nexpress().get('/sell', () => sell('a')).listen(80)\n",
    'src/shop/shop.ts': '''
        import { priceOf } from '../money/price'
        import { checkout } from './checkout'

        /** Sells one thing. */
        export function sell(name: string) {
          return checkout([name]) + priceOf(name)
        }
        export const discount = 0.1
        export function nobodyCallsThis() { return 1 }
        export function onlyTestsCallThis() { return 2 }
        ''',
    'src/shop/checkout.ts': HEAVY,
    'src/shop/README.md': 'What the player buys and how it is paid for.\n',
    'src/money/price.ts': '''
        import { discount } from '../shop/shop'
        import { round } from './round'
        export function priceOf(name: string) { return round(name.length * (1 - discount)) }
        ''',
    'src/money/round.ts': "import { cents } from './cents'\nexport const round = (n: number) => cents(n) / 100\nexport const two = 2\n",
    'src/money/cents.ts': "import { two } from './round'\nexport const cents = (n: number) => Math.floor(n * 100) * two / 2 // FIXME: rounds down\n",
    'src/shop/shop.test.ts': "import { sell, onlyTestsCallThis } from './shop'\n\ntest('sells', () => { expect(sell('a')).toBe(1); onlyTestsCallThis() })\n",
    'vendored/lib.ts': 'export const copied = 1\n',
    'scripts/build.ts': 'console.log(1)\n',
}


class Reading(Shared):
    def make(self):
        self.commit(PROJECT, 'a shop')
        self.commit({'src/money/cents.ts': PROJECT['src/money/cents.ts'].replace('100', '100.0')}, 'finer cents')
        type(self).told = self.viz('scan', '--name', 'Money and shop', '--path', 'Shop=src/shop', '--path', 'src/money')
        return self.json('visual-briefs/money-and-shop/facts.json')

    def test_scan(self):
        f = self.made
        self.assertEqual([m['name'] for m in f['modules']], ['Shop', 'money'])
        self.assertEqual({(l['from'], l['to']) for l in f['moduleLinks']}, {(0, 1), (1, 0)})
        files = {x['path']: x for x in f['files']}
        self.assertEqual((files['src/shop/checkout.ts']['longest']['name'], files['src/shop/checkout.ts']['longest']['lines']), ('checkout', 73))
        self.assertEqual(files['src/shop/shop.ts']['doc'], '')  # what one of its four small functions does is not what the file is
        links = {(l['from'], l['to']): l['names'] for l in f['links']}
        ids = {x['path']: x['id'] for x in f['files']}
        self.assertEqual(links[ids['src/shop/shop.ts'], ids['src/shop/checkout.ts']], ['checkout'])
        self.assertEqual([g['group'] for g in f['usedBy']], ['server'])
        self.assertEqual([t['path'] for t in f['tests']], ['src/shop/shop.test.ts'])

    def test_find(self):
        """What only stands around the project comes last, however often it says the word."""
        self.commit({'examples/show.ts': "import { sell } from '../src/shop/shop'\n" + "sell('b')\n" * 30}, 'an example')
        told = self.viz('find', 'sell')
        self.assertLess(told.index('- shop: sell'), told.index('- examples: sell'))
        self.assertIn('not the project itself', told)

    def test_what_looks_wrong(self):
        found = {}
        for x in self.made['findings']:
            found.setdefault(x['kind'], []).append(x['title'] + ' ' + x['detail'])
        self.assertIn('checkout', ' '.join(found['heavy']))
        self.assertIn('nobodyCallsThis', ' '.join(found['unused']))
        self.assertNotIn('onlyTestsCallThis', ' '.join(found['unused']))
        self.assertIn('onlyTestsCallThis', ' '.join(found['testonly']))
        self.assertIn('FIXME', ' '.join(found['left']))
        self.assertIn('mutual', found)

    def test_scan_again(self):
        """With only its folder the report is read afresh; more code can be added to it."""
        self.viz('scan', '--name', 'Later', '--path', 'src/money', '--out', 'visual-briefs/later')
        self.viz('scan', '--out', 'visual-briefs/later', '--path', 'Server=src/server')
        self.assertEqual([m['name'] for m in self.json('visual-briefs/later/facts.json')['modules']], ['money', 'Server'])
        self.assertEqual(self.json('visual-briefs/later/request.json')['paths'], ['src/money', 'Server=src/server'])
        self.assertIn('needs --name', self.viz('scan', '--path', 'src', fails=True))
        self.assertIn('no such file', self.viz('scan', '--name', 'x', '--path', 'src/nothing', fails=True))

    def test_the_whole_project(self):
        told = self.viz('scan', '--name', 'All', '--all')
        f = self.json('visual-briefs/all/facts.json')
        self.assertTrue(f['whole'])
        self.assertEqual({m['name']: (m['paths'], m['files'], m['about']) for m in f['modules']},
                         {'shop': (['src/shop'], 2, 'What the player buys and how it is paid for.'), 'money': (['src/money'], 3, ''), 'server': (['src/server'], 1, '')})
        names = [m['name'] for m in f['modules']]
        self.assertEqual({(names[l['from']], names[l['to']]) for l in f['moduleLinks']}, {('shop', 'money'), ('money', 'shop'), ('server', 'shop')})
        for words in ('Sells tools for the garden.', 'shop ⇄ money', 'Starts at: server/main.ts:1', 'express (1)'):
            self.assertIn(words, told)

    def test_find(self):
        told = self.viz('find', 'coins', 'price')
        self.assertLess(told.index('money'), told.index('shop') if 'shop' in told else len(told))
        self.assertIn('README.md', told)

    def test_reports_leave_git_alone(self):
        self.assertEqual(self.git('status', '--porcelain'), '')


class Around(unittest.TestCase):
    """What the project itself is made of, and what only stands around it."""

    def cut(self, files, decided=None):
        from pathlib import Path
        from vizlib.project import Project
        p = Project(Path('garden'), sorted(files), lambda path: files[path].encode(), decided=decided or {})
        p.base
        return p

    def test_names_that_mean_tools_elsewhere(self):
        """The scripts of a game, the tools of an agent and com.example are the project; examples beside a package are not."""
        for files, main, beside in (
                ({'Assets/Scripts/Plants/Rose.cs': 'class Rose {}\n' * 9, 'Assets/Scripts/Tools/Spade.cs': 'class Spade {}\n' * 9, 'Assets/Scripts/Plants/Editor/RoseEditor.cs': 'class RoseEditor {}\n', 'Assets/Plugins/Rain.cs': 'class Rain {}\n'}, {'Plants', 'Tools', 'Plugins'}, {'Editor'}),
                ({'app/src/main/java/com/example/shop/Shop.java': 'class Shop {}\n', 'app/src/main/java/com/example/money/Coin.java': 'class Coin {}\n', 'app/src/jmh/java/com/example/Fast.java': 'class Fast {}\n', 'app/build.gradle.kts': 'plugins {}\n'}, {'shop', 'money'}, {'jmh', 'Project setup'}),
                ({'src/tools/dig.ts': 'export const dig = 1\n', 'src/agent/run.ts': 'export const run = 1\n', 'tools/release.ts': 'export const x = 1\n', 'docs/site.ts': 'export const y = 1\n', 'vite.config.ts': 'export default {}\n'}, {'tools', 'agent'}, {'/tools', 'docs', 'Project setup'}),
                ({'Garden/Rose.cs': 'class Rose {}\n', 'Garden.Benchmarks/Fast.cs': 'class Fast {}\n'}, {'Garden'}, {'Garden.Benchmarks'})):
            p = self.cut(files)
            self.assertEqual((set(p.main_systems), set(p.systems) - set(p.main_systems)), (main, beside))

    def test_crumbs(self):
        """A folder with one line of code is no system; one with little code in a small project is."""
        files = {'src/app.ts': 'export const app = 1\n' * 900, 'src/pay/pay.ts': 'export const pay = 1\n' * 900, 'src/flags/one.ts': 'export const one = 1\n'}
        p = self.cut(files)
        self.assertEqual((len(p.main_systems), p.system_of('src/flags/one.ts')), (2, p.system_of('src/app.ts')))
        self.assertEqual(p.paths_of(p.system_of('src/app.ts')), ['src/', 'src/flags'])
        self.assertIn('flags', self.cut(files, {'systemsIn': ['src']}).main_systems)
        self.assertIn('flags', self.cut({**files, 'src/app.ts': 'x\n', 'src/pay/pay.ts': 'y\n'}).main_systems)

    def test_what_the_project_uses_belongs_to_it(self):
        files = {'main.py': 'from tools import dig\n\ndig.hole()\n', 'garden/rose.py': 'x = 1\n' * 30, 'tools/dig.py': 'def hole(): pass\n', 'scripts/release.py': 'x = 1\n'}
        p = self.cut(files)
        self.assertEqual((set(p.main_systems), p.system_of('scripts/release.py'), p.is_extra('tools/dig.py')), ({'garden', 'root files', 'tools'}, 'scripts', False))
        p = self.cut({**files, 'main.py': 'x = 1\n'})
        self.assertNotIn('tools', p.main_systems)
        p = self.cut({'scripts/player/walk.py': 'x = 1\n' * 9, 'scripts/shop/sell.py': 'x = 1\n' * 9, 'addons/rain.py': 'x = 1\n'})  # a game may lie there
        self.assertEqual(set(p.main_systems), {'player', 'shop', 'addons'})

    def test_a_workspace(self):
        """Each package is one system, however big, and its examples make no link between two of them."""
        files = {'Cargo.toml': '[package]\nname = "garden"\n\n[[bin]]\nname = "g"\npath = "crates/core/main.rs"\n', 'crates/core/main.rs': 'mod doc;\nmod plan;\n\nfn main() { crate::doc::help(); crate::plan::make(); rose::grow() }\n', 'crates/core/doc/mod.rs': 'pub fn help() {}\n',
                 'crates/core/plan.rs': 'pub fn make() {}\n' * 40, 'crates/rose/Cargo.toml': '[package]\nname = "rose"\n', 'crates/rose/src/lib.rs': 'pub fn grow() {}\n' * 20, 'crates/rose/examples/show.rs': 'fn main() { bee::fly() }\n',
                 'crates/bee/Cargo.toml': '[package]\nname = "bee"\n', 'crates/bee/src/lib.rs': 'pub fn fly() {}\n' * 20, 'crates/ant/Cargo.toml': '[package]\nname = "ant"\n', 'crates/ant/src/lib.rs': 'pub fn dig() {}\n' * 60, 'build.rs': 'fn main() {}\n'}
        p = self.cut(files)
        self.assertEqual((set(p.main_systems), set(p.systems) - set(p.main_systems)), ({'core', 'rose', 'bee', 'ant'}, {'examples', 'Project setup'}))
        self.assertEqual({(u.path, u.name) for u in p.base.uses('crates/core/main.rs')[0]}, {('crates/core/doc/mod.rs', 'help'), ('crates/core/plan.rs', 'make'), ('crates/rose/src/lib.rs', 'grow')})

    def test_a_named_system_leaves_the_others_alone(self):
        files = {f'lib/{a}/{b}.py': 'x = 1\n' * 20 for a in ('tea', 'cup', 'pot', 'jug') for b in 'abc'}
        before = set(self.cut(files).main_systems)
        self.assertEqual(set(self.cut(files, {'systems': {'China': ['lib/cup', 'lib/pot/a.py']}}).main_systems), before - {'cup'} | {'China'})


class Overview(unittest.TestCase):
    """The big picture of a project: few boxes, one line between two of them, and nothing that carries little."""

    def draw(self, parts, links):
        from vizlib.sets import code_overview
        names = list(parts)
        return code_overview({'whole': True, 'modules': [{'name': n, 'paths': [p], 'files': 2, 'lines': 100, 'about': ''} for n, p in parts.items()],
                              'moduleLinks': [{'from': names.index(a), 'to': names.index(b), 'n': n, 'names': [f'{a}{b}'], 'places': [['a.ts', 1]]} for a, b, n in links]})

    def test_sisters_and_mutual_use(self):
        shops = {f'shop{i}': f'shops/shop{i}' for i in range(9)}
        d = self.draw({**shops, 'core': 'src/core', 'tools': 'src/tools', 'money': 'src/money', 'log': 'src/log'}, [*((s, 'core', 5) for s in shops), ('core', 'tools', 400), ('tools', 'core', 7), ('core', 'money', 200), ('money', 'log', 3), ('core', 'log', 2)])
        self.assertEqual({t['id']: t['what'] for t in d['things']}, {'part:shops': '9 systems, 900 lines', **{f'part:{n}': '2 files, 100 lines' for n in ('core', 'tools', 'money', 'log')}})
        self.assertEqual([(l['from'][5:], l['to'][5:], l['n'], l.get('both', False)) for l in d['links']], [('core', 'tools', 407, True), ('core', 'money', 200, False), ('shops', 'core', 45, False), ('money', 'log', 3, False), ('core', 'log', 2, False)])

    def test_weak_links_of_many(self):
        """Up to 24 lines are all drawn. Of more, the weak ones stay away, but not the only one of a box and not one that the report names itself."""
        from vizlib.views import strongest
        parts = {f'p{i}': f'lib/p{i}/src' for i in range(8)}
        links = [(a, b, 90) for a in parts for b in parts if a < b < 'p7']
        d = self.draw(parts, [*links, ('p0', 'p7', 1)])
        self.assertEqual((len(d['links']), strongest(d['links'], [t['id'] for t in d['things']])), (22, (d['links'], [])))
        d = self.draw(parts, [*links, ('p0', 'p7', 1), *((f'p{i}', f'p{i - 1}', 1) for i in range(1, 7)), ('p2', 'p7', 3), ('p3', 'p7', 2), ('p4', 'p7', 2), ('p5', 'p7', 1)])
        ids = [t['id'] for t in d['things']]
        drawn, left = strongest(d['links'], ids)
        self.assertEqual(([(l['from'][5:], l['n']) for l in drawn if l['to'] == 'part:p7'], [(l['from'][5:], l['to'][5:], l['n']) for l in left]), ([('p2', 3)], [('p3', 'p7', 2), ('p4', 'p7', 2), ('p0', 'p7', 1), ('p5', 'p7', 1)]))
        mine = [{k: x for k, x in l.items() if k != 'counted' or l['from'] != 'part:p5'} for l in d['links']]
        self.assertEqual([l['from'][5:] for l in strongest(mine, ids)[1]], ['p2', 'p3', 'p4', 'p0'])

    def test_parts_without_a_link(self):
        """Among many parts those that no line leads to are named below the picture; among few they stay in it."""
        parts = {f'p{i}': f'lib/p{i}/src' for i in range(13)}
        chain = [(f'p{i}', f'p{i + 1}', 9) for i in range(11)]
        d = self.draw(parts, chain)
        self.assertEqual((d['loose'], len(d['things'])), (['p12'], 12))
        d = self.draw({k: v for k, v in parts.items() if k != 'p0'}, chain[1:])
        self.assertEqual((d['loose'], len(d['things'])), ([], 12))

    def test_few_parts_stay_apart(self):
        d = self.draw({'a': 'apps/a', 'b': 'apps/b', 'c': 'apps/c', 'core': 'core'}, [('a', 'core', 1), ('b', 'core', 1), ('c', 'core', 1)])
        self.assertEqual(({t['name'] for t in d['things']}, len(d['links'])), ({'a', 'b', 'c', 'core'}, 3))


class Words(unittest.TestCase):
    """The sentence that says what a system is, from a README that was written for people."""

    def test_the_first_sentence(self):
        from vizlib.project import first_words
        for text, wanted in (
                ('# Tea\n\n[![ci](a.svg)](b)\n\n<p align="center">x</p>\n\nBrews **tea** for people who wait. It is slow.\n', 'Brews tea for people who wait.'),
                ('Tea\n===\n\n> [!WARNING]\n> Do not drink it while it is hot.\n\nWarning: this is still being written, so expect changes.\n\nA kettle that knows when the water is ready.\n', 'A kettle that knows when the water is ready.'),
                ('# Tea\n\nSee https://example.com/docs for more about how it works.\n\nFor more details visit the page about brewing tea at home.\n\nLicensed under the MIT license, see the file beside this one.\n', ''),
                ('# Tea\n\n- one\n- two\n', '')):
            with self.subTest(text=text):
                self.assertEqual(first_words(text), wanted)


class Jvm(Shared):
    """Android and Kotlin projects lay one package out in several source sets."""

    def make(self):
        same = 'package tea.{}\n\n{}\n'
        self.commit({
            'settings.gradle': 'include ":app"\n', 'app/README.md': 'What people see when they order tea.\n',
            'app/src/main/java/tea/cup/Cup.kt': same.format('cup', 'class Cup(val size: Int)'), 'app/src/debug/java/tea/cup/Spill.kt': same.format('cup', 'class Spill { fun of(cup: Cup) = cup.size }'),
            'app/src/main/java/tea/shop/Shop.kt': same.format('shop', 'import tea.cup.Cup\nimport tea.time.Clock\n\nclass Shop { fun sell() = Cup(Clock().hour()) }'),
            'app/src/commonMain/kotlin/tea/time/Clock.kt': same.format('time', 'expect class Clock() {\n  fun hour(): Int\n}'), 'app/src/jvmMain/kotlin/tea/time/Clock.kt': same.format('time', 'actual class Clock {\n  actual fun hour() = 4\n}')}, 'tea')
        self.viz('scan', '--name', 'All', '--all')
        return self.json('visual-briefs/all/facts.json')

    def test_one_package_is_one_system(self):
        self.assertEqual({m['name']: m['files'] for m in self.made['modules']}, {'cup': 2, 'shop': 1, 'time': 2})
        cup = next(m for m in self.made['modules'] if m['name'] == 'cup')
        self.assertEqual(sorted(cup['paths']), ['app/src/debug/java/tea/cup', 'app/src/main/java/tea/cup'])

    def test_the_common_declaration_counts(self):
        """Of a class that is written once for each platform the common one is what others use."""
        ids = {f['id']: f['path'] for f in self.made['files']}
        self.assertEqual({ids[l['to']] for l in self.made['links'] if ids[l['from']].endswith('Shop.kt')}, {'app/src/main/java/tea/cup/Cup.kt', 'app/src/commonMain/kotlin/tea/time/Clock.kt'})


class Corrections(Case):
    def test_all_of_them(self):
        self.commit(PROJECT, 'a shop')
        self.viz('project', '--system', 'Trade=src/shop,src/money', '--leave-out', 'scripts')
        self.assertEqual(self.json('visual-briefs/project.json'), {'leaveOut': ['scripts'], 'systems': {'Trade': ['src/shop', 'src/money']}})
        told = self.viz('project')
        self.assertIn('- Trade: 5 files', told)
        self.assertIn('left out on request', told)
        self.viz('scan', '--name', 'a', '--all')
        self.assertEqual({m['name'] for m in self.json('visual-briefs/a/facts.json')['modules']}, {'Trade', 'server'})
        told = self.viz('project', '--reset', '--keep', 'vendored', '--systems-in', 'src')
        self.assertIn('vendored', told)
        self.assertNotIn('Trade', told)
        self.assertIn('wants "Name=folder,folder"', self.viz('project', '--system', 'Trade', fails=True))

    def test_without_git(self):
        self.write({**PROJECT, 'node_modules/express/index.js': 'module.exports = 1\n'})
        told = self.viz('project')
        self.assertIn('Systems (3)', told)
        self.assertIn('- scripts: 1 file, 1 line (scripts)', told[told.index('## Around it'):])
        self.assertNotIn('node_modules', told)
        self.assertIn('not a git repository', self.viz('diff', '--working', fails=True))


class Godot(Case):
    def test_a_changed_scene(self):
        scene = '[gd_scene load_steps=2 format=3]\n\n[ext_resource type="Script" path="res://snail.gd" id="1_a"]\n\n[node name="Garden" type="Node2D"]\n\n[node name="Snail" type="CharacterBody2D" parent="."]\nposition = Vector2(10, 20)\nscript = ExtResource("1_a")\nspeed = 4.0\n'
        before = {'project.godot': '[application]\nconfig/name="Garden"\n\n[physics]\n2d/default_gravity=980.0\n', 'garden.tscn': scene, 'snail.gd': 'extends CharacterBody2D\n@export var speed := 4.0\n'}
        self.commit(before, 'before')
        self.commit({'garden.tscn': scene.replace('speed = 4.0', 'speed = 6.0'), 'project.godot': before['project.godot'].replace('980.0', '490.0')}, 'after')
        self.viz('diff', '--commit', 'HEAD', '--out', 'out')
        d = self.json('out/changes.json')
        self.assertEqual({(f['path'], f['type']) for f in d['files']}, {('garden.tscn', 'Scene'), ('project.godot', 'Settings')})
        rows = {(v['path'], v['label']): (v['before'], v['after'], v['ratio']) for v in d['values']}
        self.assertIn((4.0, 6.0, 50), rows.values())
        self.assertIn((980.0, 490.0, -50), rows.values())


if __name__ == '__main__':
    unittest.main()
