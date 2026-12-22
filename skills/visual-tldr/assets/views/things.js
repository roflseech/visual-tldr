// Views of a set of things: grid, table, compare, scatter, gallery; and the plain ones: tiles, text.

// "needs", "unlocks" and the names of link kinds can stand wherever a field can: they give the linked things.
const linkedBy = (t, name) => {
  const pick = (list, end) => [...new Set((list ?? []).map(l => l[end]))].map(i => THINGS.get(i)).filter(Boolean);
  const into = kind => pick(INTO.get(t.id)?.filter(l => l.kind === kind), 'from'), out = kind => pick(OUT.get(t.id)?.filter(l => l.kind === kind), 'to');
  if (name === 'needs') return into('needs');
  if (name === 'unlocks') return out('needs');
  if (LINK_KINDS.has(name)) return out(name);
  for (const [kind, k] of Object.entries(D.linkKinds)) { if (k.back === name) return into(kind); if (k.label === name) return out(kind); }
  return null;
};
const LINK_KINDS = new Set(D.links.map(l => l.kind));
const isLinked = name => !D.things.some(t => t[name] !== undefined) && (name === 'needs' || name === 'unlocks' || LINK_KINDS.has(name) || Object.values(D.linkKinds).some(k => k.back === name || k.label === name));
const cellOf = (t, f, tight) => { // what stands in a cell or on a card
  if (isLinked(f)) {
    const list = linkedBy(t, f) ?? [], small = tight && list.every(x => x.icon);
    return !list.length ? '–' : tight ? h('span', {class: small ? 'minis' : ''}, list.flatMap((x, i) => small ? hover(press(sized(pic(x), 24), () => openThing(x)), () => about(x)) : [i ? ', ' : '', link(x)])) : h('span', {class: 'chips', style: {gap: 4}}, list.map(x => chip(x)));
  }
  if ([t[f]].flat().every(x => meant(x, f))) return h('span', {class: 'chips', style: {gap: 4}}, [t[f]].flat().map(x => chip(THINGS.get(x))));
  return sayIn(t[f], f);
};
const inOrder = (list, field, down, get = t => field === 'name' ? t.name : t[field]) => {
  if (!field) return [...list];
  const key = x => value(get(x)) ?? get(x), turn = down ? -1 : 1, none = x => x === undefined || x === null || x === '';
  return [...list].sort((a, b) => { const x = key(a), y = key(b); return none(x) || none(y) ? none(x) - none(y) : turn * (typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y), 'en', {numeric: true})); });
};
const matches = (t, q) => !q || q.split(/\s+/).every(w => JSON.stringify([t.name, kindName(t.kind), t.group, planOf(t), t.text, ...fieldsOf([t]).map(f => t[f])]).toLowerCase().includes(w));

const orderOf = field => field === 'kind' ? Object.keys(D.kinds) : (D.fields[field]?.values ?? []).map(x => x[0]); // the order in which the report lists the values of a field

view('grid', (body, v, api) => {
  const all = api.things, st = api.state, few = f => all.some(t => t[f] !== undefined) && new Set(all.map(t => t[f])).size > 1;
  const byGroup = st.group ?? (v.group === false ? '' : v.group ?? (few('group') ? 'group' : few('kind') ? 'kind' : ''));
  const sort = st.sort ?? v.sort ?? '', down = st.sort ? st.down : v.down;
  const used = new Set([byGroup, v.badge, ...[v.bars ?? []].flat()]);
  const show = v.show ? [v.show].flat() : fieldsOf(all).filter(f => !used.has(f) && f !== 'group' && !all.some(t => typeof t[f] === 'string' && t[f].length > 40)).slice(0, 3), bars = [v.bars ?? []].flat();
  const size = st.size ?? v.size ?? (all.length > 70 && !v.show && !v.bars ? 'small' : all.length <= 12 && all.some(t => t.text?.length > 90) ? 'wide' : 'card');
  const tint = coloring(all, v.color ?? 'kind'), icons = all.some(t => t.icon), most = Object.fromEntries(bars.map(f => [f, Math.max(...all.map(t => value(t[f]) ?? 0), 1e-9)]));
  const related = new Set(api.links().flatMap(l => [l.from, l.to])), cards = new Map(), rest = h('div');
  const light = t => { // the cards that this one needs or opens stay bright
    if (!related.has(t.id)) return;
    rest.classList.add('relating');
    const roles = new Map([[t.id, null]]), inside = new Set(all.map(x => x.id));
    for (const [list, end, n] of [[INTO.get(t.id), 'from', 1], [OUT.get(t.id), 'to', 0]]) for (const l of list ?? []) if (inside.has(l[end])) roles.set(l[end], (l.kind === 'needs' ? ['opened by it', 'needed'] : linkWords(l.kind).map(w => w.toLowerCase()))[l.kind === 'needs' ? n : n]);
    for (const [id, c] of cards) { c.classList.toggle('on', roles.has(id)); c.querySelector('.role')?.remove(); if (roles.get(id)) c.append(h('span', {class: 'role'}, roles.get(id))); }
  };
  const dim = () => { rest.classList.remove('relating'); rest.querySelectorAll('.role').forEach(r => r.remove()); };
  const card = t => {
    const c = h('article', {class: 'thing' + (planOf(t) ? ' plan' : ''), style: {'--tint': tint.of(t)}},
      v.badge && t[v.badge] !== undefined && h('span', {class: 'badge', title: label(v.badge)}, say(t[v.badge], v.badge)), icons && pic(t, true), h('b', {class: 'name'}, tied(t.name)),
      show.map(f => { const x = isLinked(f) ? (linkedBy(t, f)?.length ? cellOf(t, f, true) : null) : t[f] === undefined || t[f] === null ? null : cellOf(t, f, true); return x && h('div', {class: 'fact'}, label(f), h('b', {}, x)); }),
      bars.map(f => value(t[f]) !== null && [h('div', {class: 'fact'}, label(f), h('b', {}, say(t[f], f))), h('div', {class: 'track'}, h('i', {style: {width: clamp(value(t[f]) / most[f], 0, 1) * 100 + '%'}}))]),
      t.text && h('p', {}, inline(String(t.text).replace(/\[\[[^\]]*\]\]/g, unmarked)))); // a link inside of a card that is a button itself would be too much
    cards.set(t.id, c);
    return press(hover(c, () => size === 'small' ? about(t) : null, () => light(t), dim), () => openThing(t));
  };
  const draw = () => {
    cards.clear();
    const shown = inOrder(all.filter(t => matches(t, st.q)), sort, down), order = (v.groups ?? orderOf(byGroup)).map(g => typeof g === 'string' ? {id: g} : g), sets = groupBy(shown, t => byGroup ? [t[byGroup] ?? ''].flat()[0] : '');
    const keys = [...sets.keys()].sort((a, b) => { const i = order.findIndex(g => g.id === a), j = order.findIndex(g => g.id === b); return (i < 0 ? 99 : i) - (j < 0 ? 99 : j); });
    rest.replaceChildren(...keys.flatMap(k => { const g = order.find(g => g.id === k), list = sets.get(k);
      return [byGroup && h('div', {class: 'group-head'}, h('h3', {}, byGroup === (v.color ?? 'kind') && h('i', {class: 'key dot', style: {background: tint.of(list[0])}}), g?.name ?? (k === '' ? 'Other' : say(k, byGroup))), h('span', {class: 'hint'}, g?.text ? `${list.length} · ${g.text}` : String(list.length))), h('div', {class: 'cards ' + size + (icons ? '' : ' plain')}, list.map(card))]; }).filter(Boolean));
    if (!shown.length) rest.append(h('p', {class: 'hint'}, 'Nothing fits this search.'));
  };
  const ways = ['kind', 'group', ...wordy(all)].filter((f, i, l) => l.indexOf(f) === i && few(f)), nums = numeric(all);
  api.tools(all.length > 12 && search('Search these', st.q, q => { st.q = q; draw(); }),
    ways.length > 1 && all.length > 8 && choose('Group by', {'': 'nothing', ...fields(ways)}, byGroup, x => { st.group = x; api.redraw(); }),
    all.length > 8 && choose('Sort by', {'': 'given order', name: 'Name', ...fields(nums)}, sort, x => { st.down = false; st.sort = x; api.redraw(); }),
    all.length > 8 && pickOne({small: 'Small', card: 'Cards', wide: 'Wide'}, size, x => { st.size = x; api.redraw(); }));
  body.append(rest); draw();
  if (byGroup !== (v.color ?? 'kind')) api.legend(tint.legend());
  if (related.size > 1) api.legend(h('span', {}, 'Point at a card to see what it is linked with'));
  api.onFocus(id => { const c = cards.get(id); if (c) { c.scrollIntoView({block: 'center'}); light(THINGS.get(id)); setTimeout(dim, 1600); } });
  const f = [...new Set(['name', 'kind', 'group', v.badge, ...bars, ...show, ...fieldsOf(all)])].filter(x => x && (x === 'name' || isLinked(x) || all.some(t => t[x] !== undefined)));
  api.data(() => [f.map(label), all.map(t => f.map(x => isLinked(x) ? (linkedBy(t, x) ?? []).map(o => o.name).join(', ') : typeof t[x] === 'number' ? t[x] : say(t[x], x)))]);
});

view('table', (body, v, api) => {
  const st = api.state, free = !!v.rows, bars = [v.bars ?? []].flat(), heat = [v.heat ?? []].flat();
  const cols = v.columns.map(c => typeof c === 'string' ? {id: c, name: free ? c : label(c)} : {id: c.id ?? c.name, name: c.name ?? label(c.id)});
  const rows = free ? v.rows.map(r => ({cells: Object.fromEntries(cols.map((c, i) => [c.id, r.cells[i]])), places: r.places})) : api.things.map(t => ({t, cells: t}));
  const raw = (r, c) => { if (c === 'code' && r.t) return spot(r.t.places?.[0] ?? ['']); const x = r.cells[c]; return x?.thing ? THINGS.get(x.thing).name : isLinked(c) && r.t ? (linkedBy(r.t, c) ?? []).length : x; };
  const nums = new Set(cols.filter(c => !isLinked(c.id) && rows.some(r => value(raw(r, c.id)) !== null && typeof raw(r, c.id) !== 'boolean') && rows.every(r => raw(r, c.id) === undefined || raw(r, c.id) === null || raw(r, c.id) === '' || value(raw(r, c.id)) !== null)).map(c => c.id));
  const by = st.by ?? v.sort, down = st.by ? st.down : v.down ?? nums.has(by), most = Object.fromEntries([...bars, ...heat].map(f => [f, Math.max(...rows.map(r => Math.abs(value(raw(r, f)) ?? 0)), 1e-9)]));
  const icons = !free && rows.some(r => r.t.icon), coded = rows.some(r => r.places?.length), limit = st.all ? Infinity : v.limit ?? (rows.length > 60 ? 40 : Infinity);
  const plans = free ? [] : [...new Set(rows.map(r => planOf(r.t)))], same = rows.length > 1 && plans.length === 1 && plans[0], tagOf = t => { const p = !same && planOf(t); return p && !cols.some(c => c.id !== 'name' && String(t[c.id]).toLowerCase() === String(t.planned).toLowerCase()) && h('span', {class: 'tag plan'}, p); }; // a tag that every row has, or that a column says already, is left out
  const cell = (r, c) => {
    const x = r.cells[c.id], n = value(x);
    if (x?.thing) return h('td', {}, chip(THINGS.get(x.thing)));
    if (r.t && c.id === 'name') return h('td', {class: 'name'}, h('span', {class: 'keyed'}, icons && sized(pic(r.t, true), 26), tied(r.t.name), tagOf(r.t)));
    if (r.t && c.id === 'code') return h('td', {}, refs(r.t.places));
    if (r.t && c.id === 'kind') return h('td', {}, keyed(slotVar(D.kinds[x]?.color), kindName(x)));
    if (nums.has(c.id)) {
      const text = x === '' ? '' : say(x, free ? undefined : c.id), tone = heat.includes(c.id) && n !== null ? ramp(Math.abs(n) / most[c.id]) : null;
      return h('td', {class: 'n'}, tone ? h('span', {class: 'tone', style: {background: tone, color: inkOn(tone)}}, text) : bars.includes(c.id) && n !== null ? h('span', {class: 'cellbar'}, text, h('i', {style: {width: Math.abs(n) / most[c.id] * 90 + 'px', background: n < 0 ? sides(-.62) : null}}), h('span', {style: {width: (1 - Math.abs(n) / most[c.id]) * 90 + 'px'}})) : text);
    }
    return h('td', {}, free ? typeof x === 'string' ? inline(x) : say(x) : cellOf(r.t, c.id));
  };
  const line = r => { const e = h('tr', {}, cols.map(c => cell(r, c)), coded && h('td', {}, refs(r.places))); return r.t ? press(e, doing(r.t)) : e; };
  const holder = h('tbody');
  const draw = () => {
    let list = rows.filter(r => !st.q || (r.t ? matches(r.t, st.q) : JSON.stringify(Object.values(r.cells).map(x => x?.thing ? THINGS.get(x.thing).name : x)).toLowerCase().includes(st.q)));
    if (by) list = inOrder(list, by, down, r => by === 'name' && r.t ? r.t.name : raw(r, by));
    const sets = v.group && !st.by ? groupBy(list, r => r.cells[v.group]) : new Map([[null, list]]), order = v.group ? (v.groups ?? orderOf(v.group)).map(g => typeof g === 'string' ? {id: g} : g) : [], place = k => { const i = order.findIndex(g => g.id === k); return i < 0 ? 999 : i; };
    let left = limit;
    holder.replaceChildren(...[...sets].sort((a, b) => place(a[0]) - place(b[0])).flatMap(([k, part]) => { const some = part.slice(0, Math.max(0, left)); left -= some.length; return some.length ? [k !== null && h('tr', {class: 'group'}, h('td', {colspan: cols.length + coded}, order.find(g => g.id === k)?.name ?? say(k, v.group), ' ', h('span', {class: 'hint'}, [part.length, order.find(g => g.id === k)?.text].filter(Boolean).join(' · ')))), ...some.map(line)] : []; }).filter(Boolean),
      ...(v.total ? [h('tr', {class: 'sum'}, cols.map((c, i) => h('td', {class: nums.has(c.id) && 'n'}, [v.total].flat().includes(c.id) || v.total === true && nums.has(c.id) ? withUnit(num(total(list, r => value(raw(r, c.id)))), free ? '' : unitOf(c.id)) : i ? '' : 'Total')))] : []));
    more.hidden = list.length <= limit; more.textContent = `Show all ${list.length}`;
  };
  const more = h('button', {class: 'plain', style: {marginTop: 12}, onclick: () => { st.all = true; api.redraw(); }});
  body.append(h('div', {class: 'scroll'}, h('table', {}, h('thead', {}, h('tr', {}, cols.map(c => h('th', {class: nums.has(c.id) && 'n', 'aria-sort': by === c.id ? down ? 'descending' : 'ascending' : null}, hover(h('button', {onclick: () => { st.down = by === c.id ? !down : nums.has(c.id); st.by = c.id; api.redraw(); }}, c.name + (by === c.id ? down ? ' ↓' : ' ↑' : '')), () => [c.name, !free && D.fields[c.id]?.text, 'Click to sort']))), coded && h('th', {}, 'Code'))), holder)), more);
  if (rows.length > 14) api.tools(search('Search these', st.q, q => { st.q = q; draw(); }));
  if (same) api.legend(h('span', {}, `All of these are ${same}`));
  draw();
});

view('compare', (body, v, api) => {
  const all = api.things, st = api.state, names = [v.fields].flat(), picked = st.picked ??= [...v.start].slice(0, 6), top = Object.fromEntries(names.map(f => [f, Math.max(...all.map(t => value(t[f]) ?? 0), 1e-9)]));
  const colorAt = i => slotVar(i + 1), chosen = picked.map(i => THINGS.get(i));
  api.tools(chosen.map((t, i) => h('span', {class: 'chip'}, h('i', {class: 'key dot', style: {background: colorAt(i), marginLeft: 4}}), sized(pic(t), 20), t.name, chosen.length > 1 && h('button', {title: 'Take out', 'aria-label': `Take out ${t.name}`, onclick: () => { picked.splice(i, 1); api.redraw(); }}, '×'))),
    chosen.length < 6 && all.length > chosen.length && choose('', {'': 'Add one to compare', ...Object.fromEntries(all.filter(t => !picked.includes(t.id)).map(t => [t.id, t.name]))}, '', id => { if (id) { picked.push(id); api.redraw(); } }));
  const R = 118, C = 170, at = (i, k) => { const a = i / names.length * 2 * Math.PI - Math.PI / 2; return [C + 40 + Math.cos(a) * R * k, C + Math.sin(a) * R * k]; };
  const radar = names.length > 2 && s('svg', {width: 420, height: 340, viewBox: '0 0 420 340', class: 'fits', style: {maxWidth: '100%', flex: '0 0 auto'}, role: 'img', 'aria-label': 'Radar of the chosen things'},
    [.25, .5, .75, 1].map(k => s('polygon', {points: names.map((_, i) => at(i, k)).join(' '), fill: 'none', stroke: 'var(--line)'})), names.map((_, i) => s('line', {x1: at(i, 0)[0], y1: at(i, 0)[1], x2: at(i, 1)[0], y2: at(i, 1)[1], stroke: 'var(--line)'})),
    chosen.map((t, i) => hover(s('polygon', {points: names.map((f, j) => at(j, (value(t[f]) ?? 0) / top[f])).join(' '), fill: colorAt(i), 'fill-opacity': .1, stroke: colorAt(i), 'stroke-width': 2, 'stroke-linejoin': 'round'}), () => about(t, names))),
    chosen.map((t, i) => names.map((f, j) => { const [x, y] = at(j, (value(t[f]) ?? 0) / top[f]); return s('circle', {cx: x, cy: y, r: 3.5, fill: colorAt(i), stroke: 'var(--surface)', 'stroke-width': 1.5}); })),
    names.map((f, i) => { const [x, y] = at(i, 1.13), mid = Math.abs(x - C - 40) < 12; return wrap(label(f), 90).slice(0, 2).map((l, n, lines) => s('text', {x, y: y + (y < C - 60 ? -(lines.length - 1) * 13 : 0) + n * 13 + 4, class: 'dim', 'text-anchor': mid ? 'middle' : x < C + 40 ? 'end' : 'start'}, l)); }));
  const bar = (f, t, i) => { const n = value(t[f]); return [h('span', {class: 'hint', style: {justifySelf: 'end'}}, t.name), h('span', {class: 'track'}, n === null ? null : h('i', {class: 'bar-in', style: {width: n / top[f] * 78 + '%', '--tint': colorAt(i)}}), h('span', {}, say(t[f], f)))]; };
  body.append(h('div', {style: {display: 'flex', flexWrap: 'wrap', gap: '12px 36px', alignItems: 'center'}}, radar, h('div', {style: {flex: '1 1 340px', display: 'grid', gap: 14, gridTemplateColumns: 'repeat(auto-fit,minmax(300px,1fr))'}},
    names.map(f => h('div', {}, h('b', {style: {fontSize: 13}}, term(f)), h('div', {class: 'bars', style: {gridTemplateColumns: 'minmax(70px,max-content) 1fr', marginTop: 4, gap: '3px 10px'}}, chosen.map((t, i) => bar(f, t, i))))))));
  api.legend(h('span', {}, `Full length is the highest value among all ${all.length}`));
  api.data(() => [['Name', ...names.map(label)], all.map(t => [t.name, ...names.map(f => value(t[f]) === null ? '–' : say(t[f], f))])]);
});

// ---------------------------------------------------------------- an x and a y axis, shared by scatter, curve and others
const axisScale = (list, log, zero, room, nice = true) => {
  let [a, b] = [Math.min(...list), Math.max(...list)];
  if (log) { const pos = list.filter(x => x > 0); a = Math.min(...pos); b = Math.max(...pos); if (a === b) { a /= 2; b *= 2; } return d3.scaleLog([a / 1.15, b * 1.15], room).clamp(true); }
  if (zero && a > 0 && a < b * .6) a = 0;
  if (a === b) { a -= 1; b += 1; }
  const pad = (b - a) * .04, scale = d3.scaleLinear([a === 0 ? 0 : a - pad, b + pad], room);
  scale.whole = list.every(Number.isInteger); // things that are counted have no half steps
  return nice ? scale.nice() : scale;
};
const ticksOf = (scale, n) => scale.base ? (t => t.length > n ? t.filter(x => /^[125]/.test(x.toExponential())) : t)(scale.ticks(n)) : scale.ticks(n).filter(t => !scale.whole || Number.isInteger(t));
const plot = (body, api, W, H, x, y, m, {xName, yName, xUnit, yUnit, xText = brief, yText = brief}) => { // hairlines behind, names outside
  const root = s('svg', {width: W, height: H, viewBox: `0 0 ${W} ${H}`, class: 'fits', role: 'group'});
  let last = -1e9;
  root.append(s('g', {}, ticksOf(y, Math.max(3, H / 70)).map(t => [s('line', {class: 'gridline', x1: m.l, x2: W - m.r, y1: y(t), y2: y(t)}), s('text', {class: 'dim', x: m.l - 8, y: y(t) + 4, 'text-anchor': 'end'}, withUnit(yText(t), yUnit === '%' ? '%' : ''))]),
    ticksOf(x, Math.max(3, (W - m.l) / 90)).map(t => { const text = withUnit(xText(t), xUnit === '%' ? '%' : ''), px = x(t); if (px - last < wide(text) + 10) return null; last = px; return [s('line', {class: 'axisline', x1: px, x2: px, y1: H - m.b, y2: H - m.b + 4}), s('text', {class: 'dim', x: px, y: H - m.b + 17, 'text-anchor': 'middle'}, text)]; }).filter(Boolean),
    s('line', {class: 'axisline', x1: m.l, x2: W - m.r, y1: H - m.b, y2: H - m.b}),
    xName && s('text', {x: (m.l + W - m.r) / 2, y: H - 5, 'text-anchor': 'middle'}, withName(xName, xUnit)), yName && s('text', {x: 2, y: 13}, withName(yName, yUnit))));
  body.append(root);
  return root;
};
const roomFor = scale => Math.max(...ticksOf(scale, 8).map(t => wide(brief(t) + '%'))) + 12;

view('scatter', (body, v, api) => {
  const st = api.state, all = api.things, nums = [...new Set([v.x, v.y, ...numeric(all)])], xf = st.x ?? v.x, yf = st.y ?? v.y, log = st.log ?? (v.log === true ? 'xy' : v.log ?? '');
  const tint = coloring(all, v.color ?? 'kind'), off = st.off ??= new Set(), keyOf = t => String([t[tint.field]].flat()[0]);
  const list = all.filter(t => value(t[xf]) !== null && value(t[yf]) !== null && (!log.includes('x') || value(t[xf]) > 0) && (!log.includes('y') || value(t[yf]) > 0) && !off.has(keyOf(t)));
  if (nums.length > 2) api.tools(choose('Across', fields(nums), xf, x => { st.x = x; api.redraw(); }), choose('Up', fields(nums), yf, y => { st.y = y; api.redraw(); }));
  api.tools(pickOne({'': 'Even steps', xy: 'Doubling steps'}, log ? 'xy' : '', x => { st.log = x; api.redraw(); }));
  if (!list.length) { body.append(h('p', {class: 'hint'}, 'Nothing has both numbers.')); return; }
  const W = api.width, H = api.height(460), icons = list.filter(shown_).length > list.length / 2, sizes = v.size && list.map(t => value(t[v.size]) ?? 0), most = sizes && Math.max(...sizes, 1e-9);
  const r = t => icons ? list.length > 50 ? 13 : 17 : v.size ? 4 + 18 * Math.sqrt((value(t[v.size]) ?? 0) / most) : 6;
  let y = axisScale(list.map(t => value(t[yf])), log.includes('y'), true, [H - 44, 34]);
  const m = {l: roomFor(y), r: 24, t: 34, b: 44}, x = axisScale(list.map(t => value(t[xf])), log.includes('x'), true, [m.l + 6, W - m.r]);
  const root = plot(body, api, W, H, x, y, m, {xName: label(xf), yName: label(yf), xUnit: unitOf(xf), yUnit: unitOf(yf)});
  if (v.quadrants && xf === v.x && yf === v.y) { // four named corners, parted in the middle or where the author says
    const q = Array.isArray(v.quadrants) ? {names: v.quadrants} : v.quadrants, mid = f => d3.median(list, t => value(t[f])), qx = x(q.x ?? mid(xf)), qy = y(q.y ?? mid(yf)), [a, b, c, d] = q.names;
    root.append(s('line', {class: 'refline', x1: qx, x2: qx, y1: m.t, y2: H - m.b}), s('line', {class: 'refline', x1: m.l, x2: W - m.r, y1: qy, y2: qy}), ...[[a, m.l + 8, m.t + 14, 'start'], [b, W - m.r - 4, m.t + 14, 'end'], [c, m.l + 8, H - m.b - 8, 'start'], [d, W - m.r - 4, H - m.b - 8, 'end']].filter(q => q[0]).map(([text, tx, ty, anchor]) => s('text', {x: tx, y: ty, class: 'dim strong', 'text-anchor': anchor}, text)));
  }
  if (v.line && list.length > 2) {
    let ends = Array.isArray(v.line) && xf === v.x && yf === v.y ? v.line : null, name = 'as given';
    if (!ends) {
      const fx = log.includes('x') ? Math.log : a => a, fy = log.includes('y') ? Math.log : a => a, back = log.includes('y') ? Math.exp : a => a, xs = list.map(t => fx(value(t[xf]))), ys = list.map(t => fy(value(t[yf]))), mx = d3.mean(xs), my = d3.mean(ys);
      const sxy = d3.sum(xs, (a, i) => (a - mx) * (ys[i] - my)), sxx = d3.sum(xs, a => (a - mx) ** 2), syy = d3.sum(ys, b => (b - my) ** 2), k = sxy / sxx, rr = sxy / Math.sqrt(sxx * syy);
      ends = [d3.min(list, t => value(t[xf])), d3.max(list, t => value(t[xf]))].map(a => [a, back(my + k * (fx(a) - mx))]); name = `trend, r = ${num(+rr.toFixed(2))}`;
    }
    root.append(s('path', {class: 'refline', d: 'M' + ends.map(([a, b]) => [x(a), clamp(y(b), m.t, H - m.b)]).join('L')}));
    api.legend(h('span', {}, h('i', {class: 'key line', style: {background: 'var(--ink-2)'}}), name));
  }
  const dots = s('g'), names = s('g'), placed = list.map(t => ({x: x(value(t[xf])), y: y(value(t[yf])), w: r(t) + 1, h: r(t) + 1}));
  for (const t of [...list].sort((a, b) => r(b) - r(a))) {
    const px = x(value(t[xf])), py = y(value(t[yf])), k = r(t), g = s('g', {transform: `translate(${px} ${py})`}, s('circle', {r: Math.max(12, k), fill: 'transparent'}));
    const plan = planOf(t);
    if (icons && shown_(t)) g.append(s('circle', {r: k, class: plan && 'plan', fill: 'var(--surface)', stroke: tint.mark(t), 'stroke-width': 1.5}), stamp(t, 0, 0, 2 * k - 7));
    else g.append(s('circle', {r: k, class: plan && 'plan', fill: tint.mark(t), 'fill-opacity': plan ? .15 : v.size ? .72 : 1, stroke: plan ? tint.mark(t) : 'var(--surface)', 'stroke-width': 1.5}));
    dots.append(press(hover(g, () => about(t, [...new Set([xf, yf, v.size, ...fieldsOf([t]).slice(0, 4)])].filter(Boolean))), () => openThing(t)));
  }
  const rank = [...list].sort((a, b) => (value(b[v.size ?? yf]) ?? 0) - (value(a[v.size ?? yf]) ?? 0)), text = t => v.label ? say(t[v.label], v.label) : t.name;
  for (const t of rank.slice(0, 90)) { // a name goes where it covers no mark and no other name, else it is left to the tooltip
    const px = x(value(t[xf])), py = y(value(t[yf])), k = r(t), w = wide(text(t)) / 2, hit = [[px + k + 5 + w, py], [px - k - 5 - w, py], [px, py - k - 9], [px, py + k + 9]].find(([cx, cy]) => cx - w > m.l && cx + w < W - 4 && cy > 24 && cy < H - m.b - 4 && !placed.some(p => Math.abs(p.x - cx) < p.w + w + 1 && Math.abs(p.y - cy) < p.h + 6));
    if (!hit) continue;
    placed.push({x: hit[0], y: hit[1], w, h: 6}); names.append(s('text', {x: hit[0], y: hit[1] + 4, 'text-anchor': 'middle', class: 'halo', style: 'pointer-events:none'}, text(t)));
  }
  root.append(names, dots);
  if (!tint.numeric && tint.values.length > 1) api.legend(toggles(tint.values.filter(k => off.has(String(k)) || list.some(t => keyOf(t) === String(k))).map(k => { const t = all.find(t => [t[tint.field]].flat()[0] === k); return [String(k), tint.of(t), say(k, tint.field)]; }).slice(0, 14), off, () => api.redraw())); else api.legend(tint.legend());
  if (v.size) api.legend(h('span', {}, `Bigger: more ${label(v.size).toLowerCase()}`));
  api.data(() => [['Name', label(xf), label(yf), v.size && label(v.size)].filter(Boolean), inOrder(list, yf, true).map(t => [t.name, value(t[xf]), value(t[yf]), v.size && value(t[v.size])].filter(z => z !== undefined))]);
});

view('gallery', (body, v, api) => {
  const shot = i => {
    const t = i.thing && THINGS.get(i.thing), name = i.name ?? t?.name, cut = h('div', {class: 'shot'});
    if (i.before && i.after) {
      cut.append(h('img', {src: source(i.before), alt: `${name ?? ''} before`}), h('div', {class: 'over'}, h('img', {src: source(i.after), alt: `${name ?? ''} after`})), h('div', {class: 'rule'}));
      return h('figure', {}, cut, h('input', {type: 'range', min: 0, max: 100, value: 50, 'aria-label': 'Before or after', oninput: e => cut.style.setProperty('--at', e.target.value + '%')}), h('figcaption', {}, name && h('b', {}, name), h('p', {}, 'left: before, right: after' + (i.text ? ' · ' + i.text : ''))));
    }
    const src = source(i.image) ?? source(i.after) ?? source(i.before);
    cut.append(src ? h('img', {src, alt: name ?? ''}) : h('p', {class: 'hint', style: {padding: 12}}, 'no picture'));
    if (t && doing(t)) press(cut, doing(t)); else if (src) press(cut, () => { const all = h('div', {class: 'palette', onclick: () => all.remove()}, h('img', {src, alt: name ?? '', style: {maxWidth: '94vw', maxHeight: '84vh', background: 'var(--surface)', borderRadius: 8}})); document.body.append(all); });
    return h('figure', {}, cut, (name || i.text) && h('figcaption', {}, name && h('b', {}, name), i.text && h('p', {}, inline(i.text)), i.places && refs(i.places)));
  };
  body.append(h('div', {class: 'pics ' + (v.size ?? '')}, v.images.map(shot)));
});

view('tiles', (body, v) => { const box = headTiles(v.tiles); box.style.marginTop = 0; body.append(box); }, {bare: true, full: false});
view('text', (body, v) => { body.append(h('div', {class: 'words'}, words(v.text))); }, {bare: true, full: false});
