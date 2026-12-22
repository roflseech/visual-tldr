"""How many flags, libraries, file types and tests there are, and how long the files are that the page talks about. Reads the project as text and runs nothing of it."""
import json
import re
from pathlib import Path

here = Path(__file__).resolve().parent
root = Path(json.loads((here / 'request.json').read_text(encoding='utf-8'))['project'])
text = lambda path: (root / path).read_text(encoding='utf-8')
long = lambda path: len(text(path).splitlines())


def write(name, what):
    (here / name).write_text(json.dumps(what, ensure_ascii=False, indent=1), encoding='utf-8')


def one(pattern, where):
    return re.search(pattern, where, re.S).group(1)


flags = one(r'const FLAGS: &\[&dyn Flag\] = &\[(.*?)\n\];', text('crates/core/flags/defs.rs'))
members = one(r'members = \[(.*?)\]', text('Cargo.toml'))
threads = one(r'fn default_thread_count\(\).*?\.min\((\d+)\)', text('crates/core/flags/hiargs.rs'))
buffer = one(r'DEFAULT_BUFFER_CAPACITY: usize = (\d+) \* \(1 << 10\)', text('crates/searcher/src/line_buffer.rs'))
types = one(r'DEFAULT_TYPES: &\[\(&\[&str\], &\[&str\]\)\] = &\[(.*?)\n\];', text('crates/ignore/src/default_types.rs'))
write('numbers.json', {
    'flags': len(re.findall(r'^\s*&\w+,', flags, re.M)),
    'libraries': len(re.findall(r'"crates/\w+"', members)),
    'threads': int(threads),
    'buffer': int(buffer),
    'types': len(re.findall(r'^\s*\(&\[', types, re.M)),
    'mini': long('crates/grep/examples/simplegrep.rs'),
    'defs': long('crates/core/flags/defs.rs'),
    'hiargs': long('crates/core/flags/hiargs.rs'),
    'incremental': long('crates/ignore/src/incremental.rs'),
    'starts': sum(len(re.findall(r'^\s*rgtest!\(', p.read_text(encoding='utf-8'), re.M)) for p in (root / 'tests').glob('*.rs')),
})
