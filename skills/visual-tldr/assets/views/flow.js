// How something runs or unfolds: steps, sequence, layers, loop, timeline, beats.

view('steps', (body, v) => {
  body.append(h('ol', {class: 'steps', start: v.start, style: v.start ? {counterReset: `n ${v.start - 1}`} : {}}, v.steps.map(x => h('li', {}, h('div', {}, x.title && h('h3', {}, inline(x.title)), x.text && words(x.text)), (source(x.image) || x.places?.length) && h('div', {class: 'with'}, source(x.image) && h('img', {src: source(x.image), alt: x.title ?? ''}), refs(x.places))))));
}, {full: false});

view('sequence', (body, v, api) => { // who tells whom what, from top to bottom; what a lane does by itself is a box on it
  const n = v.lanes.length, at = name => v.lanes.findIndex(l => l.name === name), room = api.width, least = Math.max(110, Math.min(200, Math.max(...v.lanes.map(l => wide(l.name, 14, 600) + 40)))), box = h('div', {class: 'seq', style: {gridTemplateColumns: `repeat(${n},minmax(${least}px,1fr))`, minWidth: least * n + 'px'}});
  v.lanes.forEach((l, i) => box.append(h('div', {class: 'life', style: {left: `${(i + .5) / n * 100}%`}}), h('div', {class: 'lane', style: {gridColumn: i + 1, gridRow: 1}, title: l.text}, sized(pic(l), 20), l.name)));
  v.arrows.forEach((a, i) => {
    const line = {gridRow: i + 2};
    if (a.group) { box.append(h('div', {class: 'part', style: line}, a.group)); return; }
    const from = at(a.from), to = at(a.to), act = a.places?.length ? () => a.places.forEach(openCode) : null, tellIt = () => a.places?.length ? ['Open the code', ...a.places.map(spot)] : null;
    if (from === to) { box.append(press(hover(h('div', {class: 'own', style: {...line, gridColumn: from + 1}}, inline(a.text ?? '')), tellIt), act)); return; }
    const left = Math.min(from, to), right = Math.max(from, to), half = 50 / (right - left + 1);
    box.append(press(hover(h('div', {class: `msg ${to > from ? 'right' : 'left'}${a.dash ? ' back' : ''}`, style: {...line, gridColumn: `${left + 1} / ${right + 2}`, margin: `0 ${half}%`}}, h('span', {}, inline(a.text ?? ''))), tellIt), act));
  });
  body.append(h('div', {class: least * n > room ? 'scroll' : ''}, box));
  if (v.arrows.some(a => a.places?.length)) api.legend(h('span', {}, 'Click a step to open its code'), v.arrows.some(a => a.dash) && h('span', {}, 'dashed: an answer'));
  api.data(() => [['', 'From', 'To', 'What'], v.arrows.filter(a => !a.group).map((a, i) => [i + 1, a.from, a.to === a.from ? 'itself' : a.to, a.text ?? ''])]);
});

view('layers', (body, v) => {
  const chipOf = x => x.thing ? chip(THINGS.get(x.thing), {new: x.new}) : h('span', {class: 'chip'}, x.text);
  body.append(h('div', {class: 'layers'}, v.layers.map((l, i) => h('div', {class: 'layer', style: {'--tint': l.kind && D.kinds[l.kind] ? slotVar(D.kinds[l.kind].color) : `var(--s${i % 8 + 1})`}}, h('div', {}, h('h3', {}, l.name), l.text && h('p', {}, inline(l.text)), refs(l.places)), h('div', {class: 'chips'}, l.items.map(chipOf))))));
}, {full: false});

view('loop', (body, v, api) => {
  const R = 36, angle = (i, n) => i / n * 2 * Math.PI - Math.PI / 2, rings = v.loops.map((l, k) => {
    const n = l.steps.length, stops = l.steps.map((x, i) => { const a = angle(i, n), e = h('div', {class: 'stop', style: {left: 50 + Math.cos(a) * R + '%', top: 50 + Math.sin(a) * R + '%', borderColor: slotVar(k + 1)}}, sized(pic(x), 24), h('b', {}, x.name), x.text && h('small', {}, inline(x.text))); return x.places?.length ? press(e, () => x.places.forEach(openCode)) : e; });
    const [head, marker] = arrowHead('var(--ink-2)'), svg = s('svg', {viewBox: '0 0 460 460'}, s('defs', {}, marker));
    return {n, stops, head, svg, box: h('div', {class: 'loop', style: {'--tint': slotVar(k + 1)}}, svg, h('div', {class: 'mid'}, l.name && h('b', {}, l.name), l.text && h('small', {}, inline(l.text))), stops)};
  });
  body.append(h('div', {class: 'loops', style: v.loops.length === 1 ? {maxWidth: 520, margin: '0 auto'} : {}}, rings.map(r => r.box)));
  api.width; // the boxes are measured, so this is drawn again when the width changes
  for (const {n, stops, head, svg, box} of rings) { // arcs start where one box ends and stop where the next one begins
    const k = 460 / box.clientWidth, r = R * 4.6, step = 2 * Math.PI / n, p = x => [230 + Math.cos(x) * r, 230 + Math.sin(x) * r], half = stops.map(e => [e.offsetWidth * k / 2 + 5, e.offsetHeight * k / 2 + 5]);
    const covers = (i, x) => { const [a, b] = p(x), [c, d] = p(angle(i, n)); return Math.abs(a - c) < half[i][0] && Math.abs(b - d) < half[i][1]; };
    for (let i = 0; i < n && n > 1; i++) {
      let from = angle(i, n), to = from + step;
      const end = to;
      while (from < end && covers(i, from)) from += .01;
      while (to > from && covers((i + 1) % n, to)) to -= .01;
      if (to - from > .04) svg.append(s('path', {d: `M${p(from)}A${r} ${r} 0 0 1 ${p(to)}`, fill: 'none', stroke: 'var(--ink-2)', 'stroke-width': 1.8, 'marker-end': `url(#${head})`}));
    }
  }
}, {full: false});

view('timeline', (body, v, api) => {
  const told = [v.from, v.to, ...v.rows.flatMap(r => [...(r.bars ?? []).flatMap(b => [b.from, b.to]), ...(r.marks ?? []).map(m => m.at)]), ...(v.marks ?? []).map(m => m.at)], dated = told.some(x => typeof x === 'string'), clock = told.some(x => /\d[ T]\d/.test(x));
  const time = x => typeof x === 'number' ? x : Date.parse(/\d[ T]\d/.test(x) ? x.replace(' ', 'T') + 'Z' : (x.length < 8 ? x + '-01' : x) + 'T00:00Z'); // the same in every time zone
  const ends = [...v.rows.flatMap(r => [...(r.bars ?? []).flatMap(b => [time(b.from), time(b.to)]), ...(r.marks ?? []).map(m => time(m.at))]), ...(v.marks ?? []).map(m => time(m.at)), ...[v.from, v.to].filter(x => x !== undefined).map(time)], W = api.width, left = Math.min(W * .3, 220, Math.max(...v.rows.map(r => wide(r.name ?? '', 13, 600))) + 14), names = v.rows.map(r => wrap(r.name ?? '', left - 10, 13, 600));
  const x = (dated ? d3.scaleUtc : d3.scaleLinear)([Math.min(...ends), Math.max(...ends)], [left, W - 12]);
  const lanes = v.rows.map(r => { const rows = []; for (const b of [...(r.bars ?? [])].sort((a, c) => time(a.from) - time(c.from))) { let i = rows.findIndex(end => end <= time(b.from)); if (i < 0) i = rows.length; rows[i] = time(b.to); b.row = i; } const low = (r.marks ?? []).some(m => { const a = x(time(m.at)); return (r.bars ?? []).some(b => !b.row && x(time(b.from)) < a + 16 + wide(m.name ?? '') && x(time(b.to)) > a - 10); }); r.below = low ? rows.length : 0; return Math.max(1, rows.length + low); }), tall = v.rows.map((r, i) => Math.max(lanes[i] * 30, names[i].length * 17 + 6)), H = 34 + total(tall) + v.rows.length * 8 + 8; // marks that would lie on a bar stand below the bars
  const root = s('svg', {width: W, height: H, class: 'fits', role: 'group'}), ticks = x.ticks(Math.max(3, (W - left) / 110));
  const said = (t, how) => new Date(t).toLocaleString('en-GB', {...how, timeZone: 'UTC'}), midnight = t => +t % 864e5 === 0, hour = {hour: '2-digit', minute: '2-digit'}, date = {day: 'numeric', month: 'short'};
  const write = clock ? (t, i) => said(t, midnight(t) ? date : i || ticks.some(midnight) ? hour : {...date, ...hour}) : dated ? x.tickFormat() : t => withUnit(num(t), v.unit); // the day stands at midnight
  root.append(s('g', {}, ticks.map((t, i) => [s('line', {class: 'gridline', x1: x(t), x2: x(t), y1: 24, y2: H}), s('text', {class: 'dim', x: x(t), y: 14, 'text-anchor': x(t) > W - 40 ? 'end' : x(t) < left + 20 ? 'start' : 'middle'}, write(t, i))])));
  const colors = new Map([...new Set(v.rows.flatMap(r => (r.bars ?? []).map(b => b.kind ?? r.kind ?? '')))].sort((a, b) => (a !== '') - (b !== '')).map((k, i) => [k, i < 8 ? i + 1 : 0])), of = (b, r) => { const k = b.kind ?? r.kind ?? ''; return slotVar(D.kinds[k] ? D.kinds[k].color : colors.get(k)); }, day_ = t => dated ? said(t, {...date, year: 'numeric', ...(clock ? hour : {})}) : withUnit(num(t), v.unit);
  for (const m of v.marks ?? []) root.append(s('line', {class: 'refline', x1: x(time(m.at)), x2: x(time(m.at)), y1: 20, y2: H})); // behind the bars, so that no line runs through their words
  let y = 30;
  v.rows.forEach((r, i) => {
    names[i].forEach((line, k) => root.append(s('text', {x: 0, y: y + 18 + k * 17, style: 'font-size:13px;font-weight:600'}, fit(line, left - 10, 13, 600))));
    const used = [], bars = [...(r.bars ?? [])].sort((a, c) => time(a.from) - time(c.from)); // used: how far each lane is taken, names included
    for (const b of bars) {
      const a = x(time(b.from)), w = Math.max(4, x(time(b.to)) - a), text = b.name ?? '', long = wide(text), color = of(b, r), next = bars.find(o => o.row === b.row && time(o.from) > time(b.from)), free = next ? x(time(next.from)) - 4 : W;
      // A name stands in its bar, else after it, else before it. Without room for it whole, it is shortened in the bar, or left to the window that hovering opens.
      const where = long < w - 12 ? 'in' : a + w + 6 + long < free ? 'after' : a - 6 - long > (used[b.row] ?? left) ? 'before' : 'in', words = where !== 'in' || long < w - 12 ? text : w > 56 ? fit(text, w - 12) : '';
      used[b.row] = a + w + (where === 'after' ? 12 + long : 0);
      const g = s('g', {}, s('rect', {x: a + 1, y: y + b.row * 30 + 2, width: w - 2, height: 23, rx: 4, fill: color, 'fill-opacity': b.done === false ? .35 : 1}), words && s('text', {x: where === 'in' ? a + 7 : where === 'after' ? a + w + 6 : a - 6, y: y + b.row * 30 + 18, 'text-anchor': where === 'before' ? 'end' : null, style: where === 'in' ? `fill:${b.done === false ? 'var(--ink)' : inkOn(real(color))}` : null, class: where === 'in' ? null : 'halo'}, words)); hover(g, () => [text || r.name, `${day_(time(b.from))} to ${day_(time(b.to))}`, b.text]); if (b.places?.length) press(g, () => b.places.forEach(openCode)); root.append(g); }
    for (const m of r.marks ?? []) root.append(hover(s('g', {}, s('path', {d: `M${x(time(m.at))} ${y + r.below * 30 + 3}l9 10l-9 10l-9 -10z`, fill: 'var(--ink)', stroke: 'var(--surface)', 'stroke-width': 1.5}), m.name && s('text', {x: x(time(m.at)) + 13, y: y + r.below * 30 + 18, class: 'halo'}, m.name)), () => [m.name, day_(time(m.at)), m.text]));
    y += tall[i] + 8; if (i < v.rows.length - 1) root.append(s('line', {class: 'gridline', x1: 0, x2: W, y1: y - 4, y2: y - 4}));
  });
  for (const m of v.marks ?? []) { const px = x(time(m.at)); root.append(s('text', {x: px + (px > W - 90 ? -5 : 5), y: H - 5, class: 'halo strong', 'text-anchor': px > W - 90 ? 'end' : 'start'}, m.name)); }
  body.append(root);
  if (colors.size > 1) api.legend([...colors].filter(([k]) => k).map(([k, c]) => keyed(D.kinds[k] ? slotVar(D.kinds[k].color) : slotVar(c), kindName(k), '')));
  api.data(() => [['Row', 'What', 'From', 'To'], v.rows.flatMap(r => (r.bars ?? []).map(b => [r.name ?? '', b.name ?? '', String(b.from), String(b.to)]))]);
});

view('beats', (body, v, api) => { // stages across, aspects down; a thing is marked where it first appears
  const all = v.rows.flatMap(r => r.cells.flat()).map(x => x.thing).filter(Boolean), again = v.new ?? new Set(all).size < all.length; // where nothing comes back, everything would be new
  const seen = new Set(), rows = v.rows.map(r => ({...r, name: r.field ? say(r.name, r.field) : r.name, cells: r.cells.map(c => c.map(x => ({...x, new: x.new ?? (again && !!x.thing && !seen.has(x.thing) && (seen.add(x.thing), true))})))})), headOf = x => x.field ? say(x.name, x.field) : x.name, curveName = v.curveField ? label(v.curveField) : v.curveName ?? 'Intensity', chipOf = x => x.same ? h('span', {class: 'chip', style: {background: 'none', paddingLeft: 0, color: 'var(--ink-2)'}}, '→ as before') : x.thing ? chip(THINGS.get(x.thing), {new: x.new, extra: besides(THINGS.get(x.thing), v.show)}) : h('span', {class: 'chip', style: {background: 'none', paddingLeft: 0}}, h('span', {}, inline(x.text)));
  const table = h('table', {class: 'beats'}, h('thead', {}, h('tr', {}, h('th', {}, ''), v.stages.map(x => h('th', {}, h('b', {}, headOf(x)), x.text && h('small', {}, inline(x.text)))))), h('tbody', {}, v.curve && h('tr', {}, h('td', {}, curveName), h('td', {colspan: v.stages.length, class: 'curve'})), rows.map(r => h('tr', {}, h('td', {}, r.name), r.cells.map(c => h('td', {}, h('div', {class: 'chips'}, c.map(chipOf))))))));
  body.append(h('div', {class: 'scroll'}, table));
  if (v.curve) {
    const cell = table.querySelector('.curve'), W = Math.max(cell.clientWidth - 12, 200), H = 84, heads = [...table.querySelectorAll('thead th')].slice(1), x0 = cell.getBoundingClientRect().left, xs = heads.map(e => e.getBoundingClientRect().left - x0 + Math.min(60, e.offsetWidth / 2)), y = d3.scaleLinear([Math.min(0, ...v.curve), Math.max(...v.curve)], [H - 10, 22]), pts = v.curve.map((n, i) => [xs[i], y(n)]);
    api.width; // drawn again when the width changes
    cell.append(h('div', {style: {height: H + 'px'}}), s('svg', {width: W, height: H, style: 'position:absolute;left:0;top:8px'}, s('path', {d: d3.area().curve(d3.curveMonotoneX).x(p => p[0]).y0(H - 8).y1(p => p[1])(pts), fill: 'var(--s1)', 'fill-opacity': .1}), s('path', {d: d3.line().curve(d3.curveMonotoneX)(pts), fill: 'none', stroke: 'var(--s1)', 'stroke-width': 2}), pts.map(([a, b], i) => hover(s('g', {}, s('circle', {cx: a, cy: b, r: 14, fill: 'transparent'}), s('circle', {cx: a, cy: b, r: 4.5, fill: 'var(--s1)', stroke: 'var(--surface)', 'stroke-width': 2}), s('text', {x: a, y: b - 9, 'text-anchor': 'middle', class: 'halo'}, num(v.curve[i]))), () => [headOf(v.stages[i]), `${curveName}: ${v.curveField ? say(v.curve[i], v.curveField) : num(v.curve[i])}`]))));
  }
  if (rows.some(r => r.cells.flat().some(x => x.new))) api.legend(h('span', {}, h('span', {class: 'chip new'}, 'Outlined'), 'appears for the first time'));
});
