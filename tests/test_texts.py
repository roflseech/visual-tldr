"""What the texts promise: every command, option, view, recipe and file that they name is there."""
import hashlib
import json
import re
import unittest

from helpers import SKILL

ROOT = SKILL.parents[1]
TEXTS = [SKILL / 'SKILL.md', *sorted((SKILL / 'references').glob('*.md')), *sorted(ROOT.glob('*.md')), *sorted((ROOT / 'examples').glob('*.md'))]


def options():
    """{command: what may follow it}"""
    import argparse
    import importlib

    import viz
    known = {}

    def command(name, act, text):
        known[name] = argparse.ArgumentParser(prog=name)
        return known[name]
    for part in dict.fromkeys(viz.PARTS.values()):
        importlib.import_module('vizlib.' + part).arguments(command)
    assert set(known) == set(viz.PARTS), set(known) ^ set(viz.PARTS)
    return {name: {o for a in p._actions for o in a.option_strings} for name, p in known.items()}


class Texts(unittest.TestCase):
    def test_commands(self):
        known = options()
        everything = set().union(*known.values(), re.findall(r'--[\w-]+(?=:)', (SKILL / 'assets' / 'style.css').read_text(encoding='utf-8')))  # a page's colours are called --ink
        for file in TEXTS:
            text = file.read_text(encoding='utf-8')
            with self.subTest(file=file.name):
                pieces = re.findall(r'`([^`\n]+)`', text) + [line for block in re.findall(r'^```[^\n]*\n(.*?)^```', text, re.M | re.S) for line in block.split('\n')]
                for piece in pieces:
                    called = re.match(r'(?:python3? \S*)?viz(?:\.py"?)? ([a-z]+)\b(.*)', piece.strip())
                    if called:
                        self.assertIn(called.group(1), known, piece)
                        for option in re.findall(r'(?<![\w-])--[a-z][\w-]*', called.group(2)):
                            self.assertIn(option, known[called.group(1)], piece)
                    elif piece.startswith('--') and file.parent.name == 'references':
                        self.assertIn(re.match(r'--[\w-]*', piece).group(), everything, f'{file.name}: {piece}')

    def test_links(self):
        for file in TEXTS:
            text = re.sub(r'^```.*?^```', '', file.read_text(encoding='utf-8'), flags=re.M | re.S)
            for link in re.findall(r'\]\(([^)\s]+)\)|(?:src|href|srcset)="([^"]+)"', text):
                link = (link[0] or link[1]).partition('#')[0]
                if link and not re.match(r'[a-z]+:', link):
                    self.assertTrue((file.parent / link).exists(), f'{file.name} links to {link}')

    def test_files(self):
        """`system.md` in one text means the file beside it."""
        for file in (SKILL / 'references').glob('*.md'):
            for name in re.findall(r'`([\w-]+\.md)`', file.read_text(encoding='utf-8')):
                self.assertTrue(name in ('README.md', 'AGENTS.md', 'CLAUDE.md') or (SKILL / 'references' / name).exists(), f'{file.name} names {name}')

    def test_recipes(self):
        """A recipe has a name of its own, and names only views that there are."""
        from vizlib import report
        from vizlib.views import VIEWS
        described = (SKILL / 'references' / 'views.md').read_text(encoding='utf-8')
        words = set(re.findall(r'[a-z][\w-]*', ' '.join(re.findall(r'`([^`\n]+)`', described)) + ' '.join(re.findall(r'"(\w+)":', described))))
        recipes = {}
        for file in ('recipes.md', 'games.md'):
            some = report.sections(file)[1]
            self.assertFalse(set(some) & set(recipes))
            recipes.update(some)
        for name, text in recipes.items():
            for line in re.findall(r'\*\*Views.*', text):
                for word in re.findall(r'`([\w-]+)`', line):
                    self.assertTrue(word in VIEWS or word in words, f'{name} names `{word}`')
        for named in re.findall(r'`viz recipes ([a-z -]+)`', ' '.join(f.read_text(encoding='utf-8') for f in TEXTS)):
            for one in named.split():
                self.assertIn(one, recipes)

    def test_the_front_of_the_skill(self):
        """The limits of the Agent Skills standard; more than that and some tools refuse the skill."""
        text = (SKILL / 'SKILL.md').read_text(encoding='utf-8')
        head = dict(re.findall(r'^(\w+): (.+)$', text.split('---')[1], re.M))
        self.assertEqual(set(head), {'name', 'description', 'license', 'compatibility'})
        self.assertEqual(head['name'], SKILL.name)
        self.assertRegex(head['name'], r'^[a-z0-9]+(-[a-z0-9]+)*$')
        self.assertLessEqual(len(head['name']), 64)
        self.assertLessEqual(len(head['description']), 1024)
        self.assertLessEqual(len(head['compatibility']), 500)
        self.assertNotRegex(head['description'], r': |[<>]')  # YAML would read it as something else
        self.assertLess(text.count('\n'), 500)

    def test_libraries(self):
        """The bundled libraries are the official files, so their sums stand beside the licences."""
        text = (SKILL / 'assets' / 'lib' / 'LICENSES.md').read_text(encoding='utf-8')
        files = sorted((SKILL / 'assets' / 'lib').glob('*.js'))
        self.assertEqual(dict(re.findall(r'^\| `([\w.]+)` \|.*\| `([0-9a-f]{64})` \|$', text, re.M)), {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in files})

    def test_one_version(self):
        """The two manifests, the marketplace and the list of changes speak of the same thing."""
        a, b, shop = (json.loads((ROOT / f).read_text(encoding='utf-8')) for f in ('plugin.json', '.claude-plugin/plugin.json', '.claude-plugin/marketplace.json'))
        self.assertEqual({k: v for k, v in a.items() if k not in ('$schema', 'extensions')}, {k: v for k, v in b.items() if k != 'displayName'})
        self.assertEqual((a['name'], shop['plugins'][0]['name'], shop['plugins'][0]['description']), (SKILL.name, a['name'], a['description']))
        self.assertEqual(re.search(r'^## \[?(\d+\.\d+\.\d+)', (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8'), re.M).group(1), a['version'])
        self.assertIn(a['license'], (ROOT / 'LICENSE').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
