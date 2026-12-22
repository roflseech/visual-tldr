"""Runs all tests, some classes at the same time: python tests/run.py [part of a name …]"""
import concurrent.futures
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True


def classes(suite):
    for x in suite:
        if isinstance(x, unittest.TestSuite):
            yield from classes(x)
        elif x.__class__.__name__ == '_FailedTest':
            sys.exit(str(x._exception))
        else:
            yield f'{x.__class__.__module__}.{x.__class__.__name__}', x._testMethodName


def run(name):
    began = time.time()
    r = subprocess.run([sys.executable, '-X', 'utf8', '-m', 'unittest', *name], cwd=HERE, capture_output=True, text=True, encoding='utf-8', errors='replace', env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
    return name, r.returncode, r.stderr, time.time() - began


def main():
    began, wanted, groups = time.time(), sys.argv[1:], {}
    for home, method in classes(unittest.defaultTestLoader.discover(str(HERE), top_level_dir=str(HERE))):
        if not wanted or any(w.lower() in f'{home}.{method}'.lower() for w in wanted):
            groups.setdefault(home, []).append(f'{home}.{method}')
    if not groups:
        sys.exit('no such test')
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        for name, code, told, seconds in pool.map(run, groups.values()):
            print(f'{"ok    " if not code else "FAILED"} {name[0].rpartition(".")[0]}: {len(name)} in {seconds:.1f} s')
            if code:
                bad += 1
                print(told)
    print(f'{sum(map(len, groups.values()))} tests in {time.time() - began:.1f} s, ' + (f'{bad} of {len(groups)} groups failed' if bad else 'all passed'))
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
