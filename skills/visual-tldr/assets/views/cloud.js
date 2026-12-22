// The cloud: things as dots that pull their neighbours close, like the graph view of a note-taking app. Drawn on a canvas, so that
// thousands of dots stay quick. Groups become soft islands; pointing at a dot shows what it touches; a double click shows only its surroundings.

const parts = (nodes, around) => { // the sets of dots that hang together, the biggest first, neighbours next to each other
  const left = new Map(nodes.map(n => [n.id, n])), out = [];
  for (const n of [...nodes].sort((a, b) => (around.get(b.id)?.size ?? 0) - (around.get(a.id)?.size ?? 0))) {
    if (!left.delete(n.id)) continue;
    const part = [n];
    for (const x of part) for (const id of around.get(x.id) ?? []) if (left.has(id)) { part.push(left.get(id)); left.delete(id); }
    out.push(part);
  }
  return out.sort((a, b) => b.length - a.length);
};
const tangle = (nodes, wires) => { // how often lines cross each other or run through a dot they have nothing to do with
  const side = (a, b, c) => Math.sign((b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)); let bad = 0;
  wires.forEach((w, i) => {
    const a = w.source, b = w.target, dx = b.x - a.x, dy = b.y - a.y, len = dx * dx + dy * dy || 1;
    for (let j = i + 1; j < wires.length; j++) { const {source: c, target: d} = wires[j]; if (c !== a && c !== b && d !== a && d !== b && side(a, b, c) !== side(a, b, d) && side(c, d, a) !== side(c, d, b)) bad++; }
    for (const n of nodes) { if (n === a || n === b) continue; const q = clamp(((n.x - a.x) * dx + (n.y - a.y) * dy) / len, 0, 1); if (Math.hypot(a.x + dx * q - n.x, a.y + dy * q - n.y) < n.r + 4) bad++; }
  });
  return bad;
};

view('cloud', (body, v, api) => {
  const st = api.state, off = st.off ??= new Set(), offLinks = st.offLinks ??= new Set(), spots = st.spots ??= new Map();
  if (st.focus === undefined) { st.focus = v.focus ?? null; st.depth = v.depth ?? 1; }
  const field = v.color ?? (v.group && v.group !== 'kind' && new Set(api.things.map(t => t.kind)).size < 2 ? v.group : 'kind'), tint = coloring(api.things, field), keyOf = t => String([t[tint.field]].flat()[0]);
  const all = api.links(), kinds = [...new Set(all.map(l => l.kind))], links = all.filter(l => !offLinks.has(l.kind));
  let ids = new Set(api.things.filter(t => tint.numeric || !off.has(keyOf(t))).map(t => t.id));
  const around = new Map(); // who is next to whom
  for (const l of links) if (ids.has(l.from) && ids.has(l.to)) for (const [a, b] of [[l.from, l.to], [l.to, l.from]]) around.has(a) ? around.get(a).add(b) : around.set(a, new Set([b]));
  if (st.focus && !ids.has(st.focus)) st.focus = null;
  if (st.focus) { // only what lies within a few steps of one thing
    let ring = new Set([st.focus]); const near = new Set(ring);
    for (let i = 0; i < st.depth; i++) { const next = new Set(); for (const a of ring) for (const b of around.get(a) ?? []) if (!near.has(b)) { near.add(b); next.add(b); } ring = next; }
    ids = near;
  }
  const lonely = [...ids].filter(i => !around.has(i));
  if (st.lonely === undefined) st.lonely = true;
  if (!st.lonely && !st.focus) lonely.forEach(i => ids.delete(i));

  // ---- the dots
  const list = api.things.filter(t => ids.has(t.id)), icons = list.filter(shown_).length > list.length * .4, dense = list.length > 220;
  const most = Math.max(...list.map(t => v.size ? value(t[v.size]) ?? 0 : around.get(t.id)?.size ?? 0), v.size ? 1e-9 : 5), airy = clamp(3.4 - list.length / 9, 1, 3); // a few dots get more room
  const nodes = list.map(t => { const n = v.size ? value(t[v.size]) ?? 0 : around.get(t.id)?.size ?? 0; return {id: t.id, t, group: v.group ? String([t[v.group]].flat()[0] ?? '') : '', r: (icons ? 13 : dense ? 3.5 : 5) + (dense ? 13 : 19) * Math.sqrt(n / most)}; });
  const at = new Map(nodes.map(n => [n.id, n])), seen = new Map();
  for (const l of links) { if (!at.has(l.from) || !at.has(l.to)) continue; const key = l.from + '\n' + l.to + '\n' + l.kind; if (!seen.has(key)) seen.set(key, {source: at.get(l.from), target: at.get(l.to), l}); }
  const wires = [...seen.values()], W = api.width, H = api.height(clamp(210 + Math.sqrt(nodes.length) * 52, 330, 820)), flat = W / H;

  // ---- where the groups go, then where the dots go
  const sets = v.group ? groupBy(nodes, n => n.group) : new Map(), grouped = sets.size > 1 && sets.size <= 40, islands = [];
  if (grouped) {
    for (const [name, inside] of sets) islands.push({name, inside, R: Math.sqrt(total(inside, n => (n.r + 11) ** 2)) * 1.15 + 16});
    const isle = new Map(islands.map(g => [g.name, g])), ties = new Map();
    for (const w of wires) if (w.source.group !== w.target.group) { const k = [w.source.group, w.target.group].sort().join('\n'); ties.set(k, (ties.get(k) ?? 0) + 1); }
    islands.sort((a, b) => b.R - a.R).forEach((g, i) => { const a = i * 2.4, d = 60 * Math.sqrt(i); g.x = d * Math.cos(a) * flat; g.y = d * Math.sin(a); });
    d3.forceSimulation(islands).stop().force('x', d3.forceX(0).strength(.05)).force('y', d3.forceY(0).strength(.05 * flat)).force('push', d3.forceManyBody().strength(g => -g.R * 3)).force('room', d3.forceCollide(g => g.R + 12).iterations(4))
      .force('tie', d3.forceLink([...ties].map(([k, n]) => { const [a, b] = k.split('\n'); return {source: isle.get(a), target: isle.get(b), n}; })).distance(l => l.source.R + l.target.R + 24).strength(l => Math.min(.35, .06 * l.n))).tick(260);
    for (const n of nodes) n.home = isle.get(n.group);
  }
  const sim = d3.forceSimulation(nodes).stop()
    .force('link', d3.forceLink(wires).distance(w => w.source.r + w.target.r + (w.source.group === w.target.group ? dense ? 16 : 30 * airy : 70)).strength(w => (w.source.group === w.target.group || !grouped ? 1 : .08) / Math.min(around.get(w.source.id)?.size ?? 1, around.get(w.target.id)?.size ?? 1)))
    .force('push', d3.forceManyBody().strength(n => (-(dense ? 26 : 90) - n.r * (dense ? 3 : 9)) * airy).distanceMax(grouped ? 170 : 520))
    .force('x', d3.forceX(n => n.home?.x ?? 0).strength(grouped ? .17 : .045)).force('y', d3.forceY(n => n.home?.y ?? 0).strength(grouped ? .17 : .045 * flat))
    .force('room', d3.forceCollide(n => n.r + (dense ? 2.5 : 7)).iterations(2));
  const fresh = nodes.filter(n => !spots.has(n.id)).length, islets = parts(nodes, around);
  const spread = turn => { // dots that hang together start side by side, each such part in a place of its own
    let k = 0;
    islets.forEach((islet, i) => { const a = i * 2.39996 + turn, d = i ? 15 * Math.sqrt(k) + 26 : 0; islet.forEach((n, j) => { const p = spots.get(n.id), b = j * 2.39996 + turn * (1 + j % 3), q = 11 * Math.sqrt(j + .5) * (grouped ? .5 : 1); n.vx = n.vy = 0; n.x = p?.x ?? (n.home?.x ?? 0) + (d * Math.cos(a) + q * Math.cos(b)) * (grouped ? 1 : flat); n.y = p?.y ?? (n.home?.y ?? 0) + d * Math.sin(a) + q * Math.sin(b); }); k += islet.length; });
    sim.alpha(fresh ? 1 : .15).tick(fresh ? nodes.length > 900 ? 130 : 320 : 30);
  };
  spread(0);
  if (fresh === nodes.length && nodes.length > 3 && nodes.length <= 70 && wires.length <= 140) {
    let best = {bad: tangle(nodes, wires), at: nodes.map(n => [n.x, n.y])};
    for (let turn = 1; turn < 9 && best.bad; turn++) { spread(turn); const bad = tangle(nodes, wires); if (bad < best.bad) best = {bad, at: nodes.map(n => [n.x, n.y])}; }
    nodes.forEach((n, i) => { [n.x, n.y] = best.at[i]; n.vx = n.vy = 0; });
  }
  if (fresh === nodes.length && nodes.length > 2) { // a page is wider than high, so the longest way through the cloud comes to lie flat
    const mx = d3.mean(nodes, n => n.x), my = d3.mean(nodes, n => n.y), xx = d3.sum(nodes, n => (n.x - mx) ** 2), yy = d3.sum(nodes, n => (n.y - my) ** 2), xy = d3.sum(nodes, n => (n.x - mx) * (n.y - my)), a = -Math.atan2(2 * xy, xx - yy) / 2, cos = Math.cos(a), sin = Math.sin(a);
    for (const n of [...nodes, ...islands]) { const x = n.x - mx, y = n.y - my; n.x = x * cos - y * sin; n.y = x * sin + y * cos; }
    const x0 = d3.min(nodes, n => n.x), x1 = d3.max(nodes, n => n.x), y0 = d3.min(nodes, n => n.y), y1 = d3.max(nodes, n => n.y), wider = clamp(flat * .72 * (y1 - y0 + 90) / (x1 - x0 + 90), 1, grouped ? 1.7 : 1.3);
    for (const n of nodes) n.x += (n.home ? n.home.x : n.x) * (wider - 1); // and islands move apart to fill it, without changing inside
    for (const g of islands) g.x *= wider;
    sim.force('x').initialize(nodes, () => 0); sim.force('y').initialize(nodes, () => 0); // the pull to the group follows the turn
  }
  const keep = () => nodes.forEach(n => spots.set(n.id, {x: n.x, y: n.y}));
  keep();

  // ---- drawing
  const dpr = Math.min(2, window.devicePixelRatio || 1), canvas = h('canvas', {width: W * dpr, height: H * dpr, style: {width: W, height: H, display: 'block', cursor: 'grab', touchAction: api.full ? 'pinch-zoom' : 'pan-y pinch-zoom', borderRadius: 8}, role: 'img', 'aria-label': `Cloud of ${nodes.length} things and ${wires.length} links. The table button lists them.`}), c = canvas.getContext('2d');
  const veil = h('canvas', {width: W * dpr, height: H * dpr}), soft = veil.getContext('2d');
  const ink = {text: css('--ink'), dim: css('--ink-2'), page: css('--surface'), edge: css('--edge'), out: css('--s1'), into: css('--s2'), chip: css('--other')}, paintOf = new Map(nodes.map(n => [n.id, real(tint.mark(n.t))]));
  const pictures = new Map(), view_ = {k: 1, x: W / 2, y: H / 2};
  const fitAll = () => {
    const x0 = Math.min(...nodes.map(n => n.x - n.r - 26)), x1 = Math.max(...nodes.map(n => n.x + n.r + 26)), y0 = Math.min(...nodes.map(n => n.y - n.r - (grouped ? 34 : 16))), y1 = Math.max(...nodes.map(n => n.y + n.r + 26));
    view_.k = clamp(Math.min(W / (x1 - x0), H / (y1 - y0)), .08, api.full ? 2.2 : 1.35); view_.x = W / 2 - (x0 + x1) / 2 * view_.k; view_.y = H / 2 - (y0 + y1) / 2 * view_.k;
  };
  let on = null, q = st.q ?? '', chosen = null;
  const X = x => x * view_.k + view_.x, Y = y => y * view_.k + view_.y;
  const isle = (g, color, faint) => { // one soft area around all dots of a group: drawn whole, then laid over the page once
    const R = n => (n.r + 17) * view_.k, hull = g.inside.length > 2 && d3.polygonHull(g.inside.map(n => [n.x, n.y])), most_ = Math.max(...g.inside.map(n => n.r)), tree = [];
    const clean = hull && !nodes.some(n => n.group !== g.name && d3.polygonContains(hull, [n.x, n.y])) && Math.abs(d3.polygonArea(hull)) < 9 * total(g.inside, n => (n.r + 17) ** 2);
    if (!clean && g.inside.length < 260) for (let left = new Set(g.inside.slice(1)), joined = [g.inside[0]]; left.size;) { let best = null; for (const a of left) for (const b of joined) { const d = (a.x - b.x) ** 2 + (a.y - b.y) ** 2; if (!best || d < best[0]) best = [d, a, b]; } tree.push([best[1], best[2]]); joined.push(best[1]); left.delete(best[1]); }
    const shape = grow => {
      soft.lineCap = soft.lineJoin = 'round';
      if (clean) { soft.lineWidth = 2 * ((most_ * .5 + 17) * view_.k + grow); soft.beginPath(); hull.forEach(([x, y], i) => i ? soft.lineTo(X(x), Y(y)) : soft.moveTo(X(x), Y(y))); soft.closePath(); soft.fill(); soft.stroke(); }
      for (const [a, b] of tree) { soft.lineWidth = Math.max(4, Math.min(R(a), R(b)) * 1.5) + grow * 2; soft.beginPath(); soft.moveTo(X(a.x), Y(a.y)); soft.lineTo(X(b.x), Y(b.y)); soft.stroke(); }
      for (const n of g.inside) { soft.beginPath(); soft.arc(X(n.x), Y(n.y), R(n) + grow, 0, 7); soft.fill(); }
    };
    for (const [grow, hollow, a] of [[0, false, .1], [0, true, .5]]) {
      soft.setTransform(dpr, 0, 0, dpr, 0, 0); soft.globalCompositeOperation = 'source-over'; soft.clearRect(0, 0, W, H); soft.fillStyle = soft.strokeStyle = color; shape(hollow ? 1.2 : grow);
      if (hollow) { soft.globalCompositeOperation = 'destination-out'; shape(0); }
      c.globalAlpha = a * (faint ? .35 : 1); c.setTransform(1, 0, 0, 1, 0, 0); c.drawImage(veil, 0, 0); c.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    c.globalAlpha = 1;
  };
  const draw = () => {
    c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, W, H);
    const near = on ? new Set([on.id, ...around.get(on.id) ?? []]) : q ? new Set(nodes.filter(n => matches(n.t, q)).map(n => n.id)) : null, k = view_.k;
    if (grouped) for (const g of islands) isle(g, tint.field === v.group && !tint.numeric ? real(tint.mark(g.inside[0].t)) : ink.chip, near && !g.inside.some(n => near.has(n.id)));
    const many_ = wires.length > 500, arrows = v.arrows || on;
    for (const w of wires) {
      const hit = on && (w.source === on || w.target === on), a = w.source, b = w.target;
      if (near && !hit && !(q && !on && near.has(a.id) && near.has(b.id))) c.globalAlpha = .07; else c.globalAlpha = hit ? .95 : many_ ? .28 : .5;
      c.strokeStyle = c.fillStyle = hit ? w.source === on ? ink.out : ink.into : ink.edge; c.lineWidth = (hit ? 1.8 : 1.1) + Math.min(2.4, Math.log2(w.l.n ?? 1) * .35);
      c.setLineDash(kinds.indexOf(w.l.kind) % 2 ? [5, 4] : []);
      const ax = X(a.x), ay = Y(a.y), bx = X(b.x), by = Y(b.y), d = Math.hypot(bx - ax, by - ay) || 1, ux = (bx - ax) / d, uy = (by - ay) / d, end = b.r * k + 3;
      if (d < (a.r + b.r) * k) continue;
      c.beginPath(); c.moveTo(ax + ux * a.r * k, ay + uy * a.r * k); c.lineTo(bx - ux * end, by - uy * end); c.stroke();
      if (arrows && (hit || !on)) { c.setLineDash([]); const px = bx - ux * end, py = by - uy * end, z = hit ? 7 : 5.5; c.beginPath(); c.moveTo(px, py); c.lineTo(px - ux * z - uy * z * .5, py - uy * z + ux * z * .5); c.lineTo(px - ux * z + uy * z * .5, py - uy * z - ux * z * .5); c.fill(); }
    }
    c.setLineDash([]);
    for (const n of nodes) {
      const x = X(n.x), y = Y(n.y), r = Math.max(2, n.r * k);
      if (x < -40 || y < -40 || x > W + 40 || y > H + 40) continue;
      c.globalAlpha = near && !near.has(n.id) ? .15 : 1;
      const img = pictures.get(n.id);
      c.beginPath(); c.arc(x, y, r, 0, 7); c.setLineDash(planOf(n.t) ? [4, 3] : []);
      if (planOf(n.t) && !img?.naturalWidth && !(icons && shown_(n.t))) { c.fillStyle = ink.page; c.fill(); c.fillStyle = alpha(paintOf.get(n.id), .18); c.fill(); c.strokeStyle = paintOf.get(n.id); c.lineWidth = 1.6; c.stroke(); }
      else if (img?.naturalWidth) { c.fillStyle = ink.page; c.fill(); c.fillStyle = alpha(paintOf.get(n.id), .1); c.fill(); const z = r * 1.62; c.drawImage(img, x - z / 2, y - z / 2, z, z); c.strokeStyle = paintOf.get(n.id); c.lineWidth = 1.6; c.stroke(); }
      else if (icons && shown_(n.t)) { c.fillStyle = ink.page; c.fill(); c.fillStyle = alpha(paintOf.get(n.id), .1); c.fill(); c.strokeStyle = paintOf.get(n.id); c.lineWidth = 1.6; c.stroke(); c.font = `${r * 1.25}px ${FONT}`; c.textAlign = 'center'; c.fillStyle = ink.text; c.fillText(n.t.icon, x, y + r * .44); }
      else { c.fillStyle = paintOf.get(n.id); c.fill(); c.strokeStyle = ink.page; c.lineWidth = 1.5; c.stroke(); }
      c.setLineDash([]);
      if (n === chosen || n.id === st.focus) { c.beginPath(); c.arc(x, y, r + 3.5, 0, 7); c.strokeStyle = ink.text; c.lineWidth = 2; c.stroke(); }
    }
    // names: the important ones first, each only where it covers no other
    c.textAlign = 'center'; c.lineJoin = 'round';
    const taken = new Map(), clash = (x, y, w, t) => { const hits = []; for (let i = Math.floor((x - w) / 60); i <= Math.floor((x + w) / 60); i++) for (let j = Math.floor((y - t) / 20); j <= Math.floor((y + t) / 20); j++) { const key = i + ',' + j; for (const b of taken.get(key) ?? []) if (Math.abs(b.x - x) < b.w + w && Math.abs(b.y - y) < b.t + t) return true; hits.push(key); } for (const key of hits) taken.has(key) ? taken.get(key).push({x, y, w, t}) : taken.set(key, [{x, y, w, t}]); return false; };
    const write = (text, x, y, strong, color, a = 1) => { c.globalAlpha = a; c.font = `${strong ? 600 : 400} ${strong ? 13 : 12}px ${FONT}`; c.strokeStyle = ink.page; c.lineWidth = 4; c.strokeText(text, x, y); c.fillStyle = color; c.fillText(text, x, y); };
    if (grouped) for (const g of islands) {
      const topmost = g.inside.reduce((a, b) => a.y - a.r < b.y - b.r ? a : b), x = clamp(X(d3.mean(g.inside, n => n.x)), 40, W - 40), text = g.name === '' ? 'other' : say(g.name, v.group), w = wide(text, 13, 600) / 2 + 4, y = Math.max(14, Y(topmost.y - topmost.r - 17) - 5);
      if (x + w > 0 && x - w < W && y < H && !clash(x, y - 4, w, 8)) write(text, x, y, true, ink.text, near && !g.inside.some(n => near.has(n.id)) ? .35 : 1);
    }
    const rank = [...nodes].sort((a, b) => (near ? near.has(b.id) - near.has(a.id) : 0) || b.r - a.r), forced = v.labels === 'all';
    if (v.labels !== 'none') for (const n of rank) {
      const x = X(n.x), y = Y(n.y) + Math.max(2, n.r * k) + 13, hot = near?.has(n.id);
      if (x < 0 || y < 0 || x > W || y > H + 8 || near && !hot) continue;
      if (!hot && !forced && n.r * k < (dense ? 5 : 3.2)) continue;
      const w = wide(n.t.name) / 2 + 3;
      const free = [y, Y(n.y) - Math.max(2, n.r * k) - 6].find(at => !clash(x, at - 4, w, 7)); // below the dot, else above it
      if (free !== undefined || on && hot && near.size < 18) write(n.t.name, x, free ?? y, n === on, ink.text);
    }
    c.globalAlpha = 1;
  };
  const later_ = (() => { let asked = false; return () => { if (!asked) { asked = true; requestAnimationFrame(() => { asked = false; draw(); }); } }; })();

  // ---- the hand
  const port = h('div', {class: 'port', style: {height: H}}, canvas), nodeAt = e => { const r = canvas.getBoundingClientRect(), x = (e.clientX - r.left - view_.x) / view_.k, y = (e.clientY - r.top - view_.y) / view_.k; let best = null; for (const n of nodes) { const d = Math.hypot(n.x - x, n.y - y) - n.r; if (d < 7 / view_.k && (!best || d < best[0])) best = [d, n]; } return best?.[1] ?? null; };
  const zoom = (f, cx = W / 2, cy = H / 2) => { const k = clamp(view_.k * f, .08, 5); view_.x = cx - (cx - view_.x) * k / view_.k; view_.y = cy - (cy - view_.y) * k / view_.k; view_.k = k; later_(); };
  canvas.addEventListener('wheel', e => { if (!e.ctrlKey && !api.full) return; e.preventDefault(); const r = canvas.getBoundingClientRect(); zoom(Math.exp(-e.deltaY * .0015), e.clientX - r.left, e.clientY - r.top); }, {passive: false});
  let held = null;
  canvas.addEventListener('pointermove', e => {
    if (held) return;
    const n = nodeAt(e);
    if (n !== on) { on = n; canvas.style.cursor = n ? 'pointer' : 'grab'; later_(); }
    if (n) { const near = around.get(n.id)?.size ?? 0; tipAt(e.clientX, e.clientY, [...about(n.t), h('span', {}, near ? `${many(near, 'neighbour')}. Double click to see only these.` : 'No links')]); } else tipOff();
  });
  canvas.addEventListener('pointerleave', () => { tipOff(); if (on && !held) { on = null; later_(); } });
  canvas.addEventListener('pointerdown', e => {
    if (e.button) return;
    const n = nodeAt(e); held = {n, x: e.clientX, y: e.clientY, moved: false};
    const move = m => {
      const dx = m.clientX - held.x, dy = m.clientY - held.y;
      if (!held.moved && Math.hypot(dx, dy) < 4) return;
      if (!held.moved && n) { tipOff(); sim.on('tick', () => { keep(); later_(); }).alphaTarget(.25).restart(); }
      held.moved = true; held.x = m.clientX; held.y = m.clientY;
      if (n) { n.fx = (n.fx ?? n.x) + dx / view_.k; n.fy = (n.fy ?? n.y) + dy / view_.k; } else { view_.x += dx; view_.y += dy; canvas.style.cursor = 'grabbing'; later_(); }
    };
    addEventListener('pointermove', move);
    addEventListener('pointerup', () => { removeEventListener('pointermove', move); if (n) { n.fx = n.fy = null; sim.alphaTarget(0); } if (!held.moved) { chosen = n; if (n) doing(n.t)?.(); else closeThing(); later_(); } held = null; canvas.style.cursor = 'grab'; }, {once: true});
  });
  const goTo = id => { st.focus = id; st.depth = 1; closeThing(); api.redraw(); };
  canvas.addEventListener('click', e => e.stopPropagation()); // else the page takes it for a click beside the card and closes it
  canvas.addEventListener('dblclick', e => { const n = nodeAt(e); if (n) goTo(n.id); });

  // ---- controls
  if (st.focus) api.tools(h('button', {class: 'plain', onclick: () => { st.focus = null; api.redraw(); }}, '← Everything'), h('b', {}, 'Around ' + THINGS.get(st.focus).name), slider('Steps away', 1, 4, 1, st.depth, n => { if (n !== st.depth) { st.depth = n; api.redraw(); } }));
  else api.tools(nodes.length > 12 && search('Find in the cloud', st.q, x => { st.q = q = x; later_(); }));
  if (!tint.numeric && tint.values.length > 1) api.tools(toggles(tint.values.slice(0, 12).map(k => [String(k), tint.of(api.things.find(t => [t[tint.field]].flat()[0] === k)), say(k, tint.field)]), off, () => api.redraw()));
  if (kinds.length > 1) api.tools(toggles(kinds.map((k, i) => [k, i % 2 ? 'repeating-linear-gradient(90deg,var(--edge) 0 4px,transparent 4px 7px)' : 'var(--edge)', linkWords(k)[0].toLowerCase(), 'line']), offLinks, () => api.redraw()));
  if (lonely.length > 2 && !st.focus) api.tools(toggles([['lonely', 'var(--other)', `without links (${lonely.length})`]], new Set(st.lonely ? [] : ['lonely']), () => { st.lonely = !st.lonely; api.redraw(); }));
  if (tint.numeric) api.legend(tint.legend());
  if (api.things.some(planOf)) api.legend(planKey());
  api.legend(h('span', {}, v.size ? `Bigger: more ${label(v.size).toLowerCase()}` : 'Bigger: more links'), wires.length > 0 && kinds.length === 1 && [h('span', {}, h('i', {class: 'key line', style: {background: 'var(--s1)'}}), linkWords(kinds[0])[0].toLowerCase()), linkWords(kinds[0])[0] !== linkWords(kinds[0])[1] && h('span', {}, h('i', {class: 'key line', style: {background: 'var(--s2)'}}), linkWords(kinds[0])[1].toLowerCase()), h('span', {}, 'when you point at a dot')]);
  api.knobs(iconButton('plus', 'Zoom in (Ctrl + wheel)', () => zoom(1.3)), iconButton('minus', 'Zoom out', () => zoom(.77)), iconButton('fit', 'Fit', () => { fitAll(); later_(); }));
  body.append(port);
  api.onLeave(() => sim.stop());
  api.onFocus(id => { const n = at.get(id); if (!n) { st.focus = null; st.lonely = true; off.clear(); api.redraw(); return; } chosen = on = n; view_.k = Math.max(view_.k, 1); view_.x = W / 2 - n.x * view_.k; view_.y = H / 2 - n.y * view_.k; draw(); });
  api.data(() => [['Name', tint.field === 'kind' ? 'Kind' : label(tint.field), v.size && label(v.size), 'Links', 'Linked with'].filter(Boolean), [...nodes].sort((a, b) => (around.get(b.id)?.size ?? 0) - (around.get(a.id)?.size ?? 0)).map(n => [n.t.name, say(n.t[tint.field], tint.field), ...(v.size ? [value(n.t[v.size])] : []), around.get(n.id)?.size ?? 0, [...around.get(n.id) ?? []].slice(0, 12).map(i => THINGS.get(i).name).join(', ')])]);
  fitAll(); draw();
  return Promise.all(nodes.filter(n => source(n.t.icon)).map(n => { const img = new Image(); img.src = source(n.t.icon); pictures.set(n.id, img); return img.decode().catch(() => {}); })).then(got => { if (got.length) draw(); });
});
