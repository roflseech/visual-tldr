"""Writes what the page shows of Chop Chop: names and sources of the items, the quests, the island, and what a new game starts with.
It reads the Unity project that report.json names, or the one it lies in, and writes only into this folder. `viz refresh` runs it again."""
import json, math, os, re, sys
from collections import Counter, defaultdict

sys.dont_write_bytecode = True
import unityfiles as unity
from unityfiles import at, field, refs, rows, table

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, 'report.json'), encoding='utf-8') as file:
    unity.open_project(json.load(file).get('project') or os.path.dirname(os.path.dirname(HERE)))  # without one, this folder is <project>/visual-briefs/<name>

DATA = 'Assets/ScriptableObjects/'
ITEMS = DATA + 'Inventory/Items/'
QUESTS = DATA + 'Quests/'
SCENES = {'Beach': 'The beach', 'Field_Hill': 'The hill', 'Field_Farms': 'The farms', 'Town_Market': 'The market', 'Town_Inner': 'Inner town',
          'Forest': 'The forest', 'Town_Upper': 'Upper town', 'Mountain_Path': 'Mountain path', 'Mountain_Cave': 'The cave'}
short = lambda path: os.path.basename(path or '').rsplit('.', 1)[0]


def write(name, content):
    with open(os.path.join(HERE, name), 'w', encoding='utf-8', newline='\n') as out:
        json.dump(content, out, ensure_ascii=False, indent=1)


# ---- the items: what they are called, and which of them is what -------------------------------------------------------------

names = table('Inventory Item Name')
asset = {short(p): p for p in unity.GUID.values() if p.startswith(ITEMS) and p.endswith('.asset')}
things = {}
for key, path in asset.items():
    words = unity.text(path)
    number = re.search(r'_name:.*?m_KeyId: (\d+)', words, re.S)[1]
    things[key] = {'id': key, 'name': names[number], 'type': short(field(path, '_itemType')), 'group': None,
                   'code': f"{path}:{unity.line_of(path, '_name:')}-{len(words.splitlines())}"}

# recipes: what goes in, and what comes out. Only what can be eaten is used up (InventoryManager.cs:89-93), tools stay
recipe_of, mix = {}, {}
for key, path in asset.items():
    dish = short(field(path, '_resultingDish'))
    if dish and key.endswith('_Recipe'):
        recipe_of[dish], mix[dish] = key, [(short(item), amount) for item, amount in rows(path, '_ingredientsList', '_item', 'Amount')]
tools = {key for key, thing in things.items() if thing['type'] == 'Utensil'}


def raw(dish, times=1):
    """What a dish takes in the end, down to what critters and people give."""
    total = Counter()
    for item, amount in mix[dish]:
        total += raw(item, amount) if item in mix else Counter({item: 1 if item in tools else amount})
    return Counter({item: n if item in tools else n * times for item, n in total.items()})


# ---- where things stand: every prefab in the nine places of the story, once -----------------------------------------------------

CHUNKS = re.compile(r'_SceneChunks|/Structures/|TownStructures|_Compositions')
stands, seen = [], set()
for scene in SCENES:
    for name, prefab, (spot, turned, size), change, (file, key) in unity.placed_things(f'Assets/Scenes/Locations/{scene}.unity', CHUNKS):
        mark = (prefab, *(round(v) for v in spot))
        if prefab.endswith('.prefab') and mark not in seen:      # neighbouring scenes hold the same rocks and houses again, as a backdrop
            seen.add(mark)
            stands.append({'name': name, 'prefab': prefab, 'spot': spot, 'turn': turned, 'size': sum(size) / 3, 'scene': scene, 'change': change, 'file': file, 'key': key})


def reward_of(stand):
    """The drop table that really counts: what was set on the placed critter, or else on its prefab and the ones before it."""
    for change in stand['change'].values():
        if '_droppableRewardSO' in change:
            return change['_droppableRewardSO'], at(stand['file'], '_droppableRewardSO')
    path = stand['prefab']
    while path.endswith('.prefab'):
        found = re.search(r'propertyPath: _droppableRewardSO\n\s+value:.*\n\s+objectReference: (\{[^}]*\})|_droppableRewardSO: (\{[^}]*\})', unity.text(path))
        if found:
            return unity.value(found[1] or found[2]), at(path, '_droppableRewardSO')
        path = next(unity.source(body) for kind, _, body in unity.parts(path).values() if kind == 1001 and 'm_TransformParent: {fileID: 0}' in body)


KIND_OF = {'Groen': 'Groen', 'Gluecose_FarmAttack': 'Gluecose', 'Klipper': 'Klipper', 'Klipper_TerraRequest': 'Klipper'}
critters, drops = [], defaultdict(list)
for stand in stands:
    kind = KIND_OF.get(short(stand['prefab']))
    if kind:
        reward, place = reward_of(stand)
        if short(reward) == 'MountainRockCritterReward':
            kind = 'BigKlipper'
        critters.append({**stand, 'kind': kind, 'reward': reward})
for reward in sorted({c['reward'] for c in critters}):
    drops[reward] = [(short(item), chance) for item, chance in rows(reward, '_drops', '_item', '_itemDropRate')]
counts = Counter((c['kind'], c['scene']) for c in critters)


# ---- the quests ------------------------------------------------------------------------------------------------------------------

said = table('Actors')
called = {key: said[number] for key, number in unity.keys('Actors').items()}
PERSON = {'BardHare': called['BardHare'], 'Ayud': called['FarmerAssaultM'], 'Terra': called['FarmerCaveF'], 'Felfel': called['TownfolkPepper'],
          'Cerise': called['DessertChef'], 'LegendaryChef': called['LegendaryChef']}
MANAGER = 'Assets/Prefabs/Managers/GameManager.prefab'
# these recipes are no reward of a step: the game manager hands them out when it hears an event (GameManager.cs:40-56)
on_event = {field(MANAGER, '_addRockCandyRecipeEvent'): [field(MANAGER, '_rockCandyRecipe')], field(MANAGER, '_cerisesMemoryEvent'): [field(MANAGER, '_sweetDoughRecipe')],
            field(MANAGER, '_decideOnDishesEvent'): refs(MANAGER, '_finalRecipes')}
SCENE_OF = {'StartCinematic-SlimeCrittersAttack': 'the slimes attack', 'StartCinematic-RockCandyDiscovery': 'Nar sneezes fire on the cream', 'StartCinematic-TownIntroScene': 'a tour of the town'}
steps = []
for act, line in enumerate(refs('Assets/Scripts/Quests/QuestManager.asset', '_questlines'), 1):
    quests = refs(line, '_quests')
    for quest in quests:
        in_quest = refs(quest, '_steps')
        for step in in_quest:
            events = [field(step, '_endStepEvent'), field(field(step, '_dialogueBeforeStep'), '_endOfDialogueEvent')]
            if step == in_quest[-1]:
                events += [field(quest, '_endQuestEvent')] + ([field(line, '_endQuestlineEvent')] if quest == quests[-1] else [])
            gives = [(short(field(step, '_rewardItem')), field(step, '_rewardItemCount') or 1)] if field(step, '_rewardItem') and field(step, '_hasReward') else []
            gives += [(short(item), 1) for event in events if event in on_event for item in on_event[event]]
            steps.append({'act': act, 'who': short(field(step, '_actor')), 'does': ['talk', 'give', 'show'][field(step, '_type')], 'item': short(field(step, '_item')), 'gives': gives,
                          'scenes': [SCENE_OF[short(e)] for e in events if e and short(e) in SCENE_OF], 'path': step})

win, lose = (short(field('Assets/Scripts/Quests/QuestManager.asset', f)) for f in ('_winningItem', '_losingItem'))


# ---- everything the page can talk about ---------------------------------------------------------------------------------------------

CRITTER = {'Groen': ('Groen', 'BasicAttack', 'BasicHealth'), 'Gluecose': ('Gluecose', 'EliteAttack', 'EliteHealth'),
           'Klipper': ('Klipper', 'EliteAttack', 'EliteHealth'), 'BigKlipper': ('Big Klipper', 'EliteAttack', 'EliteHealth')}
CONFIG = DATA + 'Configs/'
at_place = lambda kind: ' and '.join(f'{n} {"in" if place == "Mountain_Cave" else "on" if place == "Field_Hill" else "at"} {SCENES[place].lower()}' for (k, place), n in sorted(counts.items()) if k == kind)

gives, wants = defaultdict(list), defaultdict(list)        # who hands out what, and who asks for what
for step in steps:
    gives[step['who']] += [item for item, _ in step['gives']]
    if step['item']:
        wants[step['who']].append(step['item'])
wants['LegendaryChef'] = [win, lose]
for critter in critters:
    for item, _ in drops[critter['reward']]:
        if item not in gives[critter['kind']]:
            gives[critter['kind']].append(item)

bag = dict((short(item), amount) for item, amount in rows(DATA + 'Inventory/Inventories/Inventory.asset', '_defaultItems', '_item', 'Amount'))
handed_out = {item for items in gives.values() for item in items} | set(mix) | {'PhoenixChick'}
for key, thing in things.items():
    kind = {'Ingredient': 'ingredient', 'Utensil': 'tool', 'Dish': 'dish', 'Recipe': 'recipe'}.get(thing.pop('type'), 'tool')
    thing['kind'] = kind if key in handed_out else 'stranded'
    if key not in handed_out:
        thing['planned'] = 'no way to get it'
    if key in mix:
        thing['needs'] = [{'id': item, 'text': f'{amount} ×'} for item, amount in mix[key]] + [recipe_of[key]]
        thing['seeds'] = raw(key).get('Seed', 0)
    if kind == 'recipe':                                   # a recipe is called like its dish, or nearly
        thing['name'] = f"Recipe: {things[short(field(asset[key], '_resultingDish'))]['name']}"
    thing['shelf'] = {'ingredient': 'cook', 'tool': 'cook', 'dish': 'dish', 'recipe': 'recipe', 'stranded': 'nobody'}[thing['kind']]

content = list(things.values())
for who, name in PERSON.items():
    content.append({'id': who, 'name': name, 'kind': 'person', 'gives': gives[who], 'wants': wants[who],
                    'code': [at(step['path'], '_actor:', len(unity.text(step['path']).splitlines()) - unity.line_of(step['path'], '_actor:')) for step in steps if step['who'] == who]})
for kind, (name, attack, health) in CRITTER.items():
    reward = next(c['reward'] for c in critters if c['kind'] == kind)
    content.append({'id': kind, 'name': name, 'kind': 'critter', 'gives': gives[kind], 'count': sum(n for (k, _), n in counts.items() if k == kind), 'where': at_place(kind),
                    'bites': field(CONFIG + f'Attacks/{attack}.asset', '_attackStrength'), 'code': [f"{reward}:{unity.line_of(reward, '_dropGroups')}-{len(unity.text(reward).splitlines())}"]})
write('content.json', {'things': content})

# ---- the cook book: two lines of recipes, each ending in a cake -------------------------------------------------------------------------

SOURCE = {'Seed': (['Groen'], 'from the Groens'), 'SlimeCritterEgg': (['Gluecose'], 'from the Gluecoses'), 'SpecialSpoon': (['Gluecose'], 'from a Gluecose'),
          'RockCritterEgg': (['Klipper', 'BigKlipper'], 'from the Klippers'), 'GoldenEgg': (['BigKlipper'], 'from the big Klipper'), 'Pepper': (['Cerise'], 'from Cerise'), 'PhoenixChick': ([], 'with you from the start')}
for item, (who, _) in SOURCE.items():                      # the words above are mine, so they have to fit what the files say
    found = [giver for giver, items in gives.items() if item in items]
    if sorted(found) != sorted(who):
        raise SystemExit(f'{item} comes from {found} now, not from {who}: change SOURCE')
teacher = {item: f'taught by {PERSON[who]}' for who, items in gives.items() for item in items if item.endswith('_Recipe')}
teacher['RockCandy_Recipe'] = 'found when Nar sneezes'     # nobody teaches it: the cutscene after the sweet cream does (GameManager.cs:40-56)
amount_of = lambda item, n: f"{n} {things[item]['name'].lower()}".replace(' ', '\u00a0') + ('s' if n > 1 and not things[item]['name'].endswith('s') else '')


def cooked_for(dish):
    """The dishes that go into a dish, the first ones first."""
    return [d for item, _ in mix[dish] if item in mix for d in [*cooked_for(item), item]]


lines = []
for cake in (win, lose):
    dishes = list(dict.fromkeys(cooked_for(cake)))
    lines.append({'cake': cake, 'rows': [{'dish': d, 'parts': [[item, n, item in tools] for item, n in mix[d]]} for d in dishes], 'also': [[item, n] for item, n in mix[cake] if item not in mix],
                  'total': 'in all: ' + ', '.join(amount_of(item, n) for item, n in raw(cake).items() if item not in tools)})
write('cookbook.json', {'view': 'custom', 'of': 'items', 'title': 'Seven recipes, two cakes, one winner', 'script': 'cookbook.js',
                        'data': {'lines': lines, 'source': {k: words for k, (_, words) in SOURCE.items()}, 'teacher': {dish: teacher[recipe] for dish, recipe in recipe_of.items() if recipe in teacher}}})

# ---- step by step -------------------------------------------------------------------------------------------------------------------------

ACTS = ['Sweet cream', 'Spoon and egg', 'Into town', 'Pepper and gold', 'Two cakes', 'One bite']
stands_at = {short(s['prefab']): SCENES[s['scene']].replace('The ', '').lower() for s in stands if '/NPCs_Unique/' in s['prefab']}
with open(os.path.join(HERE, 'words.json'), encoding='utf-8') as file:   # my own words about the things, where the files have none
    words_of = {thing['id']: re.sub(r'{{(\w+)\.count}}', lambda m: str(sum(n for (k, _), n in counts.items() if k == m[1])), thing.get('get', '')) for thing in json.load(file)['things']}
named = lambda item: f"[[{item}|{things[item]['name']}]]"
if len(ACTS) != steps[-1]['act']:
    raise SystemExit('the number of acts has changed: write ACTS and the cards in island.js anew')
table_rows = []
for n, step in enumerate(steps, 1):
    who, item = f"[[{step['who']}|{PERSON[step['who']]}]]", step['item']
    does = {'talk': f'talk to {who}', 'give': f'give {who} {named(item) if item else "one of the two cakes"}', 'show': f'show {who} {named(item)}'.rstrip() if item else ''}[step['does']]
    brings = [(f'{amount} × ' if amount > 1 else '') + named(got) for got, amount in step['gives']] + [f'a film: {scene}' for scene in step['scenes']] + (['a film: the verdict'] if step == steps[-1] else [])
    come = 'cook one of them' if step == steps[-1] else (f"cook it: {words_of[item]}" if item in mix else f'from {words_of[item]}') if item else ''
    place = stands_at[{'LegendaryChef': 'ChefComb'}.get(step['who'], step['who'] + ('_Market' if step['who'] == 'BardHare' and step['act'] > 1 else ''))]
    act = '' if table_rows and step['act'] == steps[n - 2]['act'] else f"**{step['act']} {ACTS[step['act'] - 1]}**".replace(' ', '\u00a0')
    table_rows.append({'cells': [n, act, place.replace(' ', '\u00a0'), does, come, ', '.join(brings)], 'code': f"{step['path']}:{unity.line_of(step['path'], '_actor:')}-{len(unity.text(step['path']).splitlines())}"})
write('steps.json', {'view': 'table', 'title': f'From the first talk to the verdict in {len(steps)} steps', 'columns': ['Step', 'Act', 'Where', 'What you do', 'How you come by it', 'What it brings'], 'rows': table_rows})

# ---- what does not fit together ------------------------------------------------------------------------------------------------------------

LINES = 'Questline Dialogue'
lines_en, number_of = table(LINES), unity.keys(LINES)
shared = next(p for p in unity.GUID.values() if p.endswith(f'/{LINES} Shared Data.asset'))
notes = {int(mark, 16): word for mark, word in re.findall(r'(?m)^    ([0-9A-F]{8}):\n(?:      .*\n)*?        m_CommentText: (.*)$', unity.text(shared))}
answers = []                                                # what the player can say to the judge, and which cake the game then looks for
for key, number in number_of.items():
    if re.fullmatch(r'C\d-D\d-SD-S1-Q1-QL6', key):
        meant = notes[int(re.search(rf'- m_Id: {number}\n\s+m_Key: .*\n\s+m_Metadata:\n\s+m_Items:\n\s+- id: (\d+)', unity.text(shared))[1])]
        answers.append((lines_en[number], {'WinningChoice': win, 'LosingChoice': lose}[meant]))
bags = [('only the sweet cake', [win]), ('only the savoury cake', [lose]), ('both cakes', [win, lose])]
verdict = lambda cakes, asked: ('wins' if asked == win else 'loses') if asked in cakes else 'asks where it is'
write('judge.json', {'view': 'matrix', 'title': 'What the judge makes of your answer', 'width': 'half', 'rows': [name for name, _ in bags], 'columns': [f'“{words}”' for words, _ in answers],
                     'values': [[verdict(cakes, asked) for _, asked in answers] for _, cakes in bags], 'scale': 'words', 'colors': {'wins': 'green', 'loses': 'red', 'asks where it is': 'yellow'},
                     'text': 'The honest answer never works: say “sweet” with the sweet cake in the bag, and he asks for the other one.', 'rowLabel': 'in the bag', 'columnLabel': 'you say'})

used = Counter()                                            # what the way to the winning cake takes: what is given away, and the cake itself
for step in steps:
    if step['does'] == 'give' and step['item']:
        used += raw(step['item']) if step['item'] in mix else Counter([step['item']])
used += raw(win)
both = used + raw(lose)
shown = [item for item in bag if item not in tools]
write('bag.json', {'view': 'chart', 'title': 'What a new game starts with, and what it takes', 'width': 'half', 'type': 'bar', 'x': [things[item]['name'] for item in shown],
                   'series': [{'name': 'in the bag of a new game', 'values': [bag[item] for item in shown], 'color': 'gray'}, {'name': 'used up on the way to the winning cake', 'values': [used[item] for item in shown], 'color': 'green'}],
                   'text': 'Only the pepper is missing in this bag, so nobody has to fight for anything.'})

lemon_trees = sum('LemonTree' in s['prefab'] for s in stands)
terra = field(next(step['path'] for step in steps if step['who'] == 'Terra'), '_actor')
townsfolk = [s for s in stands if re.search(r'/Townsfolk_[MF]\.prefab', s['prefab']) and field(s['prefab'], '_actor') == terra and not any('_actor' in c or 'm_TagString' in c for c in s['change'].values())]
descriptions = table('Inventory Item Description')
described = {key: descriptions[re.search(r'_description:.*?m_KeyId: (\d+)', unity.text(path), re.S)[1]] for key, path in asset.items()}
written = [key for key, words in described.items() if len(words) > 60]
french, italian = table('Inventory Item Name', 'fr'), table('Inventory Item Name', 'it')
in_both = [key for key, path in asset.items() if key in handed_out for number in re.findall(r'_name:.*?m_KeyId: (\d+)', unity.text(path), re.S)[:1] if number in french and number in italian]
if set(written) & handed_out:
    raise SystemExit(f'{written} are described now: change the check about the descriptions')
write('counted.json', {'seeds': used['Seed'], 'seedsBoth': both['Seed'], 'peppers': next(n for step in steps for item, n in step['gives'] if item == 'Pepper'), 'steps': len(steps), 'acts': len(ACTS), 'critters': len(critters),
                     'pots': sum('PotOverFire' in s['prefab'] for s in stands), 'lemonTrees': lemon_trees, 'townsfolk': len(townsfolk), 'standIns': len(described) - len(written), 'written': len(written), 'named': len(in_both)})

# ---- the island, seen from above ------------------------------------------------------------------------------------------------------
# All scenes share one world, so whatever stands in them can go on one map. North is to the right, so that the story runs from left to right.

SCALE, WEST, SOUTH = 1.86, -302, -452                      # pixels for a metre, and what lies at the upper left corner
WIDE, HIGH = 1240, 915
spot = lambda p: (round((p[2] - SOUTH) * SCALE, 1), round((p[0] - WEST) * SCALE, 1))
REGIONS = [('beach', r'Beach'), ('hill', r'Hill'), ('forest', r'Forest'), ('mountain', r'Mountain|Path|Cave'), ('farms', r'Farm|Lemon|Fences'), ('town', r'.')]


def region(stand):
    """The part of the island something belongs to, by the name of the piece of scenery that it was built with."""
    chunk = short(stand['file'])
    if chunk in SCENES or '_SceneChunks' in stand['file']:
        return next(name for name, words in REGIONS if re.search(words, 'Farm' if 'Farms_Cave' in chunk else chunk))


def outline(points, reach, level, step=3.0):
    """The coast around some points: every point counts for the ground near it, and where that is enough there is land."""
    left, top = min(x for x, _ in points) - 3 * reach, min(y for _, y in points) - 3 * reach
    across, down = (int((max(v[k] for v in points) + 3 * reach - low) / step) + 2 for k, low in ((0, left), (1, top)))
    grid, near = [[0.0] * across for _ in range(down)], int(2.6 * reach / step)
    for x, y in points:
        i, j = round((x - left) / step), round((y - top) / step)
        for row in range(max(0, j - near), min(down, j + near + 1)):
            for col in range(max(0, i - near), min(across, i + near + 1)):
                grid[row][col] += math.exp(-((left + col * step - x) ** 2 + (top + row * step - y) ** 2) / (2 * (reach / 1.6) ** 2))
    ends = defaultdict(list)                                # marching squares: each cell adds the piece of coast that runs through it
    cross = lambda x1, y1, v1, x2, y2, v2: (round(left + step * (x1 + (x2 - x1) * (level - v1) / (v2 - v1)), 1), round(top + step * (y1 + (y2 - y1) * (level - v1) / (v2 - v1)), 1))
    for y in range(down - 1):
        for x in range(across - 1):
            corners = [(x, y, grid[y][x]), (x + 1, y, grid[y][x + 1]), (x + 1, y + 1, grid[y + 1][x + 1]), (x, y + 1, grid[y + 1][x])]
            hits = [cross(*corners[k], *corners[(k + 1) % 4]) for k in range(4) if (corners[k][2] > level) != (corners[(k + 1) % 4][2] > level)]
            for one, two in zip(hits[::2], hits[1::2]):
                ends[one].append(two)
                ends[two].append(one)
    rings = []
    while ends:
        ring, here = [], next(iter(ends))
        while here in ends:
            ring.append(here)
            then = ends.pop(here)
            here = next((n for n in then if n in ends), None)
        if len(ring) > 14:
            rings.append(ring)
    inside = lambda q, ring: sum((a[1] > q[1]) != (b[1] > q[1]) and q[0] < (b[0] - a[0]) * (q[1] - a[1]) / (b[1] - a[1]) + a[0] for a, b in zip(ring, ring[1:] + ring[:1])) % 2
    solid = [ring for ring in rings if not any(other is not ring and len(other) > len(ring) and inside(ring[0], other) for other in rings)]
    return ''.join('M' + 'L'.join(f'{x:g} {y:g}' for x, y in ring[::2]) + 'Z' for ring in solid)


def door(scene, name):
    """Where an exit or an entrance of a scene lies."""
    return next(s['spot'] for s in stands if s['scene'] == scene and s['name'] == name)


def person(name):
    return next(s['spot'] for s in stands if short(s['prefab']) == name)


def start_of(scene):
    """Where the player stands when a scene opens without a way that leads into it, as after "new game"."""
    path = f'Assets/Scenes/Locations/{scene}.unity'
    for key, (kind, _, body) in unity.parts(path).items():
        if kind == 1001 and 'SpawnSystem' in (unity.source(body) or ''):
            where = next(c for c in unity.changes(path, key).values() if float(c.get('m_LocalPosition.x', 0)))
            return [float(where[f'm_LocalPosition.{axis}']) for axis in 'xyz']


middle = lambda spots: [sum(axis) / len(axis) for axis in zip(*spots)]
bridges = sorted((s['spot'] for s in stands if short(s['prefab']) == 'SimpleBridge_Big'), key=lambda p: p[2])
ROUTE = {
    'story': [start_of('Beach'), person('BardHare'), door('Beach', 'LocationExit'), door('Field_Hill', 'LocationEntrance_FromBeach'), middle([c['spot'] for c in critters if c['kind'] == 'Groen']),
              door('Field_Hill', 'LocationExit_ToFarms'), door('Field_Farms', 'LocationEntrance_FromHill'), person('Ayud'), person('Terra'), door('Field_Farms', 'LocationExit_ToTownMarket'), person('BardHare_Market')],
    'forest': [person('Felfel'), door('Town_Market', 'LocationExit_ToInnerTown_Riverside'), door('Town_Inner', 'LocationExit_ToForest'), door('Forest', 'LocationEntrance'), start_of('Forest'), person('Cerise')],
    'cave': [person('BardHare_Market'), door('Town_Market', 'LocationExit_ToMountainPath'), door('Mountain_Path', 'LocationEntrance_FromTown'), *bridges, door('Mountain_Path', 'LocationExit_Cave'), next(c['spot'] for c in critters if c['kind'] == 'BigKlipper')],
    'judge': [person('BardHare_Market'), door('Town_Market', 'LocationExit_ToInnerTown_Backside'), door('Town_Upper', 'LocationEntrance_FromInnerTown'), person('ChefComb')]}


def along(points, gap=7):
    """More points between those of a way, so that there is ground under all of it."""
    return [[a + (b - a) * k / n for a, b in zip(p, q)] for p, q in zip(points, points[1:]) for n in [max(1, int(math.dist(p, q) / gap))] for k in range(n)]


on_land = [s for s in stands if re.search(r'/(Nature|TownStructures|Props|Furniture|_Compositions)/', s['prefab']) and not re.search(r'Underwater|Mountaintop|IsolatedRock|Shell|Sea', s['file'] + s['prefab'])
           and s['spot'][1] > -13 and 40 <= spot(s['spot'])[0] <= WIDE and 0 <= spot(s['spot'])[1] <= HIGH]      # (one islet with three palms is left out)
ways = [s for s in stands if re.search(r'/LocationE|/NPCs_|PotOverFire|LemonTree', s['prefab'])]
ground = [spot(s['spot']) for s in on_land + ways] + [spot(p) for way in ROUTE.values() for p in along(way)]
parts_of_land = defaultdict(list)
for stand in on_land + ways:
    if region(stand):
        parts_of_land[region(stand)].append(spot(stand['spot']))


def dots(pattern, size):
    """Everything of one sort as short strokes with round ends, in a few sizes: thousands of them stay one small path each."""
    by_size = defaultdict(list)
    for stand in on_land:
        if re.search(pattern, stand['prefab']):
            x, y = spot(stand['spot'])
            by_size[round(min(max(size(stand['size']), 1.5), 13))].append(f'M{x:g} {y:g}h0')
    return [[width, ''.join(sorted(set(marks)))] for width, marks in sorted(by_size.items(), reverse=True)]


def angle(q):
    return round(math.degrees(math.atan2(2 * (q[3] * q[1] + q[0] * q[2]), 1 - 2 * (q[1] ** 2 + q[0] ** 2))), 1)


boxes = lambda pattern: [[*spot(s['spot']), -angle(s['turn']), round(s['size'], 2), round(s['spot'][1])] for s in stands if re.search(pattern, s['prefab'])]
island = {'size': [WIDE, HIGH], 'land': outline(ground, 21, .55), 'parts': {name: outline(points, 34, .5) for name, points in parts_of_land.items()},
          'rocks': dots(r'/Rocks/(Big|Rock)', lambda s: 1.2 + s * 1.25), 'trees': dots(r'/Trees/Tree(\d|\.|Big|_S|_M)', lambda s: 7 * s), 'palms': dots(r'/(Palm|BeachPalm)', lambda s: 6.5 * s),
          'plants': dots(r'/(Bamboo|Bush|Fern|Grass)', lambda s: 3), 'flowers': dots(r'/Flowers/', lambda s: 2),
          'lemons': [spot(s['spot']) for s in stands if 'LemonTree' in s['prefab']],
          'big': boxes(r'VillageHouse_Big'), 'small': boxes(r'VillageHouse_Small'), 'stalls': boxes(r'FruitStand|BigTent|Parasol'), 'fences': boxes(r'/Fence\d?\.'), 'bridges': boxes(r'SimpleBridge\.|BridgeRailings_Long\.'),
          'boat': boxes(r'/Boat'), 'statue': boxes(r'Statue_ChefComb'), 'pots': [spot(s['spot']) for s in stands if 'PotOverFire' in s['prefab']],
          'critters': [[c['kind'], *spot(c['spot'])] for c in critters],
          'people': [[short(s['prefab']), *spot(s['spot'])] for s in stands if '/NPCs_Unique/' in s['prefab'] and short(s['prefab']) not in KIND_OF],
          'ways': {name: [spot(p) for p in way] for name, way in ROUTE.items()}, 'acts': ACTS, 'count': {'lemonTrees': lemon_trees, 'townsfolk': len(townsfolk)}}
write('island.json', {'view': 'custom', 'of': 'items', 'title': 'The island of Yolk, and the six acts of its story', 'note': 'To scale: trees, rocks, houses, pots and critters stand where the scenes put them, since all scenes share one world. The coast is drawn around them, because the ground models are not in the copy that was read. The dots join the stops in their order; they are not the exact path.', 'script': 'island.js', 'data': island})
if __name__ == '__main__' and '--print' in sys.argv:
    for thing in things.values():
        print(thing)
    print('MIX'); [print('  ', dish, parts, dict(raw(dish))) for dish, parts in mix.items()]
    print('CRITTERS', dict(counts))
    [print('  ', short(reward), row) for reward, row in drops.items()]
    print('STEPS'); [print('  ', {k: v for k, v in step.items() if k != 'path'}) for step in steps]
    print('WIN', win, 'LOSE', lose, len(stands), 'objects')
