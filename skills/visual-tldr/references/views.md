# What a page can show

Read the first part once (`viz views --all`), then look up single views: `viz views diagram steps`.

## How a report is built

A report is a folder with a `report.json`. `build` checks it and writes `report.html`, one page that works offline.

```
{
  "title": "How an order is paid",
  "subtitle": "shop at commit 4f2a91c",           a small line under it: which project, state or source
  "summary": "Two or three sentences with the answer itself.",
  "project": "C:/code/shop",                     the project that code and picture paths start from; leave out without one, or inside its own visual-briefs folder
  "sets":  {"endpoints": "endpoints.csv", "systems": "code:systems"},
  "links": [["cart", "orders"], ["orders", "mail", "tells"]],       more links, if they are not in the sets
  "kinds": {"page": {"label": "Page", "color": "blue"}},            names and colours of the kinds; without it both are chosen
  "fields": {"ms": {"label": "Answers after", "unit": "ms"}},       names and units of the fields
  "linkKinds": {"tells": {"label": "tells", "back": "is told by"}},
  "tiles": [[{"count": "endpoints"}, "endpoints"], [{"max": "ms", "of": "endpoints"}, "ms for the slowest"], ["2 h", "to read it all"]],
  "numbers": {"slow": {"count": "endpoints", "where": {"ms": ">300"}}},       numbers for sentences: "{{slow}} are slow", see there
  "chapters": [{"title": "From the click to the order", "text": "…", "views": [{"view": "steps", …}]}],
  "modules": [{"name": "Payments", "role": "talks to the bank and never keeps a card number", "code": "bank.ts:12-40"}],      after a scan or a diff: what each system does, in your words, and where it shows best; the page says it wherever the system appears
  "check": [{"title": "A refund is not retried", "text": "…", "level": "high", "code": ["refund.ts:40-52"]}],
  "maps": true,                                   the chapters that come by themselves after scan and diff, see there
  "script": "make.py"                             your own script in this folder (or a list of them), if one made its files: `refresh` runs it again
}
```

**A chapter** has a `title`, which is also its name in the menu, a `text` below it, its `views`, and `asked` with the user's own words if one was wanted later. A chapter that `viz add` puts in may also bring `sets`, `links`, `kinds`, `fields` and `check`.

**A set** is a list of things. Every view draws the same things, so describe them once and use them often. A set is a list written in place, a `.json` or `.csv` file in the report folder, a list of several of these, or something the commands found: `code:overview`, `code:modules`, `code:files`, `code:systems` after `scan`; `change:systems`, `change:files`, `change:code`, `change:values`, `change:reach` after `diff`. The ids in `code:files` are `file:` and the path below the folder that all files of the report share (`file:cart/price.ts`). In a list of sources the same `id` twice is one thing: later fields win, `null` takes a field away, and `build` names the numbers that two sources disagree on. So a file written by hand can add words to one that a command wrote. A JSON file may also be `{"things": […], "links": […], "fields": {…}, "kinds": {…}, "linkKinds": {…}}`.

**A thing** has a `name`, and what is known about it: `id` (made from the name otherwise), `kind`, `group`, `icon`, `image`, `text`, `needs`, `unlocks`, `stage`, `parent`, `code`, and any other field under any name (`ms`, `price`, `owner`).
- `icon`: an emoji, or a picture in the project or the report folder. Pictures are shrunk and put into the page.
- `needs` / `unlocks`: ids. They become links of the kind `needs`. `{"id": "keys", "text": "for the tests"}` says more. **One of several is enough:** `"needs": ["wrap", ["card", "invoice"]]` is the first and one of the other two, with words `{"any": ["card", "invoice"], "text": "some way to pay"}`.
- a field can hold a number, a range `[10, 20]`, a word, yes/no, a list, or the id of another thing.
- `planned`: `true`, or a word for how sure it is (`"idea"`, `"decided"`). Such a thing gets a dashed frame in every view, so that nobody takes a plan for something that is there. Where nothing is there yet leave it out, since a mark that everything has says nothing. `"fields": {"planned": {"text": "dashed: my proposal"}}` words the legend.
- Clicking a thing in any view opens its card with everything known about it, so put details into fields rather than into the drawing.
- `fields` say how a field is written: `label`, `unit`, `text` (what it means, shown when pointing at it), `"signed": true` (+5). `false` instead of all that keeps a field out of the cards. `values` gives the order of a field's words, and colours if you want: `"status": {"values": {"done": "green", "in work": "blue", "open": "gray"}}`. Cards show the fields in the order in which they stand here.
- `kinds` keep their order in every view. Colours: `blue orange aqua yellow magenta green violet red`, and `gray` for what stands back. There are no more than these eight, so make at most eight kinds.
- `linkKinds`: `label` is said of the first thing (orders *tells* mail), `back` of the second (mail *is told by* orders). If a field already names the other thing, or a list of them, it makes the links: `"owner": {"label": "Owned by", "back": "Owns", "field": "team"}`.

**Code** is given as `"code": "cart.ts:40-52"` or a list of such places, on things, steps, nodes, edges, checks and links. Give as much of the path as makes it unique. The page shows these lines when the reader clicks. `build` stops if a place does not exist, and says later on when the code there has changed. So whatever you claim about the code gets its place.

**Tiles** (`tiles`, above the first chapter, or as a view) are big numbers with a label: `[value, label]`, or `{"value": 74, "unit": "%", "label": "…", "text": "a line below"}`. A number typed by hand is wrong after the next `refresh`, so let the page work it out: `{"count": "endpoints"}`, or `sum`, `mean`, `min`, `max` of a field (`{"max": "ms", "of": "endpoints"}`), each with `where` if only some of them count. After a scan or a diff the page has tiles by itself; yours take their place.

**Checks** (`check`) are what you found. The page writes the `level` in words: `high` (important), `mid` (worth fixing), `low` (minor), `ask` (a question, for what may be meant so), `test` (still to be tried in the running program), `ok` (checked and fine: what one would have worried about, and why there is no need to). `how` says in a few words how you know it, where that matters: "read in the code, not seen happening".

**Texts** can hold `**bold**`, `` `code` ``, lists with `- `, `[[cart]]` or `[[cart|the cart]]`, which links to a thing, and `[the postmortem](https://…)`, which links to the web. The `subtitle` is the place for the source of a page. Don't name colours in them: the page is dark or light, as the reader's computer is.

**Numbers in sentences** go out of date like those in tiles, so let the tool fill them in, in any text or title: `{{checkout.ms}}` is that field of that thing with its unit, and `{{slow}}` one of the report's `numbers`. In the texts of a thing `{{ms}}` alone is its own. What nothing fills stays as it is. The `numbers` are worked out like tiles (with a `unit` if you like), typed, or read from a JSON file that a script wrote: `"numbers": {"trace": "trace.json"}` makes `{{trace.total}}`. After `refresh` such a sentence is still true. A typed "3 endpoints" is not, and nothing warns you, because short numbers can't be told from others.

**Ready views:** a script of yours may write a view, or a list of them, into a JSON file. A chapter takes it by its name: `"views": ["latency.json", {"view": "grid", …}]`. That is the way to go for views with computed numbers in them.

**Every view** takes `title`, `text` (a line under the title: what to see in it), `note` (a line below), `height` in pixels, and `width`: `"half"`, `"third"` or `"two-thirds"` puts views beside each other. A chart without a `height` of its own grows to the line where a taller neighbour ends.

**Sliders above any view:** `"dials": [{"name": "Servers", "at": [1, 2, 4], "now": 2}]`, with buttons where `at` holds words. `cases` has what is different at each position: `[{"at": 1, "series": […]}, {"at": 2}, {"at": 4, "series": […], "text": "…"}]`. With two dials `at` is a list of two, and every combination needs its case, so let a script write them. Scales stay the same while the reader turns, and a line chart shows dotted how it was at the start. What one formula can say is simpler with `curve`.

**Views of things** choose them with `of` (a set, or a list of sets), `ids`, `where` (`{"method": "GET", "ms": ">50", "system": ["cart", "orders"], "errors": true, "stage": "!clean"}`; `true` is any value, also 0, and `false` none), and `top` with `by` (`"top": 10, "by": "calls"`). `color` names the field that colours them (the kind otherwise; numbers become light to dark). Only links between things that are both in the view are drawn; `links` limits them to some kinds (`"links": "needs"`) or switches them off (`false`). Where a view shows fields, `needs`, `unlocks` and the names of link kinds work too and show the linked things.

## Things and how they relate

### `diagram`
Boxes and arrows, laid out without crossings where possible: how parts work together, states and transitions, decisions.

```json
{"view": "diagram", "title": "What can become of an order", "nodes": [{"id": "go", "shape": "start"}, {"id": "placed", "name": "Placed", "text": "stock is held for 15 min"}, {"id": "ok", "name": "Paid in time?", "shape": "diamond"}, {"id": "packed", "name": "Packed", "group": "house"}, {"id": "sent", "name": "Sent", "text": "the customer gets a mail", "group": "house"}, {"id": "back", "name": "Sent back"}, {"id": "gone", "name": "Cancelled", "shape": "end"}], "edges": [["go", "placed"], ["placed", "ok"], ["ok", "packed", "yes"], ["ok", "gone", "no"], ["packed", "sent", "label printed"], {"from": "sent", "to": "back", "text": "within 30 days"}, {"from": "back", "to": "gone", "text": "money returned", "dash": true}], "groups": [{"id": "house", "name": "In the warehouse"}]}
```
```json
{"view": "diagram", "of": "systems", "where": {"group": ["Rules", "Core"]}, "title": "What carries the shop", "show": "files", "direction": "down"}
```
- `nodes`: ids of things, or `{id, name, text, icon, kind, shape, group, code}`. `shape`: `box`, `round`, `pill`, `diamond` (a question), `start` and `end` (a dot, or a pill if it has a `name`), `store` (data), `note`.
- List the nodes in the order of the flow. Where arrows run in a circle, the one against that order is drawn as the way back.
- `edges`: `[from, to, "words"]` or `{from, to, text, code, color, dash, both}`. A box or an arrow with `code` opens it when clicked.
- `groups`: frames around nodes; `{"id", "name", "parent"}` puts one into another. `direction`: leave it out, and the page turns the drawing the way that fits; `right` or `down` only if you have seen that one is better.
- With `of` it draws the things of a set and their links; `show` puts fields into the boxes. The `text` of a node that is a thing stands on its card, and in the box only with `"show": "text"`. Up to about 25 boxes stay readable, so split what is bigger. Ten are better than twenty, and a box needs no more than eight words.

### `cloud`
Dots that pull what they are linked with close, like the graph of a notes app: many things and many links at once.

```json
{"view": "cloud", "of": "systems", "title": "Who leans on whom", "group": "group", "color": "group", "size": "files", "arrows": true}
```
- `group`: a field; its members form an island. `size`: a number field (the number of links otherwise).
- `labels`: `all`, `none`, or as many as fit. `focus` with `depth`: start with one thing and what lies up to that many steps away.
- Good from about 15 to 800 things. With few links use a grid, with a clear order a progression or a diagram.

### `matrix`
A heatmap of two lists: who uses whom, role against right, service against region, feature against platform.

```json
{"view": "matrix", "of": "systems", "title": "How strongly systems use each other", "links": "uses", "sort": "alike", "rowLabel": "who uses", "columnLabel": "what is used"}
```
```json
{"view": "matrix", "title": "Who may do what", "rows": ["Visitor", "Customer", "Support", "Admin"], "columns": ["read prices", "order", "see all orders", "change prices"], "values": [["yes", "no", "no", "no"], ["yes", "yes", "own only", "no"], ["yes", "for others", "yes", "no"], ["yes", "yes", "yes", "yes"]], "scale": "words", "colors": {"yes": "green", "no": "gray"}}
```
- From links: `of`, or `rows` and `columns` as lists of ids or `{"of": "systems"}`; the cell is the link's `n`.
- From fields: `{"of": "endpoints", "row": "system", "column": "method", "value": "calls", "merge": "sum"}`, one thing per cell; `merge` is `sum`, `mean`, `max`, `min` or `count`.
- `scale`: `more` (light to dark), `sides` (two colours around `center`), `words` (cells are words; the same word has the same colour in every matrix of the page, and `colors` chooses them). `unit`, `totals`, `max` (the value with the full colour), `sort`: `given`, `total`, `alike`, or `false` for no buttons. Labels that count up or down (hours, sizes, prices) always keep their order. Differences are `sides` around 0 and get their sign: `[[-33, 12], [26, -23]]`.

### `tree`
What is part of what, folding open and shut: folders, menus, components, categories, a call tree.

```json
{"view": "tree", "of": "systems", "title": "What is part of what", "show": "files", "links": false}
```
- `parent`: the field with the id of the parent (`parent` otherwise); without such a field the links make the tree. `open`: how many levels are unfolded.

### `progression`
What has to come before what, from the start on the left to the end on the right: a plan, a migration, build steps, prerequisites, unlocks, tech trees.

```json
{"view": "progression", "of": "tasks", "title": "From one provider to the other", "stages": [{"id": "prepare", "name": "Prepare", "text": "nothing changes for customers"}, {"id": "build", "name": "Build"}, {"id": "switch", "name": "Switch over"}, {"id": "clean", "name": "Clean up", "text": "the end"}], "lane": "area", "key": ["wrap", "adapter", "five", "all"], "show": "size", "sum": "days", "color": "status"}
```
- `stages`: the columns in order; each thing says its own in the field `stage` (`"stage": "quarter"` reads another field). A thing without one is placed by what it needs. Without `stages` the columns are the steps of the longest chain.
- `lane`: the field that makes the rows (the kind otherwise, `false` for none); `lanes` gives their order and names.
- **Only `needs` are locks.** Links of any other kind (`helps`, `makes easier`) are drawn dotted, and nothing waits for them. If the set has no `needs` at all, every link counts as one. Alternatives (`["card", "invoice"]` in `needs`) meet in a mark "or".
- `key`: the ids that matter most (or a test, `{"status": "core"}`), outlined and shown alone on demand. Mark them; it is what makes a big plan readable.
- `show`: a field or two under each name. `sum`: a number to add up over everything needed before, on the cheapest way where there is a choice.
- `sort`: a field that orders each stack (`days`, `-days`); otherwise what is linked stands close together. More than five things in a stack that need and open nothing share one box; `fold` is another number for that, or `false`.
- Pointing at a card lights its whole way. Links form no circles; if a loop is real, draw it with `diagram` or `loop`.
- What fits: about seven columns beside each other. A chain of `needs` inside one stage takes a column for each step, and a stack of more than seven cards (four, with three lanes or more) spreads over two. So leave to a `grid` what neither needs nor opens anything.

### `grid`
One card per thing in groups, with icon, key numbers and text: services, screens, features, settings, products, items of a game.

```json
{"view": "grid", "of": "items", "title": "Everything you can carry", "badge": "price", "show": ["weight", "needs"], "bars": "damage"}
```
- `group`: the field that makes the groups (`group` or the kind otherwise; `false` for none). `groups`: their order, as names or `{"id": "tool", "name": "Tools", "text": "…"}`; kinds stand in the order of `kinds` otherwise.
- `badge`: the one field in the corner. `show`: fields as lines. `bars`: number fields as small bars.
- `sort`: a field (`-price` for the highest first); without it they stand as in the set. `size`: `small` (icon and name), `card`, `wide` (room for text).
- Pointing at a card lights up what it needs and what needs it.

### `table`
Rows and columns that sort when clicked, with bars and shading inside the cells.

```json
{"view": "table", "of": "endpoints", "title": "Every endpoint", "columns": ["name", "system", "calls", "ms", "errors", "login"], "sort": "-calls", "bars": "calls", "heat": "ms", "total": ["calls"]}
```
```json
{"view": "table", "title": "What happens if something is missing", "columns": ["Case", "Before", "Now"], "rows": [["The card is declined", "a blank page", "the cart stays, with a reason"], ["[[stock|Stock]] runs out while paying", "sold twice", "money returned within a minute"]]}
```
- Things: `columns` are fields, `code` for the places in the code; `group` makes sections, in the order of `groups`; `limit` rows are shown first. `total`: `true` adds up every column of numbers.
- Free text: `rows` are lists of cells, or `{"cells": ["Night", "…"], "code": "jobs.ts:12"}`. A cell that names a thing becomes a link to it.

### `scatter`
Two numbers against each other, one dot or icon per thing: how often against how slow, effort against worth, outliers.

```json
{"view": "scatter", "of": "endpoints", "title": "Where a faster answer pays", "x": "calls", "y": "ms", "size": "errors", "log": true, "color": "system", "quadrants": ["slow, but rare", "slow and busy", "", "fast and busy"]}
```
- `size`: a third number as the size of the dot. `log`: `x`, `y` or `true` where values double rather than add up.
- `line`: `true` for the trend, or points `[[0, 0], [100, 50]]` for the line it should follow.
- `quadrants`: names of the four corners, from top left to bottom right.

### `compare`
A few things side by side over several numbers, as radar and bars; the reader can swap them.

```json
{"view": "compare", "of": "providers", "title": "Which provider is good at what", "fields": ["fee", "countries", "methods", "payout"], "start": ["north", "grid", "harbor"]}
```
- `fields`: the numbers. `start`: which ones to show first, up to six.

## Shares and places

### `treemap`
Sizes as areas, in groups: where the lines, megabytes, money or minutes go.

```json
{"view": "treemap", "of": "systems", "title": "Where the code is, and where it moves", "size": "lines", "group": "group", "color": "changes"}
```
- `shape`: `blocks`, `circles` or `rings`; the reader can switch. `color`: a second field; a number becomes light to dark.

### `sankey`
How much flows from where to where: visitors through a funnel, requests through services, earning and spending.

```json
{"view": "sankey", "title": "What becomes of 10,000 visitors", "unit": "visitors", "flows": [["Search engine", "Shop", 6100], ["Mail", "Shop", 2400], ["Direct", "Shop", 1500], ["Shop", "Left again", 8200], ["Shop", "Cart", 1800], ["Cart", "Paid", 940], ["Cart", "Given up", 860]]}
```
- Flows run one way. What returns to its start needs a second name, or a `loop`.

### `field`
A sampled grid drawn as a heatmap, several layers over the same area: height, load by hour, noise, density, a function of two numbers.

```json
{"view": "field", "title": "One island, two layers", "extent": [0, 0, 960, 640], "unit": "m", "layers": [{"name": "Height", "file": "height.json", "scale": "earth", "unit": "m", "relief": true}, {"name": "Ground", "file": "ground.json", "legend": {"0": "Sea", "1": "Beach", "2": "Forest", "3": "Rock"}}]}
```
- A layer has `values` (rows of numbers, top row first) or a `file`: `.json`, `.csv`, or a grey picture. 50 to 300 samples a side are plenty.
- `scale`: light to dark otherwise, `earth` (sea to snow, with `sea` as the level), `depth` (shallow to deep water), `heat`, `grey`, `sides` (around `center`); `"reverse": true` turns it round. `legend`: names for whole numbers, for kinds of ground. `unit`, `text`.
- `relief`: shading by slope, `true` or a strength (0.24 is usual). Give values with two decimals then, or their steps show as rings. `contours`: `true` or a list of levels.
- `extent`: left, top, right, bottom in units of the subject. Where y grows upwards, the top is the larger number: `[-500, 500, 500, -500]`.
- Several layers: the reader switches between them, or sees them `"side": true` by side from the start. `"same": true` gives all layers of one unit the same colours for the same value, which a comparison needs; `from` and `to` in a layer set the ends of its colours by hand.
- Sample the real code on a grid of points; a redrawn guess teaches the wrong thing.

### `map`
Points, areas and paths in a place, on a picture or on a plain grid: rooms, sites, a circuit board, levels, routes.

```json
{"view": "map", "title": "The way across the island", "image": "island.svg", "extent": [0, 0, 400, 260], "unit": "m", "points": [{"id": "camp", "name": "Camp", "x": 90, "y": 150, "icon": "⛺", "kind": "place"}, {"id": "wreck", "name": "Wreck", "x": 325, "y": 175, "icon": "🚢", "kind": "place"}, {"id": "lantern", "x": 240, "y": 90}, {"name": "The ridge", "x": 268, "y": 62, "r": 0}], "areas": [{"name": "Swamp", "x": 190, "y": 150, "r": 26, "color": "red"}, {"name": "Heard from here", "x": 190, "y": 150, "r": 58, "color": "red", "dash": true, "label": false}], "paths": [{"name": "first trip", "points": [[90, 150], [150, 120], [230, 175], [325, 175]]}]}
```
- Points are things: `"of": "places", "where": {"kind": "island"}` takes all of a set, with the `x`, `y` (and `r`) they have as fields. Or give them in place, also beside `of`. `r` draws a circle of that size, `"r": 0` only the name. Icons that would cover each other move apart, with a line to the real place.
- `labels`: `false` leaves the names to pointing, a list of ids, names or kinds writes only those; `"label": false` on a point does the same for one.
- `ground`: a sampled layer as in `field` (a file, or `{"file": "height.json", "scale": "depth", "relief": true, "unit": "m"}`) under everything else; pointing tells its value. It needs `extent`, like an `image`.
- `areas`: `{name, x, y, r}`, `{name, x, y, w, h}` or `{name, points}`, with `kind` or `color`, `text`, `code`, `dash` for a border that is only roughly so, and `label` for another word on the map than the name (`false` for none). `paths`: `{name, points, dash, straight}`.
- `heat`: `[[x, y], …]` or `{"points": […], "radius": 20, "name": "Visits"}`. `flip`: y grows upwards (with an `extent`, write its top larger than its bottom instead). `"axes": false`: no grid with numbers behind it.

### `gallery`
Pictures with captions, or before and after with a slider: screenshots, designs, renderings.

```json
{"view": "gallery", "title": "The new checkout", "images": [{"name": "Checkout page", "before": "before.svg", "after": "after.svg"}, {"name": "The island", "image": "island.svg", "text": "Drawn by hand"}]}
```
- With `of`, the things that have an `image`. `size`: `small` or `large`.

## How something runs

### `steps`
Numbered steps in words, each with its code or a picture. The plainest way to explain how something works.

```json
{"view": "steps", "title": "From the click to the parcel", "steps": [{"title": "The cart is checked again", "text": "[[checkout]] reads every price anew, because a cart may be **days old**."}, {"title": "The stock is held", "text": "For 15 minutes nobody else can buy these pieces."}, "The bank answers, usually within half a second."]}
```
- On a wide page the code and the picture of a step stand beside its words. At `"width": "half"` the steps stand well beside the picture they explain. `start`: the first number, if another view between them interrupts the steps.

### `sequence`
Who tells whom what, from top to bottom: browser and server, services, threads, one frame.

```json
{"view": "sequence", "title": "Paying", "lanes": ["Browser", "Shop", "Provider", "Database"], "arrows": [["Browser", "Shop", "POST /payments"], ["Shop", "Shop", "reads the prices again"], ["Shop", "Provider", "charge(41.70)"], {"from": "Provider", "to": "Shop", "text": "ok, id 88f2", "dash": true}, {"from": "Shop", "to": "Database", "text": "order is paid"}, {"from": "Shop", "to": "Browser", "text": "thank you", "dash": true}, {"group": "If the card is declined"}, {"from": "Provider", "to": "Shop", "text": "declined", "dash": true}, {"from": "Shop", "to": "Browser", "text": "the cart, with the reason", "dash": true}]}
```
- An arrow from a lane to itself is something it does alone. `dash` is an answer. `{"group": "…"}` starts a new part. `code` on an arrow opens it.

### `layers`
Levels that stand on each other, each with its parts: architecture, a protocol, who may know whom.

```json
{"view": "layers", "title": "What stands on what", "layers": [{"name": "Pages", "text": "show, never decide", "items": ["storefront", "search", "checkout"]}, {"name": "Rules", "text": "decide what happens", "items": ["catalog", "orders", "payments"]}, {"name": "Core", "text": "knows nobody above", "items": ["users", "mail", "database"]}]}
```

### `loop`
Circles that repeat, small to large: a release cycle, a feedback loop, a cache that fills itself, the core loop of a game.

```json
{"view": "loop", "title": "How the shop gets better", "loops": [{"name": "Each day", "steps": [{"name": "Branch", "icon": "🌱"}, {"name": "Review", "icon": "👀"}, {"name": "Merge", "icon": "✅"}]}, {"name": "Each month", "text": "decides what the days are for", "steps": ["Look at the numbers", "Talk to customers", "Choose one thing", "Ship it"]}]}
```

### `timeline`
Bars along time: a trace of one request, an outage, a roadmap, what overlaps.

```json
{"view": "timeline", "title": "One slow checkout", "unit": "ms", "rows": [{"name": "Shop", "bars": [{"name": "prices", "from": 0, "to": 90}, {"name": "waits", "from": 90, "to": 610}, {"name": "saves", "from": 610, "to": 700}]}, {"name": "Provider", "kind": "outside", "bars": [{"name": "charge", "from": 110, "to": 590}]}, {"name": "Database", "bars": [{"from": 20, "to": 80}, {"from": 620, "to": 690}]}], "marks": [{"at": 500, "name": "visitors start to leave"}]}
```
- Times are numbers with a `unit`, or dates (`2027-03`, `2027-03-15` or `2027-03-15 18:30`). `kind` colours a row or bar. `done: false` is pale. Marks can also stand in a row.

### `beats`
Stages across, aspects down: what is new where. A plan on a board, the chapters of a course, a level plan, with a line above for effort or tension.

```json
{"view": "beats", "of": "tasks", "title": "The whole move on one board", "stage": "stage", "lane": "area", "stages": [{"id": "prepare", "name": "Prepare"}, {"id": "build", "name": "Build"}, {"id": "switch", "name": "Switch over"}, {"id": "clean", "name": "Clean up"}], "show": "size", "curve": "days", "curveName": "Days of work"}
```
```json
{"view": "beats", "title": "What each step changes", "stages": [{"name": "Today", "text": "one provider"}, {"name": "Both", "text": "three weeks"}, {"name": "New one", "text": "from March"}], "curveName": "Risk", "curve": [1, 6, 2], "rows": [{"name": "Who pays where", "cells": ["everybody at the old one", "5%, then all", "everybody at the new one"]}, {"name": "Can go back", "cells": ["no need", "within a minute", "="]}, {"name": "Watched", "cells": [null, ["declined cards", "refunds"], ["refunds"]]}]}
```
- Cells hold ids of things or words, `"="` for "as before", `null` for nothing. Where things come back in later stages, the first time is outlined (`"new": false` switches that off).
- **As a board** it sorts the things of a set itself: `of`, with `stage` for the field that goes across (`stage` if it has this name) and `lane` for the one that goes down (the kind otherwise). `stages` and `lanes` give order, names and a `text`; `curve` can be `"count"` or a number field to add up, `show` a field that stands small on every chip. `rows` of your own follow below.

## Numbers

### `tiles`
A few big numbers with a label.

```json
{"view": "tiles", "tiles": [{"value": {"count": "endpoints"}, "label": "endpoints"}, {"value": {"count": "endpoints", "where": {"login": "yes"}}, "label": "need a login"}, {"value": "620 ms", "label": "to check out", "text": "most of it is the bank"}]}
```
- Each is an object, or in short `[14, "systems"]`. `value` can be worked out from a set, as above.

### `chart`
Bars, lines, areas, pie, histogram, box or radar, from things or from given numbers; or any ECharts option.

```json
{"view": "chart", "of": "endpoints", "title": "Calls a day", "type": "bar", "x": "system", "y": "calls", "split": "method", "width": "two-thirds"}
```
```json
{"view": "chart", "title": "How big the systems are", "of": "systems", "type": "histogram", "x": "lines", "width": "third"}
```
```json
{"view": "chart", "title": "Answers within 200 ms", "type": "line", "x": ["Mon", "Tue", "Wed", "Thu", "Fri"], "series": [{"name": "Before the cache", "values": [81, 79, 74, 70, 62]}, {"name": "With the cache", "values": [96, 95, 95, 94, 93]}], "unit": "%", "width": "half"}
```
```json
{"view": "chart", "title": "Waiting time over a day", "type": "line", "x": ["6:00", "12:00", "18:00", "24:00"], "unit": "ms", "width": "half", "series": [{"name": "Checkout", "values": [120, 310, 640, 180]}], "dials": [{"name": "Servers", "at": [1, 2, 4], "now": 2}], "cases": [{"at": 1, "series": [{"name": "Checkout", "values": [150, 700, 2100, 300]}]}, {"at": 2}, {"at": 4, "series": [{"name": "Checkout", "values": [110, 170, 210, 130]}]}]}
```
```json
{"view": "chart", "title": "An option of the library itself", "width": "half", "option": {"xAxis": {"type": "category", "data": ["Mon", "Tue", "Wed", "Thu"]}, "yAxis": {"type": "value"}, "series": [{"type": "candlestick", "data": [[20, 34, 10, 38], [40, 35, 30, 50], [31, 38, 33, 44], [38, 15, 5, 42]]}]}}
```
- From things: `x` is a field (the name otherwise), `y` a number field, a list of them, or left out to count. `split` parts each bar by a field. `merge`: `sum`, `mean`, `max`, `min`, `count`.
- Given: `x` with the labels and `series` with `name` and `values`, and `color` or `kind` if a line belongs to something that has a colour elsewhere on the page. A series keeps its colour by its name in every chart and curve.
- Lines whose values all lie far from zero are drawn close up, and the page says so; `"zero": true` keeps the zero in. Bars always start at zero.
- A click on a bar that stands for one thing opens its card.
- `stack` (`true`, or `"share"` for 100%), `horizontal`, `sort` (biggest first), `unit`, `log`, `line` (a number or `{"at": 50, "name": "goal"}`), `bins`.
- `histogram` and `box` show how one number spreads: `x` is the number for a histogram; `x` the group and `y` the number for boxes.

### `curve`
Formulas with sliders: retries, growing costs, scores, falloff, easing. The reader sees what each number does.

```json
{"view": "curve", "title": "How long a client waits between tries", "x": {"id": "attempt", "name": "Attempt", "from": 0, "to": 10, "step": 1}, "params": {"base": {"value": 0.5, "from": 0.1, "to": 3}, "factor": {"value": 2, "from": 1, "to": 3, "step": 0.1}, "cap": {"value": 30, "from": 5, "to": 120}}, "lines": [{"id": "wait", "name": "This wait", "formula": "min(cap, base * factor ^ attempt)"}, {"name": "All waits so far", "formula": "wait", "sum": true}], "points": [{"x": 5, "y": 16, "name": "the last try today"}], "unit": "s"}
```
- `formula`: `+ - * / ^ %`, comparisons, `a ? b : c`, `min max clamp lerp step smoothstep floor ceil round sqrt log exp pow abs sin cos sigmoid`, the axis, the params, and lines above by their `id`.
- A line can have `points` instead of a formula. `sum` adds it up, `dash` draws it dashed, `hidden` computes it only for other lines. `marks`: `{"x": 5, "name": "…"}` or `{"y": 100, "name": "…"}`. `y` names the value axis, `log` makes it logarithmic. A long formula is folded away under the picture; `"formulas": true` shows it, `false` leaves all of them out.
- `points` are single values to compare with, best the ones the program has now: if the real number does not lie on the line, the formula is wrong.

### `odds`
Chances from weights: traffic splits, samplers, spawns, loot tables. Shows percent, the chance after many tries, and the average worth.

```json
{"view": "odds", "title": "What lies in a chest", "unit": "coins", "tries": 5, "cost": 40, "along": {"name": "Depth", "at": [0, 50, 100], "unit": "m"}, "tables": [{"name": "Wooden chest", "entries": [{"id": "coconut", "weight": [60, 40, 10], "value": 3}, {"id": "rope", "weight": [30, 35, 25], "value": 15}, {"id": "crystal", "weight": [5, 15, 40], "value": 140}, {"id": "gold", "weight": [0, 6, 25], "value": 220}]}]}
```
- `weight`: a number, or one per point of `along` (depth, level, load). `value`: what it is worth. `entries` without `tables` for a single one.
- `cost`: what one try costs, for all or in one table. The page then says what a try gains or loses.

## Words, code and your own drawings

### `text`
A paragraph between two views.

```json
{"view": "text", "text": "[[payments|Payments]] and [[orders]] use each other, so neither can be tested alone."}
```

### `code`
A piece of the real code in the page, with notes under chosen lines.

```json
{"view": "code", "title": "The check before anything is paid", "code": "cart.ts:1-14", "lines": [[9, "the price is read again here, so an old cart can't buy at an old price"]]}
```
- Use it for the ten lines that carry the idea. For everything else a `code` place on a step is enough. More than about 40 lines scroll in a window, so two short pieces are better than a long one.

### `diff`
The changed lines of a file, or only those in a range, with notes under chosen lines. Needs `diff` first.

```json
{"view": "diff", "title": "The new price check", "code": "cart.ts:5-14", "lines": [[9, "the price is read again here, so an old cart can't buy at an old price"]]}
```
- `files` instead of `code` shows all changed lines of these files: `"files": ["cart.ts", "price.ts"]`. Line numbers are those of the newer version.
- A range shows two lines more on each side and nothing else of the file. `build` stops if nothing changed there, or if a note's line is not among the lines shown.

### `svg`
A drawing of your own, where no view fits: a cross-section, a layout, a picture of an idea.

```json
{"view": "svg", "title": "Three places an answer can come from", "text": "On each arrow: how many requests go on to the next place.", "svg": "<svg viewBox='0 0 520 120' width='620'><g fill='var(--chip)' stroke='var(--line)'><rect x='1' y='30' width='130' height='56' rx='8'/><rect x='195' y='30' width='130' height='56' rx='8'/><rect x='389' y='30' width='130' height='56' rx='8'/></g><g text-anchor='middle'><text x='66' y='63'>browser, 0 ms</text><text x='260' y='63'>cache, 4 ms</text><text x='454' y='63'>database, 90 ms</text></g><g stroke='var(--s1)' stroke-width='2'><path d='M133 58H193'/><path d='M327 58H387'/></g><g text-anchor='middle' fill='var(--ink-2)'><text x='163' y='48'>38%</text><text x='357' y='48'>7%</text></g></svg>"}
```
- Colours of the page: `var(--s1)` to `var(--s8)`, `--ink`, `--ink-2`, `--line`, `--axis`, `--surface`, `--chip`. They follow light and dark. `file` reads an `.svg` from the report folder.

### `custom`
A script of your own: something interactive that no view offers, or a whole drawn by hand.

```json
{"view": "custom", "title": "How much of it is tested", "script": "badge.js", "data": [{"name": "Rules", "done": 92}, {"name": "Pages", "done": 61}, {"name": "Admin", "done": 18}]}
```
```json
{"view": "custom", "title": "What the visitor sees, and what carries it", "text": "The depth is to scale. Click anything to read more.", "script": "drawing.js"}
```
- The file gets `root` (the element to fill), `data` with its `{{numbers}}` filled in, and `viz` with
  - `h('div', {class: 'hint', onclick: act}, 'text', child)` and the same as `s('rect', {…})` for SVG; `slot(1…8)` for the colours, `ramp(0…1)`, `sides(-1…1)`, `inkOn(colour)`; `num(1200)`, `say(value, field)`
  - `slider(name, from, to, step, now, x => …, x => 'as text')`, `pickOne({a: 'First', b: 'Second'}, 'a', key => …)`, `choose(name, options, now, key => …)`, to be put in with `viz.tools(…)`; `viz.legend(…)` for a line below
  - `things` (a Map by id), `links`, and `ids`: those that `of`, `where` and `top` of this view choose. `openThing(id)`, `chip(thing)`, `pic(thing)`
  - `hover(node, () => [title, line])`, `press(node, act)`; `inline('**bold** and [[cart]]')` for one line of text, `words(text)` for paragraphs
  - `refs(thing.places)`: links to its code, `openCode(place)`: opens it. The page only holds files that some `code` in the report names, so give the thing its `code` there
  - `width`, `height(wanted)`, `redraw()`, and `state`, an object that outlives a redraw.
- Buttons get the class `plain`, a row of buttons of which one is chosen `pick`, small grey text `hint`. Begin the names of your own classes with a word of yours (`cart-row`), since the page has short ones like `item` and `key` itself.
- **To draw by hand,** `viz.draw` has what a picture needs; `references/drawing.js` in this skill uses nearly all of it in 35 lines, so copy from there. A point is `[x, y]`, a colour `var(--s1)` or `#rrggbb`.
  - `scene(1200, 600)` puts an empty drawing into the page, as wide as the view. `pic.add(…)` puts in what the others give, single or in lists, the later ones on top.
  - `text(x, y, 'words, some **bold**', {size, width, at: 'middle', from: 'top', color, weight, halo: true})` breaks lines at `width`; `at` is start, middle or end, `from` top, middle or base. It tells its size as `.w` and `.h`, and so do `plate`, `pill` and `bubble`.
  - `open('cart', node, …)`: a click opens the card of that thing. `icon('cart', x, y, size)`, also with an emoji. `plate('cart', x, y, width, {note})`: a box with picture and name.
  - `pill(x, y, 'words', {color, hollow})`, `badge(3, x, y, {color, hollow: 'dashed'})` for numbers and signs such as ✓, `bubble(x, y, 'a remark', {tail: 'left', width})` with the end of its tail at this point, `arrow([[x, y], [x, y]], {bend, color, width, dash, both, text})`, with corners if there are more points.
  - `land([[x, y], …], bottom, {fill})` is everything below a line, `line([[x, y], …], {round, dash})`, `axis(x, [0, 100, 200], m => y, 'm')`. `fade(['#9fd0ea', '#e9f6fb'], {across, round})` goes into `fill`, `cut(shape)` into `clip-path`.
- `script` can be a list of files, first the one with the pieces that several drawings use.
- `libs`: `d3`, `echarts` or `elk`. If you only want a slider in front of drawings that exist, `dials` do that without a script.

## Chapters that come by themselves

After `scan` or `diff` the page adds chapters made from what was found, around yours. Name one of their views in a chapter of your own to have it there instead. `"maps": false` leaves all of them out, `"maps": ["Connections"]` keeps only those chapters, and an object says more, with the titles of chapters and of views: `only` keeps these, `without` leaves these out, `texts` puts your words under them. `"maps": {"without": ["Files", "Every file as a cloud"], "texts": {"Where trouble is likely": "The parser changes every week and has the longest functions."}}`. A sentence of your own under a map is worth more than the general one, so write some where you see something.

- **After a scan,** behind your first chapter: *The systems* (or *The parts*) with *The big picture*. At the end: *Worth a look*, *Connections* (*Who uses whom*, *Every file as a cloud*, *How strongly they lean on each other*), *Ways in and out*, *Sizes and changes* (*Its files*, *In the whole project*, *Where trouble is likely*), *Files* (*Every file*, *Recent commits*).
- **After a diff,** behind your first chapter: *What it touches* (*The systems*, *What the change reaches*). At the end: *Worth a look*, *Where to look first*, *Changed values*, *Changed pictures*, *Changed code*, *Changed tests*, *All changed files*, *The commits in it*.

**The big picture** is `{"view": "diagram", "of": "code:overview", "show": ["what", "text"]}`: a box for every system, an arrow to what it uses, in red where two use each other. Of many systems, sisters that nobody uses share one box. Of more than 24 links the weakest are left out, which the page says; `"links": "uses"` draws them all. The words in the boxes come from the README or the package of each system, or better, from `modules` in your report.

### `code-modules`
After a scan: the parts of the report with their role, size and most important files.

### `code-map`
After a scan: who uses it, how its parts or files use each other, and what it uses, with the code behind each arrow.
- `level`: `modules` or `files` to start with.

### `code-ways`
After a scan: where it starts, what others take from it, which packages it brings in, and which tests name it.

### `code-findings`
After a scan: what looks wrong in the code, found by a script.
- `kinds`: `mutual` (two parts use each other), `circle` (files that need each other in a ring), `heavy` (long or branchy functions), `unused`, `testonly` (only tests use it), `left` (TODO, FIXME and the like).

### `code-commits`
After a scan: the last commits that touched it, and which of them the marked lines are from.

### `change-first`
After a diff: changed code in the order in which a mistake would cost most: used in many places, long, full of branches, or without a test that names it.

### `change-values`
After a diff: settings, versions and numbers before and after, from JSON, YAML, TOML, `.env`, project files, Godot and Unity files. In a view of your own, `"of": "change:values"` has the fields `field`, `before`, `after` and `difference`: `{"view": "chart", "of": "change:values", "where": {"field": "timeout"}, "x": "name", "y": "difference"}`.

### `change-members`
After a diff: changed types and functions that are new, gone or different, with the old and the new signature and who uses them.

### `change-tests`
After a diff: which tests are new, gone or changed.

### `change-pictures`
After a diff: changed pictures, before and after.

### `change-files`
After a diff: all changed files by system, with what happened and their lines; a click opens the difference.

### `change-findings`
After a diff: what often goes wrong and a list of files does not show, such as code that still names something removed, a test that was switched off, a swallowed error, conflict marks, debug output, a key in a file.

### `check`
The points under `check` in the report: what the reader should look at, with the code.
