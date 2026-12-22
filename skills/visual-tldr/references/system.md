# How a system works now

After five minutes with the page the reader should know how this part works and where to look first. The commands collect the facts and draw them. You decide what belongs to the subject, read the code and explain it, because names and numbers don't show behaviour.

## Which depth?

| The request sounds like | What they want | How |
|---|---|---|
| "explain how … works", "on a higher level", "how does it decide" | **To understand it.** They may not program. | Steps 1, 2, 4, 5. The maps of the code stay out (`"maps": false`); code is one click behind a step. |
| "report about the code of …", "what is where", "before I change it" | **To work on it.** | All steps, with the scan. |
| "all systems", "how do they interact", "the architecture" | **The whole.** | `overview.md` |
| "add …", "and how does it work with …?" for an existing page | **One more chapter.** | *Follow-ups* below. |

If it is not clear, explain on the higher level first and put the maps of the code below it: the page has room for both, the first screen does not.

`viz recipes request states data rules network interface` prints what is worth gathering and showing for such subjects. Read what fits before you start.

## 1. Know the project

```
viz project --project "<project>"
```

It says what the project is, which systems its folders make, where it starts, and what was left out as copied, generated or bundled. If a system is none, or two belong together, or somebody else's code counts as the project's own, correct it once, and every later command and report follows:

```
viz project --project "<project>" --system "Payments=src/pay,src/invoices" --systems-in "src/features" --leave-out "third_party/zlib"
```

This is kept in `visual-briefs/project.json`. Tell the user what you corrected.

## 2. From a vague wish to code

The user names a subject, not folders. Work out the folders yourself instead of asking for them.

1. Write down 5 to 10 words that the code might use for the subject. For the login: `login session token password auth user`.
2. `viz find --project "<project>" <words>`. Systems that use many of the words come first, followed by the docs that mention them.
3. Read what the docs, `AGENTS.md` or `CLAUDE.md` say about the subject. They show which parts belong together, and why something that looks wrong is on purpose.
4. Look into the candidates before you take them. A word can mean something else: a "session" may belong to the database.
5. Run `find` again with the central names you have come across. Who uses those often belongs to the subject without using its words.
6. Keep what does the work and what feeds it or shapes its result. Leave out what only uses the result. From a large system take only the files that matter.

Aim for 1 to 8 parts, each with a short name the user would recognise. Ask the user only when the subject has two really different meanings.

## 3. Scan (for reports about code)

```
viz scan --project "<project>" --name "Login" --path "Sessions=src/auth/session" --path "Tokens=src/auth/token.ts;src/auth/keys.ts" --path "src/users"
```

Each `--path` is a folder, a file or a pattern, with the name of its part in front if you want one; the end of a path is enough where only one fits. The report folder is `visual-briefs/<name>` in the project unless `--out` says otherwise. Lines changed in the last 14 days are marked (`--since "2 days ago"`, a date or a commit), and the commits of the last 90 days are counted (`--days`), merges aside.

The digest shows which files matter most, how the parts are connected, what others take from them, where it starts, which tests name it, and what looks wrong. A part that is not connected to the others may not belong. To change the choice, scan again with `--name` and the complete new list of paths; your texts stay.

If the digest says that only the lines were read for a language, names, callers, tests and unused code are unknown there. Read more of that code yourself, and say on the page how you know.

## 4. Read

Follow one real run from start to end: what sets it off, what it decides, what comes out. Let the digest choose the places: where other code calls in, the files used most, the functions listed as long or branchy, the lines that changed. Read up to about 3,000 lines completely; in something bigger read those places first.

Read the settings with their real values too. "It tries three times, after 0.5, 1 and 2 s" explains more than "it retries", and the value in the settings beats the default in the code.

Then look for what was meant. Search the docs, tasks and commit messages for this subject and compare what they ask for with what the code does. "The limit was raised from 64 to 128 last week, although the note from before asks for less" is worth more to the reader than ten correct facts.

While reading, look for what no tool can see:
- one value typed by hand in two places, or a setting that nothing reads any more
- leftovers of an earlier version, and comments that no longer match the code
- cases that fail without telling anyone, states without a way out
- the same thing done in two ways in two places

Check each suspicion before you write it down, for example by searching for the name in the whole project. Work a formula out to the end for one real case before you call its result wrong. Say what you only read and did not see happen (`how` in a check), and give what only the running program can answer the level `test`. One wrong claim makes the reader doubt the rest.

## 5. Explain

Write `report.json` in the report folder. What has proved itself:

- **First the whole in one picture**: a `diagram` or `layers` with at most ten boxes, in words that someone who only uses the thing would understand. A box that has code behind it gets `code`, so that names of classes need not be in the picture. One to four words on an arrow.
- **Then one concrete run** as `steps` or `sequence`, four to eight of them, one idea each, with real values, each with its `code`.
- **Then whatever carries the idea**: states as a `diagram`, rules as a `table`, a formula as a `curve` with the real settings on the sliders, times as a `timeline`, chances as `odds`.
- **A `table` "what you turn, what you see"** for the settings that matter, with their present values.
- **`modules`**: `[{"name": "Sessions", "role": "what it does for the subject, in up to ten words"}]`, if there was a scan. The names are those of the digest.
- **`check`**: what you found by reading and confirmed, with the place. Leave it empty if there is nothing; the page shows the scan's own findings by itself.

A first report usually needs two to four chapters. After a scan the page adds its maps: the parts and how they lean on each other behind your first chapter, and below yours what is worth a look, who uses whom, ways in and out, sizes and changes, files. If one of them carries your explanation, name it in a chapter to have it there (`{"view": "code-map"}`). `"maps"` keeps only some of them, or gives them your words (`viz views --all`, and near the end of `views.md`).

Write for someone who uses the thing but has not read this code. Plain words, full sentences, and a type or function only where the reader needs it to find the place.

Then build, look, compare every place with your sentence, and show, as in SKILL.md.

## Follow-ups

A follow-up becomes another chapter of the same page; `viz reports --project "<project>"` lists the pages. If only the text of a report is there and no page, run `viz refresh "<report folder>"` first.

1. Work out what is asked, as in step 2, with the new words.
2. Usually it is enough to refer to a few files outside the parts of the report. Add a part only when it really belongs to the subject; everything else is remembered: `viz scan --out "<report folder>" --path "Mail=src/mail"`. Don't add shared code that most systems use, because the map would then connect the subject to everything.
3. Read, write the chapter with the user's words in `asked`, and run `viz add "<chapter.json>" --out "<report folder>"`. Open the page at the address it prints, which jumps to the new chapter. Answer the question itself in the reply.

The page says at which commit the code was read. When it has changed since, run `viz refresh`. References follow code that only moved. For code that really changed, the places are listed: read them again, correct the text, then `viz build --accept`.

## What the findings mean

- **Possibly unused, only tests use it**: the name appears nowhere else in the project. Names are compared, not meaning, so the list is not complete, and what a library offers to others is left out. Never delete on this alone: reflection, templates, configuration and other repositories can use code too.
- **Use each other**: normal for a folder that starts everything up. Worth a mention when two parts that should not know each other do it.
- **Need each other in a circle**: files that import each other in a ring, so none can be loaded or tested alone.
- **Long or branchy**: where a reader gets lost and a mistake hides. Not wrong by itself.
- **Connections** count the places where something from the other side is named.
- **Changed lines** include uncommitted work. To explain what a change does, see `change.md`.
