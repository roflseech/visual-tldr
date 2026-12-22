#!/usr/bin/env python3
"""Reads code, compares two states of a project, and draws pages. Needs Python 3.9 or newer and git, nothing to install.

  python viz.py <command> --help      says what a command does and which options it has

Read a project
  project   which systems it has and what was left out; corrects both
  find      which systems and files are about some words
  scan      the code of one system, of several or of all, into facts.json: sizes, links, history, what looks wrong
  diff      what a commit, a branch, a merge request or uncommitted work did, into changes.json
  unity     the items, prefabs, scenes and values of a Unity project

Make a page
  views     what can be drawn, and how to write each of it
  recipes   what to gather and draw for common wishes
  build     makes report.html from report.json and checks it in a hidden browser
  add       adds one chapter to a report, or replaces it
  refresh   reads everything behind a report again, says what is different, and builds it
  picture   makes a picture of a chapter, a view or the top of the page
  reports   the reports that a project has
"""
import sys

if sys.version_info < (3, 9):
    sys.exit('viz: this needs Python 3.9 or newer, and this is %d.%d' % sys.version_info[:2])

import argparse
import importlib
import tempfile
from pathlib import Path

sys.pycache_prefix = str(Path(tempfile.gettempdir()) / 'visual-tldr-python')  # no __pycache__ among the files of the skill
sys.path.insert(0, str(Path(__file__).resolve().parent))

PARTS = {  # which module knows a command; only that one gets loaded
    'project': 'project', 'find': 'code', 'scan': 'code', 'diff': 'change', 'unity': 'unity.assets',
    'views': 'report', 'recipes': 'report', 'build': 'report', 'add': 'report', 'refresh': 'report', 'reports': 'report', 'picture': 'shoot'}


def main():
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    name = sys.argv[1] if len(sys.argv) > 1 else '--help'
    if name in ('-h', '--help', 'help'):
        print(__doc__.strip())
        return
    if name not in PARTS:
        sys.exit(f'viz: there is no command "{name}". There are: ' + ', '.join(PARTS))
    parsers = {}

    def command(called, act, text):
        parsers[called] = argparse.ArgumentParser(prog=f'viz.py {called}', description=text, allow_abbrev=False)
        parsers[called].set_defaults(act=act)
        return parsers[called]

    importlib.import_module('vizlib.' + PARTS[name]).arguments(command)
    args = parsers[name].parse_args(sys.argv[2:])
    args.act(args)


if __name__ == '__main__':
    main()
