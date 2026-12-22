"""Unity: the content of a small project, and a change in it with a planted mistake of each kind."""
import json
import unittest

import garden
from helpers import Case, Shared

ITEMS, CONTENT = 'Assets/Garden/Content/Items', 'Assets/Garden/Content'


class Content(Shared):
    """What the command `unity` reads out of assets, prefabs and scripts."""

    def make(self):
        garden.lay_out(self.root, 'unity.txt')
        self.commit({}, 'The garden as it was')
        garden.lay_out(self.root, 'unity-change.txt')
        self.git('stash', '-q', '--include-untracked')

    def unity(self, *args, **more):
        return self.viz('unity', *args, **more)

    def saved(self, *args):
        """What the command writes, and what it says."""
        told = self.unity(*args, '--out', 'visual-briefs/test/set.json')
        return self.json('visual-briefs/test/set.json'), told

    def test_what_there_is(self):
        self.assertIn(f'Item: 4 in {ITEMS}', self.unity())

    def test_fields_of_a_type(self):
        told = self.unity('--type', 'Item')
        for line in ('price (int, coins): 15 to 60 — What it costs (coins).', 'kind (ItemKind): Tool 3, Machine 1', 'effort.reach (float, m)', 'Unity ignores it: loudness', 'hand these out (1)\nHose', 'share of 0 (1)\nWhistle'):
            self.assertIn(line, told)
        some = self.unity('--type', 'Item', '--match', 'reaches')
        self.assertIn('effort.reach', some)
        self.assertNotIn('price', some)

    def test_what_lies_in_a_prefab(self):
        """What a prefab holds is not lost, but nobody gets it as long as nothing places the prefab."""
        chest = """
            %YAML 1.1
            %TAG !u! tag:unity3d.com,2011:
            --- !u!114 &11400
            MonoBehaviour:
              m_Script: {fileID: 11500000, guid: SCRIPT, type: 3}
              best: {fileID: 11400000, guid: HOSE, type: 2}
              other: {fileID: 11400000, guid: SPADE, type: 2}
            """
        for word, path in {'SCRIPT': 'Assets/Chest.cs', 'HOSE': f'{ITEMS}/Hose.asset', 'SPADE': f'{ITEMS}/Spade.asset'}.items():
            chest = chest.replace(word, garden.guid(path))
        meta = lambda path: {f'{path}.meta': f'fileFormatVersion: 2\nguid: {garden.guid(path)}\n'}
        files = {'Assets/Chest.cs': 'public class Chest : UnityEngine.MonoBehaviour { public Item best; public Item other; }\n', **meta('Assets/Chest.cs'), 'Assets/Chest.prefab': chest, **meta('Assets/Chest.prefab')}
        yard = {'Assets/Yard.unity': f"""
            %YAML 1.1
            %TAG !u! tag:unity3d.com,2011:
            --- !u!1001 &5000
            PrefabInstance:
              m_Modification:
                m_Modifications: []
              m_SourcePrefab: {{fileID: 100100000, guid: {garden.guid('Assets/Chest.prefab')}, type: 3}}
            """, **meta('Assets/Yard.unity')}
        self.addCleanup(self.write, {path: None for path in {**files, **yard}})
        self.write(files)
        told = self.unity('--type', 'Item')
        self.assertIn('Chest.best: 1 of them, in Chest', told)
        self.assertIn('nothing seems to place (1)\nHose (in the prefab Chest)', told)
        self.assertNotIn('hand these out', told)
        self.write({'Assets/Chest.prefab': chest[:chest.index('  other:')], **yard, 'Assets/Yard.unity': ''})  # with one thing in it, it is that thing's own prefab
        self.assertIn('hand these out (1)\nHose (in the prefab Chest)\nNothing places a prefab', self.unity('--type', 'Item'))
        self.write({'Assets/Chest.prefab': chest, **yard})
        told = self.unity('--type', 'Item')
        self.assertIn('through the prefab, in Yard', told)
        self.assertNotIn('nothing seems to place', told)
        spoon = f"""
                - target: {{fileID: 11400, guid: {garden.guid('Assets/Chest.prefab')}, type: 3}}
                  propertyPath: best
                  value:
                  objectReference: {{fileID: 11400000, guid: {garden.guid(f'{ITEMS}/Spade.asset')}, type: 2}}"""
        self.write({'Assets/Yard.unity': yard['Assets/Yard.unity'].replace(' []', spoon)})  # the chest in the yard has a spade in the place of the hose
        self.assertIn('nothing seems to place (1)\nHose (in the prefab Chest)', self.unity('--type', 'Item'))

    def test_a_set_of_items(self):
        d, _ = self.saved('--type', 'Item', '--fields', 'price,strength=effort.strength,metres=effect.metres?,needs', '--link', 'made from=needs')
        things = {t['id']: t for t in d['things']}
        self.assertEqual((things['Hose']['price'], things['Hose']['strength'], things['Hose']['metres'], things['Hose']['needs']), (60, 26, 2.5, ['Spade', 'Twine']))
        self.assertNotIn('metres', things['Spade'])
        self.assertEqual({(l['from'], l['to'], l['kind']) for l in d['links']}, {('Hose', 'Spade', 'made from'), ('Hose', 'Twine', 'made from'), ('Twine', 'Spade', 'made from')})
        self.assertEqual(d['fields']['price']['unit'], 'coins')
        self.assertEqual(d['made'][0], 'unity')
        self.assertNotIn('--project', d['made'])  # the report lies in the project, so nothing tells where that is

    def test_rows_of_a_list(self):
        d, told = self.saved('--type', 'Stock', '--rows', 'offers', '--fields', 'id=item,chance')
        self.assertEqual(d['things'][0], {'id': 'Spade', 'chance': 60, 'count': 2})
        self.assertIn('3 rows for 2 things', told)

    def test_curves(self):
        d, _ = self.saved('--type', 'Item', '--curves')
        self.assertEqual((d['views'][0]['view'], [l['name'] for l in d['views'][0]['lines']]), ('curve', ['Hose', 'Spade']))
        self.assertIn('wear: 1 at 0, 0.2 at 60', self.unity('--show', 'Hose.asset'))

    def test_floors_of_a_prefab(self):
        d, _ = self.saved('--plan', f'{CONTENT}/Shed.prefab', '--floor=-1..2', '--floor', '2..4')
        self.assertEqual(len(d['views']), 2)
        lower, upper = (json.dumps(v) for v in d['views'])
        self.assertTrue('Room' in lower and 'Counter' in lower and 'Attic' not in lower)
        self.assertTrue('Attic' in upper and 'Counter' not in upper)

    def test_animator(self):
        d, _ = self.saved('--animator', f'{CONTENT}/Snail.controller')
        self.assertEqual([n.get('name') for n in d['views'][0]['nodes']], [None, 'Lie', 'Run', 'Bite', 'Any state'])
        self.assertIn('Speed > 0.1', json.dumps(d['views'][0]['edges']))

    def test_prefabs(self):
        self.assertIn('speed (float, m/s): 4 to 5', self.unity('--type', 'Snail'))  # 5 is what the variant overrides
        d, _ = self.saved('--tree', f'{CONTENT}/Colony.prefab')
        self.assertEqual([(t['name'], t['kind'], t.get('parent')) for t in d['things']], [('Colony', 'object', None), ('BigSnail', 'prefab', '700')])

    def test_who_refers_to_whom(self):
        d, _ = self.saved('--graph')
        self.assertEqual({t['name']: t['usedBy'] for t in d['things'] if t['kind'] == 'Item'}, {'Hose': 1, 'Spade': 4, 'Twine': 2, 'Whistle': 1})

    def test_all_values_of_one_asset(self):
        d, _ = self.saved('--show', 'Stock.asset')
        self.assertEqual((d['values']['buys'], d['values']['days']), (['Tool', 'Food'], [14]))
        self.assertEqual(d['asset'], f'{CONTENT}/Stock.asset')

    def test_not_a_unity_project(self):
        (self.root / 'Docs' / 'package.json').write_text('{}')
        self.addCleanup((self.root / 'Docs' / 'package.json').unlink)
        self.assertIn('no Assets folder', self.unity('--project', 'Docs', fails=True))


class Apart(Case):
    def test_a_report_beside_its_project(self):
        """Sets that name no project, since the report was given to somebody, are read again from the one that the report names."""
        garden.lay_out(self.root / 'garden', 'unity.txt')
        self.viz('unity', '--project', 'garden', '--type', 'Item', '--fields', 'price', '--out', 'apart/items.json')
        items = self.json('apart/items.json')
        at = items['made'].index('--project')
        del items['made'][at:at + 2]
        items['things'][0]['price'] = 1
        self.write({'apart/items.json': json.dumps(items), 'apart/report.json': json.dumps({'title': 'Items', 'project': str(self.root / 'garden'), 'sets': {'items': 'items.json'}, 'chapters': []})})
        self.assertIn('price 1 → 60', self.viz('refresh', 'apart', '--quick'))
        self.assertNotIn('--project', self.json('apart/items.json')['made'])


class Change(Shared):
    """What `diff` tells about a change of content."""

    def make(self):
        garden.lay_out(self.root, 'unity.txt')
        self.commit({}, 'The garden as it was')
        garden.lay_out(self.root, 'unity-change.txt')
        type(self).told = self.viz('diff', '--working')
        return self.json('visual-briefs/uncommitted/changes.json') if (self.root / 'visual-briefs/uncommitted').is_dir() else self.json(next((self.root / 'visual-briefs').glob('*/changes.json')))

    def test_files(self):
        files = {f['path']: f for f in self.made['files']}
        self.assertFalse([p for p in files if p.endswith('.meta')])
        self.assertIn('3 .meta files', self.made['left'])
        self.assertEqual({files[f'{ITEMS}/{n}.asset']['type'] for n in ('Spade', 'Twine', 'Lamp')}, {'Item'})
        self.assertEqual((files[f'{ITEMS}/Twine.asset']['state'], files[f'{ITEMS}/Lamp.asset']['say']), ('removed', 'a lamp that burns all night'))
        self.assertEqual(files[f'{CONTENT}/Snail.prefab']['system'], 'Content')

    def test_values_have_the_names_of_the_scripts(self):
        rows = {(v['name'], v['label']): (v['before'], v['after'], v['ratio']) for v in self.made['values']}
        self.assertEqual(rows['Spade', 'Price (coins)'], (25, 30, 20))
        self.assertEqual(rows['Spade', 'Effort › Strength (kg)'], (18, 21, 17))
        self.assertEqual(rows['Snail', 'Speed (m/s)'][:2], (4, 5.5))
        self.assertEqual(rows['Big Snail', 'Speed (m/s)'][:2], (5, 7))  # overridden in a prefab variant
        self.assertEqual(rows['Colony › Big Snail', 'Snail › Speed (m/s)'][:2], (6, 8))  # and again where the variant stands in another prefab
        package = next(v for v in self.made['values'] if v['what'] == 'Package')
        self.assertEqual((package['name'], package['before'], package['after']), ('com.unity.inputsystem', '1.7.0', '1.8.1'))
        icon = next(v['icon'] for v in self.made['values'] if v['name'] == 'Spade' and v['what'] == 'Item')
        self.assertEqual(icon, f'{CONTENT}/Pictures/spade.png')

    def test_what_unity_would_lose(self):
        found = {f['title']: f for f in self.made['findings']}
        lost = found['`Item.weight` may have been renamed to `heaviness`']
        self.assertEqual(lost['level'], 'high')
        self.assertIn('4 files hold a value under the old name', lost['text'])
        self.assertIn('Twine.asset in Colony.prefab, Hose.asset', found['1 deleted file still referred to']['text'])
        self.assertIn('Haggle.cs', found['1 new file without a .meta file']['text'])

    def test_missing_afterwards(self):
        told = self.viz('unity', '--missing')
        self.assertIn('gone: 6 in 2 files', told)
        self.assertIn('Hose (Item.needs[])', told)
        self.assertIn('25 → 30', self.viz('unity', '--history', 'Spade.asset', '--match', 'price'))


class Nested(Case):
    """A repository that holds a Unity project in one folder and a server in another one."""

    def test_a_project_in_a_folder(self):
        garden.lay_out(self.root / 'client', 'unity.txt')
        self.commit({'server/main.py': 'def price():\n    return 25\n', 'client/visual-briefs/project.json': '{"systems": {"Trade": ["Assets/Garden/Features/Shop", "Assets/Garden/Features/Market"]}}'}, 'before')
        garden.lay_out(self.root / 'client', 'unity-change.txt')
        self.write({'server/main.py': 'def price():\n    return 30\n'})
        whole = self.viz('diff', '--working')
        self.assertIn('Item, Spade: Price (coins) 25 → 30', whole)
        self.assertIn('main.py', whole)
        told = self.viz('diff', '--working', '--project', 'client')
        self.assertIn('Price (coins) 25 → 30', told)
        self.assertIn('Haggle.cs. On every computer', told)
        d = self.json(next((self.root / 'client/visual-briefs').glob('*/changes.json')))
        self.assertIn('Trade', d['groups'])  # what was decided for the project counts, although the paths start in the repository
        self.assertNotIn('server/main.py', [f['path'] for f in d['files']])

    def test_a_moved_file(self):
        garden.lay_out(self.root, 'unity.txt')
        self.commit({}, 'before')
        (self.root / 'Assets/Garden/Content/Tools').mkdir()
        for end in ('', '.meta'):
            (self.root / f'{ITEMS}/Spade.asset{end}').rename(self.root / f'{CONTENT}/Tools/GoodSpade.asset{end}')
        moved = self.root / f'{CONTENT}/Tools/GoodSpade.asset'
        moved.write_bytes(moved.read_bytes().replace(b'price: 25', b'price: 99'))
        self.viz('diff', '--working', '--out', 'out')
        f, = self.json('out/changes.json')['files']
        self.assertEqual((f['path'], f['was'], f['state']), (f'{CONTENT}/Tools/GoodSpade.asset', f'{ITEMS}/Spade.asset', 'renamed'))
        self.assertNotIn('still referred to', self.viz('diff', '--working', '--out', 'out'))


if __name__ == '__main__':
    unittest.main()
