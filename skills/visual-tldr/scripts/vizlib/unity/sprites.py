"""One sprite out of a sheet: the only thing about pictures that needs Unity's own notes."""
import re
from pathlib import Path


def sprite(path, part, height):
    """Where a sprite lies in its sheet, as left, top, right, bottom: its name or its number, looked up in the .meta file."""
    meta = Path(str(path) + '.meta')
    if not meta.is_file():
        return None
    for block in re.split(r'\n    - serializedVersion:', meta.read_text(encoding='utf-8', errors='replace'))[1:]:
        name, number = re.search(r'\n\s+name: (.*)', block), re.search(r'internalID: (-?\d+)', block)
        if part in (name and name.group(1).strip().strip('"'), number and number.group(1)):
            x, y, w, h = (float(re.search(rf'\n\s+{k}: (-?[\d.]+)', block).group(1)) for k in ('x', 'y', 'width', 'height'))
            return round(x), round(height - y - h), round(x + w), round(height - y)
    return None
