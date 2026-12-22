// What both drawings share: the colours of the night, the sky and the stars.
const {scene, text, open, badge, arrow, fade, cut, line} = viz.draw, {s, h, state} = viz;
const INK = '#0d1440', PALE = '#b7c1f0', LIVE = '#5fd0f5', GOLD = '#ffd166', RED = '#ff6464', AMBER = '#ffab5c', GROUND = '#0f1536', LANES = ['#1c2560', '#182053'];
const chance = seed => () => (seed = seed * 16807 % 2147483647) / 2147483647; // the same stars and houses every time
const box = (a, b, y, height, how) => s('rect', {x: a, y, width: b - a, height, ...how});

// the sky over one day, as [hour, colour], and the hours at which the sun rises and sets
const BLUES = [[0, '#0c123c'], [4.4, '#131b52'], [6.8, '#34498d'], [9.4, '#80b6dd'], [12, '#93cbec'], [15.2, '#86bce2'], [17.2, '#6d93c9'], [19, '#3b4a90'], [21.2, '#1a2260'], [24, '#0c123c']];
const SUNS = [7.7, 16.9, 31.7, 40.9];
const GLOW = [[0, '#ffd3a1', .95], [.3, '#fba67c', .7], [.62, '#e5809a', .25], [1, '#e5809a', 0]];

const sky = (from, to, width, height) => { // the clock runs from left to right
  const x = t => (t - from) / (to - from) * width;
  const stops = [0, 24].flatMap(day => BLUES.map(([t, color]) => [x(t + day) / width, color]))
    .filter(([at], i, all) => (all[i + 1]?.[0] ?? 2) >= 0 && (all[i - 1]?.[0] ?? -1) <= 1); // those inside, and the next one on each side
  return s('g', {}, box(0, width, 0, height, {fill: fade(stops, {across: true})}),
    SUNS.filter(t => t > from - 4 && t < to + 4).map(t => s('ellipse', {cx: x(t), cy: height, rx: 5.4 / (to - from) * width, ry: height * .64, fill: fade(GLOW, {round: true})})));
};

const stars = (n, seed, where) => { // n of them, but only those for which where(x, y) is true
  const roll = chance(seed), all = Array.from({length: n}, () => [roll() * 1200, roll() * 190, .6 + roll() * .9, .3 + roll() * .5]);
  return s('g', {fill: '#fff'}, all.filter(([x, y]) => where(x, y)).map(([cx, cy, r, opacity]) => s('circle', {cx, cy, r, opacity})));
};
