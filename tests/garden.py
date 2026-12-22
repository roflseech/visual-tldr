"""The little Unity project that the tests read, made from samples/unity.txt and samples/unity-change.txt."""
import hashlib
import re
import struct
import zlib
from pathlib import Path

SAMPLES = Path(__file__).resolve().parent / 'samples'


def guid(path):
    return hashlib.md5(path.encode()).hexdigest()


def picture(color):
    """A PNG of 24×24 pixels: a diamond of this colour on nothing."""
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    rows = b''.join(b'\0' + b''.join(bytes((r, g, b, 255 if abs(x - 11.5) + abs(y - 11.5) < 11 else 0)) for x in range(24)) for y in range(24))
    chunk = lambda name, data: struct.pack('>I', len(data)) + name + data + struct.pack('>I', zlib.crc32(name + data))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 24, 24, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b'')


def lay_out(root, sample):
    """Writes the files of a sample, or applies the changes that it describes."""
    for part in re.split(r'^=== ', (SAMPLES / sample).read_text(encoding='utf-8'), flags=re.M)[1:]:
        head, _, body = part.partition('\n')
        name, *how = head.split()
        path, meta = root / name, root / (name + '.meta')
        if 'delete' in how:
            path.unlink()
            meta.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        body = re.sub(r'\{guid:([^}]+)\}', lambda m: guid(m.group(1)), body)
        if 'png' in how:
            path.write_bytes(picture(how[-1]))
        elif body.startswith('@@ '):  # "@@ old text" or "@@ from ... to", then what stands there now
            text = path.read_text(encoding='utf-8')
            for edit in re.split(r'^@@ ', body, flags=re.M)[1:]:
                old, _, new = edit.partition('\n')
                first, more, last = old.replace('\\n', '\n').partition(' ... ')
                at = text.index(first)
                end = text.index(last, at) + len(last) if more else at + len(first)
                text = text[:at] + new.rstrip('\n') + text[end:]
            path.write_bytes(text.encode())
        else:
            path.write_bytes(body.encode())
        if 'nometa' not in how and not meta.exists():
            sprite = 'TextureImporter:\n  spriteMode: 1\n  maxTextureSize: 2048\n' if 'png' in how else ''
            meta.write_bytes(f'fileFormatVersion: 2\nguid: {guid(name)}\n{sprite}'.encode())
