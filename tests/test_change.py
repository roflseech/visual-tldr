"""What `diff` says about a change: files, systems, declarations, values, reach, and mistakes."""
import hashlib
import re
import struct
import unittest
import zlib

from helpers import Case, Shared, remove

BEFORE = {
    'package.json': '''
        {"name": "shop", "version": "1.0.0", "main": "src/index.ts", "scripts": {"test": "vitest"}, "dependencies": {"zod": "^3.0.0"}}
        ''',
    'package-lock.json': '{"lockfileVersion": 3}\n',
    'README.md': '# Shop\n\nCall `legacyTotal` to add things up.\n',
    'src/cart/README.md': '# Cart\n\nKeeps what somebody wants to buy.\n',
    'src/index.ts': '''
        export { createCart, addItem } from './cart/cart'
        export { formatPrice } from './money/format'
        ''',
    'src/cart/cart.ts': '''
        import { formatPrice } from '../money/format'

        export const MAX_ITEMS = 20

        export interface Cart {
          items: string[]
          total: number
        }

        /** Makes an empty cart. */
        export function createCart(): Cart {
          return { items: [], total: 0 }
        }

        export function addItem(cart: Cart, item: string, price: number) {
          if (cart.items.length >= MAX_ITEMS) throw new Error('full')
          cart.items.push(item)
          cart.total += price
          return formatPrice(cart.total)
        }

        export function legacyTotal(cart: Cart) {
          return cart.total
        }

        export function describeCart(cart: Cart) {
          const words = []
          for (const item of cart.items) {
            words.push(item.toUpperCase())
          }
          return words.join(', ')
        }
        ''',
    'src/money/format.ts': '''
        export function formatPrice(value: number) {
          return '$' + value.toFixed(2)
        }
        ''',
    'src/checkout/checkout.ts': '''
        import { addItem, legacyTotal } from '../cart/cart'
        import type { Cart } from '../cart/cart'

        export function buy(cart: Cart) {
          addItem(cart, 'bag', 1)
          return legacyTotal(cart)
        }
        ''',
    'src/cart/cart.test.ts': '''
        import { addItem, createCart } from './cart'

        it('adds an item', () => {
          const cart = createCart()
          expect(addItem(cart, 'a', 2)).toBe('$2.00')
          expect(cart.items).toEqual(['a'])
        })
        it('starts empty', () => {
          expect(createCart().items.length).toBe(0)
        })
        ''',
    'config/app.yml': '''
        server:
          port: 8080
          timeout: 30
        features: [a, b]
        ''',
}
AFTER = {
    'package.json': '''
        {"name": "shop", "version": "1.0.0", "main": "src/index.ts", "scripts": {"test": "vitest"}, "dependencies": {"zod": "^4.0.0", "left-pad": "^1.3.0"}}
        ''',
    'src/cart/cart.ts': '''
        import { formatPrice } from '../money/format'
        import { track } from './tracking'
        import { roundUp } from '../money/format'
        import superagent from 'superagent'
        import { buy } from '../checkout/checkout'

        export const MAX_ITEMS = 50

        export interface Cart {
          items: string[]
          total: number
          currency: string
        }

        /** Makes an empty cart. */
        export function createCart(): Cart {
          return { items: [], total: 0, currency: 'USD' }
        }

        export function addItem(cart: Cart, item: string, price: number, currency: string) {
          if (cart.items.length >= MAX_ITEMS) throw new Error('full')
          try {
            track(item)
          } catch (e) {}
          // ... existing code ...
          cart.items.push(item)
          cart.total += roundUp(price)
          console.log(superagent, buy, currency)
          return formatPrice(cart.total)
        }
        ''',
    'src/cart/describe.ts': '''
        import type { Cart } from './cart'

        export function describeCart(cart: Cart) {
          const words = []
          for (const item of cart.items) {
            words.push(item.toUpperCase())
          }
          return words.join(', ')
        }

        export function neverCalledAnywhere(cart: Cart) {
          return cart.items.length > 3
        }
        ''',
    'src/cart/cart.test.ts': '''
        import { addItem, createCart } from './cart'

        it.skip('adds an item', () => {
          const cart = createCart()
          expect(addItem(cart, 'a', 2)).toBe('$2.00')
          expect(cart.items).toEqual(['a'])
        })
        ''',
    'src/config.ts': "export const key = 'AKIA" + "QWERTYUIOPASDFGH'\n",  # in two pieces, so that no scanner takes it for a real key
    'config/app.yml': '''
        server:
          port: 8080
          timeout: 60
        features: [a, b, c]
        ''',
}


class Change(Shared):
    def make(self):
        self.commit(BEFORE, 'before')
        self.commit(AFTER, 'after')
        type(self).told = self.viz('diff', '--commit', 'HEAD', '--out', 'out')
        return self.json('out/changes.json')

    def setUp(self):
        super().setUp()
        self.d = self.made
        self.found = {f['title']: f for f in self.d['findings']}

    def finding(self, words):
        hits = [f for t, f in self.found.items() if words in t]
        self.assertTrue(hits, f'no finding says "{words}": {list(self.found)}')
        return hits[0]

    def member(self, name):
        return next(m for g in self.d['members'] for m in g['members'] if m['name'] == name)

    def test_files_and_systems(self):
        files = {f['path']: f for f in self.d['files']}
        self.assertEqual(files['src/cart/cart.ts']['type'], 'Code')
        self.assertEqual(files['src/cart/cart.test.ts']['type'], 'Tests')
        self.assertEqual(files['package.json']['type'], 'Packages')
        self.assertEqual(files['src/cart/cart.ts']['system'], 'cart')
        self.assertEqual(files['src/cart/describe.ts']['state'], 'added')

    def test_declarations(self):
        self.assertEqual(self.member('addItem')['state'], 'changed')
        self.assertIn('currency', self.member('addItem')['signature'][1])
        self.assertEqual(self.member('MAX_ITEMS')['say'], '20 → 50')
        self.assertEqual(self.member('legacyTotal')['state'], 'removed')
        self.assertEqual(self.member('describeCart')['state'], 'moved')
        self.assertTrue(self.member('describeCart')['same'])
        cart = next(g for g in self.d['members'] if g['name'] == 'Cart')
        self.assertEqual([(m['name'], m['state']) for m in cart['members']], [('currency', 'added')])

    def test_values(self):
        values = {(v['name'], v['label']): (v['before'], v['after'], v['ratio']) for v in self.d['values']}
        self.assertEqual(values['app.yml › server', 'timeout'], (30, 60, 100))
        self.assertEqual(values['zod', 'Version'], ('^3.0.0', '^4.0.0', None))
        self.assertEqual(values['left-pad', 'Version'], (None, '^1.3.0', None))
        self.assertEqual(values['MAX_ITEMS', 'Value'], (20, 50, 150))

    def test_what_a_system_is(self):
        """The README of a system tells the reader of the page what the box stands for."""
        about = {s['name']: (s['state'], s['about']) for s in self.d['systems']}
        self.assertEqual(about['cart'], ('changed', 'Keeps what somebody wants to buy.'))
        self.assertEqual(about['checkout'], ('reached', ''))

    def test_systems_lean_on_each_other(self):
        links = {(l['from'], l['to']): l for l in self.d['systemLinks']}
        self.assertEqual(links['cart', 'checkout']['state'], 'new')
        self.assertTrue(links['checkout', 'cart'].get('hit'))
        self.finding('use each other now')

    def test_broken_names(self):
        self.assertIn('`legacyTotal`', self.finding('gone, but still used')['text'])
        self.assertIn('./tracking', self.finding('import of a file that is not there')['text'])
        self.assertIn('roundUp', self.finding('that the other file does not have')['text'])
        self.assertIn('superagent', self.finding('named in no list of packages')['text'])
        self.assertIn('needs `currency` as well', self.finding('called differently now')['text'])
        self.assertIn('legacyTotal', self.finding('The docs still explain')['text'])

    def test_what_was_lost_or_left(self):
        self.assertEqual(self.finding('A placeholder instead of code')['level'], 'high')
        self.assertEqual(self.finding('looks like a secret')['level'], 'high')
        self.assertIn('starts empty', self.finding('1 test gone')['text'])
        self.finding('1 test switched off')
        self.finding('Errors swallowed in 1 place')
        self.finding('Output for debugging in 1 new line')
        self.assertIn('neverCalledAnywhere', self.finding('that nothing uses')['text'])

    def test_packages(self):
        self.assertIn('left-pad', self.finding('1 new package')['text'])
        self.assertIn('zod', self.finding('another major version')['text'])
        self.assertIn('package-lock.json did not change', self.finding('asks for other packages')['title'])

    def test_where_to_look_first(self):
        self.assertEqual(self.d['first'][0]['name'], 'addItem')
        self.assertIn('used in 1 file outside the change', self.d['first'][0]['why'])


class States(Case):
    def test_the_same_change_in_other_states(self):
        """Committed, staged, not committed, a range or a time: the same picture of the same change."""
        self.commit(BEFORE, 'before', when='2026-01-10T12:00:00')
        self.commit(AFTER, 'after')
        seen = {}
        for how in (['--commit', 'HEAD'], ['--range', 'HEAD~1..HEAD'], ['--since', '2026-01-20'], ['--staged'], ['--working']):
            if how == ['--staged']:
                self.git('reset', '-q', '--soft', 'HEAD~1')
            self.viz('diff', *how, '--out', 'out/' + how[0])
            d = self.json(f'out/{how[0]}/changes.json')
            seen[how[0]] = sorted((f['path'], f['state'], f['added'], f['removed']) for f in d['files']), sorted(f['title'] for f in d['findings'])
        for how, what in seen.items():
            self.assertEqual(what, seen['--commit'], how)


    def test_the_same_result_every_time(self):
        """Sets have another order in every run of Python. Nothing that is written down may follow it."""
        self.commit(BEFORE, 'before')
        self.commit(AFTER, 'after')
        seen = []
        for seed in '1', '2', '3':
            told = self.viz('diff', '--commit', 'HEAD', '--out', 'out', PYTHONHASHSEED=seed) + self.viz('scan', '--name', 'all', '--all', '--out', 'out', PYTHONHASHSEED=seed)
            seen.append(re.sub(r'20\d\d-\d\d-\d\d \d\d:\d\d|\bin \d+\.\d s\b', 'NOW', told + ''.join((self.root / 'out' / f).read_text(encoding='utf-8') for f in ('changes.json', 'facts.json'))))
        self.assertEqual(seen[0], seen[1])
        self.assertEqual(seen[0], seen[2])


class Quiet(Case):
    """Changes that need no alarm."""

    def test_layout_only(self):
        self.commit({'a.py': '''
            def total(a, b):
                # adds
                return sum([a, b])
            ''', 'b.py': 'from a import total\n\nprint(total(1, 2))\n'})
        self.commit({'a.py': '''
            def total(a, b):
                # adds two numbers
                return sum(
                    [a, b],
                )
            '''})
        self.viz('diff', '--project', '.', '--commit', 'HEAD', '--out', 'out')
        d = self.json('out/changes.json')
        self.assertEqual(d['members'], [])
        self.assertEqual(d['findings'], [])
        self.assertEqual(d['first'], [])

    def test_renamed_file(self):
        code = 'def one():\n    return 1\n\n\ndef two():\n    return one() + 1\n'
        self.commit({'app/old_name.py': code, 'app/main.py': 'from app.old_name import two\n\ntwo()\n', 'app/__init__.py': ''})
        self.commit({'app/old_name.py': None, 'app/new_name.py': code, 'app/main.py': 'from app.new_name import two\n\ntwo()\n'})
        self.viz('diff', '--project', '.', '--commit', 'HEAD', '--out', 'out')
        d = self.json('out/changes.json')
        self.assertEqual({f['path']: f['state'] for f in d['files']}['app/new_name.py'], 'renamed')
        self.assertEqual([f['title'] for f in d['findings']], [])

    def test_nothing_changed(self):
        self.commit({'a.py': 'x = 1\n'})
        self.assertIn('nothing changed in staged files', self.viz('diff', '--project', '.', '--staged', fails=True))
        self.write({'a.py': 'x = 2\n'})
        self.assertIn('use --working', self.viz('diff', '--project', '.', '--staged', fails=True))

    def test_first_commit(self):
        self.commit({'a.py': 'x = 1\n', 'lib/b.py': 'def f():\n    return 2\n'})
        self.assertIn('2 files', self.viz('diff', '--project', '.', '--commit', 'HEAD', '--out', 'out'))


def png(width, height, colour=(200, 30, 30)):
    """A real picture of one colour, made without any library."""
    chunk = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    rows = b''.join(b'\0' + bytes(colour) * width for _ in range(height))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b'')


class Reached(Case):
    def test_unchanged_lines_and_types(self):
        """A file that changed elsewhere uses the new behaviour all the same, and what needs only a type can't notice another sum."""
        body = ''.join(f'  sum += {i}\n' for i in range(50))
        price = "export type Price = { sum: number }\n\nexport function priceOf(id: string): number {\n  let sum = id.length\n" + body + '  return sum\n}\n'
        cart = "import { priceOf } from './price'\n\nexport const total = (ids: string[]) => ids.reduce((s, id) => s + priceOf(id), 0)\n\nexport const title = 'Cart'\n"
        self.commit({'src/price.ts': price, 'src/cart.ts': cart, 'src/list.ts': "import type { Price } from './price'\n\nexport const none: Price = { sum: 0 }\n", 'src/shelf.ts': "import { priceOf } from './price'\n\nconsole.log(priceOf('a'))\n"})
        self.commit({'src/price.ts': price.replace('sum: number', 'sum: number; unit?: string').replace('return sum', 'return sum * 2'), 'src/cart.ts': cart.replace("'Cart'", "'Your cart'")}, 'Prices double\n\n' + 'A long story about prices. ' * 400)
        told = self.viz('diff', '--commit', 'HEAD', '--out', 'out')
        d = self.json('out/changes.json')
        names = {t['id']: t['name'] for t in d['impact']['things']}
        self.assertEqual({t['name']: t['kind'] for t in d['impact']['things']}, {'priceOf': 'changed', 'Price': 'changed', 'cart.ts': 'beside', 'shelf.ts': 'user', 'list.ts': 'user'})
        self.assertEqual({(names[l['from']], names[l['to']], l.get('text')) for l in d['impact']['links']}, {('cart.ts', 'priceOf', None), ('shelf.ts', 'priceOf', None), ('list.ts', 'Price', 'as a type')})
        self.assertIn('Unchanged lines in changed files', told)
        self.assertIn('This is not all of it. The rest: git show -s', told)
        self.assertIn('1 of 54 lines new or changed', next(x for x in d['first'] if x['name'] == 'priceOf')['why'])


class Places(Case):
    """Parts of a repository, projects inside of one, pictures, and systems that come and go."""
    SHOP = {'shop/package.json': '{"name": "shop"}\n', 'shop/src/pay/pay.ts': 'export function pay() {\n  return 1\n}\n', 'shop/src/mail/mail.ts': "import { pay } from '../pay/pay'\n\nexport const send = () => pay()\n",
            'blog/package.json': '{"name": "blog"}\n', 'blog/src/post.ts': 'export const post = 1\n', 'shop/logo.png': png(4, 4)}

    def read(self, *args, project='.'):
        self.told = self.viz('diff', '--project', project, *args, '--out', 'out')
        return self.json('out/changes.json')

    def test_a_part_of_the_change(self):
        self.commit(self.SHOP)
        self.commit({'shop/src/pay/pay.ts': 'export function pay() {\n  return 2\n}\n', 'blog/src/post.ts': 'export const post = 2\n', 'shop/src/mail/mail.ts': "import { pay } from '../pay/pay'\n\nexport const send = () => pay() + 1\n"})
        self.assertEqual([f['path'] for f in self.read('--commit', 'HEAD', '--path', 'blog')['files']], ['blog/src/post.ts'])
        d = self.read('--commit', 'HEAD', '--without', 'shop/src/mail')
        self.assertEqual({f['path'] for f in d['files']}, {'shop/src/pay/pay.ts', 'blog/src/post.ts'})
        self.assertIn('1 more file of this change lies in shop/src/mail', d['left'])
        self.assertIn('nothing changed', self.viz('diff', '--project', '.', '--commit', 'HEAD', '--path', 'elsewhere', fails=True))

    def test_a_project_in_a_folder(self):
        self.commit(self.SHOP)
        self.commit({'shop/src/pay/pay.ts': 'export function pay() {\n  return 2\n}\n', 'blog/src/post.ts': 'export const post = 2\n'})
        d = self.read('--commit', 'HEAD', project='shop')
        self.assertEqual([f['path'] for f in d['files']], ['shop/src/pay/pay.ts'])
        self.assertIn('outside of shop', d['left'])

    def test_pictures(self):
        self.commit(self.SHOP)
        self.commit({'shop/logo.png': png(8, 6, (0, 90, 200)), 'shop/new.png': png(2, 2)})
        d = self.read('--commit', 'HEAD')
        shown = {p['path']: p for p in d['pictures']}
        self.assertEqual((self.root / 'out' / shown['shop/logo.png']['before']).read_bytes(), png(4, 4))
        self.assertEqual((self.root / 'out' / shown['shop/logo.png']['after']).read_bytes(), png(8, 6, (0, 90, 200)))
        self.assertNotIn('before', shown['shop/new.png'])
        self.assertIn('4×4 → 8×6', {f['path']: f['say'] for f in d['files']}['shop/logo.png'])

    def test_pictures_in_git_lfs(self):
        """Git holds only a pointer. The picture is shown if it has been fetched before, and nothing is fetched for it."""
        old, new = png(4, 4), png(9, 9)
        pointer = lambda raw: f'version https://git-lfs.github.com/spec/v1\noid sha256:{hashlib.sha256(raw).hexdigest()}\nsize {len(raw)}\n'
        self.commit({**self.SHOP, 'shop/logo.png': pointer(old), 'shop/other.png': pointer(b'never fetched')})
        self.commit({'shop/logo.png': pointer(new), 'shop/other.png': pointer(b'nor this one')})
        for raw in old, new:
            name = hashlib.sha256(raw).hexdigest()
            self.write({f'.git/lfs/objects/{name[:2]}/{name[2:4]}/{name}': raw})
        d = self.read('--commit', 'HEAD')
        self.assertEqual([p['path'] for p in d['pictures']], ['shop/logo.png'])
        self.assertEqual((self.root / 'out' / d['pictures'][0]['before']).read_bytes(), old)
        self.assertEqual((self.root / 'out' / d['pictures'][0]['after']).read_bytes(), new)
        self.assertIn('4×4 → 9×9', {f['path']: f['say'] for f in d['files']}['shop/logo.png'])

    def test_a_system_goes_and_one_comes(self):
        self.commit(self.SHOP)
        self.commit({'shop/src/mail/mail.ts': None, 'shop/src/chat/chat.ts': "import { pay } from '../pay/pay'\n\nexport function chat(text: string) {\n  if (!text) return null\n  return text.trim() + pay()\n}\n"})
        d = self.read('--commit', 'HEAD')
        states = {s['name']: s['state'] for s in d['systems']}
        self.assertEqual((states['mail'], states['chat']), ('gone', 'new'))
        links = {(l['from'], l['to']): l['state'] for l in d['systemLinks']}
        self.assertEqual((links['mail', 'pay'], links['chat', 'pay']), ('gone', 'new'))

    def test_a_branch(self):
        """What a branch did, without what happened on the main one meanwhile; also when it is merged already."""
        self.commit(self.SHOP)
        self.git('checkout', '-q', '-b', 'feature')
        self.commit({'shop/src/pay/pay.ts': 'export function pay() {\n  return 3\n}\n'}, 'feature work')
        self.git('checkout', '-q', 'main')
        self.commit({'blog/src/post.ts': 'export const post = 5\n'}, 'meanwhile')
        self.assertEqual([f['path'] for f in self.read('--range', 'main...feature')['files']], ['shop/src/pay/pay.ts'])
        self.git('merge', '-q', '--no-ff', '-m', 'merge', 'feature')
        d = self.read('--range', 'main...feature')
        self.assertEqual([f['path'] for f in d['files']], ['shop/src/pay/pay.ts'])
        self.assertEqual([c['title'] for c in d['commits']], ['feature work'])

    def test_a_pull_request(self):
        """Its commits are fetched from the other repository; nothing that is checked out changes."""
        self.commit(self.SHOP)
        other = self.root.parent / (self.root.name + '-server')
        self.addCleanup(remove, other)
        self.git('clone', '-q', '--bare', str(self.root), str(other))
        self.git('remote', 'add', 'origin', str(other))
        self.git('fetch', '-q', 'origin')
        self.git('checkout', '-q', '-b', 'theirs')
        self.commit({'shop/src/pay/pay.ts': 'export function pay() {\n  return 7\n}\n'}, 'from somebody else')
        self.git('push', '-q', 'origin', 'theirs:refs/pull/12/head')
        self.git('checkout', '-q', 'main')
        self.git('branch', '-q', '-D', 'theirs')
        d = self.read('--pr', '12')
        self.assertEqual([f['path'] for f in d['files']], ['shop/src/pay/pay.ts'])
        self.assertIn('pull request #12', d['what'])
        self.assertEqual(self.git('status', '--porcelain', '--untracked-files=no'), '')


if __name__ == '__main__':
    unittest.main()
