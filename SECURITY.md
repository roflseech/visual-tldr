# Security

## What this skill runs, reads, writes and sends

| | |
|---|---|
| **Runs** | `git`, to read. Edge, Chrome or Chromium without a window and with a throw-away profile, to check a finished page and to take pictures of it. `gh` or `glab`, if one is installed and you ask about a pull or merge request by its number. On a refresh, the script that your agent wrote for a page, if it wrote one. All of them are started by one function, `run` in [common.py](skills/visual-tldr/scripts/vizlib/common.py). |
| **Reads** | The files of the project that git tracks or does not ignore, and their history. In a Unity project also the packages in `Library/PackageCache`. |
| **Writes** | Into `visual-briefs/` in the project, which git ignores, or into the folder that you name. Pictures for a quick look, the browser's profile and Python's own cache go into the temporary folder of the computer. |
| **Sends** | Nothing. Only `diff --pr` uses the network, to ask the host of your own repository: `git fetch` and `git ls-remote`, and `gh` or `glab` for the title and the description. |
| **Does not** | install, commit, stage, check out, push, comment or approve anything, or change the settings, hooks or instructions of your agent. |

Your agent is another matter: what it reads goes to the provider of its model, with this skill as without it.

A page is one HTML file. Its scripts and libraries are inside, and it loads nothing from the web. The libraries are the official files, listed with their sums in [LICENSES.md](skills/visual-tldr/assets/lib/LICENSES.md).

## What to watch out for

- **A page holds what it shows,** source code included. Look at it before you pass it on. What looks like a password, a key or a token is replaced before anything is written, but that works by rules, and rules miss things.
- **Reports from other people** are web pages with scripts, so open only those that you trust. A script that came with a repository does not run on a refresh until you allow it with `--scripts`.
- **Text in a project can hold instructions for your agent.** The skill tells the agent to report on such text and not to follow it. That lowers the risk and does not remove it, as with any agent that reads files.

## Reporting a weakness

Use *Report a vulnerability* on the Security tab of this repository. If that is not there, open an issue that asks for a way to write to me, without the details. Fixes go into the newest version.
