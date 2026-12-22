# Recipes

For common wishes: where the answer usually is, which views show it, and what is worth finding. `viz recipes` lists them, `viz recipes <name> [<name> …]` prints some. They are starting points. Leave out what the subject does not have, add what the question needs, and look up each view with `viz views <name>`. Those for games are in `games.md` and come with the same command.

## Software

### `architecture`
A whole project on one page: what there is, who uses whom, what is outside.

- **Read:** `overview.md` in this folder; it goes through the whole way.
- **Views:** `layers` or a `diagram` of at most ten boxes in the words of the team, with the outside world (people, other services, databases). Then *The big picture*, which comes by itself after `scan --all`. Then one or two journeys across the systems as a `sequence`.
- **Worth finding:** a system that everybody uses and somebody changes every day, two that use each other, a big one without tests, a layer that reaches past the one below it.

### `request`
One request, click, command or message from its start to its end.

- **Data:** the place where it comes in (a route, a handler, an event, a command), then every call that decides something, to the answer. Follow one real example with real values.
- **Views:** `sequence` if several processes or services take part, `steps` with `code` on each step if it stays in one. `timeline` if there is a trace with times. A `table` of what can go wrong on the way and what the caller sees then.
- **Worth finding:** a failure that nobody tells the caller, a check that comes after the work it should guard, a retry that does the work twice, a value from outside that nothing checks.

### `states`
What something can become: an order, a session, a job, a connection, a player.

- **Data:** the field or the type that holds the state, and every place that sets it. Search for all of them; the one that is easy to miss is the interesting one.
- **Views:** `diagram` with a node for each state and the condition on each arrow, both with `code`. `matrix` of state against event with words, if there are many of both: an empty cell is a question nobody has answered.
- **Worth finding:** a state without a way out, one that nothing ever sets, two that flip back and forth because the same number lets it in and out, a change of state that skips what the others do (a log, a mail, a save).

### `data`
What is stored, how it hangs together, and who writes it.

- **Data:** the schema, the migrations or the types, and the code that writes each of them.
- **Views:** `diagram` of up to about 15 tables with `code` on each; `cloud` for more. `matrix` of system against table with "reads" and "writes" as words. `table` with rows, size and what is personal.
- **Worth finding:** a table that two systems write, a column nothing reads, a link without a key, personal data nobody deletes, an index that is missing where a query filters.

### `api`
Which endpoints, commands or events there are, who calls them, and what they need.

- **Data:** the routes from the code, by a script if there are many. Calls, errors and times from logs or monitoring, if there are any.
- **Views:** `table` with method, path, login, limits and code. `scatter` of calls against time. `matrix` of role against endpoint.
- **Worth finding:** an endpoint without a login among ones that have it, two that do the same, one that nobody calls, an answer that tells more than the caller needs.

### `access`
Who may do what, and where that is checked.

- **Data:** every place that asks for a role, an owner or a token, and every way in that does not.
- **Views:** `matrix` of role against action with words. `layers` or `diagram` with the borders that a request crosses, and what is checked at each.
- **Worth finding:** a check only in the interface, an id from the caller that nobody compares with who is asking, an old way in that the new check does not cover.
- Say what you read and what you tried. A page like this helps an attacker too, so mention that it should stay inside the team.

### `rules`
Code that decides: prices, rankings, permissions, matches, what a machine player does next.

- **Data:** the conditions in the order in which they are asked, with the real values of the settings.
- **Views:** `diagram` with questions as `diamond`, or a `table` with one row for each case and what comes out. `curve` for a score, with the real numbers on the sliders. Run the rules over many inputs and draw what comes out (`chart`, `matrix`), which finds what reading does not.
- **Worth finding:** a case that no rule covers, two rules that both fire, an order that matters and that nobody wrote down, a number typed into the code beside a setting for it.

### `algorithm`
What a calculation really does, step by step or as a picture of its results.

- **Data:** the real code, called by a small script with real settings, over a grid or a range of inputs. If it can't be called, port it, compare a few values with the original, and say on the page that it is a copy.
- **Views:** `steps` on one small example with the values after each step. `field` for a function of two numbers, `curve` for one of one number, `chart` for how results spread. Two inputs side by side, because what stays the same is as interesting as what differs.
- **Worth finding:** a flat place, a jump or an edge in the picture that nobody meant; inputs where it is slow or gives nothing.

### `jobs`
What runs beside the rest: queues, timers, workers, threads, scheduled tasks.

- **Data:** who starts each of them, how often, what they share, and what happens if one fails or runs twice.
- **Views:** `timeline` of a day or of one run. `diagram` from what starts it to what it writes. `table` with rhythm, length, retries and owner.
- **Worth finding:** two that write the same thing, a job that takes longer than its pause, a failure that only a log knows, work that is lost when the process stops.

### `network`
Who decides, what is sent, what each side works out for itself.

- **Views:** `sequence` for one action from the key press to the screens of the others. `table` of what is sent, how often, how big, and who may send it. `diagram` for who owns what. `chart` or `treemap` for bytes per second.
- **Worth finding:** values trusted from the client, things sent all the time that rarely change, state that a late joiner never gets, two sides that work out the same thing differently.

### `interface`
Screens, how to get from one to another, and which action does what.

- **Views:** `diagram` for the flow between screens. `gallery` with pictures of them. `tree` for menus and components. `matrix` of action against device or state with words.
- **Worth finding:** a screen without a way back, a state without a picture (empty, loading, error, offline), one key with two meanings, an action that a keyboard can't reach.

### `settings`
Configuration, feature flags, environment variables: what can be turned, and what it changes.

- **Data:** where each is read, its default in the code, and its value for each environment. Never write a secret on the page; its name is enough.
- **Views:** `matrix` of setting against environment with words. `table` "what you turn, what you see", with the code that reads it.
- **Worth finding:** one that nothing reads any more, a default in the code that contradicts the file, a flag that has been on everywhere for months, one that is missing in one environment.

### `packages`
What it is built on: dependencies, versions, licences.

- **Data:** `scan` lists which packages the code really uses and where. Versions come from the lock file, ages and licences from the package manager.
- **Views:** `table` with version, licence and number of places. `matrix` of package against system. `treemap` for size in a bundle.
- **Worth finding:** one that nothing imports, one used in a single place for something small, two for the same job, a licence that does not fit.

### `pipeline`
Steps that data or a build goes through: CI, releases, data processing, content.

- **Data:** the workflow files, and the times of real runs if you can read them.
- **Views:** `diagram` of the steps with what each hands on. `timeline` of one run. `sankey` for how much is left after each step.
- **Worth finding:** the step that everything waits for, work done twice, a failure that does not stop the rest, a manual step nobody wrote down.

### `performance`
Where the milliseconds, megabytes or money go.

- **Data:** numbers from a profiler, a trace, a bundle or build report, a bill. Don't guess them from the code.
- **Views:** `treemap` for sizes, `timeline` for one request or frame, `chart` with `stack` and the budget as a `line`, `scatter` of cost against how often.
- **Worth finding:** the one part that decides the whole, the same work done in a loop, a slow case that the average hides (`chart` of type `box`).

### `tests`
What is tested, how, and what is not.

- **Data:** after a scan, `code:files` knows which tests name a file. Coverage comes from the tool of the project.
- **Views:** `treemap` by size, coloured by coverage. `table` of what is used most and tested least. `matrix` of behaviour against test.
- **Worth finding:** the busiest code without a test, tests that check nothing, tests that are switched off, tests that went away together with the rule they kept (`git log -S"<name>" --oneline`).

### `history`
How the project grew, and what moves now.

- **Data:** `scan --all` counts commits for each system (`--days`). For more, a script over `git log`.
- **Views:** `chart` of commits or lines per week. `treemap` coloured by commits. `timeline` of releases and big steps.
- **Worth finding:** code that is large, changes often and has no tests; a system that nobody has touched since its author left. One commit that touches many systems counts once for each, so big mixed commits make everything look busy.

### `incident`
What went wrong, in which order, and what would have caught it.

- **Data:** logs, alerts, commits, messages, each with its time and its source. Keep what is known apart from what is assumed.
- **Views:** `timeline` with a row for each system and one for the people. `sequence` or `diagram` of how one failure led to the next. `table` of what would have caught it at each point.
- **Worth finding:** the gap between the first sign and the first alert, the same cause earlier, a fix that covers only this case. Name systems, not people.

### `migration`
From the old to the new: what moves when, what works in between, how to go back.

- **Views:** `progression` of the steps with `needs`, phases as `stages` and the ones that matter as `key`. `beats` with what is different in each phase. `matrix` of part against state (old, both, new). `diagram` before and after, beside each other.
- **Worth finding:** a phase from which nobody can go back, a step that nothing waits for, a part that is on no list, two versions that both write.

## Plans and other subjects

### `roadmap`
What is planned, what depends on what, what is done.

- **Views:** `beats` as a board (`of`, `stage`, `lane`): steps across, areas down, every task in its place, with `"show": "size"` for S, M or L on it (more honest than days). `timeline` with dates and `done`. `progression` for what must come first, coloured by `status`. `scatter` of worth against effort, with names for the `quadrants`.
- **If the order is yours to choose:** first the cheapest thing that answers the riskiest question. Then what others stand on. Then the rest. Give every step its question and what must be true to go on, as `rows` below the board.

### `decision`
Options against each other: libraries, designs, services, features, names, prices.

- **Views:** `matrix` of option against criterion with words or marks, `scatter` of worth against effort, `compare` for a few numbers, `table` with sources. Start with the recommendation in the summary, and say what would change it.
- Give every number its source and its date. Where you could not find one, write that instead of a guess.

### `numbers`
A table, a CSV, measurements, results of an experiment.

- **Data:** look at it before you draw it: how many rows, what is missing, what is far off, what each column counts. Say how many it is from.
- **Views:** a `chart` for the question, `box` or `histogram` for how it spreads, `scatter` for whether two things go together, `table` with everything below. `dials` for what the reader wants to turn.
- **Worth finding:** the one group that carries the average, a value that can't be right, a difference that is smaller than the spread. That two things go together does not say that one causes the other.

### `coverage`
What is finished and what is missing: translations, tests, documentation, screens, support for platforms.

- **Views:** `matrix` of thing against aspect with words or shades. `tiles` for how much is done. `table` of the gaps, the most important first.

### `idea`
Something that exists only as an idea, to see whether it holds together.

- **Soon, then more.** They want to see their idea while it is warm. Build a first page with the parts, how they hang together and what one goes through as a user, show it, and add chapters for the harder questions. If they asked something, its answer comes first.
- **Data:** the user's own words. What you add is a proposal, and invented numbers are examples. If most of the page is yours, say so once at the top and mark what came from them, with a field such as `from`: "you", "me". If only a little is new, mark that with `"planned": "idea"`.
- **Views:** `layers` or `diagram` for the parts and what they give each other. `steps` or `sequence` for one use of it. `loop` for what repeats. `progression` for what has to be there first. `curve` with sliders for the numbers that decide.
- **Worth finding:** a part nothing else needs, questions the idea leaves open. Put these under `check`.

### `picture`
The whole on one drawn picture that is understood before anything is read: a system as a landscape, a journey, a plan, a poster.

- **When:** they ask for a picture, a scheme or an infographic, or the whole has a shape of its own (depth, height, a road, a day, a building). It takes far longer than a ready view and is worth it once per page, at the top. Dozens of equal things are clearer in a `grid` or a `progression`.
- **Backdrop:** the one the subject already has. A road from the click to the parcel, a building with a floor for each layer, an iceberg with what visitors see on top. To scale and with an axis, if numbers belong to it.
- **Order:** from left to right what comes one after the other, and above and below the picture two or three lines that can be compared from column to column, two to five words in each cell.
- **How:** `custom` with `viz.draw` (`viz views custom`); copy from `references/drawing.js`. Whatever has a card is put in with `open`, so that details stay in the cards. Take icons and pictures of the project, then emoji; draw only simple shapes yourself. Draw a piece that comes back several times once, in a file of its own.
- **What is there and what is only meant** gets a sign (`badge` with ✓, or ? in a dashed circle) and a line in the legend that explains it.
- **Look at it** after each part, with `viz picture`: words over busy ground need `halo`, nothing below size 13, nothing touches, no arrow runs over a word.

### `anything`
Any other subject: a process, a history, an organisation, a book, a research question.

- What are the things, how do they hang together, what changes over time, how much of each is there? The answers name the sets and the views.
