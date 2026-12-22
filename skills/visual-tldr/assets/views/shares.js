// Shares, heatmaps and places: matrix, treemap, field (a sampled grid such as a height map), map (points and areas on a picture).

view('matrix', (body, v, api) => {
  const st = api.state, name = x => x.thing ? THINGS.get(x.thing).name : x.name, flat = v.values.flat().filter(x => x !== null && x !== undefined && x !== ''), wordsOnly = v.scale === 'words' || flat.length > 0 && flat.every(x => typeof x === 'string');
  const n = x => typeof x === 'number' ? x : typeof x === 'boolean' ? +x : null, nums = (v.cases ? Object.values(v.cases).flatMap(c => (c.values ?? api.first.values).flat()) : flat).map(n).filter(x => x !== null), center = v.center ?? 0, high = v.max ?? Math.max(...nums, 0), low = Math.min(...nums, 0), around = v.scale === 'sides', span = around ? Math.max(v.max !== undefined ? Math.abs(v.max - center) : Math.max(...nums.map(x => Math.abs(x - center))), 1e-9) : Math.max(high - Math.min(0, low), 1e-9);
  if (v.colors) { const known = given.matrix ??= new Map(); for (const [word, n] of Object.entries(v.colors)) known.set(word, n); }
  const slots = wordsOnly ? slotsFor('matrix', flat) : null, tone = x => x === null || x === undefined || x === '' ? null : wordsOnly ? real(slotVar(slots.get(x))) : around ? sides(clamp((n(x) - center) / span, -1, 1)) : ramp((n(x) - Math.min(0, low)) / span);
  const plus = around && !center && nums.some(x => x < 0) ? x => x > 0 ? '+' : '' : () => '', short = x => typeof x === 'number' ? plus(x) + brief(x) : x === true ? '✓' : String(x); // differences show their sign
  let rs = v.rows.map((_, i) => i), cs = v.columns.map((_, i) => i);
  const inOrder = list => { const names = list.map(name), ns = names.map(x => parseFloat(x.replace(/^[^\d]*?(?=[−-]?\d)/, '').replace('−', '-').replace(/,(?=\d{3})/g, ''))), up = names.length > 2 && ns.every(isFinite) && new Set(names.map(x => x.replace(/[−-]?\d.*/, ''))).size === 1; return up && (ns.every((x, i) => !i || x > ns[i - 1]) || ns.every((x, i) => !i || x < ns[i - 1])); }; // nights, depths and prices keep their place
  const still = [inOrder(v.rows), inOrder(v.columns)], sort = st.sort ?? (v.sort || 'given'), rowSum = i => total(v.values[i], n), colSum = j => total(v.values, r => n(r[j]));
  if (sort === 'total') { if (!still[0]) rs.sort((a, b) => rowSum(b) - rowSum(a)); if (!still[1]) cs.sort((a, b) => colSum(b) - colSum(a)); }
  if (sort === 'alike') { // rows that look alike come to stand together: start with the fullest, always go on with the most similar one
    const near = (a, b) => { let d = 0, x = 0, y = 0; for (let i = 0; i < a.length; i++) { d += a[i] * b[i]; x += a[i] ** 2; y += b[i] ** 2; } return x && y ? d / Math.sqrt(x * y) : -1; };
    const chain = vectors => { const left = new Set(vectors.keys()), sums = vectors.map(r => total(r)), out = [[...left].sort((a, b) => sums[b] - sums[a])[0]]; left.delete(out[0]); while (left.size) { const last = vectors[out.at(-1)], next = [...left].sort((a, b) => near(vectors[b], last) - near(vectors[a], last) || sums[b] - sums[a])[0]; out.push(next); left.delete(next); } return out; };
    const grid = v.values.map(r => r.map(x => n(x) ?? (x ? 1 : 0)));
    if (v.square) rs = cs = chain(grid.map((r, i) => [...r, ...grid.map(q => q[i])])); else { if (!still[0]) rs = chain(grid); if (!still[1]) cs = chain(v.columns.map((_, j) => grid.map(r => r[j]))); }
  }
  if (v.sort !== false && !wordsOnly && Math.min(rs.length, cs.length) > 2 && (rs.length > 4 && !still[0] || cs.length > 4 && !still[1])) api.tools(pickOne({given: 'As given', total: 'Biggest first', alike: 'Alike together'}, sort, x => { st.sort = x; api.redraw(); }));
  const icons = [...v.rows, ...v.columns].some(x => x.thing && shown_(THINGS.get(x.thing))), W = api.width, left = Math.min(230, Math.max(...v.rows.map(r => wide(name(r), 12.5))) + (icons ? 26 : 0) + 14, W * .32), sums = v.totals ? 62 : 0;
  const cell = clamp((W - left - sums - 8) / cs.length, 15, v.columns.length < 4 ? 230 : v.columns.length < 7 ? 150 : 96), tall = clamp(cell, 18, icons ? 32 : 28), upright = Math.max(...v.columns.map(c => wide(name(c), 12))) + (icons ? 22 : 0) < cell - 6, longest = Math.min(170, Math.max(...v.columns.map(c => wide(name(c), 12))) + (icons ? 22 : 0));
  const top = upright ? 26 : Math.ceil(longest * .72) + 16, right = upright ? 0 : Math.ceil(longest * .72), w = left + cs.length * cell + sums, t = top + rs.length * tall + (v.totals ? tall + 4 : 0) + (v.rowLabel || v.columnLabel ? 0 : 0);
  const root = s('svg', {width: w + right, height: t, class: 'fits', role: 'group'}), marks = s('g'), heads = [], sides_ = [];
  const headOf = x => { const th = x.thing && THINGS.get(x.thing); return [th, th && shown_(th)]; };
  cs.forEach((j, k) => { const c = v.columns[j], [th, p] = headOf(c), x = left + (k + .5) * cell, g = s('g', {transform: upright ? `translate(${x} ${top - 9})` : `translate(${x + 3} ${top - 6}) rotate(-45)`}, p && stamp(th, upright ? -wide(name(c)) / 2 - 2 : 9, -5, 18), s('text', {x: upright ? p ? 11 : 0 : p ? 22 : 0, y: 0, 'text-anchor': upright ? 'middle' : 'start'}, fit(name(c), 170 - (p ? 22 : 0)))); heads[j] = g; root.append(th ? press(hover(g, () => about(th)), () => openThing(th)) : g); });
  rs.forEach((i, k) => { const r = v.rows[i], [th, p] = headOf(r), y = top + (k + .5) * tall, room = left - 14 - (icons ? 24 : 0), text = fit(name(r), room, 12.5), g = s('g', {transform: `translate(${left - 8} ${y})`}, p && stamp(th, -10, 0, 20), s('text', {x: p ? -26 : 0, y: 4, 'text-anchor': 'end', style: 'font-size:12.5px'}, text)); sides_[i] = g; root.append(th ? press(hover(g, () => about(th)), () => openThing(th)) : g); });
  const big = Math.max(...flat.map(x => wide(short(x)))), write = cell > big + 5 && tall >= 18, find = (a, b) => D.links.filter(l => l.from === a && l.to === b);
  const cross = (i, j) => { [...heads, ...sides_].forEach(g => g && (g.style.fontWeight = '')); for (const g of [heads[j], sides_[i]]) if (g) g.querySelector('text').style.fontWeight = 600; };
  const clear = () => [...heads, ...sides_].forEach(g => g && (g.querySelector('text').style.fontWeight = ''));
  rs.forEach((i, a) => cs.forEach((j, b) => {
    const x = v.values[i][j], own = v.square && i === j, color = tone(x), px = left + b * cell, py = top + a * tall, link = v.rows[i].thing && v.columns[j].thing && x !== null ? find(v.rows[i].thing, v.columns[j].thing)[0] : null;
    const g = s('g', {}, s('rect', {x: px + 1, y: py + 1, width: cell - 2, height: tall - 2, rx: 3, fill: color ?? 'var(--none)', 'fill-opacity': color ? 1 : own ? 1 : .45}), color && write && s('text', {x: px + cell / 2, y: py + tall / 2 + 4, 'text-anchor': 'middle', style: `fill:${inkOn(color)}`}, short(x)));
    if (color || !own) hover(g, () => [`${name(v.rows[i])} → ${name(v.columns[j])}`, color ? typeof x === 'number' ? plus(x) + withUnit(num(x), v.unit) : x === true ? 'yes' : String(x) : 'nothing', link?.text], () => cross(i, j), clear);
    if (link?.places?.length) press(g, () => link.places.forEach(openCode));
    marks.append(g);
  }));
  if (v.totals) { rs.forEach((i, a) => marks.append(s('text', {x: left + cs.length * cell + sums - 6, y: top + (a + .5) * tall + 4, 'text-anchor': 'end', class: 'strong'}, brief(rowSum(i))))); cs.forEach((j, b) => cell > 26 && marks.append(s('text', {x: left + (b + .5) * cell, y: top + (rs.length + .5) * tall + 6, 'text-anchor': 'middle', class: 'strong'}, brief(colSum(j))))); }
  root.append(marks);
  body.append(h('div', {class: 'scroll'}, root));
  if (v.rowLabel || v.columnLabel) api.legend(h('span', {}, [v.rowLabel && `Rows: ${v.rowLabel}`, v.columnLabel && `columns: ${v.columnLabel}`].filter(Boolean).join(', ')));
  if (wordsOnly) api.legend([...slots].map(([k, c]) => keyed(slotVar(c), k, ''))); else if (around) { const a = Math.max(center - span, Math.min(center, ...nums)), b = Math.min(center + span, Math.max(center, ...nums)); api.legend(rampKey('', plus(a) + withUnit(num(a), v.unit), plus(b) + withUnit(num(b), v.unit), x => sides((a + x * (b - a) - center) / span))); } else if (nums.length && new Set(nums).size > 1) api.legend(rampKey('', withUnit(num(Math.min(0, low)), v.unit), withUnit(num(high), v.unit)));
  api.data(() => [['', ...v.columns.map(name)], v.rows.map((r, i) => [name(r), ...v.values[i].map(x => x === null || x === undefined ? '' : x)])]);
});

view('treemap', (body, v, api) => {
  const st = api.state, all = api.things.filter(t => value(t[v.size]) > 0), nums = numeric(all).filter(f => f !== v.size), by = st.color ?? v.color ?? (v.group ?? 'kind'), tint = coloring(all, by, st.color ? undefined : v.max), shape = st.shape ?? v.shape ?? 'blocks';
  if (!all.length) { body.append(h('p', {class: 'hint'}, `Nothing has a ${label(v.size).toLowerCase()} above 0.`)); return; }
  const ways = [...new Set([v.color, v.group, ...nums, ...(new Set(all.map(t => t.kind)).size > 1 ? ['kind'] : [])].filter(Boolean))];
  if (ways.length > 1) api.tools(choose('Colour', fields(ways), by, x => { st.color = x; api.redraw(); }));
  api.tools(pickOne({blocks: 'Blocks', circles: 'Circles', rings: 'Rings'}, shape, x => { st.shape = x; api.redraw(); }));
  const W = api.width, H = api.height(shape === 'blocks' ? clamp(W * .42, 300, 480) : Math.min(W, 520)), sets = v.group ? groupBy(all, t => String([t[v.group]].flat()[0] ?? 'other')) : null;
  const tree = d3.hierarchy({name: '', children: sets && sets.size > 1 ? [...sets].map(([name, list]) => ({name, children: list.map(t => ({t}))})) : all.map(t => ({t}))}).sum(x => x.t ? value(x.t[v.size]) : 0).sort((a, b) => b.value - a.value);
  const sum = tree.value, root = s('svg', {width: W, height: H, role: 'group'}), nested = tree.height > 1, fillOf = t => tint.numeric ? tint.of(t) : tint.of(t), ink = t => inkOn(fillOf(t));
  const tell = d => d.data.t ? [...about(d.data.t, [...new Set([v.size, by, ...fieldsOf([d.data.t]).slice(0, 4)])]), h('span', {}, `${num(+(d.value / sum * 100).toFixed(1))}% of all`)] : [d.data.name, `${many(d.leaves().length, 'thing')}, ${say(d.value, v.size)}, ${num(+(d.value / sum * 100).toFixed(1))}% of all`];
  const wire = (g, d) => { hover(g, () => tell(d)); if (d.data.t) press(g, doing(d.data.t) ?? (() => openThing(d.data.t))); return g; };
  const nodes = new Map();
  if (shape === 'blocks') {
    d3.treemap().size([W, H]).paddingInner(2).paddingTop(d => d.depth === 1 && nested && d.x1 - d.x0 > 44 && d.y1 - d.y0 > 34 ? 21 : d.depth === 1 && nested ? 2 : 0).round(true)(tree);
    if (nested) for (const d of tree.children) { const w = d.x1 - d.x0; root.append(wire(s('g', {}, s('rect', {x: d.x0, y: d.y0, width: w, height: d.y1 - d.y0, rx: 5, fill: 'var(--chip)'}), w > 44 && d.y1 - d.y0 > 34 && s('text', {x: d.x0 + 6, y: d.y0 + 15, class: 'strong'}, fit(say(d.data.name, v.group), w - 12, 12, 600))), d)); }
    for (const d of tree.leaves()) {
      const t = d.data.t, w = d.x1 - d.x0, k = d.y1 - d.y0, img = shown_(t), g = s('g', {}, s('rect', {x: d.x0, y: d.y0, width: Math.max(1, w), height: Math.max(1, k), rx: 3, fill: fillOf(t), stroke: t.mark ? 'var(--ink)' : null, 'stroke-width': t.mark ? 2.5 : null}));
      const big = img && w > 46 && k > 62, text = w > 34 && k > 17 && fit(t.name, w - 10), style = `fill:${ink(t)};pointer-events:none`;
      if (big) { const z = Math.min(w - 16, k - 46, 64); g.append(stamp(t, d.x0 + w / 2, d.y0 + 6 + z / 2, z)); }
      if (text) g.append(s('text', {x: d.x0 + (big ? w / 2 : 5), y: big ? d.y1 - 24 : d.y0 + 15, 'text-anchor': big ? 'middle' : 'start', class: 'strong', style}, text), k > 36 && s('text', {x: d.x0 + (big ? w / 2 : 5), y: big ? d.y1 - 9 : d.y0 + 30, 'text-anchor': big ? 'middle' : 'start', style}, fit(say(t[v.size], v.size), w - 10)));
      nodes.set(t.id, g); root.append(wire(g, d));
    }
  } else if (shape === 'circles') {
    d3.pack().size([W, H]).padding(d => d.depth ? 3 : 10)(tree);
    if (nested) for (const d of tree.children) root.append(wire(s('g', {}, s('circle', {cx: d.x, cy: d.y, r: d.r, fill: 'var(--chip)'})), d));
    for (const d of tree.leaves()) { const t = d.data.t, img = shown_(t), g = s('g', {}, s('circle', {cx: d.x, cy: d.y, r: d.r, fill: img && d.r > 16 ? 'var(--surface)' : fillOf(t), stroke: img && d.r > 16 ? fillOf(t) : t.mark ? 'var(--ink)' : null, 'stroke-width': img && d.r > 16 ? 2 : t.mark ? 2.5 : null}), img && d.r > 16 ? stamp(t, d.x, d.y, d.r * 1.44) : d.r > 15 && s('text', {x: d.x, y: d.y + 4, 'text-anchor': 'middle', style: `fill:${ink(t)};pointer-events:none`}, fit(t.name, d.r * 1.8))); nodes.set(t.id, g); root.append(wire(g, d)); }
    if (nested) for (const d of tree.children) if (d.r > 26) root.append(s('text', {x: d.x, y: Math.max(13, d.y - d.r + 4), 'text-anchor': 'middle', class: 'halo strong', style: 'pointer-events:none'}, fit(say(d.data.name, v.group), d.r * 2.2, 12, 600)));
  } else {
    const R = H / 2 - 4, g0 = s('g', {transform: `translate(${W / 2} ${H / 2})`}); d3.partition().size([2 * Math.PI, R])(tree); root.append(g0);
    const inner = R * .3, ring = d => inner + (d.depth - 1) * (R - inner) / tree.height, arc = d3.arc().startAngle(d => d.x0).endAngle(d => d.x1).padAngle(.004).padRadius(R / 2).innerRadius(ring).outerRadius(d => (d.children ? ring(d) + (R - inner) / tree.height : R) - 2).cornerRadius(2);
    for (const d of tree.descendants().slice(1)) { const t = d.data.t, a = (d.x0 + d.x1) / 2, r = (ring(d) + (d.children ? ring(d) + (R - inner) / tree.height : R)) / 2, room = (R - inner) / tree.height - 10, thick = (d.x1 - d.x0) * r, g = s('g', {}, s('path', {d: arc(d), fill: t ? fillOf(t) : 'var(--chip)'}), thick > 13 && s('text', {transform: `rotate(${a * 180 / Math.PI - 90}) translate(${r} 0) rotate(${a > Math.PI ? 180 : 0})`, 'text-anchor': 'middle', y: 4, style: `pointer-events:none;${t ? `fill:${ink(t)}` : 'font-weight:600'}`}, fit(t ? t.name : say(d.data.name, v.group), room))); if (t) nodes.set(t.id, g); g0.append(wire(g, d)); }
    g0.append(s('text', {'text-anchor': 'middle', y: -2, class: 'strong', style: 'font-size:16px'}, say(sum, v.size)), s('text', {'text-anchor': 'middle', y: 16, class: 'dim'}, label(v.size).toLowerCase()));
  }
  body.append(root);
  api.legend(h('span', {}, `Size: ${label(v.size).toLowerCase()}`), tint.legend(''), all.some(t => t.mark) && h('span', {}, h('i', {class: 'key', style: {border: '2px solid var(--ink)', background: 'none'}}), 'in this report'));
  api.onFocus(id => { const g = nodes.get(id); if (g) { const p = g.querySelector('rect,circle,path'), was = [p.getAttribute('stroke'), p.getAttribute('stroke-width')]; p.setAttribute('stroke', 'var(--ink)'); p.setAttribute('stroke-width', 4); setTimeout(() => ['stroke', 'stroke-width'].forEach((k, i) => was[i] === null ? p.removeAttribute(k) : p.setAttribute(k, was[i])), 1800); } });
  api.data(() => [['Name', v.group && label(v.group), label(v.size), by !== v.group && by !== v.size && label(by), 'Share %'].filter(Boolean), [...all].sort((a, b) => value(b[v.size]) - value(a[v.size])).map(t => [t.name, ...(v.group ? [say([t[v.group]].flat()[0], v.group)] : []), value(t[v.size]), ...(by !== v.group && by !== v.size ? [say(t[by], by)] : []), +(value(t[v.size]) / sum * 100).toFixed(1)])]);
});

// ---------------------------------------------------------------- a grid of samples
const GROUNDS = { // from the lowest value to the highest, the same in light and dark pages
  earth: ['#12355b', '#1f5f8b', '#3f8fb5', '#8cc3cf', '#e8dcae', '#b9c97a', '#7fa65a', '#5b7f45', '#8a7a55', '#a99a84', '#e9e6e0'], // sea, beach, grass, rock, snow
  depth: ['#0b1f38', '#123a5e', '#1d5a84', '#3580a3', '#5fa7ba', '#98cbca', '#d3e8d9'], // deep water to shallow water
  heat: ['#fff3c4', '#ffd873', '#fbb315', '#f47230', '#dc3c3d', '#861d1e'],
  grey: ['#1d1d1d', '#f2f2f2'],
};
const openField = async l => { // values come zipped, as 16-bit steps between the lowest and the highest
  const bytes = Uint8Array.from(atob(l.data), c => c.charCodeAt(0)), raw = new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer()), out = new Float64Array(l.w * l.h);
  for (let i = 0; i < out.length; i++) { const x = raw[2 * i] | raw[2 * i + 1] << 8; out[i] = x === 65535 ? NaN : l.legend ? x : l.low + x / 65534 * l.span; }
  return out;
};
const lowest = l => l.from ?? l.low, highest = l => l.to ?? l.high; // the ends of the colours
const tones = l => { const of = l.scale === 'sides' ? x => sides(x * 2 - 1) : GROUNDS[l.scale] ? x => along(GROUNDS[l.scale], x) : ramp; return l.reverse ? x => of(1 - x) : of; };
const classesOf = l => Object.entries(l.legend).map(([k, x], i) => ({k: +k, name: typeof x === 'string' ? x : x.name, color: x.color ? namedColor(x.color) : slotVar(i + 1)}));
const tellSample = (l, x) => Number.isNaN(x) ? '–' : l.legend ? classesOf(l).find(q => q.k === x)?.name ?? String(x) : withUnit(num(x), l.unit);
const groundKey = l => l.legend ? classesOf(l).map(x => keyed(x.color, x.name, '')) : [rampKey('', withUnit(num(lowest(l)), l.unit), withUnit(num(highest(l)), l.unit), tones(l)), l.scale === 'earth' && h('span', {}, `dark line: ${withUnit(num(l.sea ?? 0), l.unit)}`)].filter(Boolean);
const paintGround = (l, data, w, tall) => { // one layer as a picture of w by tall pixels
  const small = h('canvas', {width: l.w, height: l.h}), c = small.getContext('2d'), px = c.createImageData(l.w, l.h), sea = l.sea ?? 0, low = lowest(l), high = highest(l), kinds = l.legend && new Map(classesOf(l).map(x => [x.k, rgb(real(x.color))])), around = l.scale === 'sides' ? Math.max(Math.abs(low - (l.center ?? 0)), Math.abs(high - (l.center ?? 0))) || 1 : 0;
  const tone = tones(l), table = Array.from({length: 256}, (_, i) => rgb(tone(i / 255)));
  let sum = 0, many_ = 0; if (l.relief) for (let i = l.w + 1; i < data.length - l.w; i += 3) { const d = data[i + 1] - data[i - 1] + data[i + l.w] - data[i - l.w]; if (d === d) { sum += d * d; many_++; } }
  const steep = 2.6 * Math.sqrt(sum / Math.max(1, many_)) || 1;
  const step = x => l.scale === 'sides' ? (x - (l.center ?? 0)) / around * .5 + .5 : l.scale === 'earth' ? x < sea ? .4 * (x - low) / Math.max(1e-9, sea - low) : .4 + .6 * (x - sea) / Math.max(1e-9, high - sea) : (x - low) / (high - low || 1);
  for (let i = 0; i < data.length; i++) {
    const x = data[i]; if (Number.isNaN(x)) continue;
    let [r, g, b] = kinds ? kinds.get(x) ?? [140, 140, 140] : table[Math.round(clamp(step(x), 0, 1) * 255)];
    if (l.relief && !kinds) { const at = i % l.w, dx = at && at < l.w - 1 ? data[i + 1] - data[i - 1] : 0, dy = i >= l.w && i < data.length - l.w ? data[i + l.w] - data[i - l.w] : 0, shade = 1 - clamp((dx + dy) / steep, -1, 1) * (typeof l.relief === 'number' ? l.relief : .24); r *= shade; g *= shade; b *= shade; }
    px.data.set([r, g, b, 255], i * 4);
  }
  c.putImageData(px, 0, 0);
  const canvas = h('canvas', {width: Math.round(w * 2), height: Math.round(tall * 2), style: {width: w, height: tall, display: 'block', borderRadius: 6}}), k = canvas.getContext('2d');
  k.imageSmoothingEnabled = !kinds && l.smooth !== false; k.imageSmoothingQuality = 'high'; k.drawImage(small, 0, 0, w * 2, tall * 2);
  const lines = l.contours === true ? d3.ticks(low, high, 8) : l.contours ?? (l.scale === 'earth' ? [sea] : []);
  if (lines.length && !kinds) { const path = d3.geoPath(d3.geoTransform({point(x, y) { this.stream.point(x / l.w * w * 2, y / l.h * tall * 2); }}), k); for (const g of d3.contours().size([l.w, l.h]).thresholds(lines)([...data].map(x => Number.isNaN(x) ? l.low : x))) { k.beginPath(); path(g); k.strokeStyle = l.scale === 'earth' && g.value === sea ? 'rgba(0,0,0,.75)' : 'rgba(0,0,0,.35)'; k.lineWidth = g.value === sea ? 2.4 : 1.4; k.stroke(); } }
  return canvas;
};
view('field', async (body, v, api) => {
  const st = api.state; st.values ??= await Promise.all(v.layers.map(openField));
  const now = st.now ?? 0, side = st.side ?? !!(v.side && v.layers.length > 1), W = api.width, ex = v.extent, unit = v.unit ?? '';
  if (v.same) for (const list of groupBy(v.layers.filter(l => !l.legend), l => l.unit ?? '').values()) { const a = Math.min(...list.map(l => l.low)), b = Math.max(...list.map(l => l.high)); for (const l of list) { l.from ??= a; l.to ??= b; } }
  if (v.layers.length > 1) api.tools(!side && pickOne(Object.fromEntries(v.layers.map((l, i) => [i, l.name ?? `Layer ${i + 1}`])), now, x => { st.now = +x; api.redraw(); }), pickOne({'': 'One', side: 'Side by side'}, side ? 'side' : '', x => { st.side = !!x; api.redraw(); }));
  const shown = side ? v.layers.map((_, i) => i) : [now], per = side ? W > 900 ? Math.min(3, v.layers.length) : 2 : 1, gap = 14, axis = ex && !side ? 44 : 0, tallest = api.height(560), box = h('div', {style: {display: 'grid', gridTemplateColumns: `repeat(${per},max-content)`, gap, justifyContent: 'start'}});
  for (const i of shown) {
    const l = v.layers[i], ratio = ex ? Math.abs((ex[3] - ex[1]) / (ex[2] - ex[0])) : l.h / l.w, w = Math.floor(Math.min((W - axis - gap * (per - 1)) / per, (side ? 380 : tallest) / ratio)), tall = Math.round(w * ratio), canvas = paintGround(l, st.values[i], w, tall), cross = h('div', {style: {position: 'absolute', width: 9, height: 9, border: '1.5px solid #000', boxShadow: '0 0 0 1px #fff', borderRadius: '50%', transform: 'translate(-50%,-50%)', pointerEvents: 'none', display: 'none'}});
    const at = e => { const r = canvas.getBoundingClientRect(), fx = clamp((e.clientX - r.left) / r.width, 0, .99999), fy = clamp((e.clientY - r.top) / r.height, 0, .99999); return [fx, fy]; };
    canvas.addEventListener('pointermove', e => { const [fx, fy] = at(e); tipAt(e.clientX, e.clientY, [ex ? `${num(Math.round(ex[0] + fx * (ex[2] - ex[0])))}, ${num(Math.round(ex[1] + fy * (ex[3] - ex[1])))}${unit ? ' ' + unit : ''}` : `${Math.floor(fx * l.w)}, ${Math.floor(fy * l.h)}`, ...v.layers.map((o, j) => row(o.name ?? `Layer ${j + 1}`, tellSample(o, st.values[j][Math.floor(fy * o.h) * o.w + Math.floor(fx * o.w)])))]); box.querySelectorAll('.cross').forEach(q => { q.style.display = 'block'; q.style.left = fx * 100 + '%'; q.style.top = fy * 100 + '%'; }); });
    canvas.addEventListener('pointerleave', () => { tipOff(); box.querySelectorAll('.cross').forEach(q => { q.style.display = 'none'; }); });
    cross.className = 'cross';
    const holder = h('div', {style: {position: 'relative', width: w, height: tall, marginLeft: axis}}, canvas, cross), part = h('figure', {style: {margin: 0}}, side && h('figcaption', {style: {fontWeight: 600, marginBottom: 4}}, l.name), holder);
    if (axis) { const sx = d3.scaleLinear([ex[0], ex[2]], [0, w]), sy = d3.scaleLinear([ex[1], ex[3]], [0, tall]); part.append(s('svg', {width: w + axis + 12, height: 34, style: 'overflow:visible'}, sx.ticks(w / 110).map(q => s('text', {x: axis + sx(q), y: 15, 'text-anchor': 'middle', class: 'dim'}, brief(q))), unit && s('text', {x: axis + w / 2, y: 31, 'text-anchor': 'middle', class: 'dim'}, unit))); holder.append(s('svg', {width: axis, height: tall, style: `position:absolute;left:${-axis}px;top:0;overflow:visible`}, sy.ticks(tall / 80).map(q => s('text', {x: axis - 7, y: sy(q) + 4, 'text-anchor': 'end', class: 'dim'}, brief(q))))); }
    part.append(h('div', {class: 'legend', style: {marginTop: 6, marginLeft: axis}}, groundKey(l), l.text && h('span', {}, l.text))); box.append(part);
  }
  body.append(box);
});

// ---------------------------------------------------------------- points, areas and paths in a place
view('map', async (body, v, api) => {
  const st = api.state; if (v.ground) st.values ??= await openField(v.ground);
  const off = st.off ??= new Set(), pts = v.points, list = pts.map(p => THINGS.get(p.thing)), tint = coloring(list, v.color ?? 'kind'), keyOf = t => String([t[tint.field]].flat()[0]), all = [];
  for (const p of pts) all.push([p.x, p.y]); for (const a of v.areas ?? []) { if (a.points) all.push(...a.points); else if (a.r) all.push([a.x - a.r, a.y - a.r], [a.x + a.r, a.y + a.r]); else all.push([a.x, a.y], [a.x + a.w, a.y + a.h]); } for (const p of v.paths ?? []) all.push(...p.points); for (const p of Array.isArray(v.heat) ? v.heat : v.heat?.points ?? []) all.push(p);
  const [x0, y0, x1, y1] = v.extent ?? (() => { const xs = all.map(p => p[0]), ys = all.map(p => p[1]), a = Math.min(...xs), b = Math.max(...xs), c = Math.min(...ys), d = Math.max(...ys), pad = Math.max(b - a, d - c) * .07 || 1; return v.flip ? [a - pad, d + pad, b + pad, c - pad] : [a - pad, c - pad, b + pad, d + pad]; })();
  const W0 = api.width, ratio = Math.abs((y1 - y0) / (x1 - x0)), H = Math.min(api.height(Math.min(v.image || v.ground ? 640 : clamp(330 + 18 * (pts.length + (v.areas?.length ?? 0) + (v.paths?.length ?? 0)), 380, 640), W0 * ratio)), W0 * ratio), W = Math.min(W0, H / ratio), X = x => (x - x0) / (x1 - x0) * W, Y = y => (y - y0) / (y1 - y0) * H, K = W / Math.abs(x1 - x0);
  const port = surface(body, api, W, H), g = port.ground, svg = s('svg', {width: W, height: H, style: 'pointer-events:auto;overflow:hidden'}), placed = [], names = s('g');
  if (v.ground) { // the sampled ground itself, which tells its value where the pointer is
    const l = v.ground, tell = e => { const r = svg.getBoundingClientRect(), fx = clamp((e.clientX - r.left) / r.width, 0, .99999), fy = clamp((e.clientY - r.top) / r.height, 0, .99999); return [tellSample(l, st.values[Math.floor(fy * l.h) * l.w + Math.floor(fx * l.w)]), `${l.name ? l.name + ' at ' : ''}${num(Math.round(x0 + fx * (x1 - x0)))}, ${num(Math.round(y0 + fy * (y1 - y0)))}${v.unit ? ' ' + v.unit : ''}`]; };
    svg.append(hover(s('image', {href: paintGround(l, st.values, W, H).toDataURL('image/png'), width: W, height: H, preserveAspectRatio: 'none'}), e => e ? tell(e) : []));
  } else if (v.image) svg.append(s('image', {href: source(v.image), width: W, height: H, preserveAspectRatio: 'none'})); else svg.append(s('rect', {width: W, height: H, rx: 8, fill: 'var(--chip)', 'fill-opacity': .55}));
  const bar = v.unit ? d3.ticks(0, Math.abs(x1 - x0) / 4, 3).at(-1) : 0; // the length that the scale in the corner shows
  if (!v.image && v.axes !== false) { const over = v.ground ? {class: 'halo dim', style: 'pointer-events:none'} : {class: 'dim'}, line = v.ground ? {class: 'gridline', style: 'stroke:#fff;stroke-opacity:.22;pointer-events:none'} : {class: 'gridline'}; svg.append(s('g', {}, d3.ticks(Math.min(x0, x1), Math.max(x0, x1), 6).slice(1, -1).map(t => [s('line', {...line, x1: X(t), x2: X(t), y1: 0, y2: H}), X(t) + 4 + wide(brief(t), 12) < W - (bar ? bar * K + 22 : 0) && s('text', {...over, x: X(t) + 4, y: H - 6}, brief(t))]), d3.ticks(Math.min(y0, y1), Math.max(y0, y1), 5).slice(1, -1).map(t => [s('line', {...line, x1: 0, x2: W, y1: Y(t), y2: Y(t)}), s('text', {...over, x: 5, y: Y(t) - 4}, brief(t))]))); }

  // Marks first find their places, so that no name lies on one. Icons that would cover each other move apart.
  const spots = pts.map((p, i) => ({p, t: list[i]})).filter(q => !off.has(keyOf(q.t))).map(q => { const img = shown_(q.t); return {...q, img, r: q.p.r === 0 ? 0 : q.p.r ? Math.max(4, q.p.r * K) : img ? 15 : pts.length > 60 ? 5 : 7, x: X(q.p.x), y: Y(q.p.y), ax: X(q.p.x), ay: Y(q.p.y)}; });
  const loose = spots.filter(q => q.img && !q.p.r && q.p.r !== 0);
  if (loose.length > 1 && loose.length <= 160) { const pull = d3.forceSimulation(loose).force('x', d3.forceX(q => q.ax).strength(.3)).force('y', d3.forceY(q => q.ay).strength(.3)).force('apart', d3.forceCollide(q => q.r + 1.5).strength(.9).iterations(4)).stop(); pull.tick(120); for (const q of loose) { if (Math.hypot(q.x - q.ax, q.y - q.ay) < 1.5) { q.x = q.ax; q.y = q.ay; } if (q.ax >= 0 && q.ax <= W) q.x = clamp(q.x, q.r + 1, W - q.r - 1); if (q.ay >= 0 && q.ay <= H) q.y = clamp(q.y, q.r + 1, H - q.r - 1); } }
  for (const q of spots) if (q.r) placed.push([q.x, q.y, q.r, q.r]);
  let lost = 0; // names without a free place
  const write = (text, places, strong) => { const w = wide(text, strong ? 13 : 12, strong ? 600 : 400) / 2 + 2, at = places(w).find(([a, b]) => a - w > 0 && a + w < W && b > 10 && b < H - 6 && !placed.some(p => Math.abs(p[0] - a) < p[2] + w && Math.abs(p[1] - b) < p[3] + 7)); if (!at) { lost++; return; } placed.push([...at, w, 7]); names.append(s('text', {x: at[0], y: at[1] + 4, 'text-anchor': 'middle', class: 'halo' + (strong ? ' strong' : ''), style: 'pointer-events:none' + (strong ? ';font-size:13px' : '')}, text)); };
  const round = (x, y, r) => w => [[x, y + r + 9], [x, y - r - 9], [x + w + r + 4, y], [x - w - r - 4, y]];
  const colors = slotsFor('map:' + v.id, (v.areas ?? []).map(a => a.kind ?? a.name)), titles = [];
  for (const a of v.areas ?? []) {
    const color = a.kind && D.kinds[a.kind] ? slotVar(D.kinds[a.kind].color) : a.color ? namedColor(a.color) : slotVar(colors.get(a.kind ?? a.name) ?? 0), look = {fill: color, 'fill-opacity': a.dash ? .05 : .16, stroke: color, 'stroke-width': (v.areas.length > 60 ? 1 : 1.5), 'stroke-dasharray': a.dash ? '5 4' : null}, text = a.label === false ? null : a.label ?? a.name;
    const e = a.points ? s('polygon', {points: a.points.map(p => [X(p[0]), Y(p[1])].join()).join(' '), ...look}) : a.r ? s('circle', {cx: X(a.x), cy: Y(a.y), r: a.r * K, ...look}) : s('rect', {x: Math.min(X(a.x), X(a.x + a.w)), y: Math.min(Y(a.y), Y(a.y + a.h)), width: Math.abs(a.w) * K, height: Math.abs(a.h) * K, rx: 4, ...look});
    const mid = a.points ? d3.polygonCentroid(a.points) : a.r ? [a.x, a.y - (Y(1) > Y(0) ? 1 : -1) * a.r * .72] : [a.x + a.w / 2, a.y + a.h / 2], ends = a.points ? d3.extent(a.points, p => Y(p[1])) : a.r ? [Y(a.y) - a.r * K, Y(a.y) + a.r * K] : [Y(a.y), Y(a.y + a.h)].sort((p, q) => p - q);
    svg.append(a.places?.length ? press(hover(e, () => [a.name, a.text]), () => a.places.forEach(openCode)) : hover(e, () => [a.name, a.text]));
    if (text) { const x = X(mid[0]), y = Y(mid[1]), edge = [[x, ends[0] + 13], [x, ends[1] - 13], [x, ends[0] - 11], [x, ends[1] + 11]]; titles.push([text, () => a.r && a.r * K > 45 ? [...edge, [x, y]] : [[x, y], ...edge]]); } // the name of a ring stands at its rim, so that a smaller one inside keeps its own
  }
  for (const t of titles) write(...t, true);
  if (colors.size > 1 && (v.areas ?? []).every(a => a.kind)) api.legend([...colors.keys()].filter(k => !tint.values?.includes(k)).slice(0, 9).map(k => keyed(D.kinds[k] ? slotVar(D.kinds[k].color) : slotVar(colors.get(k)), kindName(k), '')));
  const heat = Array.isArray(v.heat) ? {points: v.heat} : v.heat;
  if (heat?.points?.length) { // where many points lie close together
    const over = v.image || v.ground, hot = x => along(GROUNDS.heat.slice(1), x), r = (heat.radius ?? Math.abs(x1 - x0) / 28) * K, c = d3.contourDensity().x(p => X(p[0])).y(p => Y(p[1])).weight(p => p[2] ?? 1).size([W, H]).bandwidth(Math.max(4, r)).thresholds(12)(heat.points), top = Math.max(...c.map(x => x.value));
    svg.append(s('g', {style: 'pointer-events:none'}, c.map(x => s('path', {d: d3.geoPath()(x), fill: over ? hot(x.value / top) : ramp(x.value / top), 'fill-opacity': over ? .3 : .55})))); api.legend(rampKey(heat.name ?? 'How many', 'few', 'many', over ? hot : ramp));
  }
  for (const p of v.paths ?? []) { const [id, head] = arrowHead('var(--ink)'), d = d3.line().curve(p.straight ? d3.curveLinear : d3.curveCatmullRom)(p.points.map(q => [X(q[0]), Y(q[1])])); svg.append(s('defs', {}, head), s('path', {d, fill: 'none', stroke: 'var(--surface)', 'stroke-width': 5, 'stroke-opacity': .7}), hover(s('path', {d, fill: 'none', stroke: 'var(--ink)', 'stroke-width': 2, 'stroke-dasharray': p.dash ? '6 5' : null, 'marker-end': p.arrow === false ? null : `url(#${id})`}), () => [p.name, p.text])); if (p.name && p.points.length > 1) { const px = p.points.map(q => [X(q[0]), Y(q[1])]), far = [0]; px.slice(1).forEach((q, i) => far.push(far[i] + Math.hypot(q[0] - px[i][0], q[1] - px[i][1]))); const on = f => { const i = Math.max(1, far.findIndex(x => x >= f * far.at(-1))), t = (f * far.at(-1) - far[i - 1]) / (far[i] - far[i - 1] || 1); return [0, 1].map(k => px[i - 1][k] + (px[i][k] - px[i - 1][k]) * t); }; write(p.name, w => [.5, .38, .62, .25, .75, .12, .88].map(on).flatMap(([x, y]) => [[x, y - 12], [x, y + 12], [x + w + 14, y], [x - w - 14, y]])); } }
  const dots = s('g'), nodes = new Map();
  for (const {p, t, img, r, x, y, ax, ay} of spots) {
    if (!r) continue;
    if (Math.hypot(x - ax, y - ay) > 3) dots.append(s('line', {x1: ax, y1: ay, x2: x, y2: y, stroke: 'var(--ink)', 'stroke-width': 1, 'stroke-opacity': .7}), s('circle', {cx: ax, cy: ay, r: 2.5, fill: tint.mark(t), stroke: 'var(--surface)', 'stroke-width': 1}));
    const d = s('g', {transform: `translate(${x} ${y})`}, s('circle', {r: Math.max(12, r), fill: 'transparent'}), s('circle', {r, fill: img ? 'var(--surface)' : tint.mark(t), 'fill-opacity': p.r ? .5 : 1, stroke: img ? tint.mark(t) : 'var(--surface)', 'stroke-width': 1.8}), img && stamp(t, 0, 0, 2 * Math.min(r, 18) - 7)); nodes.set(t.id, d); dots.append(press(hover(d, () => about(t)), () => openThing(t)));
  }
  const listed = Array.isArray(v.labels) ? new Set(v.labels) : null, wants = q => q.p.r === 0 || (q.p.label ?? (listed ? listed.has(q.t.id) || listed.has(q.t.id.split('/').pop()) || listed.has(q.t.name) || listed.has(q.t.kind) : v.labels !== false)), quiet = spots.filter(q => !wants(q)).length;
  for (const q of spots.filter(wants)) write(q.t.name, q.r ? round(q.x, q.y, q.r) : w => [[q.x, q.y], [q.x, q.y + 14], [q.x, q.y - 14], [q.x + w, q.y], [q.x - w, q.y]], !q.r);
  if (lost || quiet) api.legend(h('span', {}, quiet ? 'Point at a mark to read its name' : `${many(lost, 'name')} had no room: point there to read ${lost === 1 ? 'it' : 'them'}`));
  svg.append(dots, names); g.append(svg);
  if (v.ground) api.legend(groundKey(v.ground));
  if (tint.values?.length > 1) api.legend(toggles(tint.values.slice(0, 12).map(k => [String(k), tint.of(list.find(t => [t[tint.field]].flat()[0] === k)), say(k, tint.field)]), off, () => api.redraw()));
  if (bar) svg.append(s('g', {transform: `translate(${W - bar * K - 14} ${H - 14})`, style: 'pointer-events:none'}, s('path', {d: `M0 -5V0H${bar * K}V-5`, fill: 'none', stroke: 'var(--surface)', 'stroke-width': 4, 'stroke-opacity': .6}), s('path', {d: `M0 -5V0H${bar * K}V-5`, fill: 'none', stroke: 'var(--ink)', 'stroke-width': 1.5}), s('text', {x: bar * K / 2, y: -5, 'text-anchor': 'middle', class: 'halo'}, `${num(bar)} ${v.unit}`)));
  api.onFocus(id => { const q = spots.find(q => q.t.id === id); if (q) port.see(q.x, q.y); });
  if (pts.length) api.data(() => [['Name', 'Kind', 'x', 'y'], pts.map(p => { const t = THINGS.get(p.thing); return [t.name, t.kind === undefined ? '–' : kindName(t.kind), p.x, p.y]; })]);
});
