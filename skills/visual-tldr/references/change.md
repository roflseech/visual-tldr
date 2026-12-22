# A change: merge request, commit, branch, uncommitted work

A list of files says where something changed. The reader wants to know what is different now, whether it is what was wanted, and what it could break. `viz diff` finds every difference and what it reaches. You read the code that matters and say what it means.

## 1. Which change?

| They say | Run `viz diff --project "<project>"` with |
|---|---|
| "what am I about to commit", "staged files" | `--staged` |
| "what changed", "what did you do", and nothing is committed yet | `--working` (staged, unstaged and new files) |
| "what happened since yesterday", "while I was away" | `--since yesterday` (commits and uncommitted work together) |
| "the last commit", a hash | `--commit HEAD`, `--commit <hash>` |
| "this branch", "since the release" | `--range main...feature`, `--range <tag>..HEAD` |
| "merge request 12", "PR 12", an address | `--pr 12`, `--pr <address>` |

If several could be meant, look at `git status` and `git log --oneline -10` and take the likeliest: staged files if there are any, else uncommitted work, else the last commit. Say in the reply which one it was. `--path "<folder>"` limits it to a part, `--without "<folder>"` leaves one out.

A pull or merge request is read through `gh` or `glab` where one is installed, with its title and description. Without them its commits are fetched with git, which changes nothing that is checked out. If both fail, ask for the name of the branch and use `--range`.

**A change of a few lines needs no page.** Read it and answer in the chat, unless they asked for a page.

## 2. Read, in this order

`viz diff` prints a digest: what the author says, the systems, where to look first, the code, the tests, the values, what the change reaches, and what looks wrong. It is the map for your reading, not the report.

1. **What was wanted.** The description or the commit messages. If they say little, the changed docs often say it.
2. **Where to look first.** This list is worked out from reach, size, branches and missing tests; it says where a mistake would cost most, not that there is one. Read these functions whole, not only the changed lines, because the mistake is often in the line that did not change.
3. **What it reaches.** Code outside of the change that uses what was changed still expects the old behaviour. Look at some of these places.
4. **The values.** A timeout, a limit, a version, a flag: what does the new number do?
5. **The tests.** Which are gone or switched off, and does a new one check the new behaviour or only that nothing crashes?
6. **What the change says and does not do,** and what it does and does not say. Read examples in changed docs like code, because people copy them.
7. **How it was before.** Every sentence of yours with "before" or "until now" in it needs a look at the old version, `git show <hash>^:<path>`. The removed lines show what went, not how it ran.

Languages that the digest names with "only the lines were read" have no names, callers and tests in it. Read those files yourself, and say so on the page.

For a change of hundreds of files sort first: which systems carry it, which files only follow (moves, generated files, formatting). Say on the page how much was set aside and why.

**What often goes wrong in code written by an AI,** and is easy to miss in a list of files: a second version of something the project already has, a test made to fit the code, an error that is caught and forgotten, a fallback that hides the failure, a setting that nothing reads, a comment that promises more than the code does, a change nobody asked for.

**A doubt you can settle is better than one you write down.** Search for the other callers. Work the formula out for one real case. Run the project's own tests on a copy of the commit outside of the project (`git worktree add` or `git archive`), so that work in progress is not disturbed. But don't run code from somebody you don't know unless the user asks you to.

## 3. Write the report

By itself the page has all files by system, every changed value before and after, changed pictures, types, functions and tests, the systems it touches, what it reaches, where to look first, and the findings. Add what only reading gives:

- **`title`**: the change in a few words ("Tokens are bound to one resource"), not "Commit 0a591bd2".
- **`summary`**: what is different for those who use it or build on it, and why. If the message says one thing and the code does another, say so here.
- **`modules`**: for each system it touches, what that system does in up to ten words. They appear in the boxes of *What it touches*.
- **One to four chapters**, one for each idea in the change, the most important first. Typical views:
  - `diff` with only the lines that carry the idea (`"code": "price.ts:18-28"`) and one or two notes under them. Two or three such pieces for a chapter; the rest is one click away.
  - `diagram`, `steps` or `sequence` for how it runs now, if that changed. Mark the new part with a `kind` or say it in the words on the arrow. Before and after as two small diagrams, `"width": "half"` each, if the shape of the thing changed.
  - `table` with before and after, if the behaviour did. `curve` with the old and the new formula as two lines. `chart` of `change:values` for tuning.
- **`check`**: what you have confirmed, with the place: what breaks, what was forgotten, which case is not handled, which test is missing. `"level"`: `high` for what should be mended before it goes further, `mid`, `low`; `ask` for what may be meant so; `test` for what only the running program can tell; `ok` for what a reviewer would worry about and you have checked, with the grounds. The findings of the tool have a section of their own, so don't repeat them, but look at each; if one is on purpose, say that.

Be fair. A change without problems gets a short report that says so. Invented doubts cost the reader as much time as real ones.

**Never write that it is safe to merge.** Write what you read, what you ran and what you did not look at. The decision is the reader's, and the page is there to show them where to look.

## 4. Build, look, show

As in SKILL.md: `viz build`, `viz picture`, open the page. Look at *What it touches* and at every view of your own.

The reply: which change it was, what it does in two or three sentences, what should be looked at before it goes further, with links to the lines, and the path of the page. If nothing speaks against it, say what you checked, in one sentence.

## Good to know

- Nothing is committed, staged, checked out or commented by this skill. Mend things only if the user asks.
- For a commit or a range, places in the code mean the version of that commit, also when the project has moved on: read it with `git show <hash>:<path>`.
- "Code that uses it" is found by name and import, without a compiler. Calls through reflection, strings and other repositories don't show.
- What looks like a password, a key or a token is replaced on the page and in the digest. Still look at the page before you pass it on: it holds the changed source code.
- For uncommitted work and branches, `viz refresh "<report folder>"` compares again after more was done.
