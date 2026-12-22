<div align="center">

<img src="assets/icon.png" width="96" alt="">

# Visual TL;DR

**Look before you merge.**

A skill for Claude Code, Codex, Copilot and other coding agents.<br>
It turns a pull request, a system or a whole project into one page that you understand at a glance.

[Example pages](https://roflseech.github.io/visual-tldr/) · [Install](#install) · [What to ask](#what-to-ask) · [How exact is it?](#how-exact-is-it) · [Limits](#limits)

<a href="https://roflseech.github.io/visual-tldr/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/hero-dark.webp"><img src="docs/hero-light.webp" alt="A page about a pull request: a click on a step opens its explanation and the real code. After it a page about a system, one about a whole project and one about an incident."></picture></a>

</div>

[More than 40%](https://blog.github.com/news-insights/octoverse/octoverse-commits-pushes-reach-new-highs-in-2026-as-developers-build-with-agents/) of the pull requests on GitHub now start with an agent's first draft. Nobody can read all of that line by line, and approving it unread is worse. What you need first is the picture: what changed, what it reaches, how it works now, and which few places deserve your own eyes.

So let the agent prepare it. With this skill it collects the facts with scripts, reads what matters, and gives you a page: one HTML file, drawn from your real code, that also works offline. The skill needs Python and git, nothing else, and it uploads nothing.

## Three questions it answers

### What does this change do, and what does it reach?

> I have to review this pull request and I can't read 2,200 lines. It is commit b9f2b68. What does it do, what does it touch, and where should I look myself?

<a href="https://roflseech.github.io/visual-tldr/pull-request/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/change-dark.png"><img src="docs/change-light.png" alt="A chapter of the page: three rows of bars show why two changes belong together. With the first one alone, a pass would work twice. Below stand the changed lines of both."></picture></a>

<sub>One chapter of the page about a real pull request to cloudflare/workers-oauth-provider. [Open the whole page](https://roflseech.github.io/visual-tldr/pull-request/)</sub>

The systems it changes, and the untouched code that uses them. The places where a mistake would cost most. Settings, versions and pictures before and after. And what looks forgotten: callers of something that is gone, a test switched off, a setting that nothing reads.

### How does this system work now?

> `/visual-tldr` How does Hono find the right handler for a request? I want to understand how its router works now, before I change something in it.

<a href="https://roflseech.github.io/visual-tldr/system/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/system-dark.png"><img src="docs/system-light.png" alt="Routes that the reader can change, the tree and the regular expression that the framework makes of them, and what a request finds in it."></picture></a>

<sub>[Open this page](https://roflseech.github.io/visual-tldr/system/) and change the routes yourself.</sub>

One real run step by step, with the code beside every step. States, rules and limits with their real values. Who uses it, what is tested, what changed lately.

### How do the big systems interact?

> I'm new to this project. Show me the big parts of ripgrep and how they work together.

<a href="https://roflseech.github.io/visual-tldr/overview/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/overview-dark.png"><img src="docs/overview-light.png" alt="The parts of ripgrep and what passes between them when somebody types rg foo."></picture></a>

<sub>[Open this page](https://roflseech.github.io/visual-tldr/overview/).</sub>

The systems, cut from your folders, and who leans on whom. What goes in, what comes out, and one journey through all of it. Circles between systems, and busy code without tests.

### And anything else

<table>
<tr>
<td width="50%" valign="top">

> I just joined the team of this game. Show me what is in it.

<a href="https://roflseech.github.io/visual-tldr/unity/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/unity-dark.png"><img src="docs/unity-light.png" alt="A map of the island of the game, drawn to scale from its scenes, with the six acts of the story, the critters and the items."></picture></a>

<sub>Read from the scenes and assets of Unity's open project. [Open this page](https://roflseech.github.io/visual-tldr/unity/)</sub>

</td>
<td width="50%" valign="top">

> I have to explain to my team why nobody could just restore a backup.

<a href="https://roflseech.github.io/visual-tldr/incident/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/incident-dark.png"><img src="docs/incident-light.png" alt="Every backup of a company, what it was good for that night, and why it failed."></picture></a>

<sub>No code at all, only a postmortem. [Open this page](https://roflseech.github.io/visual-tldr/incident/)</sub>

</td>
</tr>
</table>

A page is put together from 30 kinds of views, from diagrams, sequences and timelines to treemaps, money flows and curves with sliders. They draw data, plans, decisions and ideas just as well, with or without code. In a Unity project the skill also reads scenes, prefabs and assets, so a change says "Damage 12 → 18" instead of showing lines of YAML.

Everything on a page leads somewhere: a box opens the code behind it, a line in a map lists the places that make it, and a reference like `cart.ts:40` shows those lines. Pages can grow ("also show how refunds work") and be brought up to date later. Then the skill also names the sentences that still quote an old value.

## Install

You need **Python 3.9 or newer and git**. There is nothing else to install: no packages, no server, no account.

**Claude Code**

```
/plugin install visual-tldr --marketplace roflseech/visual-tldr
```

**Any other agent** (Codex, Copilot, Cursor, OpenCode and about 70 more; this way needs Node)

```
npx skills add roflseech/visual-tldr
```

<details>
<summary>More ways: older Claude Code, Codex and Copilot plugins, claude.ai, by hand</summary>

| Where | How |
|---|---|
| Claude Code before 2.1.275 | `/plugin marketplace add roflseech/visual-tldr`, then `/plugin install visual-tldr@roflseech-skills` |
| Codex CLI, as a plugin | `codex plugin marketplace add roflseech/visual-tldr`, then `codex plugin add visual-tldr@roflseech-skills` |
| Copilot CLI, as a plugin | `copilot plugin install roflseech/visual-tldr` |
| GitHub CLI | `gh skill install roflseech/visual-tldr visual-tldr --agent claude-code --scope user` |
| claude.ai | Download the ZIP from the [newest release](https://github.com/roflseech/visual-tldr/releases/latest) and add it under Skills. There it works for files that you upload and for ideas, not for a repository on your computer |
| By hand | Copy the folder `skills/visual-tldr` into `.claude/skills/` or `.agents/skills/` of a project, or of your home folder |

To update: `claude plugin update visual-tldr@roflseech-skills`, `npx skills update`, or copy the folder again.

</details>

**Codex** tells its model only the names of skills, so begin with `$visual-tldr` there.

It was built and tested with Claude Code. In Codex and Copilot only the installation has been tried so far, so please tell me how it works for you there.

## What to ask

| You want to | Say |
|---|---|
| see what your agent just did | *Make a page of what you just changed.* · *Make a page of the last commit.* |
| review | *Explain pull request 427.* · *Show me what this branch changes against main.* · *What could the last three commits break?* |
| understand a system | *Show me how payments work now.* · *Show me the enemy AI, with the code.* |
| see the whole | *Show me an overview of this project.* · *Show me which systems lean on each other too much.* |
| draw something else | *Draw this postmortem.* · *Draw a comparison of these three plans.* · *Show me all items of my game with their prices.* |
| go on | *Also show what happens without a network.* · *Bring the page about payments up to date.* |

*Show me …* usually leads to a page. To be sure, ask for one (*make a page of …*) or begin with `/visual-tldr`. A plain question like *how do payments work?* and a change of a few lines get a plain answer in the chat, and that is often enough. Vague requests are fine: the agent finds the files by itself.

## How exact is it?

**Scripts collect the facts, the agent explains them.** Files, links between them, changed lines, values, sizes and history come from scripts and are the same every time. What it means is written by the agent, and that is where mistakes can happen. So whatever it says about code carries its place, the build refuses places that don't exist, and every chapter that a script made says so.

Links and names are read without a compiler, so that nothing has to be installed or built. I compared the results with tools that do it properly:

| | compared with | in | links between files not found | functions, methods and types not found |
|---|---|---|--:|--:|
| TypeScript, JavaScript | the TypeScript compiler | hono | 0 of 1,018 | 2 of 1,949 |
| Python | Python's own parser, grimp | pip | 2 of 1,783 | 3 of 6,050 |
| Java | tree-sitter | gson | not compared | 8 of 4,080 |
| Kotlin | tree-sitter | okio | not compared | 2 of 2,979 |
| C# | tree-sitter | Newtonsoft.Json | not compared | 53 of 9,321 |
| Rust | tree-sitter | ripgrep | not compared | 27 of 2,854, unit tests aside |
| C++ | tree-sitter | leveldb | not compared | 20 of 1,889, macros aside |

It drew no link in hono and pip that isn't there. Your project will have its own surprises, so please tell me when a link is wrong.

## Why not just ask the agent for a page?

You can, and for a small question that is enough. The skill helps when the page has to be right, or when you will come back to it:

- **Facts come first.** Scripts collect files, links, values and history before the agent writes a word. So it knows the whole change, not only the files that it happened to open.
- **The page is checked.** The build refuses references to code that doesn't exist. Then a browser looks at the result and reports cut-off labels, empty drawings and places that a mouse can't reach.
- **The views are there already,** in light and dark, with search, zoom and the way to the code. The agent spends its effort on your system instead of on CSS.
- **The page can be kept true.** A refresh reads the project again and names the sentences that quote an old value.

## What it runs, reads and sends

It runs `git` and, if there is one, Edge or Chrome without a window, to look at the finished page. It writes into the folder `visual-briefs` of your project, which git ignores. It installs nothing, changes no settings, and never commits, pushes or comments. The network is used for one thing only: if you ask for a pull or merge request by its number, it asks the host of that repository, with `gh` or `glab` if you have them.

Your agent is another matter: what it reads goes to the provider of its model, with this skill as without it. [SECURITY.md](SECURITY.md) has the details.

## Limits

- **The explanations are as good as the model that writes them.** The best check is the code beside them.
- **Nine languages are read with names, links and callers:** C#, Python, JavaScript, TypeScript, C, C++, Rust, Java and Kotlin. Of other languages it knows only lines, changes and history, and it says so on the page.
- **It reads code, it doesn't run it.** Calls through reflection, dependency injection or event names are not seen. "Nothing uses this" is a hint, not a proof.
- **It is no bug finder,** and it never says that something is safe to merge.
- **A page costs time and tokens.** The example pages took 34 to 75 minutes each, because every sentence was compared with its source. If you need less, ask for less: *a short page*, or *only the risky part*.
- **A page contains what it shows,** source code included. Look at it before you pass it on.

### Something else may suit you better

- a map inside the pull request itself: [PR Lens](https://github.com/coldteadotai/pr-lens) or [archify](https://github.com/tt-a1i/archify)
- comments on single lines that go back to the agent: [plannotator](https://github.com/backnotprop/plannotator)
- a graph that your agent can query: [graphify](https://github.com/Graphify-Labs/graphify) or [GitNexus](https://github.com/abhigyanpatwari/GitNexus)
- one polished diagram for a document: [diagram-design](https://github.com/cathrynlavery/diagram-design)
- somebody who looks for bugs: `/code-review` in Claude Code, CodeRabbit or Greptile

## Contributing

The most useful thing is a wrong reading: a link that isn't there, or living code called unused. Please [open an issue](https://github.com/roflseech/visual-tldr/issues) with the smallest piece of code that shows it. Everything else is in [CONTRIBUTING.md](CONTRIBUTING.md).

Built with Claude Code. [MIT licence](LICENSE); the three bundled libraries (D3, ECharts, elkjs) keep [their own](skills/visual-tldr/assets/lib/LICENSES.md).
