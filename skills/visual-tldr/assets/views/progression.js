// The progression: what is needed for what, from the beginning on the left to the end on the right. Columns are stages (or steps, where no
// stages are given), rows are lanes. A link that others already imply is only drawn when somebody points at a card. Links of the kind
// "needs" are locks; where a link belongs to a group ("any"), one of the group is enough. Links of other kinds help, but nothing waits for them.

view('progression', (body, v, api) => {
  const st = api.state, off = st.off ??= new Set(), all = api.things, keys = new Set(v.key ?? []), tint = coloring(all, v.color ?? 'kind'), keyOf = t => String([t[tint.field]].flat()[0]);
  const given = api.links(), strict = given.some(l => l.kind === 'needs'), direct = strict ? given.filter(l => l.kind === 'needs') : given, helps = strict ? given.filter(l => l.kind !== 'needs') : [];
  const nexts = new Map(all.map(t => [t.id, []])), befores = new Map(all.map(t => [t.id, []]));
  for (const l of direct) { nexts.get(l.from).push(l.to); befores.get(l.to).push(l.from); }
  const reach = (id, map) => { const got = new Set(), todo = [...map.get(id)]; while (todo.length) { const x = todo.pop(); if (!got.has(x)) { got.add(x); todo.push(...map.get(x)); } } return got; };
  const shown = all.filter(t => !off.has(keyOf(t)) && (!st.keys || keys.has(t.id))), inside = new Set(shown.map(t => t.id));
  if (!shown.length) { body.append(h('p', {class: 'hint'}, 'Everything is hidden.')); }

  // ---- what one thing takes altogether; where one of several is enough, the cheapest counts
  const inputs = new Map(all.map(t => [t.id, {must: [], ways: new Map()}])), price = id => v.sum ? value(THINGS.get(id)[v.sum]) ?? 0 : 1, packs = new Map();
  for (const l of direct) { const n = inputs.get(l.to); if (!l.any) n.must.push(l.from); else n.ways.has(l.any) ? n.ways.get(l.any).push(l.from) : n.ways.set(l.any, [l.from]); }
  const packOf = (id, busy = new Set()) => {
    if (packs.has(id)) return packs.get(id);
    if (busy.has(id)) return null; // this way leads back to where it came from
    busy.add(id);
    const out = new Set([id]), {must, ways} = inputs.get(id), parts = must.map(b => packOf(b, busy));
    let open = parts.every(Boolean);
    if (open) parts.forEach(p => p.forEach(x => out.add(x)));
    if (open) for (const list of ways.values()) { const best = list.map(b => packOf(b, busy)).filter(Boolean).map(p => [p, total([...p].filter(x => !out.has(x)), price)]).sort((a, b) => a[1] - b[1])[0]; if (best) best[0].forEach(x => out.add(x)); else open = false; }
    busy.delete(id);
    if (open) packs.set(id, out);
    return open ? out : null;
  };

  // ---- links between what is shown: direct ones, and ones that run through hidden cards
  const links = [], have = new Set(), info = new Map(direct.map(l => [l.from + '\n' + l.to, l]));
  for (const t of shown) {
    const seen = new Set([t.id]), todo = [...nexts.get(t.id)];
    while (todo.length) { const x = todo.pop(); if (seen.has(x)) continue; seen.add(x); if (!inside.has(x)) { todo.push(...nexts.get(x)); continue; } const k = t.id + '\n' + x, l = info.get(k); have.add(k); links.push({from: t.id, to: x, via: !l, any: l?.any ? x + '\n' + l.any : null, l}); }
  }
  const go = new Map(shown.map(t => [t.id, []])), back = new Map(shown.map(t => [t.id, []])), aids = new Map(shown.map(t => [t.id, []])), sure = new Map(shown.map(t => [t.id, []]));
  for (const l of links) { go.get(l.from).push(l.to); back.get(l.to).push(l.from); if (!l.any) sure.get(l.from).push(l.to); }
  const far = new Map(), farther = id => { if (far.has(id)) return far.get(id); const got = new Set(); far.set(id, got); for (const x of sure.get(id)) { got.add(x); for (const y of farther(x)) got.add(y); } return got; };
  for (const l of links) l.implied = !l.any && sure.get(l.from).some(x => x !== l.to && farther(x).has(l.to));
  for (const l of helps) if (inside.has(l.from) && inside.has(l.to) && !have.has(l.from + '\n' + l.to)) { have.add(l.from + '\n' + l.to); links.push({from: l.from, to: l.to, help: true, l}); aids.get(l.to).push(l.from); }

  // ---- columns: a stage is as many columns wide as its longest chain
  const stages = v.stages, stageOf = id => stages ? v.at[id] : 0, before = id => stages ? [...back.get(id), ...aids.get(id)] : back.get(id);
  const deep = new Map(), depth = id => { if (deep.has(id)) return deep.get(id); deep.set(id, 0); const d = Math.max(0, ...before(id).filter(b => stageOf(b) === stageOf(id)).map(b => depth(b) + 1)); deep.set(id, d); return d; };
  shown.forEach(t => depth(t.id));
  const laneOf = t => t.pile ? t.lane : v.lane ? String([t[v.lane]].flat()[0] ?? '') : '', named = v.lanes ?? [], laneIds = [...new Set([...named.map(l => String(l.id ?? l.name)), ...(v.lane ? tint.field === v.lane ? tint.values?.map(String) ?? [] : [] : []), ...shown.map(laneOf)])].filter(l => shown.some(t => laneOf(t) === l));
  const W = api.width, laneRoom = v.lane && laneIds.length > 1 ? 24 + Math.min(120, Math.max(...laneIds.map(l => wide(named.find(n => String(n.id ?? n.name) === l)?.name ?? say(l, v.lane), 13, 600)))) + 12 : 0;
  const count = stages ? stages.length : 1, cells = new Map(), key = (s_, d, l) => `${s_}|${d}|${l}`;
  for (const t of shown) { const k = key(stageOf(t.id), depth(t.id), laneOf(t)); cells.has(k) ? cells.get(k).push(t) : cells.set(k, [t]); }

  // ---- many things in one stack that need nothing and open nothing share one box
  const tied = new Set(links.flatMap(l => [l.from, l.to])), most = v.fold === false ? Infinity : typeof v.fold === 'number' ? v.fold : 5, piles = [];
  for (const [k, list] of cells) {
    if (v.sort) cells.set(k, inOrder(list, v.sort, v.down));
    const loose = cells.get(k).filter(t => !tied.has(t.id) && !keys.has(t.id)); if (loose.length <= most) continue;
    const pile = {id: 'pile ' + k, pile: loose, lane: laneOf(loose[0])}, rest = cells.get(k).filter(t => !loose.includes(t)); piles.push(pile); back.set(pile.id, []); go.set(pile.id, []); aids.set(pile.id, []);
    pile.name = v.lane !== 'kind' && new Set(loose.map(t => t.kind)).size === 1 && loose[0].kind !== undefined ? `${kindName(loose[0].kind)} (${loose.length})` : rest.length ? `${loose.length} more` : `${loose.length} things`;
    cells.set(k, [...rest, pile]);
  }
  const cap = v.lane && laneIds.length > 2 ? 4 : 7, starts = [], columns = []; // a tall stack is spread over several columns
  for (let i = 0; i < count; i++) {
    const deepest = Math.max(-1, ...shown.filter(t => stageOf(t.id) === i).map(t => depth(t.id))); starts.push(columns.length);
    for (let d = 0; d <= deepest; d++) { const n = Math.max(1, ...laneIds.concat(v.lane ? [] : ['']).map(l => Math.ceil((cells.get(key(i, d, l))?.length ?? 0) / cap))); for (let j = 0; j < n; j++) columns.push({stage: i, depth: d, part: j, of: n}); }
    if (deepest < 0) columns.push({stage: i, depth: 0, part: 0, of: 1, empty: true});
  }
  starts.push(columns.length);

  // ---- order inside the stacks: as asked, else close to what they are linked with
  const place = new Map(), stack = (t, i) => place.set(t.id, i), laneAt = new Map(laneIds.map((l, i) => [l, i])), height = t => (laneAt.get(laneOf(t)) ?? 0) * 100 + place.get(t.id);
  for (const list of cells.values()) list.forEach(stack);
  if (!v.sort) for (let round = 0; round < 8; round++) for (const list of cells.values()) {
    const pull = t => { if (t.pile) return 1e9; const near = [...back.get(t.id), ...go.get(t.id), ...aids.get(t.id)].map(i => THINGS.get(i)); return near.length ? total(near.map(height)) / near.length : height(t); };
    list.map(t => [t, pull(t)]).sort((a, b) => a[1] - b[1]).forEach(([t], i) => { list[i] = t; stack(t, i); });
  }

  // ---- places. First the heights, from them the ways of the lines, from these how wide the gaps between the columns have to be
  const GAP = 34, icons = shown.some(t => t.icon), extra = [v.show ?? []].flat(), sub = t => extra.map(f => t[f] === undefined ? null : say(t[f], f)).filter(Boolean).join(' · '), drawn = links.filter(l => !l.implied);
  let gaps = columns.slice(1).map(() => GAP), cw, slim, room_, pos, boxes, lanesY, top, high, tracks;
  const letters = t => clamp(Math.floor(26 * room_ / Math.max(1, ...t.name.split(/\s+/).map(w => wide(w, 13, 600)))) / 2, 10.5, 13); // a long word gets smaller letters, so that it stays in one piece
  const spread = (list, of) => list.map((x, i) => [x, of(x), i]).sort((a, b) => a[1] - b[1] || a[2] - b[2]).map(x => x[0]);
  const arrange = () => {
    const room = (W - laneRoom - GAP - total(gaps)) / columns.length; slim = room < 128 && icons; cw = clamp(room, slim ? 92 : 124, 190);
    const text = room_ = cw - (icons && !slim ? 62 : 22), size = t => {
      const type = letters(t), names = Math.ceil(Math.min(4, wrap(t.name, text, type, 600).length) * type * 1.24), more = sub(t) ? Math.min(3, wrap(sub(t), text, 12).length) * 15 : 0;
      return slim ? 34 + names + more + 14 : Math.max(icons ? 34 : 18, names + more) + 14;
    };
    const span = i => total(gaps.slice(starts[i], starts[i + 1] - 1)) + (starts[i + 1] - starts[i]) * cw + 10, heads = stages && stages.map((x, i) => wrap(x.name, span(i), 14, 600).length * 18 + (x.text ? wrap(x.text, span(i), 12).length * 16.5 : 0));
    top = stages ? Math.max(...heads) + 26 : 30; pos = new Map(); boxes = []; lanesY = [];
    let y = top;
    for (const l of laneIds.length ? laneIds : ['']) {
      const cellsHere = columns.map(c => cells.get(key(c.stage, c.depth, l)) ?? []), side = Math.max(230, ...columns.map((c, i) => { const list = cellsHere[i].filter(t => !t.pile), each = Math.ceil(list.length / c.of); return total(list.slice(c.part * each, (c.part + 1) * each), t => size(t) + 12); }));
      for (const t of new Set(cellsHere.flat())) if (t.pile) { t.listed = !icons || cw > 104 && 34 + t.pile.length * 24 <= side; t.high = 34 + (t.listed ? t.pile.length * 24 : Math.ceil(t.pile.length / Math.floor((cw - 12) / 30)) * 30); } // names where there is room for them, else only pictures
      let tall = 0;
      columns.forEach((c, i) => { const list = cells.get(key(c.stage, c.depth, l)) ?? [], each = Math.ceil(list.length / c.of); let at = y; for (const t of list.slice(c.part * each, (c.part + 1) * each)) { const p = {t, c: i, y: at, h: t.pile ? t.high : size(t)}; boxes.push(p); for (const x of t.pile ?? [t]) pos.set(x.id, p); at += p.h + 12; } tall = Math.max(tall, at - y); });
      lanesY.push({l, y, h: tall}); y += tall + 16;
    }
    if (laneIds.length < 2) columns.forEach((_, i) => { const part = boxes.filter(p => p.c === i), end = Math.max(0, ...part.map(p => p.y + p.h)); part.forEach(p => { p.y += (y - 28 - end) / 2; }); }); // one lane: stacks stand in the middle
    high = Math.max(y, top + 60);

    // ways: along the height of the source, or of the target, or between two cards; up and down only in the gaps, where every source has a track of its own
    const mid = id => { const p = pos.get(id); return p.y + p.h / 2; }, taken = [];
    tracks = columns.map(() => new Map());
    for (const l of drawn) { l.y1 = mid(l.from) + (l.help ? 8 : 0); l.way = null; }
    for (const [to, into] of groupBy(drawn, l => l.to)) {
      const ports = spread([...groupBy(into, l => l.any ?? l.from + (l.help ? '~' : '')).values()], g => total(g.map(l => l.y1)) / g.length + (g[0].help ? 1e6 : 0)), step = Math.min(9, (pos.get(to).h - 16) / ports.length);
      ports.forEach((g, i) => g.forEach(l => { l.y2 = mid(to) + (i - (ports.length - 1) / 2) * step; l.alone = g.length === 1; }));
    }
    const turn = (i, k, from, to) => { const g = tracks[i].get(k) ?? {lo: 1e9, hi: -1e9, left: [], right: [], i}; g.lo = Math.min(g.lo, from, to); g.hi = Math.max(g.hi, from, to); g.left.push(from); g.right.push(to); tracks[i].set(k, g); return g; };
    for (const l of spread(drawn, l => pos.get(l.to).c - pos.get(l.from).c)) {
      const i = pos.get(l.from).c, j = pos.get(l.to).c, k = l.from + (l.help ? '~' : ''), between_ = boxes.filter(p => p.c > i && p.c < j); if (j <= i) continue;
      const clear = y => !between_.some(p => y > p.y - 3 && y < p.y + p.h + 3) && !taken.some(q => q.k !== k && Math.abs(q.y - y) < 3 && q.i < j && q.j > i), keep = y => { taken.push({k, y, i, j}); return y; };
      if (l.alone && Math.abs(l.y1 - l.y2) < 5 && clear(l.y1)) { l.y2 = keep(l.y1); l.way = []; } else if (j === i + 1) l.way = [turn(i, k, l.y1, l.y2)];
      else if (clear(l.y1)) { keep(l.y1); l.way = [turn(j - 1, k, l.y1, l.y2)]; } else if (clear(l.y2)) { keep(l.y2); l.way = [turn(i, k, l.y1, l.y2)]; } else {
        const best = spread(between_.flatMap(p => [4, 6, 8].flatMap(d => [p.y - d, p.y + p.h + d])).filter(y => y > top - 12 && clear(y)), y => Math.abs(y - l.y1) + Math.abs(y - l.y2))[0];
        if (best !== undefined) { l.mid = keep(best); l.way = [turn(i, k, l.y1, best), turn(j - 1, k, best, l.y2)]; }
      }
    }
    return tracks.slice(0, -1).map((m, i) => { // which source turns first is chosen so that few lines cross
      const list = [...m.values()], inside_ = (ys, g) => ys.filter(y => y > g.lo && y < g.hi).length, cross = (a, b) => inside_(a.right, b) + inside_(b.left, a);
      for (let again = true, n = 0; again && n < 40; n++) { again = false; for (let k = 0; k + 1 < list.length; k++) if (cross(list[k + 1], list[k]) < cross(list[k], list[k + 1])) { [list[k], list[k + 1]] = [list[k + 1], list[k]]; again = true; } }
      list.forEach((a, k) => { a.track = Math.max(-1, ...list.slice(0, k).filter(b => b.lo < a.hi + 5 && b.hi > a.lo - 5).map(b => b.track)) + 1; });
      m.n = Math.max(0, ...list.map(a => a.track + 1)); m.or = drawn.some(l => l.any && l.way && pos.get(l.to).c === i + 1) ? 20 : 0;
      return clamp(14 + m.n * 8, GAP, 90) + m.or;
    });
  };
  const need = arrange();
  if (need.some((g, i) => g > gaps[i])) { gaps = need; const again = arrange(); gaps = gaps.map((g, i) => Math.max(g, again[i])); }
  const xs = columns.map((_, i) => laneRoom + GAP / 2 + i * cw + total(gaps.slice(0, i))), w = xs.at(-1) + cw + GAP / 2, edge = c => c ? c < columns.length ? xs[c] - gaps[c - 1] / 2 : w : laneRoom;
  for (const p of boxes) { p.x = xs[p.c]; p.w = cw; }

  // ---- drawing
  api.tools(tint.values?.length > 1 && toggles(tint.values.slice(0, 12).map(k => [String(k), tint.of(all.find(t => [t[tint.field]].flat()[0] === k)), say(k, tint.field)]), off, () => api.redraw()),
    keys.size > 0 && all.length > keys.size + 3 && pickOne({'': 'Everything', keys: 'Only the key steps'}, st.keys ? 'keys' : '', x => { st.keys = !!x; st.port = null; api.redraw(); }), shown.length > 14 && search('Find in the progression', st.q, q => { st.q = q; lookFor(); }));
  const port = surface(body, api, w, high), g = port.ground, svg = s('svg', {width: w, height: high});
  if (stages) stages.forEach((x, i) => { const left = edge(starts[i]), wd = edge(starts[i + 1]) - left; g.append(h('div', {class: 'stage-band' + (i % 2 ? ' odd' : ''), style: {left, width: wd, height: high}}), h('div', {class: 'stage-head', style: {left, width: wd}}, h('b', {}, x.name), x.text && h('span', {}, x.text))); });
  else columns.forEach((c, i) => { if (!c.part) g.append(h('div', {class: 'stage-head', style: {left: xs[i] - 12, width: cw}}, h('span', {}, c.depth ? `Step ${c.depth + 1}` : 'From the start'))); });
  if (laneRoom) lanesY.forEach(({l, y}, i) => { g.append(h('div', {class: 'lane-name', style: {top: y + 6, width: laneRoom - 8}}, tint.field === v.lane && h('i', {class: 'key dot', style: {background: tint.of(shown.find(t => laneOf(t) === l))}}), named.find(n => String(n.id ?? n.name) === l)?.name ?? say(l, v.lane))); if (i) g.append(h('div', {class: 'lane-rule', style: {top: y - 14, left: 0, width: w}})); });
  g.append(svg);
  const trackAt = a => xs[a.i] + cw + (a.track + 1) * (gaps[a.i] - tracks[a.i].or) / (tracks[a.i].n + 1);
  const lineOf = l => {
    const a = pos.get(l.from), b = pos.get(l.to), y1 = l.y1 ?? a.y + a.h / 2, y2 = l.y2 ?? b.y + b.h / 2, x1 = a.x + a.w, x2 = b.x - (l.any ? 20 : 0);
    if (l.way) { const pts = [[x1, y1]]; l.way.forEach((t, k) => pts.push([trackAt(t), pts.at(-1)[1]], [trackAt(t), k < l.way.length - 1 ? l.mid : y2])); return bent([...pts, [x2, y2]], 7); }
    if (b.x > a.x + a.w) return curveTo(x1, y1, x2, y2, .45);
    return a.y < b.y ? `M${a.x + a.w / 2} ${a.y + a.h}C${a.x + a.w / 2} ${a.y + a.h + 26} ${b.x + b.w / 2} ${b.y - 26} ${b.x + b.w / 2} ${b.y}` : `M${x1} ${a.y + a.h / 2}C${x1 + 60} ${a.y + a.h / 2} ${b.x + b.w + 60} ${b.y + b.h / 2} ${b.x + b.w} ${b.y + b.h / 2}`;
  };
  const paths = links.map(l => {
    const d = lineOf(l), e = s('path', {d, class: 'wire' + (l.help ? ' help' : l.via ? ' dash' : '') + (drawn.length > 40 ? ' soft' : ''), style: l.implied ? 'display:none' : null}); svg.append(e);
    if (l.l && (l.l.text || l.l.places?.length) && !l.implied) { const wide_ = s('path', {d, stroke: 'transparent', 'stroke-width': 12, fill: 'none', class: 'feel'}); svg.append(press(hover(wide_, () => [`${THINGS.get(l.from).name} → ${THINGS.get(l.to).name}`, l.l.text, ...(l.l.places ?? []).map(spot)]), l.l.places?.length ? () => l.l.places.forEach(openCode) : null)); }
    return {...l, e};
  });
  const ors = [...groupBy(drawn.filter(l => l.any && l.way), l => l.any).values()].map(list => { const e = s('g', {class: 'or', transform: `translate(${pos.get(list[0].to).x - 11} ${list[0].y2})`}, s('rect', {x: -10, y: -8, width: 20, height: 16, rx: 8}), s('text', {y: 3.5, 'text-anchor': 'middle'}, 'or')); svg.append(e); return {e, list}; });
  const nodes = new Map();
  const trace = id => { // everything that has to be there before, and everything that it opens after
    if (!id) { g.classList.remove('tracing'); paths.forEach(p => { p.e.classList.remove('on', 'pre', 'post'); if (p.implied) p.e.style.display = 'none'; }); return; }
    const up = new Set([id, ...reach(id, back)]), down = new Set([id, ...reach(id, go)]), near = new Set(helps.filter(l => l.from === id || l.to === id).flatMap(l => [l.from, l.to]));
    g.classList.add('tracing');
    for (const [k, n] of nodes) { n.classList.toggle('on', up.has(k) || down.has(k) || near.has(k)); n.classList.toggle('self', k === id); }
    for (const p of paths) { const touch = p.from === id || p.to === id, pre = p.help ? p.to === id : up.has(p.from) && up.has(p.to), post = p.help ? p.from === id : down.has(p.from) && down.has(p.to); p.e.classList.toggle('on', pre || post); p.e.classList.toggle('pre', pre); p.e.classList.toggle('post', post && !pre); p.e.style.display = p.implied && !touch ? 'none' : ''; }
    for (const o of ors) o.e.classList.toggle('on', o.list.some(l => up.has(l.from) && up.has(l.to) || down.has(l.from) && down.has(l.to)));
  };
  const letGo = () => { nodes.forEach(n => n.classList.remove('self')); trace(null); lookFor(); };
  const lookFor = () => { if (!st.q) { g.classList.remove('tracing'); return; } g.classList.add('tracing'); for (const [k, n] of nodes) n.classList.toggle('on', matches(THINGS.get(k), st.q)); };
  const tell = t => {
    const after = [...reach(t.id, nexts)], meant = planOf(t) ? 0 : after.filter(i => planOf(THINGS.get(i))).length, only = meant === after.length ? 'all' : meant;
    const pack = packOf(t.id), up = pack ? pack.size - 1 : reach(t.id, befores).size, down = after.length, choice = pack && [...pack].some(i => inputs.get(i).ways.size);
    return [...about(t), h('span', {style: {marginTop: 3}}, up ? `Needs ${many(up, 'thing')} before it` + (choice ? ', the cheapest way' : '') : 'Open from the start', down ? `, opens the way to ${down}` + (meant ? `, ${only} only planned` : '') : ''), v.sum && up > 0 && pack && row(`${label(v.sum)}, all together`, withUnit(num(total([...pack], price)), unitOf(v.sum)))];
  };
  for (const p of boxes) {
    if (p.t.pile) {
      const list = p.t.listed;
      g.append(h('article', {class: 'pile', style: {left: p.x, top: p.y, width: p.w, height: p.h}}, h('b', {}, p.t.name), h('div', {}, p.t.pile.map(t => { const n = press(hover(h('button', {class: [list && 'one', planOf(t) && 'plan'].filter(Boolean).join(' '), style: {'--tint': tint.of(t)}, 'aria-label': t.name}, icons && sized(pic(t, true), list ? 20 : 26), list && h('span', {}, t.name), list && cw > 146 && sub(t) && h('small', {}, sub(t))), () => tell(t)), () => openThing(t)); nodes.set(t.id, n); return n; }))));
      continue;
    }
    const t = p.t, n = h('article', {class: 'node' + (keys.has(t.id) ? ' key-one' : '') + (planOf(t) ? ' plan' : ''), 'data-cut': true, style: {left: p.x, top: p.y, width: p.w, height: p.h, '--tint': tint.of(t), ...(slim ? {flexDirection: 'column', justifyContent: 'center', textAlign: 'center', gap: 2, padding: '4px 5px'} : {})}}, icons && sized(pic(t, true), slim ? 32 : 34), h('div', {style: {minWidth: 0}}, h('b', {style: {fontSize: letters(t)}, 'data-cut': true}, t.name), sub(t) && h('small', {'data-cut': true}, sub(t))));
    press(hover(n, () => tell(t), () => trace(t.id), letGo), () => openThing(t));
    nodes.set(t.id, n); g.append(n);
  }
  const hidden = links.filter(l => l.implied).length;
  api.legend(keys.size > 0 && h('span', {}, h('i', {class: 'key', style: {border: '2px solid var(--ink-2)', background: 'none'}}), 'key step'),
    links.some(l => !l.help) && [h('span', {}, h('i', {class: 'key line', style: {background: 'var(--s2)'}}), 'needed before'), h('span', {}, h('i', {class: 'key line', style: {background: 'var(--s1)'}}), 'opened after, when you point at a card')],
    ors.length > 0 && h('span', {}, h('i', {class: 'or-key'}, 'or'), 'one of them is enough'), [...new Set(links.filter(l => l.help).map(l => l.l.kind))].map(k => h('span', {}, h('i', {class: 'key dots'}), `${linkWords(k)[0]}, not required`)),
    hidden > 0 && h('span', {}, `${many(hidden, 'link')} that others imply shown only then`), piles.length > 0 && h('span', {}, 'boxes with several names: things that need nothing and open nothing'));
  api.onFocus(id => { const p = pos.get(id); if (!p) { off.clear(); st.keys = false; api.redraw(); return; } port.see(p.x + p.w / 2, p.y + p.h / 2); trace(id); setTimeout(letGo, 2200); });
  const names = list => list.map(i => THINGS.get(i).name);
  api.data(() => [[stages && 'Stage', 'Name', tint.field === 'kind' ? 'Kind' : label(tint.field), ...extra.map(label), 'Needs', 'Opens', helps.length > 0 && 'Helped by'].filter(Boolean), [...all].sort((a, b) => (v.at?.[a.id] ?? 0) - (v.at?.[b.id] ?? 0)).map(t => [...(stages ? [stages[v.at[t.id]].name] : []), t.name + (planOf(t) ? ` (${planOf(t)})` : ''), say(t[tint.field], tint.field), ...extra.map(f => say(t[f], f)),
    [...names(inputs.get(t.id).must), ...[...inputs.get(t.id).ways.values()].map(l => names(l).join(' or '))].join(', ') || '–', names(nexts.get(t.id)).join(', ') || '–', ...(helps.length ? [names(helps.filter(l => l.to === t.id).map(l => l.from)).join(', ') || '–'] : [])])]);
  if (st.q) lookFor();
});
