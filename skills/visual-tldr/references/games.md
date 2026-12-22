# What a game contains, and how a player gets through it

The reader is someone who makes the game. They know it, but they can't hold ninety items and every unlock in their head at once. After two minutes with the page they should see the whole, and have noticed something they did not know. The same way of looking helps with a course, a card game, a board game or a loyalty programme.

## 1. The content

Take the values from where the game reads them. For a Unity project `viz unity` lists, exports and draws them: see `unity.md`. For Godot, Unreal exports, JSON, CSV or spreadsheets, a set can be a `.json` or `.csv` file as it is, and a short script turns anything else into one. Without a game, take the user's words, a design doc or a wiki, and write the set by hand (`viz recipes idea`).

**Who hands it out** is the most useful part. An item becomes obtainable through the shop, the loot table, the recipe or the starting kit that refers to it. Export each of these as well. To be named somewhere is not yet to be handed out: a sound list names an item too, and code can give one that no data names. So check both before you call something obtainable or lost.

## 2. What no field says

Values say how much, not what for. Read the code and the docs for the rest and write it into a second file with the same ids, for example `more.json`. The set is then `["items.json", "more.json"]`, and the numbers can be read afresh later without losing your words.

- **`kind`**: the group by what the player uses it for (weapon, tool, food, loot, upgrade, place), four to eight of them. A folder or an enum in the project is often about something else.
- **`text`**: one line on what it does for the player, in their words.
- **`needs`**: only what is impossible without it. Follow the checks in the code: what must be owned, reached, paid or finished before this can be had or used. Where one of several will do, put them into a list of their own: `["rope", ["knife", "axe"]]`. A thing that merely helps gets a link of another kind, which the progression draws dotted.
- **`stage`**: the phase of the game where it first can be had. Use the game's own phases (areas, chapters, days), not invented ones.
- **`found`**: where it comes from (the shop's name, a creature, a place, made, given), several as a list. That is another question than `kind`, so give it a field of its own; `matrix` and `chart` can then count by it.
- **`planned`**: `true`, or a word such as `"idea"`, for what docs promise and the game does not have yet. Docs describe intentions. Whether something exists is decided by the code that uses it and the data that hold it.

For more than about thirty things don't write this blindly: list the values in a table first, then sort them in one go.

## 3. The page

A good default for content: everything as a `grid`, how it opens up (`progression`), where it comes from (`matrix` or `odds`), whether it is worth it (`scatter`), and everything as a `table`. For a progression: the chart itself first, then what each phase adds (`beats`), then cost against income. Leave out what this game has no answer for: a progression in which nothing needs anything is a grid.

- **Icons** make a grid worth looking at. If the data have none, look for pictures with the same names, or give each thing an emoji that fits it. Costs read well as emoji too: `5 🪵 3 🐚`.
- **Mark the spine.** In a progression, `key` holds the five to twelve things without which nobody finishes the game. Everything else is colour around it. If the game forces almost nothing, mark what changes most for the player, and say so.
- **Stages** get a name and a line with what they mean in the game ("the forest, about 20 minutes").
- **Numbers that belong together** come in one unit. Damage and pause become damage per second, price and time become price per hour. Compute that in a script and say how.
- **What chance and formulas really give** is better counted than reasoned about: call the game's own loot, damage or price code thousands of times from a small script.

## 4. What to look for

This is what a list alone never gives. Check each before you write it under `check`, with the place where it can be mended:

- things nobody can get, things nothing uses, things without a picture, a name or a sound
- a dearer or later thing that is worse at everything than an earlier one
- a phase that adds nothing new, or five things at once
- a jump: a price or a health value ten times the one before, or income that can't pay for it
- a needed thing that depends on luck
- a value in the code that contradicts the one in the data, or a text for the player that contradicts both
- finished content that only a test or a cheat hands out

If something looks wrong but may be meant so, say it as a question (`"level": "ask"`).

## 5. The reply

Lead with what the whole looks like ("46 items in six groups; most of the game hangs on four tools"), then two to four things worth a look, then what is planned but not built or could not be read.

## Recipes for games

### `items`
Everything of one kind (items, enemies, skills, cards, buildings): what it does, what it costs, how to get it.

- **Data:** the numbers of each thing, and whatever hands it out: shops, loot tables, recipes, starting kits. Prices are often in the shop rather than in the item.
- **Views:** `grid` by use, with icon, price as `badge` and two or three numbers that matter for that use. `progression` if some open others, else a `matrix` of item against source with words. `table` with everything, bars on the numbers. `scatter` of price against strength.
- **Worth finding:** items that nothing gives, items without a picture, a dearer item that is worse in everything, a field that no code reads, two items with the same job, a text that promises something else than the numbers.

### `progression`
From the first start to the end: what the player has, what opens what, where the big jumps are.

- **Data:** what a new game starts with, the goal, and every check that holds the player back. Search the code for those checks (`Has`, `Unlock`, `Level`, `Require`, prices, limits), then read the data that hold the numbers. The quickest way to all locks with a price is to ask who takes the money: find the method that lowers the balance and read the condition around each call, which also finds prices typed into the code. Design docs tell the plan and the code tells what exists.
- **Things:** one per upgrade, tool, ability, place and milestone, with `kind`, `stage`, `price` and one line on what changes for the player. Use `needs` only for what is truly impossible without it, otherwise the picture claims locks that aren't there.
- **Stages** are the game's own phases. Where nearly everything is open from the start, take the few moments that change what one can do, such as "Open from the start", "The first shop", "What it opens", "The end".
- **Views:** `progression` with these `stages`, `lane` by kind, and 5 to 12 `key` ids. `beats` for what each phase adds, with a line for danger or effort. `chart` of what a phase costs against what it earns. `loop` for what is repeated in between.
- **Worth finding:** things that open nothing, phases with nothing new, a price that is ten times the one before, two ways where one is always better, a lock with no key.

### `economy`
Where money and materials come from and where they go.

- **Data:** every place in the code that adds or takes a currency, with the amounts from the data.
- **Views:** `sankey` from sources through the purse to what it is spent on, with real or typical amounts per hour. `curve` for prices that grow, with the game's own formula and numbers as sliders. `chart` of income against cost per phase. `loop` for an economy that feeds itself.
- **Worth finding:** a source without a limit, nothing left to buy after some point, buying and selling at a profit, amounts typed into the code.
- Say which amounts are read from the game and which are guesses about how people play.

### `loot`
Chances: chests, drops, spawns, card packs.

- **Data:** the weights, and the code that draws from them. Look for what changes a weight on the way: depth, luck, "no two in a row", a limit per world. If the code does more than draw by weight, roll it a hundred thousand times with the game's own code and count.
- **Views:** `odds` with `along` if chances change with depth or level. `matrix` of place against item. `chart` of what an average find is worth in each place.
- **Worth finding:** entries with weight zero, something needed for progress with a small chance and no guarantee, weights that look like percent but do not add up to 100.

### `combat`
Weapons, enemies and the time between them: who wins, how fast, what can be dodged.

- **Data:** damage, reach, speed and pauses from the data; armour and multipliers from the code that applies damage.
- **Views:** `table` with damage per second and hits to kill, computed by a script. `matrix` of weapon against enemy with seconds to kill. `scatter` of danger against reward. `timeline` of one attack: wind-up, danger, recovery, and the last moment to dodge. `compare` for enemies.
- **Worth finding:** a weapon that is best at everything, an attack shorter than a person's reaction (about 0.25 s), a resistance that nothing uses.

### `balance`
Is it fair, too easy, too hard? Is there one best way to play, what is worth buying when, and which number decides?

- **How:** a small simulation in a script in the report folder: the game's numbers read from the exported sets, its rules, and three or four habits of players (careful, greedy, average). A few hundred runs are enough. Print one run step by step first and read it, because most mistakes are in the made-up player: one who never rests, or who saves for something forever.
- **Views,** which the script writes itself: who is still in the run after each stage, with `dials` for the two numbers in doubt; every number a fifth lower and higher, to see which one decides; the ways to play side by side; what each thing is worth if it comes early or late.
- **Worth finding:** a way that beats all others, a thing nobody misses, a number where a small step tips everything, a stage where most runs end.
- It can say which number matters and where most runs end. It can't say how many real people will get through. Say on the page that the players are made up.

### `crafting`
What is made from what, and what it costs in the end.

- **Views:** `progression` with the ingredients as `needs`, stations as stages and `sum` for the total price. `cloud` for many recipes at once. `matrix` of ingredient against product.
- **Worth finding:** ingredients nothing uses, products cheaper to buy than to make, circles.

### `level`
A place and what is in it: spawns, routes, areas, secrets.

- **Data:** what really stands there, read from the scene. Rooms and routes that only the code knows go on top as `areas` and `paths`. A picture from above makes the best background.
- **Views:** `map` with points, areas and paths. `field` for height, danger or how often a place is visited. `progression` for keys and locked doors. `beats` for the order of rooms.

### `pacing`
How it feels over time: what is new when, tension and rest, how long each part takes.

- **Views:** `beats` with stages across and rows such as new tools, new dangers, what it teaches, story. `chart` for the length of each part. `timeline` for a session.
- **Worth finding:** three new things at once, a long stretch without any, a hard part straight after another.

### `quests`
Quests, story and dialogue: order, branches, conditions.

- **Views:** `progression` for what follows what. `diagram` for one branching story or dialogue, with the conditions on the arrows. `table` of quest, giver, reward and place.
- **Worth finding:** branches that never meet the main line again, conditions nobody sets, rewards that come too late to be useful.

### `core-loop`
What the player does again and again, from seconds to weeks.

- **Views:** `loop` with two or three circles, each with what it gives to the next. `sankey` or `text` for what leaves the loop. `tiles` for the length of a round.

### `growth`
A formula that decides the feel: experience, prices, falloff, difficulty, camera easing.

- **Data:** the formula from the code and its numbers from the settings.
- **Views:** `curve` with the real formula, the real numbers as the sliders' values, and points for what the game has now. Put the levels, distances or times that matter in as `marks`.

### `generation`
Procedural generation: from the seed to the finished place, step by step.

- **Data:** the entry point, the order of the steps, the noise and the random draws, the settings. Find out what depends on the seed only, what on the player, and what the network carries.
- **Pictures of the real thing** say more than any words. Call the project's own code from a small script over a grid of points: the finished ground, then the same area with one step switched off, which shows what that step adds. Sample two seeds as well. If the code can't be called, port the formula, compare a few points with what the game gives, and say on the page that it is a copy.
- **Look at the sampled picture as a critic.** A flat disc, a straight edge, a ring or a pattern that repeats is a limit or a mistake in the code that nobody sees while walking through it.
- **Views:** `diagram` or `layers` for the order. `field` with one layer per step over the same area, `"same": true`. `map` with the finished ground as `ground` and what is placed on it as points. `curve` for how a noise value becomes a height or a chance. `odds` for what is placed.
- **Worth finding:** steps that depend on the order of calls or on time (worlds then differ), the same seed used for two things (patterns repeat), limits that cut the result off.

### `creature`
An enemy, an animal or a companion: what it senses, how it decides, what it does.

- **Data:** the class that decides, its settings with real values, the moves or animations it can choose.
- **Views:** `diagram` of the states, conditions on the arrows, `code` on both. If it scores choices instead, a `table` of the choices with what raises and lowers each, and a `curve` for a score. `chart` or `svg` for ranges of sight, hearing and attack. `timeline` for the phases of an attack. `steps` for one meeting told from the player's side.
- **Worth finding:** a state without a way out, two states that flip back and forth because the same number lets it in and out, a sense that is read but never used, numbers typed into the code beside a setting for them.

### `audio`
What makes which sound, where it is heard, and how loud.

- **Data:** the sound definitions, and the code or components that play them.
- **Views:** `treemap` or `grid` by group with the number of variations. `diagram` for the way from an event through buses and effects to the ear. `curve` for loudness over distance. `matrix` of event against surface or state. `table` with levels.
- **Worth finding:** events without a sound, sounds nothing plays, one clip that repeats without variation, levels far from the rest of their group. Calculate one or two real cases to the end, in decibels, before you say that something is too quiet.

### `playtest`
What players really did: where they die, stop, get lost, how long they take.

- **Data:** logs or analytics as CSV. Say how many players they are from.
- **Views:** `map` with `heat` over the picture of the level. `chart` for how many are left after each part. `chart` of type `box` for times, since averages hide the slow ones. `sankey` for the ways they took.
