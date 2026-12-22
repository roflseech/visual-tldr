# Contributing

Small, focused changes are welcome. For something bigger, open an issue first, so that nobody works for nothing.

## The most useful thing: a wrong reading

If the skill draws a link that isn't there, misses one that is, or calls living code unused, please open an issue with the smallest piece of code that shows it, and the language. These cases become tests.

## Working on it

```
git clone https://github.com/roflseech/visual-tldr
cd visual-tldr
python tests/run.py                 # everything, about a minute
python tests/run.py languages rust  # what has these words in its name
```

The tests need Python 3.9 or newer, git, and Edge, Chrome or Chromium. To try your copy in Claude Code, start it with `claude --plugin-dir .`.

| Where | What |
|---|---|
| `skills/visual-tldr/SKILL.md` | what the agent reads first; `references/` holds what it reads when it needs it |
| `skills/visual-tldr/scripts/` | the commands, one module for each task |
| `skills/visual-tldr/assets/` | the page: one frame, one file for each family of views |
| `tests/` | small projects written for the tests, in every language |
| `examples/` | the sources of the public example pages |

## Rules that keep it small

- **Only Python's standard library**, in the syntax of Python 3.9. No build step for the page.
- **Nothing from the network,** neither in the scripts nor in a page.
- **The same input gives the same output.** No random order, no time of day in a page.
- **A finding has to be right.** Better to stay silent than to raise a false alarm.
- **What is documented gets tested.** Every view needs its section in `references/views.md`; the example there is drawn by a test.
- Comments and texts are in plain words, for readers who have not seen the code before.

By sending a change you agree that it is published under the [MIT licence](LICENSE).
