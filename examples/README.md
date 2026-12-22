# Examples

These are the sources of the [example pages](https://roflseech.github.io/visual-tldr/). Claude Code made each page with this skill, from one request. The folders hold only what the agent wrote: the code of the projects comes from their public repositories when the pages are built.

| Page | What was asked | What it reads |
|---|---|---|
| [One OAuth server, many company logins](https://roflseech.github.io/visual-tldr/pull-request/) | *I have to review this pull request and I can't read 2,200 lines. It is commit b9f2b68. What does it do, what does it touch, and where should I look myself?* | [cloudflare/workers-oauth-provider#427](https://github.com/cloudflare/workers-oauth-provider/pull/427), MIT |
| [How Hono finds the handler for a request](https://roflseech.github.io/visual-tldr/system/) | *How does Hono find the right handler for a request? I want to understand how its router works now, before I change something in it.* | [honojs/hono](https://github.com/honojs/hono/tree/602ee7762c7fe2e1152a64ab963fdd38f190c0a7) 5.0.5, MIT |
| [How ripgrep is put together](https://roflseech.github.io/visual-tldr/overview/) | *I'm new to this project. Show me the big parts of ripgrep and how they work together.* | [BurntSushi/ripgrep](https://github.com/BurntSushi/ripgrep/tree/3e85c6c148fdce38a99ceeb9d2780dc7b03b4a4f), MIT or Unlicense |
| [Chop Chop: every item, and the way to the winning cake](https://roflseech.github.io/visual-tldr/unity/) | *I just joined the team of this game. Show me what is in it: the items, what they are good for, and how a player gets to them from the start to the end.* | [UnityTechnologies/open-project-1](https://github.com/UnityTechnologies/open-project-1/tree/608eac98df29cd97821a6115cd52dfb9027345b1), Apache-2.0 |
| [Why nobody could just restore a backup](https://roflseech.github.io/visual-tldr/incident/) | *Here is the postmortem of GitLab's database outage of January 31, 2017. I have to explain to my team what happened and why nobody could just restore a backup. Make something they can look at.* | [GitLab's postmortem](https://about.gitlab.com/blog/postmortem-of-database-outage-of-january-31/) |

## How they were made

Each request went to a fresh agent (Claude Opus 5.6) that had this skill and the project, and nothing else. It also knew that the page would be public and that every claim needs its place in the source. Afterwards every statement was compared with the source a second time. Mistakes were corrected, and a few passages were shortened or left out.

| Page | Time | Tokens |
|---|--:|--:|
| pull-request | 52 min | 338,000 |
| system | 75 min | 137,000 |
| overview | 45 min | 180,000 |
| unity | 66 min | 152,000 |
| incident | 34 min | 147,000 |

The tokens are what Claude Code reports for such an agent. These pages were made to be shown, with several rounds of looking and correcting. For yourself you can ask for less.

## Building them

```
python examples/build.py                # all pages, into the folder `site`
python examples/build.py overview       # one of them
python examples/build.py --pictures     # the pictures in `docs` as well
```

This fetches the projects at the commits in `examples.json`, so a page stays as it is when its project moves on. It runs the scripts in these folders, but no code of the projects.

## Whom the projects belong to

They belong to their authors and are quoted under their licences, which every page names and links. The pictures of the items on the Unity page are those of the game, made smaller. The authors have nothing to do with this skill and did not ask for these pages. What a page points out about a project is there to show the skill, not to judge the project.
