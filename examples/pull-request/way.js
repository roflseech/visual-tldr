// The way of one pass through the server, drawn by hand with viz.draw. Everything that has a card opens it when clicked.
const {scene, text, open, plate, pill, badge, bubble, arrow, line, icon} = viz.draw, {s, h} = viz;
const POINT = 'var(--s2)', TIGHT = 'var(--s1)', SAME = 'var(--edge)', SOFT = 'var(--ink-2)';
const ROAD = 178, LEFT = 226, RIGHT = 1130, END = 334, pic = scene(1200, 424), at = i => 284 + i * 112;

// what stands on the road: id, how much this change does there, its name, a word above it, a word below it
const steps = [
  ['genuine', POINT, 'Is the pass genuine?', 'Keys kept apart **for each company**', 'and seven more ways to sign'],
  ['valid', TIGHT, 'For this server, still valid?', '', 'refuses its own passes'],
  ['api', POINT, 'Which API is it for?', '**The pass says it,** if the app does not', ''],
  ['permissions', POINT, 'Which permissions?', '**Never more** than the server offers', ''],
  ['once', TIGHT, 'Was it used before?', '', 'remembered one minute longer'],
  ['who', SAME, 'Who is it here?', '', ''],
  ['store', TIGHT, 'Token is made and stored', '', 'also in the minute after the pass expired'],
  ['tell', POINT, 'The operator is told', '**New:** who got which token', '']];

// the server, with the road from the pass to the token
pic.add(
  s('rect', {x: LEFT, y: 36, width: RIGHT - LEFT, height: END - 36, rx: 14, fill: 'var(--chip)', opacity: .55}),
  text(LEFT + 4, 23, '**The server,** built with this library: eight steps from a pass to a token', {size: 14}),
  line([[LEFT - 30, ROAD], [RIGHT + 14, ROAD]], {width: 9, color: 'var(--axis)'}));

// who comes from outside
pic.add(
  plate('company', 0, 36, 176, {size: 14, icon: 30}),
  arrow([[88, 86], [88, 148]]), text(100, 114, 'signs a pass', {size: 13, color: SOFT}), text(100, 131, 'for an employee', {size: 13, color: SOFT}),
  plate('app', 0, 152, 176, {size: 14, icon: 30}),
  arrow([[178, ROAD], [LEFT + 22, ROAD]], {width: 4, color: 'var(--axis)', head: false}),
  icon('🔓', RIGHT + 36, ROAD, 34), text(RIGHT + 36, ROAD + 40, '**Token** for the app', {size: 13, at: 'middle', width: 66}));

// the pass itself, in the order in which the steps read it
const says = [['iss', 'who signed it'], ['aud', 'for which server'], ['client_id', 'for which app'], ['exp', 'good until when'], ['resource', 'for which API'], ['scope', 'which permissions'], ['jti', 'its number'], ['sub', 'which employee']];
const T = 232, B = T + 186, notch = T + 32, code = (x, y, word) => s('text', {x, y, style: 'font:12.5px ui-monospace,"Cascadia Code",Consolas,monospace;fill:var(--ink)'}, word);
pic.add(
  line([[202, ROAD + 16], [202, notch], [194, notch]], {dash: '2 4', color: SOFT}),
  open('pass',
    s('path', {d: `M9 ${T}H185a9 9 0 0 1 9 9V${notch - 7}a7 7 0 0 0 0 14V${B - 9}a9 9 0 0 1 -9 9H9a9 9 0 0 1 -9 -9V${notch + 7}a7 7 0 0 0 0 -14V${T + 9}a9 9 0 0 1 9 -9z`, fill: 'var(--surface)', stroke: 'var(--axis)', 'stroke-width': 1.2}),
    line([[14, notch], [180, notch]], {dash: '3 4'}),
    text(12, T + 21, '**What the pass says**', {size: 13.5}),
    says.map(([word, means], i) => [code(12, notch + 19 + i * 17, word), text(86, notch + 19 + i * 17, means, {size: 12.5, color: SOFT})])),
  icon('🎫', 202, ROAD - 2, 26));

steps.forEach(([id, color, name, above, below], i) => {
  const x = at(i), main = color === POINT, words = text(x, ROAD + 30, name, {size: 14.5, weight: 650, width: 106, at: 'middle', from: 'top'});
  pic.add(open(id,
    s('rect', {x: x - 54, y: ROAD - 20, width: 108, height: END - ROAD + 10, fill: 'transparent'}),
    above && bubble(x, ROAD - 20, above, {width: i ? 110 : 116, color, size: 13.5}),
    badge(i + 1, x, ROAD, main ? {color, size: 34} : {color, size: 28, hollow: true}), words,
    below && text(x, ROAD + 36 + words.h, below, {size: 13, width: 104, at: 'middle', from: 'top', color: SOFT})));
});

// what the operator writes, and which step asks it
for (const [id, i] of [['f-trusted', 0], ['f-replay', 4], ['f-map', 5], ['f-told', 7]]) {
  const kind = viz.things.get(id).kind;
  pic.add(arrow([[at(i), 380], [at(i), END + 4]], {both: true, color: SOFT, width: 1.6}), open(id, pill(at(i), 395, viz.things.get(id).name, {size: 13, hollow: true, color: {new: POINT, changed: TIGHT}[kind] ?? SAME})));
}
pic.add(text((at(0) + at(4)) / 2 + 4, 388, '**Functions that the operator writes,**\nwhoever runs the server', {size: 13, at: 'middle', from: 'middle', color: SOFT}));

const key = (color, words, ring) => h('span', {class: 'keyed'}, h('i', {class: 'key dot', style: ring ? {boxShadow: `inset 0 0 0 2px ${color}`} : {background: color}}), words);
viz.legend(key(POINT, 'one of the four points of this change'), key(TIGHT, 'also changed', true), key(SAME, 'as before', true));
