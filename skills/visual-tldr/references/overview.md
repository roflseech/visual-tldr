# How the big systems interact

The reader wants to hold the whole project in their head: which big parts there are, what each is for, who leans on whom, what comes from outside, and where a request goes. Somebody new should be able to say after two minutes where they would look for something.

## 1. The systems

```
viz project --project "<project>"
```

The systems are cut from the folders. Go through the list: would the team name each of these? Two folders that are one thing become one (`--system "Payments=src/pay,src/invoices"`), a folder whose subfolders are the real parts gets opened (`--systems-in "src/features"`), somebody else's code goes out (`--leave-out`). Between 5 and 20 systems make a good picture. It is worth the two minutes, because every map below hangs on it, and it is kept for all later reports.

What only stands around the project is listed under *Around it*: tests, examples, docs, benchmarks, tools, build files. An overview leaves it out and says so. If one of these is a part of the product after all, `--keep "<folder>"` brings it back.

## 2. Scan and read

```
viz scan --project "<project>" --name "Overview" --all
```

The digest lists every system with its size, its changes and what its README says, who uses whom and for what, the files that matter most, where the program starts, and what looks wrong.

Then read what tells the roles apart:
1. The README, the docs about the architecture, `AGENTS.md` or `CLAUDE.md`. They say what was meant.
2. Where it starts. It shows what is wired to what.
3. For each big system the one or two files that others use most. They are its public face.
4. The strongest links, and those that go both ways. Why are they there?
5. What it talks to outside: databases, services, the browser, the file system. A search for the packages in *Ways in and out* finds them.
6. One or two real journeys from the outside to the inside and back, the most important thing that the program does.

## 3. Write

- **`summary`**: what the project does, its three or four biggest parts, and the one thing that somebody has to know before changing anything.
- **`modules`**: `[{"name": "router", "role": "finds the handler for a path"}]` for **every** system, in up to ten words that say what it is for, not what it consists of. They stand in the boxes of *The big picture*, on the cards and in the legend; without them the boxes hold what the READMEs say, which is often nothing.
- **The first chapter** is the view from further away than the tool can see: `layers`, a `diagram` with at most ten boxes, or a picture of your own (`custom`), with the people and the services outside, and what goes over each arrow. Group the systems the way the team talks about them. *The big picture* from the scan follows by itself, so don't draw it a second time. If yours says the same and says it better, leave the other out: `"maps": {"without": ["The big picture"]}`.
- **One or two journeys** as a `sequence` with the systems as lanes: "a visitor signs in", "a file is saved". With `code` on the arrows that decide something.
- **Where the work goes on**, in a sentence of your own under *Where trouble is likely* or *In the whole project* (`"maps": {"texts": {…}}`), if you see something there.
- **`check`**: what stands out about the whole, confirmed by reading. Two systems that use each other and why that hurts, a system that does two jobs, a layer that is skipped, the busiest code without tests, docs that describe another architecture than the code has.

An overview says what is true of the whole. Details belong to a page about one system (`system.md`), and a follow-up "and how does … work?" can become a chapter of this one.

## 4. Look at the big picture

After `build`, make a picture of it: `viz picture "The big picture" --out "<report folder>"`, and compare it with what you have read. An arrow that you can't explain, or one that you miss, is worth a look at the code behind it. If it is a knot, the cut is wrong more often than the project: join small helpers into one system, open one that is too big. An arrow in both directions is red. If there are many, that is a finding, and usually the most important one.

With many systems, sisters that nobody uses share one box by themselves. Of more than 24 links the weakest are left out; the page says how many, and `build` names the strongest of them. `"links": "uses"` in a view of your own draws them all. For the rest, use `cloud` with `code:systems`, or one page for each area.

For a language of which only the lines are read there are no arrows. Then draw them yourself from what you read, as `links` between the things of `code:overview`, or as a `diagram`, and say so on the page.
