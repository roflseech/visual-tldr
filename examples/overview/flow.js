// What passes between the parts when somebody types "rg foo": the program in the middle, the terminal left and right of it, the files below.
const {scene, text, open, plate, pill, badge, arrow} = viz.draw, {s, things} = viz;
const W = 1280, H = 580, pic = scene(W, H), FLOW = 'var(--s1)', DEAL = 'var(--s2)', DIM = 'var(--ink-2)';
const mono = (x, y, parts, size = 14) => s('text', {x, y, 'xml:space': 'preserve', style: `font:${size}px ui-monospace,"Cascadia Code",Consolas,monospace`}, parts.map(([said, color, bold]) => s('tspan', {style: `fill:${color};font-weight:${bold ? 700 : 400}`}, said)));
const terminal = (x, y, width, height, lines) => s('g', {}, s('rect', {x, y, width, height, rx: 10, fill: '#1b1d21', stroke: 'var(--axis)', 'stroke-width': 1}),
  [0, 1, 2].map(i => s('circle', {cx: x + 15 + i * 13, cy: y + 14, r: 3.6, fill: '#5b606b'})), lines.map((l, i) => mono(x + 14, y + 44 + i * 22, l)));
const go = (from, to, how) => arrow([from, to], {color: FLOW, width: 2.5, ...how}), said = (x, y, words, how) => text(x, y, words, {size: 13.5, weight: 600, ...how}), aside = (x, y, words, how) => text(x, y, words, {size: 13.5, color: DIM, ...how});

// the program: a frame with its name on top
const L = 186, R = 1050, TOP = 12, BOTTOM = 408;
pic.add(s('rect', {x: L, y: TOP, width: R - L, height: BOTTOM - TOP, rx: 16, fill: 'var(--chip)', stroke: 'var(--axis)', 'stroke-width': 1.2}),
  open('part:core', s('rect', {x: L, y: TOP, width: R - L, height: 66, rx: 16, fill: 'var(--surface)', stroke: FLOW, 'stroke-width': 2}),
    text(L + 54, TOP + 28, '**core**, the program itself', {size: 17}), text(L + 54, TOP + 51, `reads your flags, builds the four parts below and runs them, by default on up to ${data.threads} threads`, {size: 14.5, color: DIM})),
  badge(1, L + 30, TOP + 33, {color: FLOW, size: 26}));

// the four libraries that do the work
const part = (n, id, x, y, width, note) => { const p = plate(id, x, y, width, {text: `**${things.get(id).name}**`, note, icon: 0, size: 16, color: FLOW}); pic.add(p, badge(n, x - 5, y - 5, {color: FLOW, size: 26})); return {l: x, r: x + width, t: y, b: y + p.h, c: x + width / 2}; };
const ig = part(2, 'part:ignore', 216, 128, 214, 'walks the folders and never opens what the rules exclude'), se = part(3, 'part:searcher', 528, 128, 222, `reads the file in pieces of ${data.buffer} KB and cuts out the line around each match`),
  pr = part(5, 'part:printer', 844, 128, 182, 'adds path, line number and colours'), re = part(4, 'part:regex', 592, 314, 222, 'finds foo; with -P the part pcre2 takes its place');
const between = (a, b) => (a + b) / 2, ROW = 168;
pic.add(
  go([ig.l + 60, TOP + 66], [ig.l + 60, ig.t - 3]), said(ig.l + 72, TOP + 88, 'walk ./'),
  go([ig.r, ROW], [se.l - 3, ROW]), said(between(ig.r, se.l), ROW - 10, 'one file', {at: 'middle'}),
  go([se.r, ROW], [pr.l - 3, ROW]), said(between(se.r, pr.l), ROW - 10, 'this line', {at: 'middle'}),
  go([670, se.b + 3], [670, re.t - 3], {both: true}), said(684, se.b + 24, 'next match?'), said(684, re.t - 14, 'here'));

// the two contracts, and what they are good for
const deal = (id, x, y) => pic.add(open(id, pill(x, y, id, {color: DEAL, size: 13})));
deal('Sink', between(se.r, pr.l), ROW + 20);
deal('Matcher', 624, between(se.b, re.t));
pic.add(s('circle', {cx: 856, cy: 303, r: 6, fill: DEAL}), text(870, 308, '**Two contracts**', {size: 13.5}), aside(850, 316, 'are all the searcher knows. Put another engine or printer behind them, and it does not notice.', {width: 182, from: 'top'}));

// in and out
pic.add(terminal(0, TOP, 140, 66, [[['$ ', '#8b919c'], ['rg foo', '#ffffff', true]]]), go([140, TOP + 33], [L - 3, TOP + 33]), aside(2, TOP + 78, 'and what your config file adds, if you have one', {width: 150, from: 'top'}),
  terminal(1096, 116, 184, 84, [[['src/main.rs', '#d98bd6']], [['12', '#6fcf7c'], [':let ', '#e6e6e6'], ['foo', '#ff6b6b', true], [' = 1;', '#e6e6e6']]]), go([pr.r, ROW], [1093, ROW]), aside(1098, 210, 'all matches of a file at once, so that threads never mix', {width: 180, from: 'top'}));

// the files
const FILES = 456, files = [['src/main.rs', 'searched, one match'], ['README.md', 'searched, no match, so nothing is printed'], ['logo.png', 'opened, left at its first NUL byte: binary'], ['target/', 'never opened: listed in .gitignore', true], ['.env', 'never opened: hidden', true]];
pic.add(s('rect', {x: 1, y: FILES, width: W - 2, height: H - FILES - 2, rx: 16, fill: 'none', stroke: 'var(--axis)', 'stroke-width': 1.2, 'stroke-dasharray': '6 5'}), text(22, FILES + 26, '**Your files**, as an example', {size: 14.5}),
  files.map(([name, fate, out], i) => [mono(22 + i * 252, FILES + 58, [[name, out ? DIM : 'var(--ink)', !out]], 14.5), aside(22 + i * 252, FILES + 66, fate, {width: 200, from: 'top'})]).flat());
pic.add(arrow([[ig.c, FILES - 3], [ig.c, ig.b + 3]], {color: DIM, dash: true}), aside(ig.c + 10, BOTTOM + 28, 'names'), arrow([[556, FILES - 3], [556, se.b + 3]], {color: DIM, dash: true}), aside(546, BOTTOM + 28, 'contents', {at: 'end'}));
