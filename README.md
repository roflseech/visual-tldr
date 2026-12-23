<div align="center">

<img src="assets/icon.png" width="96" alt="">

# Visual TL;DR

A skill for Claude Code and other coding agents.<br>
It turns a commit, a system or a whole project into an interactive HTML page with diagrams and code.

[Example pages](https://roflseech.github.io/visual-tldr/) · [Install](#install) · [Use](#use)

</div>

<a href="https://roflseech.github.io/visual-tldr/pull-request/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/change-dark.png"><img src="docs/change-light.png" alt="Part of a page about a commit: a timeline compares the behaviour before and after, and below it stand the changed lines of two files."></picture></a>

<sub>Part of a page about [a commit in cloudflare/workers-oauth-provider](https://github.com/cloudflare/workers-oauth-provider/pull/427): what changed in the behaviour, and the code that changed it. [Open the whole page](https://roflseech.github.io/visual-tldr/pull-request/)</sub>

## What it does

You ask your agent about some code, and it makes a page about it:

- **A change:** a commit, a branch, a pull request or uncommitted work. What it does, what it touches, and the changed code.
- **A system:** how one part of the project works now, step by step, with its code.
- **A project:** its main parts and how they work together.
- **Something else:** a plan, a comparison, a table of data, a postmortem.

The page is one HTML file that works offline. Click a part of a diagram to open the code behind it.

It finds names and callers in C#, Python, JavaScript, TypeScript, C, C++, Rust, Java and Kotlin. In other languages it sees only lines, history and changes. In Unity projects it also reads scenes, prefabs and assets.

## More examples

### A system

> How does Hono find the right handler for a request?

<a href="https://roflseech.github.io/visual-tldr/system/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/system-dark.png"><img src="docs/system-light.png" alt="Routes that the reader can change, the tree and the regular expression that Hono makes of them, and what a request finds there."></picture></a>

<sub>[Open this page](https://roflseech.github.io/visual-tldr/system/)</sub>

### A project

> Show me the big parts of ripgrep and how they work together.

<a href="https://roflseech.github.io/visual-tldr/overview/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/overview-dark.png"><img src="docs/overview-light.png" alt="The parts of ripgrep and what passes between them when somebody types rg foo."></picture></a>

<sub>[Open this page](https://roflseech.github.io/visual-tldr/overview/)</sub>

### A Unity game and a postmortem

<table>
<tr>
<td width="50%" valign="top">

> I just joined the team of this game. Show me what is in it.

<a href="https://roflseech.github.io/visual-tldr/unity/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/unity-dark.png"><img src="docs/unity-light.png" alt="A map of the island of the game, drawn to scale from its scenes, with the six acts of the story, the critters and the items."></picture></a>

<sub>[Open this page](https://roflseech.github.io/visual-tldr/unity/)</sub>

</td>
<td width="50%" valign="top">

> Here is GitLab's postmortem. Show why nobody could just restore a backup.

<a href="https://roflseech.github.io/visual-tldr/incident/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/incident-dark.png"><img src="docs/incident-light.png" alt="Every backup that there was, what it was good for that night, and why it failed."></picture></a>

<sub>[Open this page](https://roflseech.github.io/visual-tldr/incident/)</sub>

</td>
</tr>
</table>

The requests are shortened here. [examples/](examples/README.md) has the full ones and the sources of the pages.

## Install

You need Python 3.9 or newer and git. The skill installs straight from this repository.

**Claude Code**

```
/plugin marketplace add roflseech/visual-tldr
/plugin install visual-tldr@roflseech-skills
```

To update, run this in a terminal:

```
claude plugin marketplace update roflseech-skills
claude plugin update visual-tldr@roflseech-skills
```

**Codex, Copilot, Cursor and other agents** (needs Node)

```
npx skills add roflseech/visual-tldr
```

To update: `npx skills update`

**By hand**

Copy the folder `skills/visual-tldr` into `.claude/skills/` (Claude Code) or `.agents/skills/` (other agents), in your project or your home folder. To update, copy it again.

The skill was tested with Claude Code. In Codex and Copilot only the installation has been tried.

## Use

Ask for a page in your own words:

- *Make a page of the last commit.*
- *Show me what this branch changes against main.*
- *Explain pull request 427.*
- *Show me how payments work now.*
- *Show me an overview of this project.*
- *Draw a comparison of these three plans.*

To be sure that the skill is used, begin with `/visual-tldr`, or with `$visual-tldr` in Codex.

Pages are saved in the folder `visual-briefs` of your project, which git ignores. You can ask for more on a page (*Also show what happens without a network*) or have it brought up to date after the code has changed.

The skill's scripts upload nothing. They use the network only when you ask for a pull or merge request by its number. What your agent reads still goes to the provider of its model. Details are in [SECURITY.md](SECURITY.md).

## Licence

[MIT](LICENSE). The bundled libraries (D3, ECharts, elkjs) keep [their own licences](skills/visual-tldr/assets/lib/LICENSES.md).
