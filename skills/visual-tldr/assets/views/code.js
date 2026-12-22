// Code: listings, differences, what a scan found, and what fits nowhere else (svg, custom).

const notesOn = v => new Map((v.lines ?? []).map(l => Array.isArray(l) ? l : [l.at, l.text])); // [[12, "why"]] or [{at: 12, text: "why"}]
const listing = (path, rows, said) => { // some lines with the notes under them; what is about one screen high is shown without a scroll bar
  const code = h('div', {class: 'code' + flows(path), tabindex: '0'}); code.innerHTML = rows;
  let told = 0;
  for (const r of [...code.children]) { const note = !r.classList.contains('minus') && said.get(+r.querySelector('s')?.textContent); if (note) { told++; r.classList.add('hl'); r.after(h('div', {class: 'skip note'}, '↑ ', ...inline(note))); } }
  code.classList.add(code.children.length <= 44 ? 'short' : told ? 'told' : 'long');
  return code;
};
view('code', (body, v) => {
  const said = notesOn(v);
  for (const p of v.places) body.append(h('div', {class: 'code-title'}, ref(p), webLink(p)), listing(p[0], codeRows(p[0], p[1] ?? 1, p[2] ?? p[1] ?? 1), said));
}, {full: false});

const plusMinus = (a, b, most) => { const k = 110 / Math.max(most, a + b); return h('span', {class: 'plusminus', title: `${a} added, ${b} removed`}, h('i', {style: {width: a * k + 'px', background: 'var(--good)'}}), h('i', {style: {width: b * k + 'px', background: 'var(--critical)'}})); };
const cutTo = (k, a, b) => { // the part of a hunk between two lines of the newer version, with two more on each side
  let o = k.old, n = k.new, start = null; const lines = [];
  for (const l of k.lines) { if (n >= a - 2 && n <= b + 2) { start ??= [o, n]; lines.push(l); } if (l[0] !== '+') o++; if (l[0] !== '-') n++; }
  return start && {...k, lines, old: start[0], new: start[1], head: lines.length < k.lines.length ? '' : k.head};
};
view('diff', (body, v) => { // whole files, or only the lines asked for, with a note under a line
  const said = notesOn(v);
  v.places.forEach(([path, a, b], i) => {
    const f = D.changes?.files.find(f => f.path === path), all = f?.hunks ?? [], hunks = v.born?.includes(i) ? [{old: 0, new: a, head: 'new', lines: D.sources[path].split('\n').slice(a - 1, b).map(l => ['+', l])}] : b > 1 || a > 1 ? all.map(k => cutTo(k, a, b)).filter(k => k?.lines.some(l => l[0] !== ' ')) : all;
    if (!hunks.length) { body.append(h('p', {class: 'hint'}, `${base(path)} has no changed lines ${all.length ? 'there' : 'to show'}.`)); return; }
    body.append(h('div', {class: 'code-title'}, ref([path, a, b]), h('span', {class: 'hint'}, `+${f.added} −${f.removed}` + (b > 1 || a > 1 ? ' in the whole file' : ''))), listing(path, diffRows({...f, hunks}), said));
  });
}, {full: false});

view('svg', (body, v) => { const box = h('div', {class: 'scroll'}); box.innerHTML = v.svg; const e = box.querySelector('svg'); if (e) { e.style.maxWidth = '100%'; if (e.getAttribute('viewBox')) e.style.height = 'auto'; } body.append(box); });
view('custom', (body, v, api) => new Function('root', 'data', 'viz', v.script)(body, v.data, {...api, h, s, D, things: THINGS, ids: v.ids ?? [], links: D.links, css, slot: slotVar, real, ramp, sides, inkOn, coloring, num, say, label, chip, pic, about, hover, press, tipAt, tipOff, openThing, openCode, refs, words, inline, surface: (w, t) => surface(body, api, w, t), arrowHead, axisScale, plot, slider, choose, pickOne, draw: drawing(body, api)}));

// ---------------------------------------------------------------- from reading the code
const F = D.facts, roles = new Map(D.modules.map(m => [m.name, m])), many_ = F && F.modules.length > 1, FILES = new Map((F?.files ?? []).map(f => [f.id, f]));
const folderSlots = F ? slotsFor('group', F.files.map(f => f.folder || 'top folder')) : new Map(), folderColor = name => slotVar(folderSlots.get(name || 'top folder') ?? 0);
const weightOf = new Map((F?.files ?? []).map(f => [f.id, 0])); // how much a file is used and uses
if (F) { for (const l of F.links) for (const id of [l.from, l.to]) weightOf.set(id, weightOf.get(id) + l.n); for (const g of [...F.uses, ...F.usedBy]) for (const l of g.links) weightOf.set(l.file, weightOf.get(l.file) + l.n); }
const keyFiles = name => F.files.filter(f => f.folder === name).sort((a, b) => (weightOf.get(b.id) * 3 + b.lines) - (weightOf.get(a.id) * 3 + a.lines));
const keyNames = (files, n = 5) => { const out = []; for (let i = 0; out.length < n && i < 4; i++) for (const f of files) if (f.declares[i] && out.length < n && !out.some(x => x[0] === f.declares[i][0])) out.push([f.declares[i][0], [f.path, ...f.declares[i].slice(1)]]); return out; }; // the first name of every file, then the second …

view('code-modules', body => {
  body.append(h('div', {class: 'modules'}, F.modules.map(m => { const role = roles.get(m.name), about = role?.role || m.about; return h('article', {class: 'module'}, h('h3', {}, h('i', {class: 'key dot', style: {background: folderColor(m.name)}}), m.name), about && h('p', {}, inline(about)),
    h('p', {class: 'hint', style: {margin: '0 0 4px'}}, [many(m.files, 'file'), many(m.lines, 'line'), F.history && `${m.commits} of ${many(F.history.commits, 'commit')}`].filter(Boolean).join(' · ')),
    h('div', {}, role?.places.length ? role.places.map(ref) : keyNames(keyFiles(m.name)).map(([name, place]) => h('button', {class: 'ref', title: written(place), onclick: () => openCode(place)}, name)))); })));
}, {full: false});

const flagged = new Map(); // what the scan found, by file
if (F) { const worst = F.findings.filter(f => f.kind === 'heavy').slice(0, 5); for (const f of F.findings) if (['unused', 'testonly', 'left'].includes(f.kind) || worst.includes(f)) for (const path of new Set(f.places.map(p => p[0]))) flagged.set(path, [...flagged.get(path) ?? [], f]); }
view('code-map', (body, v, api) => { // who uses it on the left, its files or parts in the middle, what it uses on the right
  const st = api.state, level = st.level ?? v.level ?? (many_ ? 'modules' : 'files'), modular = level === 'modules' && many_, partly = F.whole ? 'Systems' : 'Parts';
  if (many_) api.tools(pickOne({modules: partly, files: 'Files'}, modular ? 'modules' : 'files', x => { st.level = x; api.redraw(); }));
  const home = new Map(F.files.map(f => [f.id, F.modules.findIndex(m => m.name === f.folder)])), fold = list => list.map(g => { const by = new Map(); for (const l of g.links) { const m = home.get(l.file), was = by.get(m); by.set(m, {file: m, n: (was?.n ?? 0) + l.n, places: was?.places ?? l.places}); } return {...g, links: [...by.values()]}; });
  const M = modular ? {nodes: F.modules.map((m, id) => ({id, name: m.name, lines: m.lines, folder: m.name, doc: roles.get(m.name)?.role || m.about || '', files: m.files})), links: F.moduleLinks, uses: fold(F.uses), usedBy: fold(F.usedBy)} : {nodes: F.files, links: F.links, uses: F.uses, usedBy: F.usedBy};
  const size = modular ? n => Math.min(46, 16 + Math.sqrt(n) * .28) : n => Math.min(30, 7 + Math.sqrt(n) * .5), tell = t => modular ? `${many(t.files, 'file')}, ${many(t.lines, 'line')}` : `${many(t.lines, 'line')}${t.folder ? ', in ' + t.folder : ''}`, open_ = t => { const f = modular ? keyFiles(t.name)[0] : t; return f && [f.path]; };
  const weight = new Map(M.nodes.map(t => [t.id, 0])), add = (id, n) => weight.set(id, (weight.get(id) ?? 0) + n);
  for (const l of M.links) { add(l.from, l.n); add(l.to, l.n); } for (const g of [...M.uses, ...M.usedBy]) for (const l of g.links) add(l.file, l.n);
  const shown = [...M.nodes].sort((a, b) => (weight.get(b.id) * 2 + Math.sqrt(b.lines)) - (weight.get(a.id) * 2 + Math.sqrt(a.lines))).slice(0, 34), users = new Map(M.usedBy.map(g => [g.group, g])), used = new Map(M.uses.map(g => [g.group, g])), ends = [[], []];
  for (const name of new Set([...users.keys(), ...used.keys()])) { const a = users.get(name), b = used.get(name); ends[(a?.n ?? 0) >= (b?.n ?? 0) ? 0 : 1].push({name, in: a, out: b, both: !many_ && !!(a && b), n: (a?.n ?? 0) + (b?.n ?? 0)}); }
  ends.forEach(e => e.sort((a, b) => (b.both - a.both) || b.n - a.n));
  const hidden = ends.map(e => e.splice(modular ? 8 : 14)), crowded = ends.flat().filter(g => g.both).length > 3, W = Math.max(860, api.width), rows = Math.max(ends[0].length, ends[1].length), H = Math.max(480, rows * 38 + 70, 290 + shown.length * 14), BOX = 158;
  const nodes = shown.map(t => { const r = size(t.lines), into = total(M.usedBy, g => total(g.links.filter(l => l.file === t.id), l => l.n)), out = total(M.uses, g => total(g.links.filter(l => l.file === t.id), l => l.n)); return {t, r, w: Math.max(2 * r, wide(t.name, 13)) + 10, h: 2 * r + 20, pull: into + out ? (out - into) / (out + into) * (modular ? .35 : 1) : 0}; });
  const at = new Map(nodes.map(n => [n.t.id, n])), links = M.links.filter(l => at.has(l.from) && at.has(l.to) && !(l.both && l.from > l.to)), X0 = ends[0].length ? BOX + 60 : 16, X1 = W - (ends[1].length ? BOX + 60 : 16), cx = (X0 + X1) / 2, cy = H / 2 + 8; // a side where nobody stands belongs to the middle
  nodes.forEach((n, i) => { const a = i * 2.39996, d = 30 * Math.sqrt(i + .5); n.x = cx + d * Math.cos(a) + n.pull * 80; n.y = cy + d * Math.sin(a); });
  const sets = [...groupBy(nodes, n => n.t.folder).values()].filter(g => g.length > 1), groups = many_ && !modular ? sets : [];
  groups.forEach((g, i) => { const a = i / groups.length * 2 * Math.PI; for (const n of g) { n.x = cx + 170 * Math.cos(a) + (n.x - cx) * .4; n.y = cy + 150 * Math.sin(a) + (n.y - cy) * .4; } });
  const pairs = act => { for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) act(nodes[i], nodes[j]); };
  for (let k = 0; k < 480; k++) {
    const heat = Math.max(0, 1 - k / 400);
    if (heat) {
      for (const l of links) { const a = at.get(l.from), b = at.get(l.to), dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1, f = (d - a.r - b.r - (modular ? 130 : 90)) / d * .035 * heat; a.x += dx * f; a.y += dy * f; b.x -= dx * f; b.y -= dy * f; }
      pairs((a, b) => { const dx = b.x - a.x || .1, dy = b.y - a.y || .1, d2 = dx * dx + dy * dy, f = Math.min(9, (modular ? 26000 : 9000) / d2) * heat / Math.sqrt(d2); a.x -= dx * f; a.y -= dy * f; b.x += dx * f; b.y += dy * f; });
      for (const g of groups) { const gx = total(g, n => n.x) / g.length, gy = total(g, n => n.y) / g.length; for (const n of g) { n.x += (gx - n.x) * .07 * heat; n.y += (gy - n.y) * .07 * heat; } }
      for (const n of nodes) { n.x += (cx + n.pull * (X1 - X0 - 230) / 2 - n.x) * .012 * heat; n.y += (cy - n.y) * .01 * heat; }
    }
    pairs((a, b) => { const dx = b.x - a.x, dy = b.y - a.y, ox = (a.w + b.w) / 2 - Math.abs(dx), oy = (a.h + b.h) / 2 - Math.abs(dy); if (ox <= 0 || oy <= 0) return; if (ox < oy) { const q = (dx < 0 ? -1 : 1) * ox * .3; a.x -= q; b.x += q; } else { const q = (dy < 0 ? -1 : 1) * oy * .3; a.y -= q; b.y += q; } });
    for (const n of nodes) { n.x = clamp(n.x, X0 + n.w / 2, X1 - n.w / 2); n.y = clamp(n.y, 34 + n.r, H - 26 - n.r); }
  }
  if (nodes.length > 2) { // pulled apart as far as there is room: a long line has a place for its number
    const x0 = Math.min(...nodes.map(n => n.x - n.w / 2)), x1 = Math.max(...nodes.map(n => n.x + n.w / 2)), y0 = Math.min(...nodes.map(n => n.y - n.r)), y1 = Math.max(...nodes.map(n => n.y + n.r)), kx = clamp((X1 - X0) * (modular ? .8 : .94) / (x1 - x0), 1, modular ? 2.1 : 2.8), ky = clamp((H - 90) / (y1 - y0), 1, 1.5);
    for (const n of nodes) { n.x = clamp(cx + (n.x - (x0 + x1) / 2) * kx, X0 + n.w / 2, X1 - n.w / 2); n.y = clamp(cy + (n.y - (y0 + y1) / 2) * ky, 34 + n.r, H - 26 - n.r); }
  }
  const root = s('svg', {width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: 'group', 'aria-label': 'Map of connections', class: 'fits'}), [head, m1] = arrowHead(), [bad, m2] = arrowHead('var(--critical)'), [hot, m3] = arrowHead('var(--ink)'); root.append(s('defs', {}, m1, m2, m3));
  const edges = [], counts = [], lines = s('g'), dots = s('g'), taken = nodes.flatMap(n => [{x: n.x, y: n.y, w: n.r + 2, h: n.r + 2}, {x: n.x, y: n.y + n.r + 10, w: wide(n.t.name, 12.5) / 2 + 2, h: 8}]); let unnumbered = 0;
  const draw = (d, keys, {far, red, both}) => { const e = s('path', {d, class: 'wire', style: `${far ? 'stroke-width:1.2;opacity:.45;' : ''}${red ? 'stroke:var(--critical);' : ''}`, 'marker-end': `url(#${red ? bad : head})`, 'marker-start': both && `url(#${red ? bad : head})`}); edges.push({e, keys, red}); lines.append(e); };
  for (const l of links) {
    const a = at.get(l.from), b = at.get(l.to), dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1, ux = dx / d, uy = dy / d;
    draw(`M${a.x + ux * (a.r + 3)} ${a.y + uy * (a.r + 3)}L${b.x - ux * (b.r + 3)} ${b.y - uy * (b.r + 3)}`, ['t' + l.from, 't' + l.to], {red: l.both, both: l.both});
    if (!modular) continue;
    const ask = () => [l.both ? `${a.t.name} ⇄ ${b.t.name}` : `${a.t.name} → ${b.t.name}`, `${a.t.name} uses ${l.names.slice(0, 6).join(', ')} (${many(l.n, 'place')})`, back && `${b.t.name} uses ${back.names.slice(0, 6).join(', ')} (${many(back.n, 'place')})`], see = () => { openCode(l.places[0]); if (back) openCode(back.places[0]); };
    lines.append(press(hover(s('path', {d: `M${a.x} ${a.y}L${b.x} ${b.y}`, stroke: 'transparent', 'stroke-width': 14, 'aria-label': `${a.t.name} and ${b.t.name}`}), () => ask()), () => see()));
    const back = l.both && M.links.find(x => x.from === l.to && x.to === l.from), all = l.n + (back ? back.n : 0), right = dx >= 0, text = !back ? num(all) : right ? `${num(l.n)} ⇄ ${num(back.n)}` : `${num(back.n)} ⇄ ${num(l.n)}`, half = wide(text) / 2 + 5;
    if (all < (links.length > 9 ? 5 : 2)) continue; // small numbers only clutter; the tooltip and the table have them
    const crossed = p => links.some(o => { if (o === l) return false; const c = at.get(o.from), e = at.get(o.to), ex = e.x - c.x, ey = e.y - c.y, q = clamp(((p.x - c.x) * ex + (p.y - c.y) * ey) / (ex * ex + ey * ey || 1), 0, 1); return Math.abs(c.x + ex * q - p.x) < p.w && Math.abs(c.y + ey * q - p.y) < 11; });
    const free_ = [.5, .44, .56, .38, .62, .32, .68, .26, .74, .2, .8].map(q => ({x: a.x + dx * q, y: a.y + dy * q, w: half, h: 11})).filter(p => !taken.some(q => Math.abs(p.x - q.x) < q.w + p.w && Math.abs(p.y - q.y) < q.h + p.h)), spot_ = free_.find(p => !crossed(p)) ?? free_[0]; // best where no other line runs, so that it is clear whose number it is
    if (!spot_) { unnumbered++; continue; }
    taken.push(spot_);
    counts.push(press(hover(s('g', {transform: `translate(${spot_.x} ${spot_.y})`}, s('rect', {x: -half, y: -11, width: 2 * half, height: 22, rx: 6, fill: 'var(--surface)'}), s('text', {y: 4.5, 'text-anchor': 'middle', class: 'dim'}, text)), ask), see));
  }
  const keys = new Map(), bright = key => { const on = new Set([key]); for (const x of edges) { const hit = !key || x.keys.includes(key); x.e.style.opacity = key ? hit ? 1 : .08 : ''; if (key && hit) { x.keys.forEach(q => on.add(q)); x.e.style.stroke = x.red ? '' : 'var(--ink)'; x.e.setAttribute('marker-end', `url(#${x.red ? bad : hot})`); } else { x.e.style.stroke = x.red ? 'var(--critical)' : ''; x.e.setAttribute('marker-end', `url(#${x.red ? bad : head})`); if (!key && x.keys.some(q => q[0] === 'g')) x.e.style.opacity = .45; } } for (const [k, g] of keys) g.style.opacity = key && !on.has(k) ? .25 : ''; };
  const wire = (g, key, tellIt, act) => { keys.set(key, g); press(hover(g, tellIt, () => bright(key), () => bright(null)), act); dots.append(g); };
  const name_ = F.system;
  ends.forEach((side, k) => {
    const x = k ? W - BOX : 0, inner = k ? x : BOX, step = Math.min(44, (H - 60) / Math.max(1, side.length)), top = cy - step * side.length / 2 + step / 2;
    if (side.length) root.append(s('text', {x: k ? W : 0, y: 14, class: 'dim', 'text-anchor': k ? 'end' : 'start'}, k ? `${fit(name_, 200)} uses` : `Uses ${fit(name_, 200)}`));
    side.forEach((g, i) => {
      const y = top + i * step, key = 'g' + g.name;
      for (const [part, incoming] of [[g.in, true], [g.out, false]]) for (const l of part?.links ?? []) { const n = at.get(l.file); if (!n) continue; const q = Math.sign(inner - n.x), ex = n.x + q * (n.r + 3), mid = (inner + ex) / 2; draw(incoming ? `M${inner} ${y}C${mid} ${y} ${mid} ${n.y} ${ex} ${n.y}` : `M${ex} ${n.y}C${mid} ${n.y} ${mid} ${y} ${inner} ${y}`, [key, 't' + l.file], {far: true, red: g.both && !crowded}); }
      wire(s('g', {transform: `translate(${x} ${y - 15})`}, s('rect', {width: BOX, height: 30, rx: 7, fill: 'var(--chip)', stroke: g.both ? 'var(--critical)' : 'none', 'stroke-width': 1.5}), g.both && s('text', {x: 10, y: 19, style: 'fill:var(--critical);font-weight:700'}, '⇄'), s('text', {x: g.both ? 28 : 10, y: 19}, fit(g.name, BOX - (g.both ? 66 : 48))), s('text', {x: BOX - 10, y: 19, class: 'dim', 'text-anchor': 'end'}, num(g.n))), key,
        () => [g.name, g.in && `uses ${name_} in ${many(g.in.n, 'place')}: ${g.in.names.slice(0, 5).join(', ')}`, g.out && `${name_} uses it in ${many(g.out.n, 'place')}: ${g.out.names.slice(0, 6).join(', ')}`, g.in && g.out && 'They use each other.'], () => { if (g.in) openCode(g.in.places[0].slice(0, 2)); if (g.out) openCode(g.out.places[0].slice(0, 2)); });
    });
    if (hidden[k].length) root.append(s('text', {x: k ? W : 0, y: H - 4, class: 'dim', 'text-anchor': k ? 'end' : 'start'}, `and ${hidden[k].length} more`));
  });
  for (const n of nodes) {
    const t = n.t, warn = modular ? null : flagged.get(t.path);
    wire(s('g', {transform: `translate(${n.x} ${n.y})`}, s('circle', {r: Math.max(13, n.r + 3), fill: 'transparent'}), s('circle', {r: n.r, fill: folderColor(t.folder), stroke: 'var(--surface)', 'stroke-width': 2}), s('text', {y: n.r + 14, 'text-anchor': 'middle', class: 'halo', style: 'font-size:12.5px'}, t.name), warn && s('g', {transform: `translate(${n.r * .75} ${-n.r * .75})`}, s('circle', {r: 7.5, fill: 'var(--warning)', stroke: 'var(--surface)', 'stroke-width': 1.5}), s('text', {y: 4, 'text-anchor': 'middle', style: 'fill:#0b0b0b;font-weight:700;font-size:11px'}, '!'))), 't' + t.id,
      () => [t.name, tell(t), t.doc?.slice(0, 220), warn && 'To check: ' + warn.slice(0, 3).map(b => `${b.title} (${(FOUND[b.kind]?.[0] ?? b.kind).toLowerCase()})`).join(', ')], () => { const p = open_(t); if (p) openCode(p); });
  }
  root.append(lines, ...counts, dots); body.append(h('div', {class: 'scroll'}, root));
  const names = [...new Set(shown.map(t => t.folder))];
  api.legend(!modular && names.length > 1 && names.slice(0, 9).map(f => keyed(folderColor(f), f || 'top folder')), h('span', {}, 'bigger = more lines'), modular && h('span', {}, 'number = places where one uses the other' + (links.length > 9 ? ', from 5 up' : '') + (counts.length && links.some(l => l.both) ? '; with ⇄ the left number is what the left one uses' : '') + (unnumbered ? `; ${many(unnumbered, 'line')} had no room for it, point at them` : '')), !modular && shown.some(t => flagged.has(t.path)) && h('span', {}, h('span', {class: 'warn'}, '!'), 'something to check'), (ends.flat().some(g => g.both) || links.some(l => l.both)) && h('span', {}, h('span', {class: 'bad'}, '⇄'), 'use each other'), M.nodes.length > shown.length && h('span', {}, `${M.nodes.length - shown.length} less connected ${modular ? partly.toLowerCase() : 'files'} not drawn`));
  api.data(() => [['System', `${name_} uses it`, `It uses ${name_}`, 'What is named'], [...ends.flat(), ...hidden.flat()].sort((a, b) => b.n - a.n).map(g => [g.name, g.out?.n ?? 0, g.in?.n ?? 0, [...g.out?.names ?? [], ...g.in?.names ?? []].slice(0, 8).join(', ')])]);
});

const FOUND = {mutual: ['Use each other', 'Neither side can change or be tested alone.'], circle: ['Go round in a circle', 'Whoever wants one of these files gets all of them.'], heavy: ['Long or branchy', 'At least 60 lines or 15 branches in one function, so it is hard to check by eye.'],
  unused: ['Possibly unused', 'The name appears nowhere else in the project. Check before deleting: a framework, a configuration or somebody outside may still call it. The list is not complete, since unused code with a common name is not caught.'], testonly: ['Only tests use it', 'Nothing outside of the tests names it.'], left: ['Left over in the code', 'Placeholders, and marks that something is still to be done.']};
const whole = p => `${p[0]}:${p[1]}${p[2] && p[2] !== p[1] ? '-' + p[2] : ''}`, forAgent = (title, text, places) => `${title}. ${text ?? ''} ${(places ?? []).map(whole).join(', ')}`, about2 = [D.project, D.title].filter(Boolean).join(', ');
const item = (title, text, places, level, how) => h('div', {class: 'item'}, h('div', {}, level && h('span', {class: 'level ' + level}, {high: 'important', mid: 'worth fixing', low: 'minor', ask: 'a question', test: 'to be tried', ok: 'checked, fine'}[level] ?? level), h('span', {class: 'name'}, inline(title)), text && words(text), how && h('p', {class: 'hint'}, inline(how))),
  refs(places, level !== 'ok' && (D.facts || D.changes || places?.length) && copyButton(`${about2}: ${forAgent(title, text, places)}${how ? ` (${how})` : ''}`)));
view('check', body => { body.append(...D.check.length ? D.check.map(c => item(c.title, c.text, c.places, c.level, c.how)) : [h('p', {class: 'hint'}, 'Nothing was noted while reading.')]); }, {full: false});
view('code-findings', (body, v) => {
  const wanted = v.kinds ? [v.kinds].flat() : Object.keys(FOUND); let any = false;
  for (const kind of wanted) {
    const rows = F.findings.filter(f => f.kind === kind), [name, why] = FOUND[kind] ?? [kind, '']; if (!rows.length) continue; any = true;
    const told = ['mutual', 'circle', 'left'].includes(kind), first = told ? 6 : 10, where = f => base(f.places[0]?.[0] ?? ''); // some are a story of their own, the others are lists
    const list = told ? rows.map(f => item(f.title, f.detail, f.places)) : kind === 'heavy' ? rows.map(f => [f.title, f.lines, f.branches, refs(f.places)])
      : [...groupBy(rows, where)].map(([file, some]) => [file, h('div', {}, some.map(f => hover(h('button', {class: 'ref', onclick: () => f.places.forEach(openCode)}, f.title), () => [f.title, f.detail, ...f.places.map(spot)])))]);
    const heads = {heavy: ['Function', 'Lines', 'Branches', 'Code'], unused: ['File', 'What nothing names'], testonly: ['File', 'What only tests name']}[kind], draw = some => told ? some : some.length ? tableOf(heads, some) : null;
    body.append(...[h('h3', {style: {marginTop: body.children.length ? 24 : 0}}, `${name} (${rows.length})`, !told && copyButton(`${about2}: ${name}. ${why}\n` + rows.map(f => '- ' + forAgent(f.title, f.detail, f.places)).join('\n'))), h('p', {class: 'hint'}, why), draw(list.slice(0, first)), list.length > first && h('details', {}, h('summary', {}, `Show ${list.length - first} more`), draw(list.slice(first)))].flat().filter(Boolean));
  }
  if (!any) body.append(h('p', {class: 'hint'}, 'The scan found nothing to flag.'));
}, {full: false});
view('code-ways', body => { // what others take from it, where it starts, what it needs from outside, which tests name it
  const box = (title, hint, ...inside) => h('section', {class: 'way'}, h('h3', {}, title), hint && h('p', {class: 'hint'}, hint), inside), lines = (list, make, first = 10) => [list.slice(0, first).map(make), list.length > first && h('details', {}, h('summary', {}, `Show ${list.length - first} more`), list.slice(first).map(make))];
  const most = Math.max(1, ...F.taken.map(t => t.n)), line = (left, right, n, tip, act) => press(hover(h('div', {class: 'way-row'}, h('span', {class: 'name'}, left), h('span', {class: 'hint'}, right), n !== undefined && h('span', {class: 'amount'}, h('i', {style: {width: 4 + 56 * n / most + 'px'}}), num(n))), tip), act);
  const parts = [[
    F.taken.length > 0 && box('What others take from it', 'By how many places outside of it use each name. This is what must not change by accident.', lines(F.taken, t => { const f = FILES.get(t.file), at = f?.declares.find(d => d[0] === t.name), places = t.places.map(p => p.slice(0, 2)); return line(t.name, f?.short, t.n, () => [t.name, `named in ${many(t.n, 'place')}, such as`, ...places.slice(0, 4).map(spot), 'A click opens it and its first user.'], () => { openCode(at ? [f.path, at[1], at[2]] : [f.path]); if (places[0]) openCode(places[0]); }); }))], [
    F.starts.length > 0 && box('Where it starts', 'A program, a page or a job begins here.', lines(F.starts, ([path, at, what]) => line(spot([path, at]), what, undefined, () => [path, what], () => openCode([path, at])))),
    F.packages.length > 0 && box('What it takes from outside the project', 'Packages and how many places name them.', h('div', {class: 'chips'}, F.packages.slice(0, 36).map(p => press(hover(h('button', {class: 'chip'}, p.name, h('small', {class: 'hint'}, num(p.n))), () => [p.name, `named in ${many(p.n, 'place')}`, ...p.places.slice(0, 3).map(spot)]), () => p.places.slice(0, 2).forEach(openCode))), F.packages.length > 36 && h('span', {class: 'hint'}, `and ${F.packages.length - 36} more`)))], [
    F.tests.length > 0 ? box('Tests that use it', '', lines(F.tests, t => line(base(t.path), t.files.slice(0, 3).map(base).join(', ') + (t.files.length > 3 ? ' …' : ''), undefined, () => [t.path, `names it in ${many(t.n, 'place')}`], () => openCode([t.path])))) : !F.whole && box('Tests that use it', 'No test in this project names any of it.')]].map(list => list.filter(Boolean)).filter(list => list.length);
  body.append(h('div', {class: 'ways'}, parts.map(list => h('div', {}, list))));
}, {full: false});
view('code-commits', (body, v, api) => { const late = F.commits.filter(c => c.new).length, last = F.history?.here?.last; if (late && late < F.commits.length) api.legend(h('span', {}, `The first ${late > 1 ? late + ' are' : 'one is'} from the time whose changed lines the maps mark (since ${day(F.since.date)}).`)); body.append(F.commits.length ? tableOf(['Date', 'What', 'Commit'], F.commits.map(c => [c.date, c.title, c.hash])) : h('p', {class: 'hint'}, last ? `None in this time. The last one was on ${day(last)}.` : 'None found.')); }, {full: false});
