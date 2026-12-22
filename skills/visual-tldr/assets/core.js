// What every view uses: the data, small builders, numbers and words, colours, tooltips, the detail card, code windows,
// surfaces that zoom, and the frame around a view. The views themselves are in views/*.js.

const D = JSON.parse(document.getElementById('data').textContent);
const HASH = decodeURIComponent(location.hash.slice(1));
const CHECK = HASH === 'check';
const CLICKS = location.hash.split('&').filter(x => x.startsWith('click=')).map(x => decodeURIComponent(x.slice(6))); // what to click first, for the same
const ALONE = HASH.startsWith('alone=') ? HASH.slice(6).split('&')[0].split(',') : null; // some chapters or views by themselves, for pictures
const screenTall = () => ALONE || CHECK ? 1000 : innerHeight; // for a check and for pictures the window has whatever height; the drawings must not follow it
const THINGS = new Map(D.things.map(t => [t.id, t]));
const OUT = new Map(), INTO = new Map(); // links by the thing they start and end at
for (const l of D.links) for (const [map, id] of [[OUT, l.from], [INTO, l.to]]) map.has(id) ? map.get(id).push(l) : map.set(id, [l]);

// ---------------------------------------------------------------- building elements
const byId = id => document.getElementById(id);
const fill = (e, props, kids) => {
  for (const [k, v] of Object.entries(props ?? {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'style' && typeof v === 'object') for (const [a, b] of Object.entries(v)) a.startsWith('--') ? e.style.setProperty(a, b) : e.style[a] = typeof b === 'number' && !['opacity', 'zIndex', 'flex', 'fontWeight', 'lineHeight', 'gridRow', 'gridColumn'].includes(a) ? b + 'px' : b;
    else if (k === 'text') e.textContent = v;
    else e.setAttribute(k, v === true ? '' : v);
  }
  for (const kid of kids.flat(Infinity)) if (kid !== null && kid !== undefined && kid !== false && kid !== '') e.append(kid);
  return e;
};
const h = (tag, props, ...kids) => fill(document.createElement(tag), props, kids);
const s = (tag, props, ...kids) => fill(document.createElementNS('http://www.w3.org/2000/svg', tag), props, kids);
const press = (node, act) => { // a click that also works from the keyboard
  if (!act) return node;
  node.classList.add('hit');
  if (node.tagName !== 'BUTTON') {
    node.setAttribute('tabindex', '0'); node.setAttribute('role', 'button');
    node.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); e.stopPropagation(); act(e); } });
  }
  node.addEventListener('click', e => { e.stopPropagation(); act(e); });
  return node;
};
const wait = ms => new Promise(done => setTimeout(done, ms));
const later = (act, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => act(...a), ms); }; };
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const total = (list, of = x => x) => list.reduce((n, x) => n + (of(x) || 0), 0);
const groupBy = (list, of) => { const m = new Map(); for (const x of list) { const k = of(x); m.has(k) ? m.get(k).push(x) : m.set(k, [x]); } return m; };

// ---------------------------------------------------------------- numbers and words
const num = x => {
  if (typeof x !== 'number' || !isFinite(x)) return String(x);
  const a = Math.abs(x);
  return x.toLocaleString('en-US', {maximumFractionDigits: a >= 100 || Number.isInteger(x) ? 0 : a >= 10 ? 1 : a >= 1 ? 2 : a >= .01 ? 3 : 5}).replace(/^-/, '−');
};
const brief = x => { // for axes: 1.2K, 3M
  const a = Math.abs(x);
  return a >= 1e9 ? num(+(x / 1e9).toPrecision(3)) + 'B' : a >= 1e6 ? num(+(x / 1e6).toPrecision(3)) + 'M' : a >= 1e4 ? num(+(x / 1e3).toPrecision(3)) + 'K' : num(x);
};
const many = (n, one, more = one + 's') => `${num(n)} ${n === 1 ? one : more}`;
const unitOf = field => (typeof field === 'object' ? field : D.fields[field])?.unit ?? '';
const withUnit = (text, unit) => !unit ? text : text === '1' && /^[a-z]{4,}s$/.test(unit) ? `1\u00a0${unit.slice(0, -1)}` : /^[$€£¥]$/.test(unit) ? (text.startsWith('−') ? '−' + unit + text.slice(1) : unit + text) : /^[%‰°×x′″]/.test(unit) ? text + unit : `${text}\u00a0${unit}`;
const label = field => D.fields[field]?.label ?? ({kind: 'Kind', name: 'Name', text: 'What it is', group: 'Group', stage: 'Stage', parent: 'Part of'}[field] ?? field.replace(/([a-z])([A-Z])/g, '$1 $2').replace(/[_-]/g, ' ').replace(/^./, c => c.toUpperCase()));
const kindName = k => D.kinds[k]?.label ?? k;
const isRange = v => Array.isArray(v) && v.length === 2 && v.every(x => typeof x === 'number');
const value = v => typeof v === 'number' ? v : typeof v === 'boolean' ? +v : isRange(v) ? (v[0] + v[1]) / 2 : null;
const NAMED = new Map(); // what a view calls the values of a field: its stages, lanes and groups
for (const v of D.chapters.flatMap(c => c.views)) for (const [field, list] of [[v.view === 'progression' && v.stage, v.stages], [v.lane, v.lanes], [typeof v.group === 'string' && v.group, v.groups]]) if (field) for (const x of list ?? []) if (x?.name && x.id !== undefined) NAMED.set(field + '\n' + x.id, x.name);
const LEADS = new Map(); // whether the values of a field name other things ("found": "shop")
const leads = field => { if (!LEADS.has(field)) { const words = [...new Set(D.things.flatMap(t => [t[field] ?? []].flat()).filter(x => typeof x === 'string'))]; LEADS.set(field, field !== 'unit' && words.filter(x => THINGS.has(x)).length * 2 >= words.length); } return LEADS.get(field); };
const meant = (v, field) => typeof v === 'string' && THINGS.has(v) && (field === undefined || leads(field) || !/^[a-z]+$/.test(v) || THINGS.get(v).name.toLowerCase() === v); // not a plain word, such as a unit, that some id happens to be as well
const say = (v, field) => { // a value the way a person writes it
  if (v === null || v === undefined || v === '') return '–';
  if (field === 'kind') return kindName(v);
  if (NAMED.has(field + '\n' + v)) return NAMED.get(field + '\n' + v);
  if (typeof v === 'boolean') return v ? 'yes' : 'no';
  const sign = D.fields[field]?.signed && value(v) > 0 ? '+' : '';
  if (typeof v === 'number') return sign + withUnit(num(v), unitOf(field));
  if (isRange(v)) return v[0] === v[1] ? say(v[0], field) : withUnit(`${num(v[0])}–${num(v[1])}`, unitOf(field));
  if (Array.isArray(v)) return v.map(x => say(x, field)).join(', ');
  if (typeof v === 'object') return Object.entries(v).map(([k, x]) => `${k} ${say(x)}`).join(', ');
  return meant(v, field) ? THINGS.get(v).name : tied(unmarked(v));
};
const sayIn = (v, field) => typeof v === 'string' && /\*\*|`|\[\[/.test(v) ? inline(v) : say(v, field); // the same where bold words, code and links can be shown
const HIDDEN = new Set(['id', 'name', 'kind', 'icon', 'image', 'text', 'places', 'inline', 'mark', 'x', 'y', 'r', 'squares']);
const planOf = t => { const p = t?.planned; return p === true || p === 'planned' || p === 'yes' ? 'planned' : typeof p === 'string' && p && p !== 'no' ? `planned: ${p}` : null; }; // only meant, not there yet: every view draws it with a dashed frame
const ORDER = new Map(Object.keys(D.fields).map((k, i) => [k, i]));
const fieldsOf = things => { // the fields that hold something, most common first, then as the report lists them
  const n = new Map();
  for (const t of things) for (const k in t) if (!HIDDEN.has(k) && t[k] !== null && t[k] !== '' && !D.fields[k]?.hide && !(k === 'planned' && planOf(t))) n.set(k, (n.get(k) ?? 0) + 1);
  return [...n.keys()].sort((a, b) => n.get(b) - n.get(a) || (ORDER.get(a) ?? 999) - (ORDER.get(b) ?? 999));
};
const numeric = things => fieldsOf(things).filter(f => { const v = things.map(t => t[f]).filter(x => x !== undefined && x !== null); return v.length > 1 && v.every(x => value(x) !== null && typeof x !== 'boolean') && new Set(v.map(value)).size > 1; });
const wordy = things => ['kind', ...fieldsOf(things)].filter(f => { const v = things.map(t => t[f]).filter(x => typeof x === 'string' || typeof x === 'boolean'); return v.length > things.length * .5 && new Set(v).size > 1 && new Set(v).size <= Math.max(12, things.length * .4); });
const measure = document.createElement('canvas').getContext('2d');
const FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif';
const wide = (text, size = 12, weight = 400) => { measure.font = `${weight} ${size}px ${FONT}`; return measure.measureText(text).width; };
const fit = (text, room, size = 12, weight = 400) => {
  if (wide(text, size, weight) <= room) return text;
  let t = text;
  while (t.length > 1 && wide(t + '…', size, weight) > room) t = t.slice(0, -1);
  return t.length > 1 ? t.trimEnd() + '…' : '';
};
const wrap = (text, room, size = 12, weight = 400) => {
  const lines = [''];
  for (const word of String(text).split(/[ \t\n]+/)) { // not at the space that ties a number to its unit
    const next = lines.at(-1) ? lines.at(-1) + ' ' + word : word;
    if (lines.at(-1) && wide(next, size, weight) > room) lines.push(word); else lines[lines.length - 1] = next;
  }
  return lines;
};

// Text may hold **bold**, `code`, lists with "- " and links to things: [[crowbar]] or [[crowbar|the bar]].
const find = word => THINGS.get(word) ?? D.things.find(t => t.name === word || t.name === unmarked(word)) ?? D.things.find(t => t.inline && t.id === `${t.inline}/${word}`);
const slashes = path => path.split(/(?<=\/)/).flatMap((x, i) => i ? [h('wbr'), x] : [x]); // a path breaks after a slash, not in the middle of a name
const tied = text => text.replace(/([±≈~≤≥<>]) (?=\d)/g, '$1\u00a0').replace(/(\d) (?=\p{Extended_Pictographic}|(?:[a-zµ°%]{1,3}|km\/h|m\/s)(?![\p{L}\d]))/gu, '$1\u00a0'); // "110 m" and "5 🪵" too
const WEB = /\[([^\]\n]+)\]\((https?:\/\/(?:[^\s()]|\([^\s()]*\))+)\)/;
const inline = text => String(text).split(/(\[\[[^\]]+\]\]|\[[^\]\n]+\]\(https?:\/\/(?:[^\s()]|\([^\s()]*\))+\)|\*\*[^*]+\*\*|`[^`]+`)/).filter(Boolean).map(part => {
  if (part.startsWith('[[')) {
    const [id, words] = part.slice(2, -2).split('|'), t = find(id.trim());
    return t ? link(t, words) : words ?? id;
  }
  const web = part.startsWith('[') && part.match(WEB);
  if (web) return h('a', {class: 'web', href: web[2], target: '_blank', rel: 'noreferrer'}, web[1]);
  if (part.startsWith('**') && part.length > 4) return h('b', {}, inline(part.slice(2, -2)));
  if (part.startsWith('`') && part.length > 2) return h('code', {class: 'ref' + (part.length < 26 ? ' whole' : ''), style: {margin: 0}}, part.length < 26 ? part.slice(1, -1) : slashes(part.slice(1, -1)));
  return tied(part.replace(/(\d)–(?=[\d−])/g, '$1\u2060–\u2060')); // "10–20" stays on one line
});
const unmarked = text => String(text).replace(new RegExp(WEB, 'g'), '$1').replace(/\*\*([^*]+)\*\*/g, '$1').replace(/`([^`]+)`/g, '$1').replace(/\[\[([^\]|]*)(?:\|([^\]]*))?\]\]/g, (m, id, words) => words ?? THINGS.get(id.trim())?.name ?? id); // where only plain letters can stand
const words = text => { // whole paragraphs
  const out = [];
  for (const block of String(text ?? '').split(/\n\s*\n/).filter(b => b.trim())) {
    let list = null, para = null;
    for (const line of block.split('\n')) {
      const m = line.match(/^\s*(?:[-*•]|(\d+)\.)\s+(.*)/), kind = m?.[1] ? 'OL' : 'UL';
      if (m) { if (list?.tagName !== kind) out.push(list = h(kind.toLowerCase(), {start: m[1] ?? null})); list.append(h('li', {}, inline(m[2]))); para = null; }
      else if (line.trim()) { if (!para) out.push(para = h('p')); else para.append(' '); para.append(...inline(line.trim()).map(x => x)); list = null; }
    }
  }
  return out;
};

// ---------------------------------------------------------------- colours
const dark = () => document.documentElement.dataset.theme === 'dark';
const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim(); // the colour itself, for canvas and charts
const slotVar = n => n > 0 && n < 9 ? `var(--s${n})` : 'var(--other)';
const real = color => color.startsWith('var(') ? css(color.slice(4, -1)) : color;
const namedColor = c => slotVar(['', 'blue', 'orange', 'aqua', 'yellow', 'magenta', 'green', 'violet', 'red'].indexOf(c)); // any other word is gray
const BLUES = ['#cce3fd', '#b6d5f8', '#9dc8f7', '#84b9f3', '#6aabf1', '#519ced', '#338ced', '#257de0', '#2370cd', '#1b64be', '#1757ac', '#0f4a96', '#0e3d7e'];
const REDS = ['#fbd9d8', '#f8c4c3', '#f4afae', '#f09998', '#ec8382', '#e66c6b', '#dc3c3d', '#c93334', '#b32b2c', '#9c2425', '#861d1e', '#701718', '#5a1112'];
const rgb = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16));
const hex = c => '#' + c.map(x => Math.round(clamp(x, 0, 255)).toString(16).padStart(2, '0')).join('');
const between = (a, b, t) => { const x = rgb(a), y = rgb(b); return hex(x.map((v, i) => v + (y[i] - v) * t)); };
const along = (steps, t) => { const at = clamp(t, 0, 1) * (steps.length - 1), i = Math.min(steps.length - 2, Math.floor(at)); return between(steps[i], steps[i + 1], at - i); };
const ramp = t => along(dark() ? [...BLUES].reverse() : BLUES, t); // cells that lie side by side: little is close to the page
const rampMark = t => along(dark() ? BLUES.slice(0, 11).reverse() : BLUES.slice(3), t); // single marks: even the lowest can be seen
const sides = t => { // two colours around a middle: blue above it, red below
  const mid = dark() ? '#383838' : '#efefef', arm = (t < 0 ? REDS : BLUES), steps = dark() ? [mid, ...arm.slice(3, 11).reverse()] : [mid, ...arm.slice(1, 11)];
  return along(steps, Math.abs(t));
};
const light = c => { const [r, g, b] = rgb(c).map(v => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * r + .7152 * g + .0722 * b; };
const inkOn = c => { const l = light(real(c)); return (1.05) / (l + .05) >= (l + .05) / (light('#0b0b0b') + .05) ? '#ffffff' : '#0b0b0b'; };
const alpha = (c, a) => { const [r, g, b] = rgb(real(c)); return `rgba(${r},${g},${b},${a})`; };

const given = {}; // the same value of the same field keeps its colour in every view
const slotsFor = (field, values) => {
  const order = [...new Map([...groupBy(values.filter(v => v !== undefined && v !== null), v => v)].sort((a, b) => b[1].length - a[1].length)).keys()];
  if (field === 'kind') { const all = Object.keys(D.kinds); return new Map(order.sort((a, b) => all.indexOf(a) - all.indexOf(b)).map(k => [k, D.kinds[k]?.color ?? 0])); }
  const listed = D.fields[field]?.values ?? [];
  if (!given[field] && listed.length) { const own = given[field] = new Map(), used = new Set(listed.map(x => x[1]).filter(Boolean)); for (const [v, n] of listed) { const slot = n ?? [1, 2, 3, 4, 5, 6, 7, 8].find(k => !used.has(k)) ?? 0; own.set(v, slot); used.add(slot); } }
  if (listed.length) { const at = v => { const i = listed.findIndex(x => x[0] === v); return i < 0 ? 99 : i; }; order.sort((a, b) => at(a) - at(b)); }
  const known = given[field] ??= new Map(), taken = new Set(order.map(v => known.get(v)).filter(Boolean)), out = new Map(), all = [1, 2, 3, 4, 5, 6, 7, 8];
  for (const v of order) {
    if (!known.has(v)) { const used = new Set(known.values()), free = all.find(n => !taken.has(n) && !used.has(n)) ?? all.find(n => !taken.has(n)) ?? 0; known.set(v, free); taken.add(free); }
    out.set(v, known.get(v));
  }
  return out;
};
// What a view needs to colour its things by a field: the colour of each, and a legend.
const coloring = (things, field, max) => {
  const have = things.map(t => t[field]).filter(v => v !== undefined && v !== null);
  if (field && have.length && have.every(v => value(v) !== null && typeof v !== 'boolean')) {
    const nums = have.map(value), low = Math.min(...nums, 0), high = max ?? Math.max(...nums), at = v => high > low ? (value(v) - low) / (high - low) : 0;
    return {field, numeric: true, of: t => value(t[field]) === null ? css('--none') : ramp(at(t[field])), mark: t => value(t[field]) === null ? css('--other') : rampMark(at(t[field])), slot: () => 1,
      legend: () => [rampKey(label(field), say(low, field), say(high, field))]};
  }
  const key = v => typeof v === 'boolean' ? (v ? 'yes' : 'no') : Array.isArray(v) ? v[0] : v;
  const slots = slotsFor(field ?? 'kind', things.map(t => key(t[field ?? 'kind']))), of = t => slotVar(slots.get(key(t[field ?? 'kind'])) ?? 0);
  const seen = groupBy(things, t => key(t[field ?? 'kind']));
  return {field: field ?? 'kind', numeric: false, of, mark: of, slot: t => slots.get(key(t[field ?? 'kind'])) ?? 0, values: [...slots.keys()],
    legend: (shape = 'dot', least = 2) => {
      if (slots.size < least) return [];
      const named = [...slots].filter(([, n]) => n > 0), rest = [...slots].filter(([, n]) => !n);
      return [...named.map(([v, n]) => keyed(slotVar(n), say(v, field ?? 'kind'), shape, seen.get(v)?.length)), rest.length && keyed('var(--other)', rest.length > 3 ? `${rest.length} more` : rest.map(([v]) => say(v, field ?? 'kind')).join(', '), shape)];
    }};
};
const keyed = (color, text, shape = 'dot', title) => h('span', {class: 'keyed', title: title && String(title)}, h('i', {class: 'key ' + shape, style: {background: color}}), text);
const rampKey = (name, low, high, of = ramp) => h('span', {}, name && h('span', {}, name + ':'), low, h('i', {class: 'ramp', style: {background: `linear-gradient(90deg,${Array.from({length: 21}, (_, i) => of(i / 20)).join(',')})`}}), high);

// ---------------------------------------------------------------- pictures and chips
const source = key => (key && D.images[key]) || (key?.startsWith?.('data:') ? key : null);
const pic = (t, mono) => {
  const key = typeof t === 'string' ? t : t?.icon, src = source(key);
  if (src) return h('span', {class: 'pic'}, h('img', {src, alt: '', draggable: 'false'}));
  if (key && !(key in D.images)) return h('span', {class: 'pic', 'aria-hidden': 'true'}, key);
  return mono ? h('span', {class: 'pic mono', 'aria-hidden': 'true'}, t.name.replace(/[^\p{L}\p{N} ]/gu, '').split(' ').filter(Boolean).slice(0, 2).map(w => w[0]).join('').toUpperCase() || '·') : null;
};
const stamp = (t, x, y, size) => { // the same picture inside an SVG drawing, around a point
  const key = typeof t === 'string' ? t : t?.icon, src = source(key);
  return src ? s('image', {href: src, x: x - size / 2, y: y - size / 2, width: size, height: size}) : key && !(key in D.images) ? s('text', {x, y: y + size * .3, 'text-anchor': 'middle', style: `font-size:${size * .82}px;pointer-events:none`}, key) : null;
};
const shown_ = t => !!(t?.icon && (source(t.icon) || !(t.icon in D.images))); // there is a picture or an emoji to show
const sized = (node, size) => { if (node) { node.style.width = node.style.height = size + 'px'; node.style.fontSize = size * (node.classList.contains('mono') ? .4 : .62) + 'px'; } return node; };
const besides = (t, show) => (show ?? []).filter(f => (t[f] ?? null) !== null).map(f => say(t[f], f)).join(', ') || null; // fields that stand small beside a name
const chip = (t, props = {}) => {
  const act = doing(t);
  const node = h(act ? 'button' : 'span', {class: 'chip' + (props.new ? ' new' : '') + (planOf(t) ? ' plan' : '')}, sized(pic(t), 20), h('span', {}, tied(t.name)), props.extra && h('small', {class: 'hint'}, props.extra));
  if (act) press(node, act);
  return hover(node, () => about(t, null, props.new && 'first appears here'));
};
const link = (t, text) => hover(press(h('button', {class: 'link'}, sized(pic(t), 20), h('span', {class: 'on'}, tied(text ?? t.name))), () => openThing(t)), () => about(t));

// ---------------------------------------------------------------- tooltip
const tip = byId('tip');
const tipAt = (x, y, content) => {
  const parts = [content].flat(Infinity).filter(Boolean);
  if (!parts.length) return tipOff();
  tip.replaceChildren(...parts.map((p, i) => typeof p === 'string' ? h(i ? 'span' : 'b', {}, p) : p));
  tip.style.display = 'block';
  const w = tip.offsetWidth, t = tip.offsetHeight;
  tip.style.left = Math.max(8, x + 16 + w > innerWidth - 8 ? x - w - 14 : x + 16) + 'px';
  tip.style.top = clamp(y + 14 + t > innerHeight - 8 ? y - t - 10 : y + 14, 8, innerHeight) + 'px';
};
const tipOff = () => { tip.style.display = 'none'; };
const hover = (node, content, on, off) => {
  node.addEventListener('pointermove', e => { if (e.pointerType !== 'touch') { e.stopPropagation(); tipAt(e.clientX, e.clientY, content(e)); } });
  node.addEventListener('focus', () => { if (!node.matches(':focus-visible')) return; const r = node.getBoundingClientRect(); tipAt(r.right - 8, r.bottom - 8, content()); on?.(); });
  if (on) node.addEventListener('pointerenter', on);
  for (const e of ['pointerleave', 'blur']) node.addEventListener(e, () => { tipOff(); off?.(); });
  return node;
};
const withName = (name, unit) => unit && unit !== '%' && !name.toLowerCase().split(/[^\p{L}\p{N}]+/u).includes(unit.toLowerCase()) ? `${name} (${unit})` : name; // the unit beside the name of an axis, if the name does not say it already
const term = f => D.fields[f]?.text ? hover(h('span', {class: 'term'}, label(f)), () => [label(f), D.fields[f].text]) : label(f); // a field's name that explains itself
const row = (name, text) => h('span', {class: 'row'}, h('i', {}, name), text);
const about = (t, fields, extra) => { // the tooltip of a thing: name, kind, a few numbers, the start of its text
  const show = (fields ?? fieldsOf([t]).filter(f => f !== 'group' && f !== 'parent' && !(typeof t[f] === 'string' && t[f].length > 60)).slice(0, 5)).filter(f => t[f] !== undefined && t[f] !== null);
  return [h('b', {}, t.name), (t.kind !== undefined && !t.inline || planOf(t)) && h('span', {}, [!t.inline && t.kind !== undefined && kindName(t.kind), !t.inline && !D.fields.group?.hide && t.group !== undefined && say(t.group, 'group'), planOf(t)].filter(Boolean).join(' · ')), extra && h('span', {}, extra), ...show.map(f => row(label(f), say(t[f], f))), t.text && h('span', {style: {marginTop: 3}}, unmarked(t.text).slice(0, 170) + (t.text.length > 170 ? '…' : ''))];
};

// ---------------------------------------------------------------- the card of one thing
const LINKED = {needs: ['Unlocks', 'Needs'], uses: ['Uses', 'Used by'], link: ['Linked with', 'Linked with']};
const linkWords = kind => { const k = D.linkKinds[kind]; return [k?.label ?? LINKED[kind]?.[0] ?? kind, k?.back ?? LINKED[kind]?.[1] ?? `${k?.label ?? kind} (from)`]; };
const relations = t => { // [heading, [[other thing, link], …]], needs first; things that can stand in for each other have a heading of their own
  const rows = new Map(), add = (key, title, other, l) => { if (!THINGS.has(other)) return; rows.has(key) || rows.set(key, [title, []]); const list = rows.get(key)[1]; if (!list.some(([x]) => x.id === other)) list.push([THINGS.get(other), l]); };
  for (const l of INTO.get(t.id) ?? []) add(`<${l.kind}${l.any ?? ''}`, linkWords(l.kind)[1] + (l.any ? ' one of' : ''), l.from, l);
  for (const l of OUT.get(t.id) ?? []) add('>' + l.kind, linkWords(l.kind)[0], l.to, l);
  return [...rows.values()];
};
const linkRows = list => { // a few words stand inside the chip; longer ones, and places in the code, beside it
  const long = ([, l]) => l.text?.length >= 40 || l.places?.length > 0 && list.length < 9, told = list.filter(long), rest = list.filter(x => !long(x));
  return [rest.length > 0 && h('div', {class: 'chips'}, rest.slice(0, 40).map(([o, l]) => chip(o, {extra: l.text || (l.n > 1 ? '×' + num(l.n) : null)})), rest.length > 40 && h('span', {class: 'hint'}, `and ${rest.length - 40} more`)),
    ...told.slice(0, 40).map(([o, l]) => h('div', {class: 'told'}, chip(o), l.text && h('span', {}, inline(l.text)), refs(l.places)))];
};
const bare = t => !t.text && !t.image && !fieldsOf([t]).length && !INTO.has(t.id) && !OUT.has(t.id);
const doing = t => bare(t) ? t.places?.length ? () => t.places.forEach(openCode) : null : () => openThing(t); // what a click on a thing does
const drawer = byId('drawer');
const closeThing = () => { drawer.hidden = true; };
const openThing = t => {
  t = typeof t === 'string' ? THINGS.get(t) : t;
  if (!t) return;
  tipOff();
  const shown = fieldsOf([t]).filter(f => f !== 'group' || t.group !== t.kind), where = [...frames.values()].filter(f => f.box.isConnected && f.holds.has(t.id));
  drawer.replaceChildren(...[
    h('button', {class: 'icon-btn shut', title: 'Close (Esc)', 'aria-label': 'Close', onclick: closeThing}, icon('shut')),
    h('header', {}, sized(pic(t), 64), h('div', {}, h('h3', {}, t.name), t.kind !== undefined && h('span', {class: 'hint'}, keyed(slotVar(D.kinds[t.kind]?.color), kindName(t.kind))), planOf(t) && h('span', {class: 'tag plan', style: {marginLeft: t.kind === undefined ? 0 : null}}, planOf(t)))),
    source(t.image) && h('img', {class: 'big', src: source(t.image), alt: t.name}),
    t.text && h('div', {class: 'words'}, words(t.text)),
    shown.length > 0 && h('dl', {class: 'facts'}, shown.map(f => [h('dt', {}, term(f)), h('dd', {}, [t[f]].flat().every(x => meant(x, f)) ? h('div', {class: 'chips'}, [t[f]].flat().map(x => chip(THINGS.get(x)))) : sayIn(t[f], f))])),
    ...relations(t).flatMap(([title, list]) => [h('h4', {}, `${title} (${list.length})`), ...linkRows(list)]),
    t.places?.length > 0 && [h('h4', {}, 'Code'), refs(t.places)],
    where.length > 1 && [h('h4', {}, 'Shown in'), h('div', {class: 'chips'}, where.map(f => h('button', {class: 'chip', onclick: () => f.reveal(t.id)}, f.name)))],
  ].flat().filter(Boolean));
  drawer.hidden = false;
  drawer.scrollTop = 0;
};

// ---------------------------------------------------------------- code windows
const leaf = path => path.split('/').pop(), base = path => D.names?.[path] ?? leaf(path); // with as much of the folder as it takes to know which lib.rs is meant
const flows = path => /\.(mdx?|markdown|txt|rst|adoc)$/i.test(path) ? ' flows' : ''; // prose has lines as long as a paragraph
const spot = p => base(p[0]) + (p[1] > 1 || p[2] > p[1] ? ':' + p[1] + (p[2] && p[2] !== p[1] ? '–' + p[2] : '') : '');
const onWeb = ([path, a = 1, b = a]) => D.web && !D.changes?.files.some(f => f.path === path && f.state === 'removed') ? D.web[1] + path.split('/').map(encodeURIComponent).join('/') + (a > 1 || b > a ? D.web[2] + a + (b > a ? D.web[3] + b : '') : '') : null; // the same lines on GitHub, GitLab, …
const webLink = place => onWeb(place) && h('a', {href: onWeb(place), target: '_blank', rel: 'noreferrer', class: 'copy'}, 'on ' + D.web[0]);
const written = ([path, a = 1, b = a]) => path + (a > 1 || b > a ? `:${a}` + (b > a ? '-' + b : '') : '');
const newLines = path => { // the lines a file has gained since the scan's date, or in the change
  const out = new Set(), f = D.changes?.files.find(f => f.path === path);
  if (f) { for (const k of f.hunks ?? []) { let n = k.new; for (const [m] of k.lines) { if (m === '+') out.add(n); if (m !== '-') n++; } } }
  else for (const [a, b] of D.facts?.files.find(f => f.path === path)?.ranges ?? []) for (let i = a; i <= b; i++) out.add(i);
  return out;
};
const codeRows = path => {
  const fresh = newLines(path), {lines = 0, parts = [[1, D.sources[path]]]} = D.sources[path]; // of a very long file the page holds only parts
  let next = 1;
  const gap = to => { const n = to - next; return n > 0 ? `<div class="skip">${num(n)} line${n > 1 ? 's' : ''} that this page does not hold</div>` : ''; };
  return parts.map(([first, text]) => {
    const rows = lit(path, text).map((l, i) => `<div class="${fresh.has(first + i) ? 'new' : ''}"><s>${first + i}</s><pre>${l || ' '}</pre></div>`), before = gap(first);
    next = first + rows.length;
    return before + rows.join('');
  }).join('') + gap(lines + 1);
};
const diffRows = f => (f.hunks ?? []).map(k => {
  let a = k.old, b = k.new;
  const both = lit(f.path, k.lines.map(l => l[1]).join('\n')), pairs = changedWords(k.lines);
  return `<div class="skip">${f.state === 'removed' ? 'deleted' : f.state === 'added' ? 'new file' : 'line ' + k.new}${k.head && f.state !== 'added' ? ' · ' + esc(k.head) : ''}</div>` + k.lines.map(([m, t], i) => {
    const n = m === '-' ? a++ : m === '+' ? b++ : (a++, b++);
    return `<div class="${m === '+' ? 'plus' : m === '-' ? 'minus' : 'same'}"><s>${n}</s><pre>${pairs[i] ?? (both[i] || ' ')}</pre></div>`;
  }).join('');
}).join('');
const changedWords = lines => { // in lines that were changed rather than added or removed, only the changed part is marked
  const out = {};
  for (let i = 0; i < lines.length; i++) {
    if (lines[i][0] !== '-') continue;
    let j = i; while (lines[j]?.[0] === '-') j++;
    let k = j; while (lines[k]?.[0] === '+') k++;
    if (j - i === k - j) for (let n = 0; n < j - i; n++) {
      const a = lines[i + n][1], b = lines[j + n][1];
      let p = 0; while (p < Math.min(a.length, b.length) && a[p] === b[p]) p++;
      let q = 0; while (q < Math.min(a.length, b.length) - p && a.at(-1 - q) === b.at(-1 - q)) q++;
      if (p + q > Math.max(a.length, b.length) * .3) for (const [at, t] of [[i + n, a], [j + n, b]]) out[at] = esc(t.slice(0, p)) + `<mark>${esc(t.slice(p, t.length - q))}</mark>` + esc(t.slice(t.length - q));
    }
    i = k - 1;
  }
  return out;
};

const windows = new Map(), wins = byId('wins'), split = byId('split');
const deskRoom = () => document.documentElement.style.setProperty('--deskroom', split.classList.contains('open') && !document.documentElement.classList.contains('narrow') ? byId('desk').offsetWidth + 'px' : '0px');
const showDesk = open => {
  if (split.classList.contains('open') === open) return;
  const seen = [...document.querySelectorAll('main .view, main h2')].find(e => e.getBoundingClientRect().bottom > 90), was = seen?.getBoundingClientRect().top;
  split.classList.toggle('open', open);
  deskRoom();
  if (seen) scrollBy(0, seen.getBoundingClientRect().top - was); // what was being read stays where it is
};
const openWindow = (path, make) => {
  let w = windows.get(path);
  if (!w) {
    w = make(); windows.set(path, w);
    w.close = () => { w.el.remove(); windows.delete(path); if (!windows.size) showDesk(false); };
    wins.append(w.el);
  }
  showDesk(true);
  return w;
};
const flash = node => { node.classList.add('flash'); setTimeout(() => node.classList.remove('flash'), 900); };
const openCode = (place, how) => { // how: 'diff' for the change at that place instead of the whole file
  tipOff();
  const [path, a = 1, b = a] = place, change = D.changes?.files.find(f => f.path === path && f.hunks?.length), held = path in D.sources;
  if (!held && !change && onWeb(place)) { open(onWeb(place), '_blank', 'noreferrer'); return; }
  const w = openWindow(path, () => {
    const code = h('div', {class: 'code' + flows(path), tabindex: '0', 'aria-label': 'Code of ' + base(path)}), name = h('b', {title: path}), links = h('span', {class: 'links'}), swap = h('button', {hidden: true, class: 'copy'});
    const w = {code, name, links, mode: null, el: h('article', {class: 'win'}, h('header', {}, name, swap, links, h('button', {onclick: () => w.close()}, 'Close')), code),
      set(mode) {
        if (w.mode === mode) return;
        w.mode = mode; code.innerHTML = mode === 'diff' ? diffRows(change) : mode === 'file' ? codeRows(path) : `<div class="skip note">The page does not hold this file. It is <b>${esc(path)}</b> in the project.</div>`;
        swap.hidden = !change || !held; swap.textContent = mode === 'diff' ? 'Whole file' : 'Only the change'; swap.onclick = () => { w.set(mode === 'diff' ? 'file' : 'diff'); if (w.mode === 'file') w.at(change.first ?? 1, change.first ?? 1); };
      },
      at(a, b) {
        code.querySelectorAll('.hl').forEach(n => n.classList.remove('hl'));
        const rows = w.mode === 'file' && !D.sources[path].parts ? [...code.children].slice(a - 1, b) : [...code.children].filter(r => !r.classList.contains('minus') && +r.querySelector('s')?.textContent >= a && +r.querySelector('s')?.textContent <= b);
        if (b > a || a > 1) if (w.mode === 'file') rows.forEach(r => r.classList.add('hl'));
        if (rows[0]) code.scrollTop = rows[0].offsetTop - 58;
      }};
    return w;
  });
  w.name.textContent = spot(place); w.links.replaceChildren(...[webLink(place), copyButton(written(place), 'copy path')].filter(Boolean));
  w.set(change && (how === 'diff' || a <= 1 || !held) ? 'diff' : held ? 'file' : 'none'); w.at(a, b);
  w.el.scrollIntoView({block: 'nearest'}); flash(w.el);
};
const ref = p => h('button', {class: 'ref' + (p[3] ? ' old' : ''), title: p[3] ? 'This code changed after the text was written' : p[0], onclick: () => openCode(p)}, spot(p) + (p[3] ? ' (changed since)' : ''));
const refs = (places, more) => places?.length || more ? h('div', {class: 'refs'}, (places ?? []).map(ref), new Set((places ?? []).map(p => p[0])).size > 1 && h('button', {class: 'copy', onclick: () => places.forEach(openCode)}, 'open all'), more) : null;
const copyButton = (text, name = 'copy for an agent') => h('button', {class: 'copy', onclick: async e => {
  const b = e.currentTarget;
  try { await navigator.clipboard.writeText(text); } catch { const t = h('textarea', {}, text); document.body.append(t); t.select(); document.execCommand('copy'); t.remove(); }
  b.textContent = 'copied'; setTimeout(() => { b.textContent = name; }, 1200);
}}, name);

// ---------------------------------------------------------------- small controls
const ICONS = {shut: 'M4 4l8 8M12 4l-8 8', full: 'M6 2H2v4M10 2h4v4M6 14H2v-4M10 14h4v-4', table: 'M2 3h12v10H2zM2 6.5h12M2 10h12M6.5 3v10', plus: 'M8 3v10M3 8h10', minus: 'M3 8h10', fit: 'M5 2H2v3M11 2h3v3M5 14H2v-3M11 14h3v-3M5.5 5.5h5v5h-5z', search: 'M7 2.5a4.5 4.5 0 100 9 4.5 4.5 0 000-9zM10.5 10.5L14 14', theme: 'M8 2a6 6 0 100 12A6 6 0 008 2zM8 2v12M8 5h4.7M8 8h6M8 11h4.7'};
const icon = name => s('svg', {viewBox: '0 0 16 16', 'aria-hidden': 'true'}, s('path', {d: ICONS[name]}));
const iconButton = (name, title, act) => h('button', {class: 'icon-btn', title, 'aria-label': title, onclick: act}, icon(name));
const pickOne = (options, now, set) => h('span', {class: 'pick', role: 'group'}, Object.entries(options).map(([k, name]) => h('button', {'aria-pressed': String(k === String(now)), onclick: () => set(k)}, name)));
const choose = (name, options, now, set) => { const e = h('select', {onchange: () => set(e.value)}, Object.entries(options).map(([k, text]) => h('option', {value: k, selected: k === String(now)}, text))); return h('label', {class: 'choose'}, name, e); };
const search = (hint, now, set) => { const e = h('input', {class: 'find', type: 'search', placeholder: hint, 'aria-label': hint, value: now ?? '', oninput: later(() => set(e.value.trim().toLowerCase()), 120)}); return e; };
const slider = (name, from, to, step, now, set, show = num) => {
  const out = h('b', {}, show(now)), e = h('input', {type: 'range', min: from, max: to, step, value: now, 'aria-label': name, oninput: () => { out.textContent = show(+e.value); set(+e.value); }});
  return h('label', {class: 'slide'}, name, e, out);
};
const toggles = (list, off, act) => list.map(([k, color, text, shape]) => h('button', {class: 'toggle', 'aria-pressed': String(!off.has(k)), onclick: () => { off.has(k) ? off.delete(k) : off.add(k); act(); }}, h('i', {class: 'key ' + (shape ?? 'dot'), style: {background: color}}), text));
const fields = list => Object.fromEntries(list.map(f => [f, label(f)]));

const tableOf = (columns, rows, limit = 400) => h('div', {class: 'scroll'}, h('table', {}, h('thead', {}, h('tr', {}, columns.map((c, i) => h('th', {class: rows.some(r => typeof r[i] === 'number') && 'n'}, c)))), h('tbody', {}, rows.slice(0, limit).map(r => h('tr', {}, r.map((c, i) => h('td', {class: typeof c === 'number' && 'n'}, typeof c === 'number' ? num(c) : c ?? '–')))))), rows.length > limit && h('p', {class: 'hint'}, `and ${rows.length - limit} more`));

// ---------------------------------------------------------------- a surface that can be moved and zoomed
const surface = (body, api, w, t, {least = .56, most = 1, pad = 0} = {}) => { // smaller than least nobody can read: then a part of it, big enough, to be dragged
  const room = api.width, tall = api.full ? api.height(600) : null, state = api.state;
  const k0 = api.full ? clamp(Math.min(room / w, tall / t), .1, 1.6) : room / w < least ? .75 : Math.min(room / w, most), whole = w * k0 <= room + 1; // what fits the width is shown in full height, as the page scrolls anyway
  const high = tall ?? Math.min(t * k0 + pad, api.v.height ?? Math.max(whole ? 1700 : 760, screenTall() * .85));
  const ground = h('div', {class: 'ground', style: {width: w, height: t}}), root = h('div', {class: 'port', style: {height: Math.ceil(high)}, 'data-need': `${Math.ceil(w * k0)},${Math.ceil(t * k0)},${room},${Math.floor(high)},${k0.toFixed(2)}`}, ground);
  const at = {k: k0, x: Math.max(0, (room - w * k0) / 2), y: api.full ? Math.max(0, (high - t * k0) / 2) : 0};
  if (state.port && state.port.w === w && !api.full) Object.assign(at, state.port.at); // where the reader has moved it to
  const put = moved => {
    const bx = room - w * at.k, by = high - t * at.k; // the drawing never leaves the frame altogether
    at.x = bx >= 0 ? clamp(at.x, 0, bx) : clamp(at.x, bx - 40, 40); at.y = by >= 0 ? clamp(at.y, 0, by) : clamp(at.y, by - 40, 40);
    ground.style.transform = `translate(${at.x}px,${at.y}px) scale(${at.k})`;
    if (moved) state.port = {w, at: {...at}};
  };
  const zoom = (f, cx = room / 2, cy = high / 2) => { const k = clamp(at.k * f, .15, 3); at.x = cx - (cx - at.x) * k / at.k; at.y = cy - (cy - at.y) * k / at.k; at.k = k; put(true); };
  root.addEventListener('wheel', e => { if (!e.ctrlKey && !api.full) return; e.preventDefault(); const r = root.getBoundingClientRect(); zoom(Math.exp(-e.deltaY * .0015), e.clientX - r.left, e.clientY - r.top); }, {passive: false});
  const loose = k => w * k > room + 1 || t * k > high + 1; // there is more than the frame shows
  root.addEventListener('pointerdown', e => {
    if (e.button || e.pointerType === 'touch' && !loose(at.k)) return;
    let x = e.clientX, y = e.clientY, moved = false;
    const move = m => { if (!moved && Math.hypot(m.clientX - x, m.clientY - y) < 4) return; moved = true; root.classList.add('moving'); at.x += m.clientX - x; at.y += m.clientY - y; x = m.clientX; y = m.clientY; put(true); };
    const up = () => { removeEventListener('pointermove', move); root.classList.remove('moving'); if (moved) root.addEventListener('click', c => { c.stopPropagation(); c.preventDefault(); }, {capture: true, once: true}); setTimeout(() => {}, 0); };
    addEventListener('pointermove', move); addEventListener('pointerup', up, {once: true});
  });
  api.knobs(iconButton('plus', 'Zoom in (Ctrl + wheel)', () => zoom(1.25)), iconButton('minus', 'Zoom out', () => zoom(.8)), iconButton('fit', 'Fit', () => { at.k = clamp(Math.min(room / w, high / t), .1, 1.6); at.x = (room - w * at.k) / 2; at.y = 0; put(true); }));
  root.style.userSelect = 'none';
  body.append(root); put();
  if (loose(k0) && !api.full) api.legend(h('span', {}, matchMedia('(pointer: coarse)').matches ? 'Drag it sideways, or open it in full screen' : 'Drag to move, Ctrl + wheel to zoom'));
  return {root, ground, at, see: (x, y) => { at.x = room / 2 - x * at.k; at.y = high / 2 - y * at.k; put(); }};
};
const bent = (pts, r = 8) => { // a line with corners, each of them rounded
  let d = `M${pts[0]}`;
  for (let i = 1; i < pts.length - 1; i++) {
    const [a, b, c] = [pts[i - 1], pts[i], pts[i + 1]], q = Math.min(r, Math.hypot(b[0] - a[0], b[1] - a[1]) / 2, Math.hypot(c[0] - b[0], c[1] - b[1]) / 2), to = p => { const n = Math.hypot(p[0] - b[0], p[1] - b[1]) || 1; return [b[0] + (p[0] - b[0]) / n * q, b[1] + (p[1] - b[1]) / n * q]; };
    d += `L${to(a)}Q${b} ${to(c)}`;
  }
  return d + `L${pts.at(-1)}`;
};
const curveTo = (x1, y1, x2, y2, bend = .5) => { const d = Math.max(24, Math.abs(x2 - x1) * bend); return `M${x1} ${y1}C${x1 + d} ${y1} ${x2 - d} ${y2} ${x2} ${y2}`; };
let marks = 0;
const arrowHead = (color = 'var(--edge)') => { const id = 'head' + ++marks; return [id, s('marker', {id, viewBox: '0 0 8 8', refX: 7, refY: 4, markerWidth: 8, markerHeight: 8, markerUnits: 'userSpaceOnUse', orient: 'auto-start-reverse'}, s('path', {d: 'M0 .8L7.4 4L0 7.2z', fill: color}))]; };

// ---------------------------------------------------------------- the frame around a view
const VIEWS = {}, frames = new Map(), problems = [];
const view = (name, draw, how = {}) => { VIEWS[name] = {draw, ...how}; };
const idsIn = v => { // every thing a view draws, so that a card can tell where else it appears
  const found = new Set([...v.ids ?? [], ...Object.keys(v.up ?? {})]);
  const walk = x => { if (Array.isArray(x)) x.forEach(walk); else if (x && typeof x === 'object') { if (typeof x.thing === 'string') found.add(x.thing); for (const k in x) if (!['option', 'data', 'values'].includes(k)) walk(x[k]); } };
  walk(v);
  return found;
};
const planKey = () => h('span', {}, h('i', {class: 'key plan'}), D.fields.planned?.text ?? 'dashed: planned, not there yet');
class Frame {
  constructor(v) {
    this.v = this.first = v; this.state = {}; this.how = VIEWS[v.view] ?? {}; this.holds = idsIn(v); this.name = unmarked(v.title ?? v.view);
    const bare = this.how.bare && !v.title;
    this.tools = h('div', {class: 'tools'}); this.under = h('div', {class: 'legend'}); this.body = h('div', {class: 'body'}); this.side = h('div', {class: 'side'});
    const told = h('div', {class: 'hint'}), tell = () => told.replaceChildren(...words(this.v.text).map(p => { p.style.margin = '2px 0 0'; return p; })), hinted = v.text && v.view !== 'text'; tell();
    this.head = h('div', {class: 'head'}, (v.title || hinted) && h('div', {}, v.title && h('h3', {}, inline(v.title)), hinted && told), this.side);
    const at = v.dials?.map(d => d.now), turn = (i, k) => { at[i] = k; this.v = {...v, ...v.cases[at.join()]}; if (hinted) tell(); this.draw(); }; // every position was worked out beforehand
    this.turn = turn;
    const dials = v.dials && h('div', {class: 'tools dials'}, v.dials.map((d, i) => {
      if (d.at.every(x => typeof x === 'number')) return slider(d.name, 0, d.at.length - 1, 1, d.now, k => turn(i, k), k => withUnit(num(d.at[k]), d.unit));
      const e = h('span', {class: 'choose'}, d.name, pickOne(Object.fromEntries(d.at.map((x, k) => [k, say(x)])), d.now, k => { e.querySelectorAll('button').forEach((b, n) => b.setAttribute('aria-pressed', String(n === +k))); turn(i, +k); }));
      return e;
    }));
    this.box = h('section', {class: 'view' + (bare ? ' bare' : '') + (['half', 'third', 'two-thirds'].includes(v.width) ? ' ' + v.width : ''), id: v.id, 'data-view': v.view}, this.head, dials, this.tools, this.body, this.under, v.note && h('p', {class: 'hint', style: {marginTop: 10}}, inline(v.note)));
    frames.set(v.id, this);
  }
  get api() {
    const f = this, v = this.v, round = f.round;
    return {v, first: f.first, state: f.state, full: f.box.classList.contains('full'), redraw: () => f.draw(),
      get width() { f.measured = true; return Math.max(200, f.body.clientWidth); },
      height: (wanted, fixed) => { // fixed: a map, whose height follows from its width
        if (f.box.classList.contains('full')) return Math.max(300, innerHeight - (f.body.getBoundingClientRect().top - f.box.getBoundingClientRect().top + f.box.scrollTop) - 70);
        if (v.height || fixed) return v.height ?? wanted;
        f.tall = wanted; return wanted + (f.extra ?? 0);
      },
      tools: (...nodes) => f.tools.append(...nodes.flat(Infinity).filter(Boolean)),
      legend: (...nodes) => f.under.append(...nodes.flat(Infinity).filter(Boolean)),
      knobs: (...nodes) => { if (round === f.round && !(f.state.table && f.twin)) f.drawn ? f.side.prepend(...nodes) : f.knobs.push(...nodes); }, // beside the title, where they cover nothing
      data: make => { f.twin = make; }, onFocus: act => { f.focus = act; }, onLeave: act => { f.leave = act; },
      things: (v.ids ?? []).map(i => THINGS.get(i)).filter(Boolean),
      links: (ids = new Set(v.ids)) => v.links === false ? [] : D.links.filter(l => ids.has(l.from) && ids.has(l.to) && (!v.links || v.links === true || [v.links].flat().includes(l.kind)))};
  }
  draw() {
    const able = () => [...this.box.querySelectorAll('input,select,textarea,button,[tabindex]')], like = e => e.tagName + (e.type ?? '') + (e.tagName === 'BUTTON' ? e.textContent + e.title : ''), held = this.box.contains(document.activeElement) ? document.activeElement : null, nth = held && able().indexOf(held);
    this.leave?.(); this.leave = this.twin = this.focus = null; this.measured = this.drawn = false; this.tall = 0; this.knobs = []; this.round = (this.round ?? 0) + 1; tipOff();
    this.tools.replaceChildren(); this.under.replaceChildren();
    const body = h('div', {class: 'body'}), keep = this.body.offsetHeight; // a new place each time, so that a late drawing can't mix with the next one
    this.body.style.minHeight = '';
    this.body.replaceWith(body); this.body = body;
    if (keep) body.style.minHeight = keep + 'px'; // the page must not jump while something is drawn again
    const fail = e => { console.error(e); problems.push(`${this.v.id} (${this.v.view}${this.v.title ? ': ' + this.v.title : ''}): ${e.message ?? e}`); body.replaceChildren(h('p', {class: 'fail'}, `This view could not be drawn: ${e.message ?? e}`)); };
    const done = () => { body.style.minHeight = ''; if (!this.state.table && body.isConnected && body.querySelector('.plan:not(.tag)')) this.under.append(planKey()); };
    try {
      if (!this.how.draw) throw new Error(`no drawing for "${this.v.view}"`);
      this.ready = Promise.resolve(this.how.draw(body, this.v, this.api)).then(done, fail);
      if (this.state.table && this.twin) { const [columns, rows] = this.twin(); this.leave?.(); this.leave = null; this.tools.replaceChildren(); this.under.replaceChildren(); this.knobs = []; body.replaceChildren(tableOf(columns, rows)); }
    } catch (e) { fail(e); this.ready = Promise.resolve(); done(); }
    const full = this.box.classList.contains('full');
    this.side.replaceChildren(...[...this.knobs,
      this.twin && iconButton('table', this.state.table ? 'Back to the drawing' : 'Show the data as a table', () => { this.state.table = !this.state.table; this.draw(); }),
      this.how.full !== false && iconButton(full ? 'shut' : 'full', full ? 'Leave full screen (Esc)' : 'Full screen', () => this.toggleFull()),
    ].filter(Boolean));
    this.drawn = true; this.width = body.clientWidth;
    const again = held && !held.isConnected && able()[nth]; // whoever types or uses the keyboard stays where they were
    if (again && like(again) === like(held)) { again.focus({preventScroll: true}); if (held.selectionStart != null) again.setSelectionRange(held.selectionStart, held.selectionEnd); }
    return this.ready;
  }
  toggleFull(on = !this.box.classList.contains('full')) {
    if (this.box.classList.contains('full') === on) return;
    this.box.classList.toggle('full', on); document.body.classList.toggle('has-full', on);
    this.draw();
    if (!on) this.box.scrollIntoView({block: 'nearest'});
  }
  reveal(id) {
    const big = document.querySelector('.view.full');
    if (big && big !== this.box) frames.get(big.id)?.toggleFull(false);
    this.box.scrollIntoView({block: 'start', behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth'});
    this.focus?.(id);
  }
}
const evenRows = async () => { // views that stand side by side end at the same line: a chart takes the room that a taller neighbour leaves under it
  const grown = [];
  for (const holder of document.querySelectorAll('.views')) for (const line of groupBy([...holder.children].filter(e => e.offsetParent), e => e.offsetTop).values()) for (const box of line.length > 1 ? line : []) {
    const f = frames.get(box.id), last = [...box.children].filter(e => e.offsetHeight).at(-1);
    if (!f?.tall || f.extra || f.state.table) continue;
    const free = Math.floor(box.getBoundingClientRect().bottom - parseFloat(getComputedStyle(box).paddingBottom) - last.getBoundingClientRect().bottom - 1);
    if (free > 20) { f.extra = Math.min(free, f.tall * .8); f.draw(); grown.push(f.ready); }
  }
  await Promise.all(grown);
};
new ResizeObserver(later(async () => {
  deskRoom();
  const moved = [...frames.values()].filter(f => f.measured && f.box.isConnected && Math.abs(f.body.clientWidth - f.width) > 3);
  for (const f of moved) { f.extra = 0; f.draw(); }
  await Promise.all(moved.map(f => f.ready));
  if (moved.length) evenRows();
}, 120)).observe(byId('main'));
