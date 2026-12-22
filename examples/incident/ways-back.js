// Five places to look for a copy of the database, to scale in time.
// Above the ground: the site and its lights. Below it: the copies, a lane for each place.
const W = 1200, SITE = 226, TOP = 284, LANE = 77, H = TOP + 5 * LANE;
const x = hour => 28 + hour * 26.8, hourAt = px => (px - 28) / 26.8; // hours since January 31, 0:00 UTC
const DAILY = 1, BY_HAND = 17 + 1 / 3, SLOW = 19, LAGS = 23, WIPED = 23.5, BACK = 41, DONE = 42, now = x(WIPED);
const mid = i => TOP + i * LANE + LANE / 2 - 3;

state.real ??= true; // that night, or without the copy taken by hand
const real = state.real, used = real ? BY_HAND : DAILY, home = real ? 4 : 3;
const pic = scene(W, H);

// ---- the city is the site: its lights are on while GitLab.com runs
const roll = chance(4), houses = [], lit = [], dark = [];
for (let a = -4; a < W;) {
  const width = 15 + roll() * 20, tall = 16 + roll() * roll() * 58, t = hourAt(a + width / 2);
  const share = t < SLOW || t > DONE ? .74 : t < WIPED ? .34 : 0;
  houses.push(`M${a} ${SITE}v${-tall}h${width}v${tall}z`);
  for (let b = a + 3.5; b < a + width - 5; b += 5.5)
    for (let y = SITE - tall + 4; y < SITE - 6; y += 7) (roll() < share ? lit : dark).push(`M${b} ${y}h3v3.6h-3z`);
  a += width + (roll() < .25 ? 4 : 0);
}
const shape = (list, fill) => s('path', {d: list.join(''), fill});
const starry = (px, y) => (px < x(4.6) || px > x(20.4) && px < x(29.4)) && !(px > now - 160 && px < now + 215 && y < 150); // at night, and not behind the words

// ---- the ground: a band that says how the site is, and the lanes
const hatch = s('pattern', {id: 'lost-hours', width: 9, height: 9, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)'},
  box(0, 9, 0, 9, {fill: RED, 'fill-opacity': .32}), box(0, 4, 0, 9, {fill: RED, 'fill-opacity': .5}));
pic.add(s('g', {'clip-path': cut(s('rect', {width: W, height: H, rx: 12}))},
  hatch, sky(hourAt(0), hourAt(W), W, SITE), stars(150, 11, starry), shape(houses, '#11183f'), shape(dark, '#242d62'), shape(lit, '#ffdd92'),
  box(0, W, SITE, H - SITE, {fill: GROUND}), data.map((d, i) => box(0, W, TOP + i * LANE, LANE - 4, {fill: LANES[i % 2]})),
  box(0, now, SITE, 24, {fill: LIVE}), box(now, x(DONE), SITE, 24, {fill: '#4a1a35'}), box(x(DONE), W, SITE, 24, {fill: LIVE}),
  box(x(used), now, SITE, 24, {fill: 'url(#lost-hours)'})));
const onBand = {size: 14, from: 'middle', weight: 600};
pic.add(real && text(44, SITE + 12, 'GitLab.com is online', {...onBand, color: INK}),
  text((now + x(DONE)) / 2, SITE + 12, real ? 'offline for around 18 hours' : 'offline, probably just as long', {...onBand, at: 'middle', color: '#ffd0d0'}));
for (const t of [0, 6, 12, 18, 24, 30, 36, 42]) {
  pic.add(line([[x(t), SITE + 24], [x(t), SITE + 30]], {color: PALE}));
  if (t % 24) pic.add(text(x(t), SITE + 45, `${String(t % 24).padStart(2, '0')}:00`, {size: 13, at: 'middle', color: PALE}));
  else pic.add(text(x(t) + (t ? 2 : -14), SITE + 45, t ? 'February 1' : 'January 31', {size: 13, weight: 700, color: '#fff'}));
}

// ---- what lies in a lane: a copy is a drum and stands at its time; what should be there and is not, is dashed
const drum = (t, i, {fill, edge, sign}) => s('g', {fill: fill ?? 'none', stroke: edge, 'stroke-width': 1.8, 'stroke-dasharray': fill ? null : '4 3.5'},
  s('path', {d: `M${x(t) - 15} ${mid(i) - 15}v30a15 5.5 0 0 0 30 0v-30`}), s('ellipse', {cx: x(t), cy: mid(i) - 15, rx: 15, ry: 5.5}),
  sign && s('g', {stroke: 'none'}, text(x(t), mid(i) + 4, sign, {size: 17, at: 'middle', from: 'middle', weight: 700, color: edge})));
const missing = i => [box(14, now - 20, TOP + i * LANE + 6, LANE - 16, {rx: 9, fill: 'none', stroke: '#7683cc', 'stroke-width': 1.5, 'stroke-dasharray': '5 5'}),
  drum(DAILY, i, {edge: '#97a3e6', sign: '?'})];
const reach = (t, i, color, words) => { // the time between a copy and the accident is the work that is lost with it
  const a = x(t) + 22, b = now - 18, y = mid(i) + 25, end = px => line([[px, y - 5], [px, y + 5]], {color, width: 2});
  return [line([[a, y], [b, y]], {color, width: 2}), end(b), end(a), text(b - 6, y - 8, words, {size: 14, at: 'end', weight: 600, color})];
};
const found = {fill: GOLD, edge: '#fff3cf'}, marks = {
  standby: i => [line([[14, mid(i) + 25], [x(LAGS), mid(i) + 25]], {color: LIVE, width: 5}), text(x(LAGS) - 10, mid(i) + 14, 'until ±\u00a023:00', {size: 14, at: 'end', weight: 600, color: LIVE})],
  dump: missing,
  azure: missing,
  daily: i => [drum(DAILY, i, real ? {fill: '#7a5334', edge: AMBER} : found), reach(DAILY, i, real ? AMBER : GOLD, 'almost 24 hours')],
  byhand: i => real ? [drum(BY_HAND, i, found), reach(BY_HAND, i, GOLD, 'roughly 6 hours')] : missing(i)};

const dotted = (hour, from, to) => line([[x(hour), from], [x(hour), to]], {color: GOLD, width: 2, dash: '2 5'});
pic.add(real && [dotted(BY_HAND, 20, SITE), dotted(BY_HAND, TOP, mid(4) - 24)], line([[now, 20], [now, H]], {color: RED, width: 3}));
data.forEach((d, i) => {
  const says = real ? d : {...d, ...d.without}, [sign, color] = {gone: ['✕', RED], old: ['!', AMBER], good: ['✓', GOLD]}[says.status];
  const title = {size: 16, weight: 700}, small = {size: 14, color: PALE};
  pic.add(open(d.id, box(0, W, TOP + i * LANE, LANE - 4, {fill: 'transparent'}), marks[d.id](i),
    text(84, mid(i) - 7, viz.things.get(d.id).name, {...title, color: '#fff'}), text(84, mid(i) + 13, d.note, small),
    text(now + 30, mid(i) - 7, says.found, {...title, color}), text(now + 30, mid(i) + 13, says.why, small),
    badge(sign, now, mid(i), {color, size: 26})));
});
pic.add(arrow([[now + 20, mid(home) + 27], [x(BACK), mid(home) + 27], [x(BACK), SITE + 26]], {color: GOLD, width: 6, corner: 22})); // the way back

// ---- what happened, written into the sky
const say = (px, time, title, more, {at = 'start', width = 215, color = '#fff', strong = color} = {}) => {
  const a = text(px, 18, time, {size: 14, at, from: 'top', weight: 700, color: strong});
  const b = text(px, 18 + a.h, title, {size: 17, at, from: 'top', weight: 700, width, color});
  pic.add(a, b, text(px, 21 + a.h + b.h, more, {size: 14, at, from: 'top', width, color}));
};
const lost = (y, words, how) => text((x(used) + now) / 2, y, words, {at: 'middle', from: 'top', color: '#fff', ...how});
pic.add(open('lost', box(x(used), now, 20, SITE - 20, {fill: 'url(#lost-hours)', opacity: .6}),
  lost(32, real ? '6 hours of changes are lost' : 'Almost 24 hours of changes would be lost', {size: 17, weight: 700, width: real ? 140 : 420}),
  real && lost(80, 'about 5,000 projects, 5,000 comments, 700 new accounts', {size: 14, width: 130})));
if (real) say(x(BY_HAND) - 12, '±\u00a017:20', 'A copy is taken by hand', 'to try something out\non the staging system', {at: 'end', color: INK});
say(now + 14, '±\u00a023:30', 'The live database is emptied by accident', 'A command for the standby runs on the live server.', {width: 190, strong: '#ffa3a3'});
pic.add(dotted(BACK, 20, SITE));
say(x(BACK) - 12, real ? '17:00' : 'some time later', 'The database is back', `as it was at ${real ? '±\u00a017:20' : '01:00'}\nthe day before`, {at: 'end', color: INK});

viz.tools(viz.pickOne({real: 'That night', other: 'If nobody had taken the copy by hand'}, real ? 'real' : 'other', key => { state.real = key === 'real'; viz.redraw(); }));
viz.legend(h('span', {}, 'The whole story in GitLab’s own words: ',
  h('a', {href: 'https://about.gitlab.com/blog/postmortem-of-database-outage-of-january-31/', target: '_blank', rel: 'noreferrer', style: {color: 'inherit'}}, 'Postmortem of database outage of January 31')));
