"""A very small project in each language that can be read: what it declares, which file uses which, and what comes from outside. And what happens to others."""
import unittest

from helpers import Case

SAMPLES = {
    # language: (files, declarations of the first file, links as "from → to: name", packages from outside)
    'TypeScript': ({
        'src/shop/shop.ts': '''
            import { priceOf, type Coin } from '../money'
            import express from 'express'

            /** Sells things. */
            export class Shop {
              private open = true
              sell(name: string): Coin {
                return this.open ? priceOf(name) : { coins: 0 } // priceOf("no")
              }
            }
            export const start = () => express().listen(new Shop().sell(`a ${'}'} b`).coins)
            ''',
        'src/money/index.ts': "export * from './price'\n",
        'src/money/price.ts': '''
            export interface Coin { coins: number }
            export function priceOf(name: string): Coin { return { coins: name.length } }
            '''}, {'Shop': 'class', 'Shop.open': 'property', 'Shop.sell': 'method', 'start': 'function'},
        {'src/shop/shop.ts → src/money/price.ts: priceOf', 'src/shop/shop.ts → src/money/price.ts: Coin', 'src/money/index.ts → src/money/price.ts: '}, {'express'}),
    'JavaScript': ({
        'lib/shop.js': '''
            const { priceOf } = require('./price')
            const fs = require('fs')
            function sell(name) { return priceOf(name) / 2 /* priceOf */ }
            module.exports = { sell, save: () => fs.writeFileSync('a', /"/.source) }
            ''',
        'lib/price.js': 'exports.priceOf = name => name.length\n'}, {'sell': 'function'}, {'lib/shop.js → lib/price.js: priceOf'}, {'fs'}),
    'Vue': ({
        'src/Shop.vue': '''
            <template><Price :of="name" /></template>
            <script setup lang="ts">
            import Price from './Price.vue'
            import { ref } from 'vue'
            const name = ref('a')
            function sell() { name.value = '' }
            </script>
            ''',
        'src/Price.vue': '<template><b>{{ of }}</b></template>\n<script setup>\ndefineProps(["of"])\n</script>\n'}, {'name': 'value', 'sell': 'function'}, {'src/Shop.vue → src/Price.vue: '}, {'vue'}),
    'Svelte': ({
        'src/Shop.svelte': '''
            <script>
              import Price from './Price.svelte'
              export let name = 'a'
              const sell = () => { name = '' }
            </script>
            <Price of={name} on:click={sell} />
            ''',
        'src/Price.svelte': '<script>\n  export let of\n</script>\n<b>{of}</b>\n'}, {'name': 'value', 'sell': 'function'}, {'src/Shop.svelte → src/Price.svelte: '}, set()),
    'Astro': ({
        'src/pages/shop.astro': '''
            ---
            import Price from '../parts/Price.astro'
            const name = 'a'
            ---
            <Price of={name} />
            ''',
        'src/parts/Price.astro': '---\nconst { of } = Astro.props\n---\n<b>{of}</b>\n'}, None, {'src/pages/shop.astro → src/parts/Price.astro: '}, set()),
    'Python': ({
        'garden/shop.py': '''
            """Sells things."""
            import requests
            from .money import price as cost, Coin

            class Shop:
                """A shop."""
                def sell(self, name: str) -> Coin:
                    # cost("no")
                    return cost(name)

            def start():
                requests.get("cost(name)")
                return Shop().sell("a")
            ''',
        'garden/__init__.py': '',
        'garden/money.py': 'class Coin:\n    pass\n\ndef price(name):\n    return Coin()\n'}, {'Shop': 'class', 'Shop.sell': 'method', 'start': 'function'},
        {'garden/shop.py → garden/money.py: price', 'garden/shop.py → garden/money.py: Coin'}, {'requests'}),
    'Rust': ({
        'Cargo.toml': '[package]\nname = "garden"\n\n[workspace]\nmembers = ["tools", "rake"]\n\n[dependencies]\nserde = "1"\nanyhow = "1"\ntools = { path = "tools" }\n',
        'src/shop.rs': '''
            use crate::money::{price, Coin};
            use serde::Serialize;

            /// A shop.
            #[derive(Serialize)]
            pub struct Shop { open: bool }

            impl Shop {
                pub fn sell<'a>(&self, name: &'a str) -> Coin { price(name) }
                pub fn clean(&self) -> anyhow::Result<usize> { Ok(tools::rake::Rake::new(std::mem::size_of::<u8>()).teeth) }
            }
            ''',
        'tools/Cargo.toml': '[package]\nname = "tools"\n', 'tools/src/lib.rs': 'pub extern crate garden_rake as rake;\n',
        'rake/Cargo.toml': '[package]\nname = "garden-rake"\n', 'rake/src/lib.rs': 'pub struct Rake { pub teeth: usize }\n\nimpl Rake {\n    pub fn new(teeth: usize) -> Rake { Rake { teeth } }\n}\n',
        'src/lib.rs': 'pub mod shop;\npub mod money;\n',
        'src/money.rs': 'pub struct Coin(pub usize);\n\npub fn price(name: &str) -> Coin { Coin(name.len()) }\n'}, {'Shop': 'struct', 'Shop.sell': 'method', 'Shop.clean': 'method'},
        {'src/shop.rs → src/money.rs: price', 'src/shop.rs → src/money.rs: Coin', 'src/shop.rs → rake/src/lib.rs: Rake', 'tools/src/lib.rs → rake/src/lib.rs: '}, {'serde', 'anyhow'}),
    'Java': ({
        'src/main/java/garden/shop/Shop.java': '''
            package garden.shop;

            import garden.money.Price;
            import com.google.gson.Gson;

            /** A shop. */
            public final class Shop {
                private final Gson gson = new Gson();
                public int sell(String name) { return Price.of(name) - garden.money.tax.Tax.OF + java.lang.Math.abs(1); }
            }
            ''',
        'src/main/java/garden/money/tax/Tax.java': 'package garden.money.tax;\n\npublic class Tax {\n    public static final int OF = 1;\n}\n',
        'src/main/java/garden/money/Price.java': 'package garden.money;\n\npublic class Price {\n    public static int of(String name) { return name.length(); }\n}\n'}, {'Shop': 'class', 'Shop.sell': 'method'},
        {'src/main/java/garden/shop/Shop.java → src/main/java/garden/money/Price.java: Price', 'src/main/java/garden/shop/Shop.java → src/main/java/garden/money/tax/Tax.java: Tax'}, {'com.google.gson'}),
    'Kotlin': ({
        'src/shop/Shop.kt': '''
            package garden.shop

            import garden.money.priceOf
            import kotlinx.coroutines.launch

            class Shop(private val open: Boolean) {
                fun sell(name: String) = if (open) priceOf(name) - garden.money.Tax.OF else 0
            }
            ''',
        'src/money/Tax.kt': 'package garden.money\n\nobject Tax { const val OF = 1 }\n',
        'src/money/Price.kt': 'package garden.money\n\nfun priceOf(name: String): Int = name.length\n'}, {'Shop': 'class', 'Shop.sell': 'method'}, {'src/shop/Shop.kt → src/money/Price.kt: priceOf', 'src/shop/Shop.kt → src/money/Tax.kt: Tax'}, {'kotlinx.coroutines'}),
    'C#': ({
        'Shop/Shop.cs': '''
            using Garden.Money;
            using Newtonsoft.Json;

            namespace Garden.Shops;

            /// <summary>A shop.</summary>
            public sealed class Shop
            {
                private readonly bool _open = true;
                public int Sell(string name) => Price.Of(name + $"{{Price.Of}} {name}") - Tools.Tax.Of + global::Garden.Tools.Fee.Of;
            }
            ''',
        'Tools/Tax.cs': 'namespace Garden.Tools;\n\npublic static class Tax { public const int Of = 1; }\n',
        'Tools/Fee.cs': 'namespace Garden.Tools;\n\npublic static class Fee { public const int Of = 1; }\n',
        'Money/Price.cs': 'namespace Garden.Money\n{\n    public static class Price\n    {\n        public static int Of(string name) => name.Length;\n    }\n}\n'}, {'Shop': 'class', 'Shop.Sell': 'method'},
        {'Shop/Shop.cs → Money/Price.cs: Price', 'Shop/Shop.cs → Tools/Tax.cs: Tax', 'Shop/Shop.cs → Tools/Fee.cs: Fee'}, {'Newtonsoft.Json'}),
    'C++': ({
        'src/shop.cpp': '''
            #include <vector>
            #include "money/price.h"

            namespace garden {
            class Shop {
             public:
              int sell(const char* name) { return price(name) + sizeof('"'); }
            };
            }
            ''',
        'src/money/price.h': '#pragma once\nint price(const char* name);\n'}, {'Shop': 'class', 'Shop.sell': 'method'}, {'src/shop.cpp → src/money/price.h: price'}, {'vector'}),
    'C': ({
        'src/shop.c': '''
            #include <stdio.h>
            #include "price.h"

            struct shop { int open; };

            static int sell(struct shop *s, const char *name)
            {
                return s->open ? price(name) : 0;
            }
            ''',
        'src/price.h': 'int price(const char *name);\n',
        'src/price.c': '#include "price.h"\n\nint price(const char *name)\n{\n    return name[0];\n}\n'}, {'shop': 'struct', 'sell': 'function'},
        {'src/shop.c → src/price.h: price', 'src/price.c → src/price.h: '}, {'stdio.h'}),
}


class Languages(Case):
    def test_every_language_has_a_sample(self):
        from vizlib.languages import LANGUAGES
        self.assertEqual({l.name for l in LANGUAGES if not l.plain}, set(SAMPLES))


class Others(Case):
    """Of languages that nobody reads the lines count all the same, and both the agent and the page say that no more is known."""
    BEFORE = {
        'shop/shop.go': 'package shop\n\n// Sell sells.\nfunc Sell(name string) int {\n\treturn len(name) * 3 // not 4\n}\n', 'shop/till.go': 'package shop\n\nvar Open = true\n', 'shop/shop_test.go': 'package shop\n\nfunc TestSell(t *testing.T) {}\n',
        'garden/snail.rb': "class Snail\n  SPEED = 4 # slow\nend\n", 'garden/plant.rb': 'class Plant; end\n', 'web/page.ts': "console.info('Sell')\n"}

    def setUp(self):
        super().setUp()
        self.commit(self.BEFORE, 'before')

    def test_scan(self):
        told = self.viz('scan', '--name', 'all', '--all', '--out', 'out')
        self.assertIn('Go (2 files), Ruby (2 files): only the lines were read', told)
        d = self.json('out/facts.json')
        self.assertEqual(d['plain'], [['Go', 2], ['Ruby', 2]])
        self.assertEqual({m['name']: (m['files'], m['lines']) for m in d['modules']}, {'shop': (2, 9), 'garden': (2, 4), 'web': (1, 1)})
        self.assertEqual({f['path'] for f in d['files']}, {'shop/shop.go', 'shop/till.go', 'garden/snail.rb', 'garden/plant.rb', 'web/page.ts'})
        self.assertEqual((d['links'], d['findings']), ([], []))

    def test_a_change(self):
        self.commit({'shop/shop.go': self.BEFORE['shop/shop.go'].replace('* 3', '* 5'), 'garden/snail.rb': "class Snail\n  SPEED = 6 # slow\n  # TODO: the rest of the code\nend\n"}, 'after')
        told = self.viz('diff', '--commit', 'HEAD', '--out', 'out')
        self.assertIn('Go (1 file), Ruby (1 file): only the lines were read', told)
        d = self.json('out/changes.json')
        self.assertEqual({(f['path'], f['type'], f['system'], f['added'], f['removed']) for f in d['files']}, {('shop/shop.go', 'Code', 'shop', 1, 1), ('garden/snail.rb', 'Code', 'garden', 2, 1)})
        self.assertEqual((d['plain'], d['members']), ([['Go', 1], ['Ruby', 1]], []))
        self.assertEqual({(v['path'], v['before'], v['after']) for v in d['values']}, {('garden/snail.rb', 4, 6), ('shop/shop.go', 3, 5)})
        self.assertIn('A placeholder instead of code', {f['title'] for f in d['findings']})


def one(name):
    def test(self):
        from vizlib.project import Project
        files, declared, links, outside = SAMPLES[name]
        self.write(files)
        project = Project(self.root)
        base = project.base
        first = next(p for p in files if '/' in p and p in base.known)
        if declared is not None:
            self.assertEqual({d.full: d.kind for d in base.source(first).decls}, declared)
        found, packages = set(), set()
        for p in project.code:
            uses, others = base.uses(p)
            found |= {f'{p} → {u.path}: {u.name or ""}' for u in uses}
            packages |= set(others)
        self.assertEqual(found, links)
        self.assertEqual(packages, outside)
    return test


for name_ in SAMPLES:
    setattr(Languages, 'test_' + name_.lower().replace('#', 'sharp').replace('+', 'p'), one(name_))

if __name__ == '__main__':
    unittest.main()
