"""Puts pictures into the page. Big ones are made small by the browser that also checks the page; Python alone reads the rest."""
import base64
import re
import struct
import zlib
from pathlib import Path

from .common import count
from .views import PICTURE

SHOWN = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.gif': 'image/gif', '.svg': 'image/svg+xml', '.avif': 'image/avif', '.bmp': 'image/bmp', '.ico': 'image/x-icon', '.tga': 'image/png'}
SMALL = 24_000  # bytes; below this it is not worth to make a picture smaller
ROOM = 1_500_000  # and as long as all of them together stay below this


def as_text(kind, raw):
    return f'data:{kind};base64,' + base64.b64encode(raw).decode()


class Pictures:
    """Called with the name of a picture and the most pixels it will be shown with. `finish` then reads all of them."""

    def __init__(self, folder, root, wrong, notes):
        self.folder, self.root, self.wrong, self.notes, self.made, self.wanted = folder, root, wrong, notes, {}, {}

    def path(self, name):
        for base in (self.folder, self.root):
            if base and (base / name).is_file():
                return base / name
        return Path(name) if Path(name).is_absolute() and Path(name).is_file() else None

    def __call__(self, name, size, where):
        if name.startswith('data:') or name in self.wanted:
            return name
        if not PICTURE.search(name):
            if len(name) <= 4 or not re.search(r'[\w./\\]{5,}', name):
                return name  # an emoji or a letter or two
            self.wrong.say(f'{where}: "{name[:60]}" is no picture file, and too long for an icon of letters')
            return None
        file, _, part = name.partition('#')
        path = self.path(file)
        if not path:
            self.wrong.say(f'{where}: no picture "{file}" in the report folder' + (' or in the project' if self.root else ''))
            return None
        key = f'{name}@{size}'
        self.wanted[key] = (path, part, size)
        return key

    def finish(self, remake):
        """Fills `made`. remake(jobs) draws pictures anew: [(data, box or None, most pixels)] → [data], or None without a browser."""
        big = []
        for key, (path, part, size) in self.wanted.items():
            kind, raw = SHOWN.get(path.suffix.lower()), path.read_bytes()
            raw = png_of_tga(raw) if path.suffix.lower() == '.tga' else raw
            if not kind or not raw:
                self.notes.append(f'{path.name} is of a kind that browsers can\'t show. Save it as PNG in the report folder and name that one')
                self.made[key] = ''
                continue
            self.made[key], area, box = as_text(kind, raw), size_of(raw), None
            if part and area:
                from .unity.sprites import sprite
                box = sprite(path, part, area[1])
            if box or area and max(area) > size and len(raw) > SMALL and kind != 'image/gif':
                big.append((len(raw), key, box, size))
        whole = sum(map(len, self.made.values()))
        jobs = big if whole > ROOM else [j for j in big if j[2]]
        done = remake([(self.made[key], box, size) for _, key, box, size in jobs]) if jobs else []
        for (_, key, _, _), data in zip(jobs, done or ()):
            self.made[key] = data or self.made[key]
        if jobs and done is None and whole > 8 * ROOM:
            self.notes.append(f'{count(len(jobs), "picture")} went into the page in full size, {whole / 1e6:.0f} MB, because there is no Edge or Chrome here to make them smaller')


def size_of(raw):
    """Width and height of a PNG, a JPEG, a GIF, a WebP, a BMP or a PSD, from its first bytes."""
    if not raw:
        return None
    if raw[:8] == b'\x89PNG\r\n\x1a\n':
        return struct.unpack('>II', raw[16:24])
    if raw[:4] == b'8BPS':
        return struct.unpack('>II', raw[14:22])[::-1]
    if raw[:4] == b'GIF8':
        return struct.unpack('<HH', raw[6:10])
    if raw[:2] == b'BM' and len(raw) > 26:
        return tuple(map(abs, struct.unpack('<ii', raw[18:26])))
    if raw[:4] == b'RIFF' and raw[8:12] == b'WEBP' and len(raw) > 30:
        if raw[12:16] == b'VP8X':
            return tuple(1 + int.from_bytes(raw[i:i + 3], 'little') for i in (24, 27))
        if raw[12:16] == b'VP8L':
            n = int.from_bytes(raw[21:25], 'little')
            return 1 + (n & 0x3fff), 1 + (n >> 14 & 0x3fff)
        return tuple(n & 0x3fff for n in struct.unpack('<HH', raw[26:30]))
    if raw[:2] == b'\xff\xd8':
        at = 2
        while at + 9 < len(raw) and raw[at] == 0xff:
            if 0xc0 <= raw[at + 1] <= 0xcf and raw[at + 1] not in (0xc4, 0xc8, 0xcc):
                return struct.unpack('>HH', raw[at + 5:at + 9])[::-1]
            at += 2 + struct.unpack('>H', raw[at + 2:at + 4])[0]
    return None


def png(width, height, rows, colour):
    """A PNG file from rows of bytes. colour: 0 gray, 2 RGB, 6 RGB with alpha."""
    part = lambda name, data: struct.pack('>I', len(data)) + name + data + struct.pack('>I', zlib.crc32(name + data))
    return b'\x89PNG\r\n\x1a\n' + part(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, colour, 0, 0, 0)) + part(b'IDAT', zlib.compress(b''.join(b'\0' + r for r in rows), 6)) + part(b'IEND', b'')


def png_of_tga(raw):
    """Browsers can't read TGA, which games are full of. None for the rare kinds with a table of colours."""
    if len(raw) < 18 or raw[2] not in (2, 3, 10, 11) or raw[16] not in (8, 24, 32):
        return None
    width, height, step = *struct.unpack('<HH', raw[12:16]), raw[16] // 8
    at, need, data = 18 + raw[0], width * height * step, bytearray()
    if raw[2] > 8:  # runs of the same pixel are written once
        while len(data) < need and at < len(raw):
            n = (raw[at] & 127) + 1
            if raw[at] > 127:
                data += raw[at + 1:at + 1 + step] * n
                at += 1 + step
            else:
                data += raw[at + 1:at + 1 + n * step]
                at += 1 + n * step
    else:
        data += raw[at:at + need]
    if len(data) < need:
        return None
    if step > 1:
        data[0::step], data[2::step] = data[2::step], data[0::step]
    rows = [bytes(data[i:i + width * step]) for i in range(0, need, width * step)]
    return png(width, height, rows if raw[17] & 32 else rows[::-1], {1: 0, 3: 2, 4: 6}[step])


def rows_of_png(raw):
    """The brightness of every pixel, as rows of numbers: for height maps and masks. None for a kind that this does not know."""
    if raw[:8] != b'\x89PNG\r\n\x1a\n':
        return None
    at, data, table = 8, b'', b''
    while at + 8 <= len(raw):
        size, name = struct.unpack('>I4s', raw[at:at + 8])
        part = raw[at + 8:at + 8 + size]
        if name == b'IHDR':
            width, height, deep, colour, _, _, laced = struct.unpack('>IIBBBBB', part)
        elif name == b'PLTE':
            table = part
        elif name == b'IDAT':
            data += part
        at += 12 + size
    many = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[colour]
    if laced or deep not in (8, 16):
        return None
    step, data, before, out = many * deep // 8, zlib.decompress(data), None, []
    long = width * step
    for y in range(height):
        way, row = data[y * (long + 1)], bytearray(data[y * (long + 1) + 1:(y + 1) * (long + 1)])
        up = before or bytes(long)
        if way == 1:
            for i in range(step, long):
                row[i] = row[i] + row[i - step] & 255
        elif way == 2:
            row = bytearray(a + b & 255 for a, b in zip(row, up))
        elif way == 3:
            for i in range(long):
                row[i] = row[i] + ((row[i - step] if i >= step else 0) + up[i] >> 1) & 255
        elif way == 4:
            for i in range(long):
                a, b, c = (row[i - step] if i >= step else 0), up[i], (up[i - step] if i >= step else 0)
                p = a + b - c
                x, y_, z = abs(p - a), abs(p - b), abs(p - c)
                row[i] = row[i] + (a if x <= y_ and x <= z else b if y_ <= z else c) & 255
        before = bytes(row)
        values = struct.unpack(f'>{width * many}H', before) if deep == 16 else before
        if colour == 3:
            values = [v for i in values for v in table[i * 3:i * 3 + 3]]
        n = 3 if colour in (2, 3) else many
        out.append(list(values[::n]) if n < 3 else [round(.299 * r + .587 * g + .114 * b, 1) for r, g, b in zip(values[::n], values[1::n], values[2::n])])
    return out
