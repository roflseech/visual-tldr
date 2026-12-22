// The evening on two servers: what they saw, what they did and on which server, and what was behind it.
const W = 1200, LEFT = 122, COL = 179, CARD = 146, SKY = 172, LANE = 88, HIDDEN = SKY + 2 * LANE, H = HIDDEN + 166;
const LATER = '#ffe2a8', at = i => LEFT + i * COL, mid = server => SKY + (server === 'live' ? 0 : LANE) + (LANE - 4) / 2;
state.all ??= true;
state.told ??= new Set(); // with the lowest row hidden: the columns that are open already
const pic = scene(W, H);
const words = (x, y, said, width, how) => text(x, y, said, {size: 14, width, from: 'top', color: PALE, ...how});

pic.add(s('g', {'clip-path': cut(s('rect', {width: W, height: H, rx: 12}))}, sky(19, 24, W, SKY), box(0, W, SKY, H - SKY, {fill: GROUND}),
  box(0, W, SKY, LANE - 4, {fill: LANES[0]}), box(0, W, SKY + LANE, LANE - 4, {fill: LANES[1]})));
const row = (y, name, note, color = '#fff') => pic.add(words(16, y, name, 90, {size: 15, weight: 700, color}), note && words(16, y + 39, note, 90, {size: 13}));
row(18, 'What they saw');
row(mid('live') - 29, 'On the live server', 'db1', LIVE);
row(mid('standby') - 29, 'On the standby', 'db2', PALE);
row(HIDDEN + 14, 'What was behind it', state.all ? '' : 'click a ?');

const card = (i, server, said, how, color = INK) => {
  const t = words(0, 0, said, CARD - 18, {color});
  pic.add(s('rect', {x: at(i), y: mid(server) - 33, width: CARD, height: 66, rx: 9, ...how}), s('g', {transform: `translate(${at(i) + 10} ${mid(server) - t.h / 2})`}, t));
};
const go = (i, server, how) => pic.add(arrow([[at(i - 1) + CARD + 2, mid(data[i - 1].on)], [at(i) - 2, mid(server)]], {color: '#fff', width: 2.5, ...how}));
data.forEach((d, i) => {
  const wrong = !!d.meant, title = words(at(i), 38, d.title, COL - 14, {size: 17, weight: 700, color: '#fff'});
  pic.add(d.time && words(at(i), 18, d.time, COL, {weight: 700, color: wrong ? '#ffa3a3' : LATER}), title, words(at(i), 41 + title.h, d.saw, COL - 16, {color: '#e6eaff'}));
  if (wrong) { // where the command was meant to run
    go(i, 'standby', {dash: true, color: PALE});
    card(i, 'standby', d.meant, {fill: 'none', stroke: PALE, 'stroke-width': 1.6, 'stroke-dasharray': '5 4'}, PALE);
  }
  if (i) go(i, d.on, wrong ? {color: RED, width: 4} : {});
  card(i, d.on, d.did, {fill: wrong ? RED : d.on === 'live' ? LIVE : PALE}, wrong ? '#2a0710' : INK);
  if (state.all || state.told.has(i)) pic.add(d.later && words(at(i), HIDDEN + 14, 'Found out later:', COL, {weight: 700, color: LATER}), words(at(i), HIDDEN + (d.later ? 32 : 14), d.behind, COL - 16));
  else pic.add(viz.press(badge('?', at(i) + 14, HIDDEN + 29, {color: LATER, size: 28}), () => { state.told.add(i); viz.redraw(); }));
});

viz.tools(viz.pickOne({all: 'The whole story', seen: 'Only what they saw and did'}, state.all ? 'all' : 'seen', key => { state.all = key === 'all'; state.told.clear(); viz.redraw(); }));
viz.legend(h('span', {}, 'The technical words, explained from general knowledge:'), viz.ids.map(id => viz.chip(viz.things.get(id))));
