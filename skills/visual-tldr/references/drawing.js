// A whole drawn by hand with viz.draw: a web shop as an iceberg. Whatever has a card opens it when clicked.
const {scene, text, open, plate, pill, badge, bubble, arrow, fade, cut, line, axis} = viz.draw, {s} = viz;
const W = 1200, LEFT = 100, SEA = 190, down = lines => SEA + lines * .0165, pic = scene(W, 640); // the depth is to scale: 1,000 lines of code are 16.5 of the drawing
const frame = () => s('rect', {x: LEFT, y: 20, width: W - LEFT, height: 600, rx: 12, fill: fade(['#d6ecf7', '#f3fafd'])});

// sky, water, and the ice above and below it
const ice = [[330, SEA], [420, 120], [500, 138], [600, 48], [700, 126], [800, 104], [900, SEA], [1010, 300], [980, 430], [800, 560], [560, 596], [330, 520], [210, 380], [230, 260]];
pic.add(
  s('g', {'clip-path': cut(frame())}, frame(),
    s('rect', {x: LEFT, y: SEA, width: W, height: 440, fill: fade(['#2f7ea6', '#0d3550'])}),
    s('polygon', {points: ice.map(p => p.join()).join(' '), fill: fade(['#ffffff', '#dbeef6', '#9cc7da', '#4d8cab'])}),
    line([[LEFT, SEA], [W, SEA]], {color: '#ffffff', width: 2})),
  axis(LEFT - 6, [0, 5000, 10000, 15000, 20000, 25000], down, 'lines'));

// what a visitor sees, and what carries it
const row = (ids, x, y, width) => ids.forEach((id, i) => pic.add(plate(id, x + i * (width + 14), y, width)));
row(['storefront', 'checkout'], 480, 144, 120);
row(['cart', 'search', 'admin'], 400, 226, 128);
row(['catalog', 'orders', 'payments', 'users'], 300, 330, 138);
row(['stock', 'shipping', 'mail'], 400, 434, 128);
row(['database'], 556, 520, 138);

// one order on its way down, and a word about it
const go = (n, from, to, how = {}) => pic.add(arrow([from, to], {color: '#d9480f', width: 4, ...how}), badge(n, from[0] + (how.bend ? 62 : -20), from[1] + 22, {color: '#d9480f'}));
go(1, [736, 164], [830, 326], {bend: -46}); go(2, [677, 186], [677, 326]); go(3, [677, 374], [677, 516]);
pic.add(bubble(1000, 344, 'Nobody sees these, and nine of ten bugs of last year were here.', {width: 170, tail: 'left'}), pill(1060, 60, 'made-up numbers', {hollow: true, color: '#0d3550'}));
pic.add(text(LEFT + 22, 50, '**What the visitor sees**', {size: 17, color: '#0d3550'}), text(LEFT + 22, 226, '**What carries it**', {size: 17, color: '#ffffff'}));
