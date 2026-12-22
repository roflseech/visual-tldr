// The island from above, drawn from what stands in the scenes, with the six acts of the story on it. North is to the right.
const {scene, text, open, icon, pill, badge, arrow, fade, cut} = viz.draw, {s} = viz, d = data;
const [W, H] = d.size, pic = scene(W, H), all = (...parts) => s('g', {}, ...parts.flat());
const path = (shape, how) => s('path', {d: shape, 'stroke-linejoin': 'round', ...how});
const marks = (list, color, more = {}, dx = 0, dy = 0, by = 1) => list.map(([width, shape]) => path(shape, {fill: 'none', stroke: color, 'stroke-width': width * by, 'stroke-linecap': 'round', transform: `translate(${dx} ${dy})`, ...more}));
const GROUND = {beach: '#eedfb2', forest: '#8fb263', farms: '#cbcb7c', hill: '#aac56e', mountain: '#bdb19c', town: '#dfcba2'};
const ACT = '#c8431b', INK = '#33281c', PALE = '#6b5c4a', PAPER = '#fffaec';

// ground and water
pic.add(s('defs', {}, s('filter', {id: 'soft', x: '-10%', y: '-10%', width: '120%', height: '120%'}, s('feGaussianBlur', {stdDeviation: 7}))));
pic.add(s('rect', {width: W, height: H, rx: 14, fill: fade(['#2f7a90', '#25627a', '#1b4a5e'])}));
pic.add(path(d.land, {fill: 'none', stroke: '#6fb3bd', 'stroke-width': 34, 'stroke-opacity': .28}), path(d.land, {fill: 'none', stroke: '#8fcacb', 'stroke-width': 16, 'stroke-opacity': .45}),
  path(d.land, {fill: '#eedfb2'}),
  s('g', {'clip-path': cut(path(d.land, {}))}, s('g', {filter: 'url(#soft)'}, ...Object.keys(GROUND).map(name => path(d.parts[name], {fill: GROUND[name]}))), path(d.land, {fill: 'none', stroke: '#f3e7c2', 'stroke-width': 9})));

const wave = ([x, y]) => path(`M${x} ${y}q4.5 -5 9 0t9 0M${x + 13} ${y + 7}q4.5 -5 9 0t9 0`, {fill: 'none', stroke: '#bfe3e6', 'stroke-width': 1.6, 'stroke-linecap': 'round', 'stroke-opacity': .3});
pic.add([[52, 66], [128, 112], [40, 232], [28, 470], [66, 590], [1108, 118], [1172, 176], [1092, 246], [1186, 286], [622, 252], [500, 470], [744, 352], [642, 590], [396, 800], [470, 846], [870, 902], [966, 868], [1046, 470], [252, 880], [1000, 20]].map(wave));

// what stands on it
const shade = {'stroke-opacity': .16};
pic.add(marks(d.rocks, '#3c352b', shade, 1.5, 2), marks(d.rocks, '#948a7c'), marks(d.rocks, '#b3a999', {}, -.6, -.8, .55),
  marks(d.plants, '#7fa652'), marks(d.flowers, '#f0a6bd'));
const house = (color, w, h) => ([x, y, turn, size]) => s('g', {transform: `translate(${x} ${y}) rotate(${turn})`},
  s('rect', {x: -w / 2 + 1.5, y: -h / 2 + 2, width: w, height: h, rx: 1.5, fill: '#2b2119', 'fill-opacity': .22}), s('rect', {x: -w / 2, y: -h / 2, width: w, height: h, rx: 1.5, fill: color}), s('rect', {x: -w / 2, y: -h / 2, width: w, height: h / 2, rx: 1.5, fill: '#fff', 'fill-opacity': .2}));
pic.add(d.fences.map(([x, y, turn]) => s('rect', {x: x - 2.6, y: y - .6, width: 5.2, height: 1.2, fill: '#8a6a42', transform: `rotate(${turn} ${x} ${y})`})),
  d.bridges.map(house('#a67c4e', 16, 5)), d.small.map(house('#c9674a', 13, 11)), d.big.map(house('#b8533c', 19, 14)), d.stalls.map(house('#e0a13a', 8, 6)), d.boat.map(house('#8b5a35', 22, 9)));
pic.add(marks(d.trees, '#22391f', shade, 1.5, 2), marks(d.trees, '#4d8245'), marks(d.trees, '#75a65c', {}, -.9, -1.1, .5), marks(d.palms, '#22391f', shade, 1.5, 2), marks(d.palms, '#6f9f45'), marks(d.palms, '#a3c766', {}, -.6, -.8, .45),
  d.lemons.map(([x, y]) => all(s('circle', {cx: x, cy: y, r: 3.6, fill: '#5d9147'}), s('circle', {cx: x - .8, cy: y - .8, r: 1.4, fill: '#ffe14d'}))));

// the way of the story: dots from stop to stop
const trail = (way, color, dx = 0, dy = 0) => { const g = arrow(way, {corner: 26, head: false, color, width: 5, dash: '.1 9.5'}); g.setAttribute('transform', `translate(${dx} ${dy})`); g.querySelector('path').setAttribute('stroke-linecap', 'round'); return g; };
for (const way of Object.values(d.ways)) pic.add(trail(way, 'rgba(51,33,16,.55)', .8, 1.6), trail(way, '#fffdf4'));

// names of the places
const place = (x, y, words) => pic.add(text(x, y, words, {size: 20, at: 'middle', from: 'middle', weight: 800, color: INK, halo: 'rgba(255,248,230,.85)'}));
place(158, 345, 'Beach'); place(372, 316, 'Hill'); place(486, 700, 'Farms'); place(935, 130, 'Forest'); place(950, 690, 'Truffleton'); place(1080, 824, 'Mountains');

// pots, critters with what they drop, people
const people = d.people.map(([who, x, y]) => [x, y]);
const beside = ([x, y]) => { const near = people.find(p => Math.hypot(p[0] - x, p[1] - y) < 24); if (!near) return [x, y]; const far = Math.hypot(x - near[0], y - near[1]) || 1; return [near[0] + (x - near[0]) / far * 25, near[1] + (y - near[1]) / far * 25]; };
const pot = (x, y) => s('g', {transform: `translate(${x} ${y})`}, s('circle', {r: 11, fill: PAPER, stroke: INK, 'stroke-width': 1.5}), path('M0 7.6C-3.4 7.6 -3.6 5 -2 3.2C-1.6 4.4 -.6 4 -.4 2.4C1.6 3.2 1 4.6 2.2 4C3.6 5.8 2.6 7.6 0 7.6Z', {fill: '#ee7a1c'}), path('M-6.4 -4.6H6.4V-2.8H5.4C5.6 1.6 3.4 3.4 0 3.4S-5.6 1.6 -5.4 -2.8H-6.4Z', {fill: INK}));
const dot = (x, y, r = 4.6) => s('circle', {cx: x, cy: y, r, fill: '#d3202f', stroke: '#fff', 'stroke-width': 1.6});
pic.add(d.pots.map(beside).map(([x, y]) => pot(x, y)), d.critters.map(([kind, x, y]) => open(kind, dot(x, y, kind === 'BigKlipper' ? 7 : 4.6))));
const drops = (kind, item, x, y, words) => { const said = text(x + 34, y + 15, words, {size: 13.5, from: 'middle', weight: 700, color: INK}); pic.add(open(kind, s('rect', {x, y, width: said.w + 45, height: 30, rx: 15, fill: PAPER, stroke: '#d3202f', 'stroke-width': 1.5}), icon(item, x + 18, y + 15, 25), said)); };
drops('Groen', 'Seed', 318, 380, '6 Groens'); drops('Gluecose', 'SlimeCritterEgg', 608, 607, '3 Gluecoses'); drops('Klipper', 'RockCritterEgg', 762, 790, '1 Klipper'); drops('BigKlipper', 'GoldenEgg', 1046, 706, '5 Klippers');
const WHO = {BardHare_Market: 'BardHare', ChefComb: 'LegendaryChef'};
const SIDE = {BardHare: [17, 14, 'start'], BardHare_Market: [3, 26, 'middle'], Ayud: [0, 25, 'middle'], Terra: [0, 25, 'middle'], Felfel: [18, -4, 'start'], Cerise: [19, -5, 'start'], ChefComb: [-18, 2, 'end']};
const label = (x, y, words, at) => text(x, y, words, {size: 14, weight: 700, at, from: 'middle', color: INK, halo: 'rgba(255,248,230,.9)'});
const face = (sign, x, y, ring = INK) => s('g', {}, s('circle', {cx: x, cy: y, r: 13, fill: '#fff', stroke: ring, 'stroke-width': 2}), icon(sign, x, y, 17));
for (const [who, x, y] of d.people) { const id = WHO[who] ?? who, [dx, dy, at] = SIDE[who]; pic.add(open(id, label(x + dx, y + dy, viz.things.get(id).name, at), face(id, x, y))); }
const [startX, startY] = d.ways.story[0];
pic.add(label(startX - 6, startY + 28, 'You', 'end'), face('🐷', startX + 9, startY + 11));

// what is not finished
const loose = (x, y, width, words, tail) => { const said = text(x + 11, y + 8, words, {size: 13, width: width - 22, from: 'top', color: PAPER}); pic.add(path(tail, {fill: INK}), s('rect', {x, y, width: said.w + 22, height: said.h + 15, rx: 9, fill: INK}), said); };
loose(446, 521, 150, `${d.count.lemonTrees} lemon trees, but no lemon to be had`, 'M536 555L554 592L556 560Z');
loose(606, 518, 122, `${d.count.townsfolk} townsfolk, and each of them is Terra`, 'M694 574L763 619L712 562Z');
loose(696, 446, 150, 'Fall down here and nothing loads', 'M820 470L864 497L820 486Z');

// the six acts
const card = (n, x, y, w, said, ...row) => {
  const words = text(x + 14, y + 41, said, {size: 13.5, width: w - 28, from: 'top', color: INK}), top = y + 41 + words.h + 6, size = 40, out = [];
  let at = x + 14;
  for (const part of row) {
    if (part === '→') { out.push(text(at + 5, top + size / 2, part, {size: 17, weight: 700, at: 'middle', from: 'middle', color: PALE})); at += 14; continue; }
    const [id, name] = part, under = text(0, 0, name, {size: 13, at: 'middle', from: 'top', color: PALE}), wide = Math.max(size, under.w);
    under.setAttribute('transform', `translate(${at + wide / 2} ${top + size})`);
    out.push(open(id, icon(id, at + wide / 2, top + size / 2, size), under)); at += wide + 7;
  }
  const tall = top - y + (row.length ? size + 26 : 6);
  pic.add(s('rect', {x: x + 1, y: y + 3, width: w, height: tall, rx: 13, fill: '#0b2430', 'fill-opacity': .35}), s('rect', {x, y, width: w, height: tall, rx: 13, fill: PAPER}), badge(n, x + 24, y + 23, {size: 26, color: ACT}), text(x + 44, y + 23, d.acts[n - 1], {size: 16.5, weight: 700, from: 'middle', color: INK}), words, out);
};
card(1, 204, 12, 250, 'Maqam wants a seed; the Groens on the hill have them. Three make sweet cream. Then your chick Nar sneezes fire on it: rock candy.', ['Seed', '3 seeds'], '→', ['SweetCream_Dish', 'sweet cream'], '→', ['RockCandy_Dish', 'rock candy']);
card(2, 14, 640, 338, 'Gluecoses raid Ayud’s harvest. Beat two of them, and you have the spoon that every dough needs. Terra wants the egg of a rock critter and gives the recipe for salty dough.', ['SlimeCritterEgg', 'slime egg'], ['SpecialSpoon', 'spoon'], ['RockCritterEgg', 'rock egg'], '→', ['SavoryDough_Recipe', 'salty dough']);
card(3, 478, 292, 236, 'Maqam shows you Truffleton, the town of the festival. The forest and the mountains lie next to it.');
card(4, 468, 12, 220, 'Felfel is out of pepper. Cerise swaps four for a rock candy and knows who has golden eggs: the Klippers in the mountains.', ['Pepper', '4 pepper'], ['GoldenEgg', 'golden egg']);
card(5, 1022, 322, 204, '“Mix what you feel fit together”, says Maqam, and you know how to bake both cakes.', ['CakeWithRockCandy_Dish', 'sweet'], ['SpicyCakeWithPepper_Dish', 'savoury']);
card(6, 1022, 512, 204, 'Chef Comb tastes one cake. The sweet one is a “masterpiece”, the savoury one “uninspired”.', ['CakeWithRockCandy_Dish', '**wins**'], ['SpicyCakeWithPepper_Dish', '**loses**']);
for (const [n, x, y] of [[1, 214, 292], [2, 543, 690], [3, 803, 658], [5, 797, 680], [4, 873, 652], [6, 848, 552], [4, 966, 766]]) pic.add(badge(n, x, y, {size: 21, color: ACT}));

// how to read it
const white = '#eaf6f7', key = (x, words) => text(x, 888, words, {size: 13.5, from: 'middle', color: white});
pic.add(trail([[394, 888], [431, 888]], '#fffdf4'), key(442, 'the order of the story'), pot(606, 888), key(624, 'a pot to cook in'), dot(748, 888), key(759, 'a critter to fight'));
pic.add(s('circle', {cx: 1196, cy: 44, r: 25, fill: 'none', stroke: white, 'stroke-width': 1.4, 'stroke-opacity': .6}), path('M1214 44L1184 38L1189 44L1184 50Z', {fill: white}), text(1196, 82, '+Z in Unity', {size: 13, at: 'middle', from: 'middle', color: white}));
