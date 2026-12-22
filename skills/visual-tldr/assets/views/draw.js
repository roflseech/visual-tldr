// ---------------------------------------------------------------- a kit for drawings of one's own; a "custom" script finds it as viz.draw
const lines_ = (said, room, size, weight) => { // lines of words, a word being [[piece, bold], …]; breaks where a line is full and at every \n
  const out = [], gap = wide(' ', size, weight);
  let bold = false;
  for (const part of String(said).split('\n')) {
    let line = Object.assign([], {w: 0}); out.push(line);
    for (const word of tied(part).split(/[ \t]+/)) {
      const pieces = word.split('**').map((p, i) => [p, i ? bold = !bold : bold]).filter(([p]) => p), w = total(pieces, ([p, b]) => wide(p, size, b ? 700 : weight));
      if (!pieces.length) continue;
      if (line.length && line.w + gap + w > room) out.push(line = Object.assign([], {w: 0}));
      line.w += (line.length ? gap : 0) + w; line.push(pieces);
    }
  }
  return out;
};
const through = (pts, round) => pts.reduce((d, p, i) => { // a path through points, straight or as a soft line
  if (!i) return `M${p}`;
  if (!round) return `${d}L${p}`;
  const a = pts[i - 2] ?? pts[i - 1], b = pts[i - 1], c = pts[i + 1] ?? p;
  return `${d}C${b[0] + (p[0] - a[0]) / 6} ${b[1] + (p[1] - a[1]) / 6} ${p[0] - (c[0] - b[0]) / 6} ${p[1] - (c[1] - b[1]) / 6} ${p}`;
}, '');
const drawing = (body, api) => {
  let defs = null;
  const shared = node => { if (!defs) throw new Error('draw.scene(width, height) comes first'); const id = node.id = 'drawn' + ++marks; defs.append(node); return `url(#${id})`; };
  const known = id => { const t = find(id); if (!t) throw new Error(`nothing on this page is called "${id}". A set comes onto the page when a view chooses it: "of": "<name of the set>"`); return t; };

  const scene = (w, t, {least = .5, most = 1.15} = {}) => { // as wide as the view; what gets too small to read can be dragged instead
    defs = s('defs');
    const svg = s('svg', {class: 'drawn', width: w, height: t, viewBox: `0 0 ${w} ${t}`, role: 'img', 'aria-label': unmarked(api.v.title ?? 'A drawing')}, defs);
    surface(body, api, w, t, {least, most}).ground.append(svg);
    svg.add = (...nodes) => fill(svg, {}, nodes);
    return svg;
  };
  const text = (x, y, said, {size = 15, width = 1e5, at = 'start', from = 'base', color = 'var(--ink)', weight = 400, halo, lead = 1.28} = {}) => {
    const lines = lines_(said, width, size, weight), step = Math.round(size * lead), tall = lines.length * step, first = (from === 'base' ? y : (from === 'top' ? y : y - tall / 2) + (step - size) / 2 + size * .82);
    const g = s('g', {}, lines.map((l, i) => s('text', {x, y: first + i * step, 'text-anchor': at, style: `font-size:${size}px;font-weight:${weight};fill:${color}` + (halo ? `;paint-order:stroke;stroke:${halo === true ? 'var(--surface)' : halo};stroke-width:4px;stroke-linejoin:round` : '')},
      l.flatMap((word, j) => word.map(([p, b], k) => s('tspan', b ? {style: 'font-weight:700'} : {}, (j && !k ? ' ' : '') + p))))));
    return Object.assign(g, {w: Math.max(...lines.map(l => l.w)), h: tall});
  };
  const open = (id, ...nodes) => { const t = known(id); frames.get(api.v.id)?.holds.add(t.id); return hover(press(s('g', {}, ...nodes), doing(t)), () => about(t)); };
  const icon = (what, x, y, size = 32) => { // the picture of a thing, or an emoji
    const t = THINGS.get(what), e = stamp(t ?? what, x, y, size);
    if (e) e.style.pointerEvents = ''; // so that it can be clicked inside of open()
    return e ?? s('g', {}, s('circle', {cx: x, cy: y, r: size / 2, fill: 'var(--chip)'}), text(x, y, (t?.name ?? String(what)).slice(0, 2), {size: size * .42, at: 'middle', from: 'middle', weight: 600, color: 'var(--ink-2)'}));
  };
  const plate = (id, x, y, width = 180, {text: said, note, size = 14, icon: pict = 28, height = 0, color} = {}) => { // a thing as a box with its picture and name
    const t = known(id), room = width - (pict ? pict + 16 : 10) - 10, name = text(0, 0, said ?? t.name, {size, width: room, weight: 600, from: 'top'}), more = note && text(0, name.h, note, {size: size - 1.5, width: room, color: 'var(--ink-2)', from: 'top'});
    const inside = name.h + (more ? more.h : 0), tall = Math.max(height, pict + 12, inside + 12);
    return Object.assign(open(id, s('rect', {x, y, width, height: tall, rx: 9, fill: 'var(--surface)', stroke: color ?? 'var(--axis)', 'stroke-width': color ? 2 : 1.2, 'stroke-dasharray': planOf(t) ? '5 4' : null}), pict && icon(t.id, x + 8 + pict / 2, y + tall / 2, pict),
      s('g', {transform: `translate(${x + (pict ? pict + 16 : 10)} ${y + (tall - inside) / 2})`}, name, more)), {w: width, h: tall});
  };
  const pill = (x, y, said, {color, size = 13, hollow} = {}) => { // a word on a plate, around a point
    const filled = color && !hollow, words = text(x, y, said, {size, at: 'middle', from: 'middle', weight: 600, color: filled ? inkOn(color) : 'var(--ink)'}), w = words.w + size * 1.6, tall = words.h + size * .55;
    return Object.assign(s('g', {}, s('rect', {x: x - w / 2, y: y - tall / 2, width: w, height: tall, rx: Math.min(tall / 2, 14), fill: filled ? color : hollow ? 'var(--surface)' : 'var(--chip)', stroke: hollow ? color ?? 'var(--axis)' : 'none', 'stroke-width': 1.5}), words), {w, h: tall});
  };
  const badge = (sign, x, y, {color = 'var(--ink)', size = 22, hollow} = {}) => s('g', {}, // a number or a sign in a circle
    s('circle', {cx: x, cy: y, r: size / 2 - (hollow ? .75 : 0), fill: hollow ? 'var(--surface)' : color, stroke: hollow ? color : 'none', 'stroke-width': 1.5, 'stroke-dasharray': hollow === 'dashed' ? '3 2.5' : null}), text(x, y, sign, {size: size * .6, at: 'middle', from: 'middle', weight: 700, color: hollow ? color : inkOn(color)}));
  const bubble = (x, y, said, {width = 210, tail = 'down', color = 'var(--axis)', size = 14} = {}) => { // what somebody says; the point is where the tail ends, near the mouth
    const words = text(0, 0, said, {size, width: width - 24, from: 'top'}), w = words.w + 24, tall = words.h + 16, side = tail === 'left' || tail === 'right';
    const left = tail === 'left' ? x + 13 : tail === 'right' ? x - 13 - w : x - w / 2, top = tail === 'up' ? y + 13 : tail === 'down' ? y - 13 - tall : y - tall / 2, edge = {down: top + tall - 1, up: top + 1, left: left + 1, right: left + w - 1}[tail];
    const box = {fill: 'var(--surface)', stroke: color, 'stroke-width': 1.5, 'stroke-linejoin': 'round'};
    return Object.assign(s('g', {}, s('rect', {x: left, y: top, width: w, height: tall, rx: 11, ...box}), s('path', {d: side ? `M${edge} ${y - 7}L${x} ${y}L${edge} ${y + 7}` : `M${x - 7} ${edge}L${x} ${y}L${x + 7} ${edge}`, ...box}), s('g', {transform: `translate(${left + 12} ${top + 8})`}, words)), {w, h: tall});
  };
  const arrow = (pts, {bend = 0, corner = 10, color = 'var(--ink-2)', width = 2, dash, both, head = true, text: said, size = 13} = {}) => { // from point to point; bend pushes the middle of a straight one aside
    const big = 5 + width * 2.4, [a, b] = [pts[0], pts.at(-1)], long = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], pull = [mid[0] - (b[1] - a[1]) / long * bend * 2, mid[1] + (b[0] - a[0]) / long * bend * 2];
    const way = pts.length > 2 || !bend ? pts.map(p => [...p]) : [a, pull, b].map(p => [...p]), cut = (p, q) => { const d = Math.hypot(p[0] - q[0], p[1] - q[1]) || 1, n = Math.min(big * .6, d * .9) / d; p[0] += (q[0] - p[0]) * n; p[1] += (q[1] - p[1]) * n; }; // the line ends inside the head, not beside its tip
    if (head) cut(way.at(-1), way.at(-2));
    if (both) cut(way[0], way[1]);
    const id = 'drawn' + ++marks, at = pts.length === 2 ? [(mid[0] + pull[0]) / 2, (mid[1] + pull[1]) / 2] : pts[Math.floor(pts.length / 2)];
    return s('g', {}, (head || both) && s('defs', {}, s('marker', {id, viewBox: '0 0 8 8', refX: 2.6, refY: 4, markerWidth: big, markerHeight: big, markerUnits: 'userSpaceOnUse', orient: 'auto-start-reverse'}, s('path', {d: 'M0 .4L8 4L0 7.6L1.4 4z', fill: color}))),
      s('path', {d: pts.length === 2 && bend ? `M${way[0]}Q${way[1]} ${way[2]}` : bent(way, corner), fill: 'none', stroke: color, 'stroke-width': width, 'stroke-dasharray': dash === true ? '6 5' : dash, 'marker-end': head ? `url(#${id})` : null, 'marker-start': both ? `url(#${id})` : null}),
      said && text(...at, said, {size, at: 'middle', from: 'middle', weight: 600, halo: true}));
  };
  const fade = (stops, {across, round} = {}) => shared(s(round ? 'radialGradient' : 'linearGradient', round ? {} : {x1: 0, y1: 0, x2: across ? 1 : 0, y2: across ? 0 : 1}, // a gradient for "fill": colours, or [where 0…1, colour, how solid 0…1]
    stops.map((x, i) => [x].flat()).map((x, i) => x.length > 1 ? x : [i / Math.max(1, stops.length - 1), x[0]]).map(([at, color, solid = 1]) => s('stop', {offset: at, 'stop-color': color, 'stop-opacity': solid}))));
  const cut = node => shared(s('clipPath', {}, node)); // for "clip-path": only what lies inside of this shape is seen
  const land = (pts, bottom, {round = true, ...how} = {}) => s('path', {d: `${through(pts, round)}L${pts.at(-1)[0]} ${bottom}L${pts[0][0]} ${bottom}Z`, ...how}); // ground, hills, water: everything from a line down to the bottom
  const line = (pts, {round, color = 'var(--axis)', width = 1.5, dash, ...how} = {}) => s('path', {d: through(pts, round), fill: 'none', stroke: color, 'stroke-width': width, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'stroke-dasharray': dash === true ? '6 5' : dash, ...how});
  const axis = (x, values, y, unit = '') => s('g', {}, values.map(v => [text(x - 9, y(v), withUnit(num(v), unit), {size: 13, at: 'end', from: 'middle', color: 'var(--ink-2)'}), line([[x - 5, y(v)], [x, y(v)]])])); // heights, depths or hours beside a drawing that is to scale
  return {scene, text, open, icon, plate, pill, badge, bubble, arrow, fade, cut, land, line, axis};
};
