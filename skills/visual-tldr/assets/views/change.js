// What a change did: where to look first, changed values, pictures, code, tests and files. All of it comes from comparing two states of the project.

const C = D.changes, STATE = {added: 'new', removed: 'deleted', renamed: 'moved', moved: 'moved'}, SIGN = {added: ['+', 'up'], removed: ['−', 'down'], changed: ['~', ''], moved: ['→', ''], renamed: ['→', '']};
const stateTag = state => STATE[state] && h('span', {class: 'tag state ' + state}, STATE[state]);
const openChange = place => openCode(place, 'diff');

view('change-first', (body, v, api) => { // the changed code in the order in which a second look pays off
  const st = api.state, most = Math.max(...C.first.map(x => x.weight), 1), list = st.all ? C.first : C.first.slice(0, 10);
  body.append(h('ol', {class: 'look'}, list.map((x, i) => press(h('li', {}, h('span', {class: 'rank'}, i + 1), h('div', {class: 'what'}, h('span', {class: 'name'}, x.name), stateTag(x.state), h('div', {class: 'hint'}, slashes(x.path), x.places[0] && `:${x.places[0][1]}`)),
    h('div', {class: 'chips'}, x.why.map(w => h('span', {class: 'chip why' + (/no test/.test(w) ? ' untested' : '')}, w))), h('span', {class: 'weigh', title: 'How much a second look is worth, compared with the first in the list'}, h('i', {style: {width: x.weight / most * 100 + '%'}}))), () => x.places.forEach(openChange)))));
  if (list.length < C.first.length) body.append(h('button', {class: 'plain', style: {marginTop: 12}, onclick: () => { st.all = true; api.redraw(); }}, `Show ${C.first.length - list.length} more`));
  api.data(() => [['What', 'File', 'State', 'Why', 'Branches', 'Used in files outside', 'Tests that name it'], C.first.map(x => [x.name, x.path, STATE[x.state] ?? 'changed', x.why.join(', '), x.branches, x.users, x.tests])]);
}, {full: false});

view('change-files', (body, v, api) => { // by system; a long list first shows a few files of each, and files that nobody writes by hand stand at the end
  const st = api.state, own = C.files.filter(f => !f.aside), aside = C.files.filter(f => f.aside), most = Math.max(...own.map(f => f.added + f.removed), 1), long = own.length > 45, open_ = st.open ??= new Set(), holder = h('tbody');
  const line = f => {
    const e = h('tr', {}, h('td', {style: {minWidth: 270}}, h('span', {style: {fontWeight: 600}}, leaf(f.path)), stateTag(f.state), h('div', {class: 'hint', style: {overflowWrap: 'break-word'}}, slashes(f.path.split('/').slice(0, -1).join('/')))),
      h('td', {}, f.type), h('td', {}, f.say ?? ''), h('td', {class: 'n', style: {whiteSpace: 'nowrap'}}, f.added || f.removed ? `+${num(f.added)} −${num(f.removed)}` : f.size ?? ''), h('td', {}, f.added || f.removed ? plusMinus(f.added, f.removed, most) : ''));
    return f.hunks?.length || f.path in D.sources ? press(e, () => openCode([f.path])) : e;
  };
  const heading = (name, list, more) => h('tr', {class: 'group'}, h('td', {colspan: 5}, name, ' ', h('span', {class: 'hint'}, `${many(list.length, 'file')}, +${num(total(list, f => f.added))} −${num(total(list, f => f.removed))}`), more));
  const button = (text, act) => h('button', {class: 'copy', style: {margin: 0}, onclick: act}, text);
  const draw = () => {
    const fits = f => !st.q || (f.path + ' ' + f.type + ' ' + (f.say ?? '')).toLowerCase().includes(st.q), sets = groupBy(own.filter(fits), f => f.system), rest = aside.filter(fits);
    holder.replaceChildren(...[...sets].flatMap(([k, list]) => {
      const some = long && !st.q && !open_.has(k) && list.length > 7 ? list.slice(0, 5) : list;
      return [heading(k, list), ...some.slice(0, 400).map(line), some.length < list.length && h('tr', {}, h('td', {colspan: 5}, button(`show the other ${list.length - some.length}`, () => { open_.add(k); draw(); })))].filter(Boolean);
    }), ...rest.length ? [heading('Not written by hand', rest), ...open_.has('') || st.q ? rest.slice(0, 400).map(line) : [h('tr', {}, h('td', {colspan: 5}, h('span', {class: 'hint'}, [...groupBy(rest, f => f.aside)].map(([why, l]) => `${why} ${l.length}`).join(', ') + ' '), button('show them', () => { open_.add(''); draw(); })))]] : []);
  };
  body.append(h('div', {class: 'scroll'}, h('table', {}, holder)));
  if (C.files.length > 14) api.tools(search('Search the files', st.q, q => { st.q = q; draw(); }));
  if (C.left) api.legend(h('span', {}, C.left));
  draw();
}, {full: false});

view('change-findings', body => { body.append(...C.findings.length ? C.findings.map(f => item(f.title, f.text, f.places, f.level)) : [h('p', {class: 'hint'}, `Nothing was found. Looked for: ${C.looked}.`)]); }, {full: false});

view('change-values', (body, v, api) => { // first what changed in many files at once, then thing by thing
  const st = api.state, tell = x => x === null || x === undefined ? '–' : Array.isArray(x) ? x.map(tell).join(', ') : typeof x === 'object' ? JSON.stringify(x) : typeof x === 'number' ? num(x) : x === true ? 'yes' : x === false ? 'no' : String(x), ends = ([a, b]) => a === b ? num(a) : `${num(a)} … ${num(b)}`;
  const by = (x, unit = '%') => x ? h('span', {class: 'hint', style: {margin: 0, whiteSpace: 'nowrap'}}, x > 0 ? `▲ ${num(x)}${unit}` : `▼ ${num(Math.abs(x))}${unit}`) : '', apart = x => typeof x.before === 'number' && typeof x.after === 'number' ? x.after - x.before : 0, moved = x => x.ratio ? by(x.ratio) : by(+apart(x).toPrecision(4), ''), wide_ = (C.valueGroups ?? []).filter(g => g.n > 7), last = x => x.label.split(' › ').at(-1), inWide = x => wide_.some(g => g.what === x.what && g.label === last(x));
  if (wide_.length) body.append(h('h4', {}, 'The same field in many places'), h('div', {class: 'scroll'}, h('table', {}, h('thead', {}, h('tr', {}, ['What', 'Value', 'Places', 'Before', 'After', '', ''].map((x, i) => h('th', {class: (i === 2 || i === 3) && 'n'}, x)))), h('tbody', {}, wide_.slice(0, 20).flatMap(g => { const each = C.values.filter(x => !x.aside && x.what === g.what && last(x) === g.label).sort((a, b) => Math.abs(apart(b)) - Math.abs(apart(a))), under = h('tr', {hidden: true}, h('td', {colspan: 6}, h('div', {class: 'value-things'}, each.map(x => { const e = h(x.places?.length ? 'button' : 'div', {title: x.path}, h('span', {}, x.name), h('span', {style: {whiteSpace: 'nowrap'}}, tell(x.before), ' → ', h('b', {}, tell(x.after)))); return x.places?.length ? press(e, () => openChange(x.places[0])) : e; })))); return [press(h('tr', {title: 'Show each of them'}, h('td', {class: 'name'}, g.what), h('td', {}, g.label), h('td', {class: 'n'}, num(g.n)), h('td', {class: 'n', style: {color: 'var(--ink-2)'}}, g.from ? ends(g.from) : ''), h('td', {}, g.to ? ['→ ', h('b', {}, ends(g.to))] : ''), h('td', {}, g.typical ? by(g.typical) : g.shift ? h('span', {class: 'hint', style: {margin: 0}}, `${g.shift > 0 ? '+' : '−'}${num(Math.abs(g.shift))}`) : ''), h('td', {class: 'hint'}, 'show each')), () => { under.hidden = !under.hidden; }), under]; })))));
  const things_ = list => [...groupBy(list, x => x.path + '\n' + x.name).values()], icon_ = x => source(x.icon) && sized(pic(x), 24);
  const rowsOf = sets => h('div', {class: 'scroll'}, h('table', {}, h('thead', {}, h('tr', {}, ['What', 'Value', 'Before', 'After', ''].map(x => h('th', {class: x === 'Before' && 'n'}, x)))), h('tbody', {}, sets.flatMap(rows => rows.map((x, i) => press(h('tr', {title: x.path}, h('td', {class: 'name'}, !i && h('span', {class: 'keyed'}, icon_(x), h('span', {}, x.name, h('div', {class: 'hint', style: {fontWeight: 400}}, x.what === 'Data' ? base(x.path) : x.what)))), h('td', {}, x.label), h('td', {class: 'n', style: {color: 'var(--ink-2)'}}, tell(x.before)), h('td', {}, '→ ', h('b', {}, tell(x.after))), h('td', {}, moved(x))), x.places?.length ? () => openChange(x.places[0]) : null))))));
  const near = things_(C.values.filter(x => !x.aside && !inWide(x))), far = things_(C.values.filter(x => x.aside)); let n = 0; // a screen or two first, the rest on demand
  const some = st.all ? near : near.filter((l, i) => (n += l.length) <= 45 || i < 3), rest = total(near, l => l.length) - total(some, l => l.length);
  if (wide_.length && some.length) body.append(h('h4', {style: {marginTop: 20}}, 'One by one'));
  if (some.length) body.append(rowsOf(some));
  if (rest) body.append(h('button', {class: 'plain', style: {marginTop: 12}, onclick: () => { st.all = true; api.redraw(); }}, `Show ${num(rest)} more`));
  if (far.length) body.append(h('details', {open: !near.length && !wide_.length || null, style: {marginTop: 16}}, h('summary', {}, `In files that nobody writes by hand: ${many(total(far, l => l.length), 'value')}`), rowsOf(far)));
}, {full: false});

view('change-pictures', (body, v, api) => VIEWS.gallery.draw(body, {images: C.pictures.map(p => ({name: p.name, text: p.before && p.after ? '' : p.after ? 'new' : 'deleted', before: p.before, after: p.after, image: p.after ?? p.before})), size: C.pictures.length > 8 ? 'small' : ''}, api));

view('change-members', (body, v, api) => { // a card for every type or file whose code changed, by system
  const st = api.state, open_ = st.open ??= new Set(), holder = h('div'), plainly = x => x.replace(/`/g, ''), told = m => (/^[(<]/.test(m.say) ? '' : ' ') + plainly(m.say);
  const card = t => h('article', {class: 'module'}, h('h3', {}, t.places?.length ? h('button', {onclick: () => t.state === 'changed' && t.kind !== 'file' ? openChange(t.places[0]) : openCode(t.places[0])}, t.name) : t.name, stateTag(t.state)), h('p', {class: 'hint', style: {margin: '0 0 4px'}}, [t.kind, t.kind !== 'file' && base(t.path), t.count, t.was && 'was ' + base(t.was)].filter(Boolean).join(' · ')), t.say && h('p', {}, plainly(t.say)), t.state === 'changed' && !t.say && !t.members?.length && h('p', {}, 'defined differently'),
    (t.members ?? []).slice(0, 14).map(m => { const [sign, tone] = SIGN[m.state] ?? ['', '']; const e = h(m.places?.length ? 'button' : 'div', {class: 'member'}, h('b', {class: tone}, sign), h('span', {}, m.name, m.say && h('span', {class: 'hint'}, told(m)))); return m.places?.length ? press(e, () => openChange(m.places[0])) : e; }), t.members?.length > 14 && h('p', {class: 'hint'}, `and ${t.members.length - 14} more`));
  const draw = () => {
    const fits = t => !st.q || [t.name, t.path, ...(t.members ?? []).map(m => m.name)].join(' ').toLowerCase().includes(st.q), sets = [...groupBy(C.members.filter(fits), t => t.system)], crowded = C.members.length > 40 && !st.q;
    holder.replaceChildren(...sets.flatMap(([name, list]) => { const some = crowded && !open_.has(name) ? list.slice(0, 6) : list; return [sets.length > 1 && h('h3', {class: 'of'}, name, ' ', h('span', {class: 'hint'}, `${num(list.length)}`)), h('div', {class: 'modules'}, some.map(card)), some.length < list.length && h('button', {class: 'plain', style: {marginTop: 10}, onclick: () => { open_.add(name); draw(); }}, `Show the other ${list.length - some.length} of ${name}`)].filter(Boolean); }));
  };
  if (C.members.length > 12) api.tools(search('Search the changed code', st.q, q => { st.q = q; draw(); }));
  api.legend(...[['changed', 'changed'], ['added', 'new'], ['removed', 'gone'], ['moved', 'moved or renamed']].filter(([k]) => C.members.some(t => t.members?.some(m => m.state === k || k === 'moved' && m.state === 'renamed'))).map(([k, text]) => h('span', {}, h('b', {class: SIGN[k][1]}, SIGN[k][0]), text)));
  body.append(holder); draw();
}, {full: false});

view('change-tests', body => { // what the tests of the change promise now, in their own words, and which promises are gone
  const plus = total(C.tests, t => t.added.length), minus = total(C.tests, t => t.removed.length);
  const row = (t, name, state) => { const at = t.lines?.[name], e = h(at ? 'button' : 'div', {class: 'member'}, h('b', {class: SIGN[state][1]}, SIGN[state][0]), h('span', {}, name)); return at ? press(e, () => openChange([t.path, at, at])) : e; };
  body.append(h('p', {class: 'hint'}, [plus && `${many(plus, 'new test')}`, minus && h('b', {class: 'down'}, `${many(minus, 'test')} gone`)].filter(Boolean).flatMap((x, i) => i ? [', ', x] : [x]), '. The names are those that the tests give themselves.'),
    ...C.tests.map(t => { const rows = [...t.removed.map(n => row(t, n, 'removed')), ...t.added.map(n => row(t, n, 'added'))], first = C.tests.length > 6 ? 6 : 12; return h('section', {class: 'tested'}, h('h3', {}, h('button', {onclick: () => openCode([t.path])}, base(t.path)), stateTag(t.state), ' ', h('span', {class: 'hint'}, t.state === 'removed' ? '' : `${many(t.n, 'test')} now`)), h('div', {class: 'names'}, rows.slice(0, first)), rows.length > first && h('details', {}, h('summary', {}, `Show ${rows.length - first} more`), h('div', {class: 'names'}, rows.slice(first)))); }));
}, {full: false});
