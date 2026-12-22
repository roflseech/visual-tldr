"""Pictures in a page: reading their sizes and pixels without a library, and making them smaller with the browser."""
import base64
import json
import random
import re
import struct
import unittest
import zlib

from helpers import Case

from vizlib.pictures import png, png_of_tga, rows_of_png, size_of
from vizlib.unity.sprites import sprite

RED, GREEN, BLUE, WHITE = (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255)
light = lambda *rows: [[round(.299 * r + .587 * g + .114 * b, 1) for r, g, b in row] for row in rows]


def tga(kind, deep, down, data, width=2, height=2, note=b''):
    return struct.pack('<BBBHHBHHHHBB', len(note), 0, kind, 0, 0, 0, 0, 0, width, height, deep, 32 if down else 0) + note + data


def filtered(width, height, colour, deep, pixels):
    """A PNG in which every row is written in another of the five ways that the format allows."""
    many, step = {0: 1, 2: 3, 6: 4}[colour], {0: 1, 2: 3, 6: 4}[colour] * deep // 8
    long, rows, before = width * step, b'', bytes(width * step)
    for y in range(height):
        row, way, out = pixels[y * long:(y + 1) * long], y % 5, bytearray()
        for i, v in enumerate(row):
            a, b, c = row[i - step] if i >= step else 0, before[i], before[i - step] if i >= step else 0
            near = min((a, b, c), key=lambda x: (abs(a + b - c - x), (a, b, c).index(x)))
            out.append(v - (0, a, b, (a + b) // 2, near)[way] & 255)
        rows, before = rows + bytes([way]) + out, row
    chunk = lambda name, data: struct.pack('>I', len(data)) + name + data + struct.pack('>I', zlib.crc32(name + data))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, deep, colour, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b'')


class Formats(unittest.TestCase):
    def test_tga(self):
        """Browsers can't show it: plain and packed, from the top and from the bottom, in colour and in gray."""
        plain = png_of_tga(tga(2, 24, False, bytes((0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255)), note=b'made by hand'))  # blue comes first, and the lowest row
        self.assertEqual((size_of(plain), rows_of_png(plain)), ((2, 2), light((BLUE, WHITE), (RED, GREEN))))
        packed = png_of_tga(tga(10, 32, True, bytes((0x82, 0, 0, 255, 255, 0x00, 255, 0, 0, 128))))  # three times red, then one blue
        self.assertEqual(rows_of_png(packed), light((RED, RED), (RED, BLUE)))
        self.assertEqual(rows_of_png(png_of_tga(tga(3, 8, True, bytes((0, 50, 100, 200))))), [[0, 50], [100, 200]])
        self.assertIsNone(png_of_tga(tga(1, 8, True, b'\0' * 4)))
        self.assertIsNone(png_of_tga(tga(2, 24, True, b'\0' * 5)))

    def test_png(self):
        chance = random.Random(4)
        for colour, deep in ((0, 8), (0, 16), (2, 8), (6, 8)):
            with self.subTest(colour=colour, deep=deep):
                step = {0: 1, 2: 3, 6: 4}[colour] * deep // 8
                pixels = bytes(chance.randrange(256) for _ in range(9 * 10 * step))
                rows = rows_of_png(filtered(9, 10, colour, deep, pixels))
                one = lambda i: pixels[i] if deep == 8 else pixels[i * 2] * 256 + pixels[i * 2 + 1]
                self.assertEqual(rows, [[one(y * 9 + x) for x in range(9)] for y in range(10)] if not colour else light(*([tuple(pixels[(y * 9 + x) * step + c] for c in range(3)) for x in range(9)] for y in range(10))))
        self.assertIsNone(rows_of_png(b'GIF89a'))

    def test_sizes(self):
        for raw, size in ((png(3, 2, [b'\0' * 9] * 2, 2), (3, 2)), (b'GIF89a' + struct.pack('<HH', 7, 5), (7, 5)), (b'BM' + b'\0' * 16 + struct.pack('<ii', 4, -6) + b'\0' * 9, (4, 6)), (b'8BPS' + b'\0' * 10 + struct.pack('>II', 9, 8), (8, 9)),
                          (b'RIFF\0\0\0\0WEBPVP8X' + b'\0' * 8 + (10).to_bytes(3, 'little') + (20).to_bytes(3, 'little') + b'\0' * 4, (11, 21)), (b'RIFF\0\0\0\0WEBPVP8L\0\0\0\0\x2f' + ((29 << 14) | 39).to_bytes(4, 'little') + b'\0' * 9, (40, 30)),
                          (b'\xff\xd8\xff\xe0\0\x04ab\xff\xc2\0\x0b\x08' + struct.pack('>HH', 12, 34) + b'\0' * 9, (34, 12)), (b'', None), (b'<svg/>', None)):
            with self.subTest(raw=raw[:16]):
                self.assertEqual(tuple(size_of(raw)) if size else size_of(raw), size)


SHEET = '''fileFormatVersion: 2
guid: 0123456789abcdef0123456789abcdef
TextureImporter:
  spriteMode: 2
  spriteSheet:
    sprites:
    - serializedVersion: 2
      name: tools_0
      rect:
        serializedVersion: 2
        x: 0
        y: 0
        width: 8
        height: 16
      internalID: 21300000
    - serializedVersion: 2
      name: tools_1
      rect:
        serializedVersion: 2
        x: 8
        y: 8
        width: 8
        height: 8
      internalID: -77
'''


class InAPage(Case):
    def pictures(self, things):
        self.write({'report.json': json.dumps({'title': 'Pictures', 'sets': {'things': things}, 'chapters': [{'title': 'All', 'views': [{'view': 'grid', 'of': 'things'}]}]})})
        told = self.viz('build', self.root)
        self.assertNotIn('was not checked', told, 'this test needs Edge or Chrome')
        text = (self.root / 'report.html').read_text(encoding='utf-8')
        page = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', text, re.S).group(1))
        shown = lambda key: base64.b64decode(page['images'].get(key, key).partition(',')[2])
        return {t['id']: shown(t['icon']) for t in page['things']}, len(text)

    def test_big_ones_get_smaller(self):
        chance = random.Random(1)
        big = png(1000, 700, [chance.randbytes(3000) for _ in range(700)], 2)
        self.write({'noise.png': big, 'small.png': png(16, 16, [bytes(RED) * 16] * 16, 2)})
        made, size = self.pictures([{'id': 'noise', 'icon': 'noise.png'}, {'id': 'small', 'icon': 'small.png'}])
        self.assertLess(size, 1_000_000)
        width, height = size_of(made['noise'])
        self.assertLess(width, 400)
        self.assertAlmostEqual(width / height, 10 / 7, delta=.05)
        self.assertEqual(size_of(made['small']), (16, 16))

    def test_pictures_of_a_page(self):
        """A wrong name does not stop the others, and a click shows a view in another state."""
        turn = "const st = viz.state; viz.tools(viz.pickOne({a: 'First', b: 'Second'}, st.now ?? 'a', x => { st.now = x; viz.redraw(); })); root.append(viz.h('div', {style: {height: st.now === 'b' ? 500 : 100}}, 'x'));"
        self.write({'turn.js': turn, 'report.json': json.dumps({'title': 'Two', 'chapters': [{'title': 'All', 'views': [{'view': 'custom', 'title': 'It turns', 'script': 'turn.js'}, {'view': 'text', 'title': 'It stays', 'text': 'Some words.'}]}]})})
        self.viz('build', self.root, '--quick')
        told = self.viz('picture', 'It turns', 'nowhere', 'It stays', '--out', self.root, '--light', '--file', self.root / 'made', fails=True)
        self.assertIn('there is no chapter or view "nowhere"', told)
        self.assertEqual({p.name for p in (self.root / 'made').iterdir()}, {'it-turns-light.png', 'it-stays-light.png'})
        first = size_of((self.root / 'made' / 'it-turns-light.png').read_bytes())
        self.viz('picture', 'It turns', '--click', 'second', '--out', self.root, '--light', '--file', self.root / 'made')
        self.assertEqual(size_of((self.root / 'made' / 'it-turns-light.png').read_bytes()), (first[0], first[1] + 400))
        self.viz('picture', 'It stays', '--out', self.root, '--light', '--dark', '--file', self.root / 'both.png')
        light, dark = ((self.root / f'both-{name}.png').read_bytes() for name in ('light', 'dark'))
        self.assertEqual(size_of(light), size_of(dark))
        self.assertNotEqual(light, dark)
        self.assertIn('there is nothing to click with the text "third"', self.viz('picture', 'It turns', '--click', 'third', '--out', self.root))

    def test_one_sprite_of_a_sheet(self):
        left, right = bytes((*RED, 255)) * 8, bytes((*BLUE, 255)) * 8
        self.write({'tools.png': png(16, 16, [left + right] * 8 + [left + bytes(32)] * 8, 6), 'tools.png.meta': SHEET})
        self.assertEqual(sprite(self.root / 'tools.png', 'tools_0', 16), (0, 0, 8, 16))
        self.assertEqual(sprite(self.root / 'tools.png', '-77', 16), (8, 0, 16, 8))  # the notes count from below, a picture from above
        self.assertIsNone(sprite(self.root / 'tools.png', 'tools_2', 16))
        made, _ = self.pictures([{'id': 'by its name', 'icon': 'tools.png#tools_0'}, {'id': 'by its number', 'icon': 'tools.png#-77'}])
        self.assertEqual((size_of(made['by its name']), size_of(made['by its number'])), ((8, 16), (8, 8)))


if __name__ == '__main__':
    unittest.main()
