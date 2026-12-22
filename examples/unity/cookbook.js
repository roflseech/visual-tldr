// Two lines of recipes from left to right: what goes in, the dish, the cake, and what the judge says.
const {scene, text, open, icon, badge, pill, bubble, arrow} = viz.draw, {s} = viz, d = data;
const W = 1240, ROW = 114, TOP = 100, FOOT = 34, INK2 = 'var(--ink-2)', BROWN = '#7d5a31', HEART = '#c2334d', of = id => viz.things.get(id);
const count = l => l.rows.length + (l.also.length ? 1 : 0), high = l => TOP + count(l) * ROW - 28, pic = scene(W, d.lines.reduce((sum, l) => sum + high(l) + 18, FOOT - 6));

const dish = (id, x, y, r, stays) => [s('circle', {cx: x, cy: y + r * .1, r, fill: '#2b2119', 'fill-opacity': .13}), s('circle', {cx: x, cy: y, r, fill: '#fbf3e2', stroke: stays ? BROWN : '#e2d3b6', 'stroke-width': stays ? 2.2 : 1.2, 'stroke-dasharray': stays ? '5 4' : null}), icon(id, x, y, r * 1.5)];
const thing = (id, x, y, r, second, {times = 1, stays, eaten, wide = 124} = {}) => {
  const heals = eaten && of(id).heals;
  return open(id, dish(id, x, y, r, stays), times > 1 && badge(`${times}×`, x + r * .8, y - r * .72, {size: 24, color: BROWN}), heals && pill(x + r * (r > 50 ? .92 : 1.12), y - r * .56, `♥ ${heals}`, {color: HEART}),
    text(x, y + r + 7, of(id).name, {size: r > 50 ? 16 : 13.5, weight: 600, at: 'middle', from: 'top', width: wide}), second && text(x, y + r + (r > 50 ? 29 : 25), second, {size: 13, at: 'middle', from: 'top', color: INK2, width: 170}));
};
const END = [
  {title: 'The sweet line', sub: 'ends in the cake that wins', quote: '“… masterpiece.”', sign: '✓', color: '#2e8b57', word: 'You win the festival', after: 'An evening on the beach follows, then the credits.'},
  {title: 'The savoury line', sub: 'ends in the cake that loses', quote: '“… uninspired.”', sign: '✗', color: '#c0392b', word: 'You lose', after: 'No ending follows, and there is no second try.'}];

let top = 0;
d.lines.forEach((l, n) => {
  const end = END[n], middle = top + TOP + (count(l) - 1) * ROW / 2 - 14;
  pic.add(s('rect', {x: 0, y: top, width: W, height: high(l), rx: 14, fill: 'var(--chip)'}), text(26, top + 36, end.title, {size: 19, weight: 700}), text(26, top + 57, end.sub, {size: 14, color: INK2}));
  [...l.rows, ...l.also.map(([id, times]) => ({id, times}))].forEach((row, i, all) => {
    const y = top + TOP + i * ROW - 14, into = middle - 14 + (i - (all.length - 1) / 2) * 27;
    pic.add(arrow([[552, y], [670, y], [692, into], [731, into]], {corner: 22, color: 'var(--edge)', width: 2.5}));
    if (!row.dish) return pic.add(thing(row.id, 507, y, 28, d.source[row.id], {times: row.times}));
    row.parts.forEach(([part, times, stays], k) => {
      const x = 368 - (row.parts.length - 1 - k) * 130;
      pic.add(thing(part, x, y, 28, d.source[part], {times, stays}), k > 0 && text(x - 65, y, '+', {size: 20, at: 'middle', from: 'middle', color: INK2}));
    });
    pic.add(arrow([[410, y], [456, y]], {color: INK2, width: 2.5}), thing(row.dish, 507, y, 34, d.teacher[row.dish], {eaten: true}));
  });
  pic.add(thing(l.cake, 802, middle - 14, 62, d.teacher[l.cake], {eaten: true, wide: 260}), text(802, middle + 98, l.total, {size: 13, at: 'middle', from: 'top', color: INK2, width: 260}));
  pic.add(arrow([[876, middle - 14], [938, middle - 14]], {color: INK2, width: 2.5}), open('LegendaryChef', s('circle', {cx: 974, cy: middle - 14, r: 25, fill: '#fff', stroke: '#33281c', 'stroke-width': 2}), icon('LegendaryChef', 974, middle - 14, 32)), bubble(1004, middle - 14, `**${end.quote}**`, {tail: 'left', size: 17}));
  pic.add(badge(end.sign, 962, middle + 42, {size: 24, color: end.color}), text(982, middle + 42, end.word, {size: 16, weight: 700, from: 'middle'}), text(950, middle + 61, end.after, {size: 14, from: 'top', width: 270, color: INK2}));
  top += high(l) + 18;
});
const y = top + 8, say = (x, words) => text(x, y, words, {size: 13.5, from: 'middle', color: INK2}), first = pill(42, y, '♥ 20', {color: HEART});
pic.add(first, say(70, 'health you get back when you eat it'), s('circle', {cx: 326, cy: y, r: 10, fill: '#fbf3e2', stroke: BROWN, 'stroke-width': 2.2, 'stroke-dasharray': '5 4'}), say(344, 'a tool: the pot does not use it up'));
