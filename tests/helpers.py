"""A small git repository for a test, and the command line tool run on it."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / 'skills' / 'visual-tldr'
VIZ = SKILL / 'scripts' / 'viz.py'
sys.path.insert(0, str(SKILL / 'scripts'))
sys.dont_write_bytecode = True
ENV = {**os.environ, 'GIT_AUTHOR_NAME': 'Ada', 'GIT_AUTHOR_EMAIL': 'ada@example.com', 'GIT_COMMITTER_NAME': 'Ada', 'GIT_COMMITTER_EMAIL': 'ada@example.com', 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1', 'PYTHONDONTWRITEBYTECODE': '1'}


def remove(folder):
    """Deletes a folder of a test. Git marks its files as read-only, and Windows does not delete such files."""
    for file in folder.rglob('*'):
        if file.is_file():
            os.chmod(file, 0o666)
    shutil.rmtree(folder, ignore_errors=True)


class Case(unittest.TestCase):
    """A test with a folder of its own, which is gone afterwards."""
    maxDiff = 2000

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='viz-test-')).resolve()
        self.addCleanup(remove, self.root)

    def write(self, files, root=None):
        for path, text in files.items():
            file = (root or self.root) / path
            if text is None:
                file.unlink()
                continue
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(text if isinstance(text, bytes) else textwrap.dedent(text).lstrip('\n').encode('utf-8'))

    def git(self, *args, **env):
        r = subprocess.run(['git', '-C', str(self.root), *args], capture_output=True, text=True, encoding='utf-8', env={**ENV, **env})
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def commit(self, files, title='work', when=None):
        self.write(files)
        if not (self.root / '.git').is_dir():
            self.git('init', '-q', '-b', 'main')
        self.git('add', '-A')
        self.git('commit', '-q', '-m', title, **({'GIT_AUTHOR_DATE': when, 'GIT_COMMITTER_DATE': when} if when else {}))
        return self.git('rev-parse', 'HEAD')

    def viz(self, *args, fails=False, **env):
        """What the tool prints. It must end well, or badly if `fails`."""
        r = subprocess.run([sys.executable, str(VIZ), *map(str, args)], capture_output=True, text=True, encoding='utf-8', env={**ENV, **env}, cwd=self.root)
        self.assertNotIn('Traceback', r.stderr, r.stderr)
        self.assertEqual(bool(r.returncode), fails, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def json(self, path):
        return json.loads((self.root / path).read_text(encoding='utf-8'))


class Shared(Case):
    """Tests that only read. Their project is made once for all of them, by `make`, which returns what they read."""

    def setUp(self):
        home = type(self)
        if 'root' not in vars(home):
            home.root = Path(tempfile.mkdtemp(prefix='viz-test-')).resolve()
            home.addClassCleanup(remove, home.root)
            home.made = self.make()
