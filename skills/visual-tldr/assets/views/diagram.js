// Boxes and arrows, laid out by ELK so that lines run around the boxes; and the tree, which needs no library.

const SHAPED = n => n.shape ?? 'box';
const squares = t => t.squares && h('span', {class: 'squares'}, t.squares.map(q => { // one for each file of a system, the changed ones in colour
  const e = h('i', {class: q.path && 'on', style: {background: q.color === 'gray' ? null : namedColor(q.color)}});
  if (q.path) { hover(e, () => [base(q.path), q.text, 'Click to open the change']); e.addEventListener('click', c => { c.stopPropagation(); openCode([q.path]); }); }
  return e;
}));
const EDGES = {both: ['red', 'use each other'], new: ['green', 'a new link'], gone: ['red', 'a link that is gone'], hit: ['orange', 'leads from unchanged code to code that was changed']}; // what the links between systems say in a change
view('diagram', async (body, v, api) => {
  const st = api.state, icons = v.nodes.some(n => THINGS.get(n.thing).icon), manyKinds = new Set(v.nodes.map(n => THINGS.get(n.thing).kind).filter(k => k !== undefined)).size > 0;
  const tint = coloring(v.nodes.map(n => THINGS.get(n.thing)).filter(t => t[v.color ?? 'kind'] !== undefined), v.color ?? 'kind');
  const W = api.width, widest = Math.min(v.nodes.length > 14 ? 210 : 250, W < 900 ? Math.max(130, W * .22) : 250); // narrow boxes on a narrow page
  const lab = h('div', {style: {position: 'absolute', visibility: 'hidden', left: 0, top: 0, width: '100%', height: 0, overflow: 'hidden'}}); body.append(lab);
  const makeBox = n => { const t = THINGS.get(n.thing), shape = SHAPED(n), ends = shape === 'start' || shape === 'end', blank = ends && t.inline && t.name === t.id.slice(t.inline.length + 1); // a dot, or a pill if it was given a name
    return h('div', {class: `box ${shape}` + (ends && !blank ? ' named' : '') + (planOf(t) && !blank ? ' plan' : '') + (t[v.color ?? 'kind'] !== undefined && manyKinds ? ' tinted' : ''), style: {'--tint': tint.of(t), maxWidth: blank ? null : (shape === 'diamond' ? Math.min(widest, 180) : widest) + 'px'}, title: blank ? t.name : null},
      !blank && icons && sized(pic(t), 30), !blank && h('div', {}, h('b', {}, t.name), t.inline && t.text && h('small', {}, inline(t.text)), !t.inline && v.show && [v.show].flat().filter(f => (t[f] ?? null) !== null).map(f => h('small', {}, f === 'text' ? inline(t.text) : say(t[f], f))), squares(t)),
      shape === 'diamond' && s('svg', {viewBox: '0 0 100 100', preserveAspectRatio: 'none'}, s('path', {d: 'M50 1L99 50L50 99L1 50z', fill: 'var(--surface)', stroke: t[v.color ?? 'kind'] !== undefined && manyKinds ? tint.of(t) : 'var(--axis)', 'stroke-width': 1.2, 'vector-effect': 'non-scaling-stroke'})));
  };
  const boxes = v.nodes.map(makeBox), wordsOf = v.edges.map(e => e.text && h('div', {class: 'edge-word', style: {maxWidth: 150}}, e.text)); lab.append(...boxes, ...wordsOf.filter(Boolean));
  boxes.forEach((b, i) => { // a diamond is as big as its words need to stay inside: their corners touch its sides
    if (SHAPED(v.nodes[i]) !== 'diamond') return;
    const {width, height} = b.getBoundingClientRect(), t = Math.min(.55, Math.max(.38, height / 100)), side = Math.ceil(width * t / (1 - t) / 2);
    Object.assign(b.style, {maxWidth: 'none', width: Math.ceil(width) + 1 + 2 * side + 'px', padding: `${Math.ceil(height * (1 / t - 1) / 2)}px ${side}px`});
  });
  const sizes = boxes.map(b => [Math.ceil(b.getBoundingClientRect().width) + 1, Math.ceil(b.getBoundingClientRect().height)]), wsizes = wordsOf.map(w => w && [Math.ceil(w.getBoundingClientRect().width) + 1, Math.ceil(w.getBoundingClientRect().height)]);
  const elk = new ELK(), next = groupBy(v.edges, e => e.from), state = new Map(), round = id => { if (state.has(id)) return state.get(id) === 1; state.set(id, 1); const hit = (next.get(id) ?? []).some(e => e.from !== e.to && round(e.to)); state.set(id, 2); return hit; };
  const loops = v.nodes.some(n => round(n.thing)); // only where the arrows run in a circle does the order of the nodes say which of them runs back
  const lay = direction => {
    const groups = new Map(v.groups.map(g => [g.id, {id: 'g:' + g.id, g, children: [], layoutOptions: {'elk.padding': '[top=36,left=16,bottom=16,right=16]', 'elk.nodeSize.constraints': 'MINIMUM_SIZE', 'elk.nodeSize.minimum': `(${Math.ceil(wide(g.name, 12.5, 600)) + 28},40)`}}])), roots = [];
    v.nodes.forEach((n, i) => (n.group ? groups.get(n.group).children : roots).push({id: 'n' + i, i, width: sizes[i][0], height: sizes[i][1]}));
    for (const g of groups.values()) if (g.children.length || v.groups.some(x => x.parent === g.g.id)) (g.g.parent ? groups.get(g.g.parent).children : roots).push(g);
    const index = new Map(v.nodes.map((n, i) => [n.thing, i])), down = direction === 'down';
    return elk.layout({id: 'root', children: roots, edges: v.edges.map((e, i) => ({id: 'e' + i, i, sources: ['n' + index.get(e.from)], targets: ['n' + index.get(e.to)], labels: wsizes[i] ? [{id: 'l' + i, text: e.text, width: wsizes[i][0], height: wsizes[i][1]}] : []})),
      layoutOptions: {'elk.algorithm': 'layered', 'elk.direction': down ? 'DOWN' : 'RIGHT', 'elk.edgeRouting': 'ORTHOGONAL', 'elk.hierarchyHandling': 'INCLUDE_CHILDREN', 'elk.layered.spacing.nodeNodeBetweenLayers': down ? '40' : '46', 'elk.spacing.nodeNode': '24', 'elk.spacing.edgeNode': '16', 'elk.spacing.edgeEdge': '12', 'elk.layered.spacing.edgeNodeBetweenLayers': '16', 'elk.layered.spacing.edgeEdgeBetweenLayers': '12', 'elk.spacing.edgeLabel': '4', 'elk.layered.considerModelOrder.strategy': 'NODES_AND_EDGES', 'elk.layered.cycleBreaking.strategy': loops ? 'MODEL_ORDER' : 'GREEDY', 'elk.layered.nodePlacement.strategy': 'NETWORK_SIMPLEX', 'elk.layered.nodePlacement.favorStraightEdges': 'true', 'elk.spacing.componentComponent': '34', 'elk.padding': '[top=4,left=4,bottom=4,right=4]'}});
  };
  const loss = g => { const k = Math.min(1, W / g.width); return (1 - k) * 900 + Math.max(0, g.height * k - 420) * (W < 900 ? .2 : .8); }; // how much it has to shrink, and how far one has to scroll, which on a narrow page is nothing new
  let direction = st.direction ?? v.direction, graph;
  if (direction) {
    graph = await lay(direction);
    if (!st.direction && W < graph.width * .85) { const other = direction === 'down' ? 'right' : 'down', turned = await lay(other); if (loss(turned) < loss(graph)) [direction, graph] = [other, turned]; } // chosen for a wide page, and this one is narrow
  } else { const [a, b] = [await lay('down'), await lay('right')]; [direction, graph] = loss(b) <= loss(a) ? ['right', b] : ['down', a]; }
  lab.remove();
  if (v.nodes.length > 4) api.tools(pickOne({right: 'Left to right', down: 'Top to bottom'}, direction, x => { st.direction = x; st.port = null; api.redraw(); }));
  const w = graph.width, t = graph.height, port = surface(body, api, w, t), g = port.ground, svg = s('svg', {width: w, height: t}), [hot, hotMarker] = arrowHead('var(--ink)'), heads = new Map(), defs = s('defs', {}, hotMarker), most = Math.max(...v.edges.map(e => e.n || 0)), stroke = e => e.color ? namedColor(e.color) : ''; svg.append(defs);
  const headOf = e => { if (!heads.has(e.color)) { const [id, marker] = arrowHead(stroke(e) || undefined); defs.append(marker); heads.set(e.color, id); } return heads.get(e.color); }, thick = e => e.n && most > 1 ? 1.2 + 2.4 * Math.sqrt(e.n / most) : e.color ? 2 : null; // a link with a number is as thick as it is strong
  const origin = new Map([['root', [0, 0]]]), nodes = new Map(), wires = [], titles = []; // a line may cross the title of a group, so that lies on top
  const walk = (list, ox, oy) => { for (const c of list ?? []) { const x = ox + c.x, y = oy + c.y; origin.set(c.id, [x, y]); if (c.g) { g.append(h('div', {class: 'group-box', style: {left: x, top: y, width: c.width, height: c.height}})); titles.push(h('b', {class: 'group-name', style: {left: x + 8, top: y + 7}}, c.g.name)); walk(c.children, x, y); } else { const b = boxes[c.i], th = THINGS.get(v.nodes[c.i].thing); Object.assign(b.style, {left: x + 'px', top: y + 'px', width: c.width + 'px', height: c.height + 'px', maxWidth: 'none'}); nodes.set(th.id, b); } } };
  walk(graph.children, 0, 0); g.append(svg, ...titles, ...boxes);
  const gather = c => [...(c.edges ?? []), ...(c.children ?? []).flatMap(gather)], place = new Map(v.nodes.map((n, i) => [n.thing, i]));
  const onto = (p, thing) => { // lines are led to the frame around a box, and a diamond only touches its frame with the four tips
    const i = place.get(thing);
    if (v.nodes[i].shape !== 'diamond') return p;
    const [x, y] = origin.get('n' + i), a = sizes[i][0] / 2, b = sizes[i][1] / 2, dx = (p[0] - x - a) / a, dy = (p[1] - y - b) / b;
    return Math.abs(dy) >= Math.abs(dx) ? [p[0], y + b + Math.sign(dy) * (1 - Math.abs(dx)) * b * .98] : [x + a + Math.sign(dx) * (1 - Math.abs(dy)) * a * .98, p[1]];
  };
  for (const e of gather(graph)) {
    const given = v.edges[e.i], [ox, oy] = origin.get(e.container ?? 'root') ?? [0, 0], word = wordsOf[e.i];
    for (const sec of e.sections ?? []) {
      const way = [sec.startPoint, ...(sec.bendPoints ?? []), sec.endPoint].map(p => [p.x + ox, p.y + oy]); way[0] = onto(way[0], given.from); way.push(onto(way.pop(), given.to));
      const d = bent(way), p = s('path', {d, class: 'wire' + (given.dash ? ' dash' : ''), style: {stroke: stroke(given), strokeWidth: thick(given) && thick(given) + 'px'}, 'marker-end': `url(#${headOf(given)})`, 'marker-start': given.both && `url(#${headOf(given)})`});
      svg.append(p); wires.push({given, p, word});
      const tell = () => [`${THINGS.get(given.from).name} → ${THINGS.get(given.to).name}`, given.text ?? given.about, given.n > 1 && many(given.n, 'place'), ...(given.places ?? []).map(spot)], feel = s('path', {d, stroke: 'transparent', 'stroke-width': 16, fill: 'none', class: 'feel'});
      if (given.places?.length) svg.append(hover(press(fill(feel, {'aria-label': 'Open the code of this step'}, []), () => given.places.forEach(openCode)), tell)); else if (given.about || given.n > 1) svg.append(hover(feel, tell));
    }
    if (word) { const l = e.labels[0]; Object.assign(word.style, {left: l.x + ox + 'px', top: l.y + oy + 'px', width: l.width + 'px', maxWidth: 'none'}); if (given.places?.length) press(hover(word, () => ['Open the code', ...given.places.map(spot)]), () => given.places.forEach(openCode)); g.append(word); }
  }
  const trace = id => {
    const near = new Set([id]);
    for (const x of wires) { const hit = id && (x.given.from === id || x.given.to === id); if (hit) { near.add(x.given.from); near.add(x.given.to); } x.p.style.stroke = hit && !x.given.color ? 'var(--ink)' : stroke(x.given); x.p.setAttribute('marker-end', `url(#${hit && !x.given.color ? hot : headOf(x.given)})`); x.p.style.opacity = id && !hit ? .2 : ''; if (x.word) x.word.style.opacity = id && !hit ? .3 : ''; }
    for (const [k, b] of nodes) b.style.opacity = id && !near.has(k) ? .35 : '';
  };
  for (const [id, b] of nodes) { const th = THINGS.get(id), act = doing(th); hover(b, () => th.inline && !th.places?.length ? null : th.inline ? [th.name, 'Click to open ' + th.places.map(spot).join(', ')] : about(th), () => v.edges.length > 3 && trace(id), () => trace(null)); if (act) press(b, act); }
  api.legend(manyKinds && tint.legend('dot', v.nodes.some(n => THINGS.get(n.thing).squares) ? 1 : 2), Object.entries(EDGES).filter(([k]) => v.edges.some(e => e.state === k)).map(([, [color, text]]) => keyed(namedColor(color), text, 'line')), v.nodes.some(n => THINGS.get(n.thing).squares) && h('span', {}, 'one square = one file'), v.left && h('span', {}, v.left));
  api.onFocus(id => { const b = nodes.get(id); if (b) { port.see(b.offsetLeft + b.offsetWidth / 2, b.offsetTop + b.offsetHeight / 2); trace(id); setTimeout(() => trace(null), 1800); } });
  api.data(() => [['From', 'To', 'What'], v.edges.map(e => [THINGS.get(e.from).name, THINGS.get(e.to).name, e.text ?? ''])]);
});

view('tree', (body, v, api) => {
  const st = api.state, all = api.things, kids = new Map(all.map(t => [t.id, []])), roots = [], tint = coloring(all, v.color ?? 'kind'), extra = [v.show ?? []].flat();
  for (const t of all) (v.up[t.id] && kids.has(v.up[t.id]) ? kids.get(v.up[t.id]) : roots).push(t);
  const below = new Map(), count = t => { const n = total(kids.get(t.id), k => 1 + count(k)); below.set(t.id, n); return n; }; roots.forEach(count);
  if (!st.shut) { st.shut = new Set(); const open = v.open ?? (all.length > 70 ? 2 : 99), walk = (t, d) => { if (d >= open && kids.get(t.id).length) st.shut.add(t.id); kids.get(t.id).forEach(k => walk(k, d + 1)); }; roots.forEach(t => walk(t, 1)); }
  const icons = all.some(t => t.icon), rows = [], wideAt = [], put = new Map(), sub = t => extra.map(f => t[f] === undefined ? null : say(t[f], f)).filter(Boolean).join(' · ');
  const walk = (t, d) => { // leaves take one line each, a parent stands in the middle of its children
    const w = wide(t.name, 13) + (icons || t.icon ? 26 : 0) + (sub(t) ? wide(sub(t), 13) + 8 : 0) + (kids.get(t.id).length ? wide(String(below.get(t.id)), 11) + 18 : 0) + 20, open = !st.shut.has(t.id) && kids.get(t.id).length;
    wideAt[d] = Math.max(wideAt[d] ?? 0, w);
    const ys = open ? kids.get(t.id).map(k => walk(k, d + 1)) : [], y = open ? (ys[0] + ys.at(-1)) / 2 : rows.push(t) * 32 - 32;
    put.set(t.id, {t, d, y, w, open}); return y;
  };
  roots.forEach((r, i) => { walk(r, 0); });
  const xs = wideAt.reduce((list, w) => [...list, list.at(-1) + w + 46], [0]), w = xs.at(-1) - 40, high = rows.length * 32, port = surface(body, api, w, high), g = port.ground, svg = s('svg', {width: w, height: high}); g.append(svg);
  for (const p of put.values()) {
    const x = xs[p.d], up = p.t.id in v.up && put.get(v.up[p.t.id]);
    if (up) svg.append(s('path', {class: 'wire', d: curveTo(xs[up.d] + up.w, up.y + 15, x, p.y + 15)}));
    const n = kids.get(p.t.id).length, box = h('div', {class: 'leaf' + (planOf(p.t) ? ' plan' : ''), style: {left: x, top: p.y + 2, width: p.w, borderColor: tint.values?.length > 1 ? tint.of(p.t) : null}}, sized(pic(p.t), 20), h('span', {}, p.t.name), sub(p.t) && h('small', {}, sub(p.t)),
      n > 0 && press(h('span', {class: 'more', title: p.open ? 'Fold' : 'Unfold', 'aria-label': p.open ? 'Fold' : 'Unfold'}, p.open ? '−' : '+' + below.get(p.t.id)), () => { st.shut.has(p.t.id) ? st.shut.delete(p.t.id) : st.shut.add(p.t.id); api.redraw(); }));
    g.append(press(hover(box, () => about(p.t)), () => openThing(p.t)));
  }
  if (all.length > 14 && [...kids.values()].some(k => k.length)) api.tools(h('button', {class: 'plain', onclick: () => { st.shut.clear(); st.port = null; api.redraw(); }}, 'Unfold all'), h('button', {class: 'plain', onclick: () => { roots.forEach(r => kids.get(r.id).forEach(k => kids.get(k.id).length && st.shut.add(k.id))); st.port = null; api.redraw(); }}, 'Fold'));
  if (tint.values?.length > 1) api.legend(tint.legend());
  api.onFocus(id => { let up = v.up[id]; while (up) { st.shut.delete(up); up = v.up[up]; } api.redraw(); });
  api.data(() => [['Name', 'Part of', ...extra.map(label)], all.map(t => [t.name, v.up[t.id] ? THINGS.get(v.up[t.id]).name : '–', ...extra.map(f => say(t[f], f))])]);
});
