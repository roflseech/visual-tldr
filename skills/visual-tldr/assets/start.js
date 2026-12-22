// Puts the page together: the bar with the chapters, the head, every chapter with its views, the search, and the self-check.

let theme = null;
try { theme = localStorage.getItem('viz-theme'); } catch { /* a page opened as a file may have no storage */ }
const wanted = HASH.match(/theme=(light|dark)/)?.[1] ?? theme; // a picture shows what the page shows on this computer
const system = matchMedia('(prefers-color-scheme:dark)');
const setTheme = name => { document.documentElement.dataset.theme = name ?? (system.matches ? 'dark' : 'light'); for (const f of frames.values()) if (f.width !== undefined) f.draw(); };
setTheme(wanted);
system.addEventListener('change', () => { if (!wanted) setTheme(); });
const width_ = HASH.match(/width=(\d+)/)?.[1]; // for pictures: the page keeps this width, however wide its window is
if (width_) { document.documentElement.style.width = width_ + 'px'; document.documentElement.style.setProperty('--desk', width_ * .4 + 'px'); }
const across = () => { for (const [name, most] of [['narrow', 1100], ['phone', 700]]) document.documentElement.classList.toggle(name, (width_ ?? innerWidth) <= most); }; // for the style sheet, which would only know the window
across();
addEventListener('resize', across);

const main = byId('main'), day = d => new Date(d.slice(0, 10) + 'T12:00').toLocaleDateString('en-GB', {day: 'numeric', month: 'short', year: 'numeric'});
const nav = h('nav', {'aria-label': 'Chapters'});
byId('bar').append(nav,
  iconButton('search', 'Find anything (Ctrl + K)', () => openSearch()),
  iconButton('theme', 'Light or dark', () => { const next = dark() ? 'light' : 'dark'; try { localStorage.setItem('viz-theme', next); } catch { /* not kept then */ } setTheme(next); }));

const headTiles = list => h('div', {class: 'tiles', style: {'--cols': list.length < 3 ? list.length : Math.ceil(list.length / 2), '--last': list.length > 2 && list.length % 2 ? 2 : 1}}, list.map(t => h('div', {class: 'tile'}, h('b', {}, typeof t.value === 'number' ? withUnit(num(t.value), t.unit) : t.value), h('span', {}, t.label), t.text && h('p', {class: 'hint'}, inline(t.text)))));
const codeTiles = () => { // what the scan counted, for reports about code
  const f = D.facts, some = f.modules.length > 1, them = some ? 'them' : 'it';
  return [[f.files.length, f.files.length === 1 ? 'file' : 'files'], [total(f.files, x => x.lines), 'lines of code'], some ? [f.modules.length, f.whole ? 'systems' : 'parts'] : [total(f.files, x => x.functions), 'functions'], !f.whole && [f.uses.length, some ? 'other systems they use' : 'systems it uses'], !f.whole && [f.usedBy.length, some ? 'other systems use them' : 'systems use it'], !f.whole && [f.tests.length, `test files use ${them}`],
    f.since && [total(f.files, x => x.changed), `lines changed since ${day(f.since.date ?? f.scanned).replace(/ \d{4}$/, '')}`], f.history?.here && !f.whole && [`${num(f.history.here.commits)} of ${num(f.history.commits)}`, `commits touched ${them} in ${f.history.days} days`], f.whole && f.history && [f.history.commits, `commits in ${f.history.days} days`]].filter(Boolean).map(([value, label]) => ({value, label}));
};
const changeTiles = () => {
  const c = D.changes, touched = c.systems.filter(s => ['new', 'changed', 'gone'].includes(s.state)).length, reached = c.systems.filter(s => s.state === 'reached').length, plus = total(c.tests, t => t.added.length), minus = total(c.tests, t => t.removed.length);
  return [[c.files.length, c.files.length === 1 ? 'file' : 'files'], [`+${num(total(c.files, f => f.added))} −${num(total(c.files, f => f.removed))}`, 'lines'], touched > 0 && [touched, touched === 1 ? 'system changed' : 'systems changed'], reached > 0 && [reached, `other ${reached === 1 ? 'system uses' : 'systems use'} what was changed`], c.values.length > 0 && [c.values.length, c.values.length === 1 ? 'value changed' : 'values changed'], c.pictures.length > 0 && [c.pictures.length, c.pictures.length === 1 ? 'picture changed' : 'pictures changed'],
    (plus || minus) > 0 && [`+${num(plus)} −${num(minus)}`, 'tests']].filter(Boolean).map(([value, label]) => ({value, label}));
};
const at_ = D.facts?.head, about_ = [D.project, D.facts && `code read ${D.facts.scanned}` + (at_ ? ` at commit ${at_.hash}` + (at_.open ? ` with ${many(at_.open, 'file')} not committed` : '') : ''), D.changes?.what, D.subtitle].filter(x => x && String(x).toLowerCase() !== D.title.toLowerCase());
const top_ = h('div', {id: 'top'}, h('h1', {}, D.title), about_.length > 0 && h('p', {class: 'sub'}, about_.flatMap((x, i) => [i ? ' · ' : '', ...inline(x)])), h('div', {class: 'intro'}, D.summary && h('div', {class: 'summary'}, words(D.summary)),
  D.tiles.length ? headTiles(D.tiles) : D.facts ? headTiles(codeTiles()) : D.changes ? headTiles(changeTiles()) : null));
main.append(top_);
const mixed = D.chapters.some(c => c.auto) && D.chapters.some(c => !c.auto); // facts and words in one report: each chapter says which it is
for (const c of D.chapters) {
  const views = h('div', {class: 'views'});
  main.append(h('section', {class: 'chapter', id: c.id, 'data-auto': c.auto ? '' : null}, h('h2', {}, c.title, c.new && h('span', {class: 'tag'}, 'new'), c.auto && mixed && hover(h('span', {class: 'tag read'}, 'read by a script'), () => ['Read by a script', 'This chapter was worked out from the files and from git. The chapters without this mark were written by the agent that made the page.'])),
    (c.asked || c.added) && h('p', {class: 'hint asked'}, [c.asked && `Asked: “${c.asked}”`, c.added && `Added ${day(c.added)}`].filter(Boolean).join(' · ')),
    c.text.trim() && h('div', {class: 'words'}, words(c.text)), views));
  for (const v of c.views) views.append(new Frame(v).box);
  nav.append(h('a', {href: '#' + c.id}, c.title));
}

main.append(h('footer', {class: 'foot'}, 'Made ', D.made && `on ${day(D.made)} `, 'with ', h('a', {href: D.home, target: '_blank', rel: 'noreferrer'}, 'visual-tldr'), D.facts || D.changes ? '. Numbers, links and lists come from reading the files' + (D.summary || D.chapters.some(c => !c.auto) ? '; the explanations were written by an AI agent.' : '.') : ''));

// ---------------------------------------------------------------- find anything
const everything = () => [
  ...D.chapters.map(c => ({name: c.title, what: 'chapter', act: () => byId(c.id).scrollIntoView()})),
  ...[...frames.values()].filter(f => f.v.title).map(f => ({name: f.name, what: 'view', act: () => f.reveal()})),
  ...D.things.filter(t => !t.inline).map(t => ({name: t.name, what: t.kind === undefined ? '' : kindName(t.kind), t, act: () => openThing(t)})),
  ...(D.facts?.files ?? []).flatMap(f => f.declares.map(([name, a, b]) => ({name, what: f.short, act: () => openCode([f.path, a, b])}))),
  ...(D.changes?.first ?? []).map(x => ({name: x.name, what: 'changed code', act: () => x.places.forEach(p => openCode(p, 'diff'))})),
  ...Object.keys(D.sources).map(p => ({name: base(p), what: 'file', act: () => openCode([p])}))];
let list = null;
const openSearch = () => {
  if (document.querySelector('.palette')) return;
  list ??= everything();
  let hits = [], on = 0;
  const input = h('input', {placeholder: 'Find a chapter, a system, a name, a file', 'aria-label': 'Find'}), ul = h('ul');
  const shut = () => box.remove(), take = i => { shut(); hits[i]?.act(); };
  const show = () => {
    const q = input.value.trim().toLowerCase(), parts = q.split(/\s+/).filter(Boolean);
    const rank = x => { const n = x.name.toLowerCase(); return n === q ? 0 : n.startsWith(q) ? 1 : n.includes(q) ? 2 : 3; };
    hits = (q ? list.filter(x => parts.every(p => (x.name + ' ' + x.what).toLowerCase().includes(p))).sort((a, b) => rank(a) - rank(b) || a.name.length - b.name.length) : list).slice(0, 60);
    on = clamp(on, 0, Math.max(0, hits.length - 1));
    ul.replaceChildren(...hits.map((x, i) => h('li', {class: i === on && 'on', onclick: () => take(i)}, x.t && sized(pic(x.t), 22), x.name, h('small', {}, x.what))));
    ul.children[on]?.scrollIntoView({block: 'nearest'});
  };
  const box = h('div', {class: 'palette', onclick: e => { if (e.target === box) shut(); }}, h('div', {}, input, ul));
  input.addEventListener('input', () => { on = 0; show(); });
  input.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); on = (on + (e.key === 'ArrowDown' ? 1 : -1) + hits.length) % Math.max(1, hits.length); show(); }
    else if (e.key === 'Enter') take(on); else if (e.key === 'Escape') { e.stopPropagation(); shut(); }
  });
  document.body.append(box); show(); input.focus();
};
addEventListener('keydown', e => {
  const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName);
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k' || e.key === '/' && !typing) { e.preventDefault(); openSearch(); }
  else if (e.key === 'Escape') { const over = document.querySelector('.palette'); if (over) over.remove(); else if (!drawer.hidden) closeThing(); else frames.get(document.querySelector('.view.full')?.id)?.toggleFull(false); }
});
main.addEventListener('click', e => { if (!drawer.hidden && !e.target.closest('.hit,button,select,input,a')) closeThing(); });

// ---------------------------------------------------------------- the desk
byId('deskClose').onclick = () => { for (const w of [...windows.values()]) w.close(); };
const grip = byId('grip');
grip.addEventListener('pointerdown', e => {
  grip.setPointerCapture(e.pointerId);
  const move = m => { document.documentElement.style.setProperty('--desk', clamp(innerWidth - m.clientX, 340, innerWidth - 480) + 'px'); deskRoom(); };
  grip.addEventListener('pointermove', move);
  grip.addEventListener('pointerup', () => grip.removeEventListener('pointermove', move), {once: true});
});

// ---------------------------------------------------------------- draw, then check
const alone = () => { // only the asked chapters and views stay, one below the other, each as wide as on the page
  const targets = ALONE.map(id => byId(id) ?? byId('top')), root = document.documentElement;
  root.classList.add('alone'); if (targets.every(t => t.classList.contains('view'))) root.classList.add('pure');
  for (const e of main.children) e.hidden = !targets.some(t => e === t || e.contains(t));
  for (const c of main.querySelectorAll('.chapter')) if (!targets.includes(c)) { for (const e of c.children) e.hidden = !e.classList.contains('views'); for (const v of c.querySelectorAll('.view')) { v.hidden = !targets.includes(v); v.style.gridColumn = '1/' + ({half: 'span 3', third: 'span 2', 'two-thirds': 'span 4'}[frames.get(v.id).v.width] ?? '-1'); } }
  return targets;
};
const better = []; // not broken, but not good either
const inspect = () => { // what a person would call broken, found by measuring
  const found = [];
  for (const f of frames.values()) {
    const name = `${f.v.id} (${f.v.view}${f.v.title ? ': ' + f.v.title : ''})`, box = f.body.getBoundingClientRect(), hints = f.box.closest('[data-auto]') ? [] : better; // nobody can mend what comes by itself
    if (box.height < 24 && !f.body.textContent.trim()) found.push(`${name}: nothing was drawn`);
    if (f.body.scrollWidth > f.body.clientWidth + 2 && !f.body.querySelector('.scroll,.port')) found.push(`${name}: wider than the page by ${f.body.scrollWidth - f.body.clientWidth} px`);
    for (const svg of f.body.querySelectorAll('svg.fits')) { // drawings that promise to keep their labels inside
      const r = svg.getBoundingClientRect();
      const cut = [...svg.querySelectorAll('text')].filter(t => { const b = t.getBoundingClientRect(); return b.width && (b.left < r.left - 2 || b.right > r.right + 2 || b.top < r.top - 3 || b.bottom > r.bottom + 3); }).map(t => t.textContent.slice(0, 30));
      if (cut.length) found.push(`${name}: ${many(cut.length, 'label')} cut off at the edge: ${cut.slice(0, 4).join(', ')}`);
    }
    const dead = [...f.body.querySelectorAll('.hit')].filter(e => getComputedStyle(e).pointerEvents === 'none');
    if (dead.length) found.push(`${name}: ${many(dead.length, 'place')} to click that the mouse can't reach, since something above has "pointer-events: none": ${dead.slice(0, 3).map(e => e.textContent.trim().slice(0, 30)).join(', ')}`);
    for (const img of f.body.querySelectorAll('img')) if (img.complete && !img.naturalWidth) { found.push(`${name}: a picture is broken`); break; }
    for (const port of f.body.querySelectorAll('.port[data-need]')) { // a frame around a bigger drawing
      const [w, t, room, high, k] = port.dataset.need.split(',').map(Number);
      if (w > room + 2) hints.push(`${name}: ${w} px wide, the page shows ${room}. Readers have to drag it: fewer side by side, or split it`);
      if (t > high + 2) hints.push(`${name}: ${t} px high, shown are ${high}. Give it "height": ${Math.ceil(t / 50) * 50}, or show less`);
      if (k < .76) hints.push(`${name}: drawn at ${Math.round(k * 100)}% to fit, so its text is only about ${Math.round(13 * k)} px high: fewer side by side${f.v.view === 'diagram' ? ', "direction": "down", or no "groups"' : ''}`);
    }
    for (const code of f.body.querySelectorAll('.code.told')) { const under = [...code.querySelectorAll('.note')].filter(n => n.offsetTop + n.offsetHeight > code.clientHeight).length; if (under) hints.push(`${name}: ${many(under, 'note')} can only be seen after scrolling: show fewer lines, or make two views of it`); }
    for (const e of f.body.querySelectorAll('[data-cut]')) if (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1) { hints.push(`${name}: a label is cut off: ${e.textContent.slice(0, 40)}`); break; }
    const cards = [...f.body.querySelectorAll('.thing p')], cut = cards.filter(p => p.scrollHeight > p.clientHeight + 2).length;
    if (cut > 1 && cut > cards.length / 4) hints.push(`${name}: ${cut} of ${cards.length} cards cut off their text (a click shows all of it): shorter texts, or "size": "wide"`);
    const parts = [...f.body.querySelectorAll({matrix: 'svg.fits', map: '.ground', diagram: '.ground', field: 'figure'}[f.v.view] ?? 'none')].map(e => e.getBoundingClientRect()), used = parts.length ? Math.max(...parts.map(r => r.right)) - Math.min(...parts.map(r => r.left)) : 0;
    if (used && box.width > 900 && used < box.width * .55) hints.push(`${name}: uses ${Math.round(used / box.width * 100)}% of its width: "width": "half" or "two-thirds", and something beside it`);
  }
  for (const holder of document.querySelectorAll('.views')) for (const line of groupBy([...holder.children].filter(e => e.offsetParent), e => e.offsetTop).values()) for (const box of line.length > 1 ? line : []) {
    const last = [...box.children].filter(e => e.offsetHeight).at(-1), free = Math.round(box.getBoundingClientRect().bottom - last.getBoundingClientRect().bottom - 18), f = frames.get(box.id);
    if (free > 200 && free > box.offsetHeight * .4 && !box.closest('[data-auto]')) better.push(`${box.id} (${f.v.view}${f.v.title ? ': ' + f.v.title : ''}): ${free} px stay empty under it, because the view beside it is taller: put it beside something of its height, or give it the full width`);
  }
  if (document.documentElement.scrollWidth > innerWidth + 1) found.push(`the page scrolls sideways by ${document.documentElement.scrollWidth - innerWidth} px`);
  return found;
};
const jump = () => { // links into the page: #thing=rope opens its card, #code=Shop.cs:40-52 the code, anything else is a chapter or a view
  const hash = decodeURIComponent(location.hash.slice(1)), [, what, rest] = hash.match(/^(thing|code)=([^&]+)/) ?? [];
  if (what === 'thing') openThing(find(rest));
  else if (what === 'code') for (const place of rest.split(',')) { const [, name, a = 1, b = a] = place.match(/^(.+?)(?::(\d+)(?:-(\d+))?)?$/); openCode([Object.keys(D.sources).find(p => p === name || p.endsWith('/' + name)) ?? name, +a, +b]); }
  else if (hash) byId(hash)?.scrollIntoView();
};
addEventListener('hashchange', () => { if (/^#(thing|code)=/.test(location.hash)) jump(); });
addEventListener('error', e => problems.push(e.message));
addEventListener('unhandledrejection', e => problems.push(String(e.reason?.message ?? e.reason)));
(async () => {
  const targets = ALONE && alone(), seen = [...frames.values()].filter(f => !ALONE || f.box.offsetParent);
  let start = performance.now();
  for (const f of seen) { f.draw(); if (performance.now() - start > 40) { await wait(0); start = performance.now(); } }
  await Promise.all(seen.map(f => f.ready));
  if (CHECK) for (const f of seen) if (f.first.cases) { const keys = Object.keys(f.first.cases), home = f.first.dials.map(d => d.now); for (const key of [...keys.filter((_, i) => i % Math.ceil(keys.length / 40) === 0), home.join()]) { f.v = {...f.first, ...f.first.cases[key]}; f.draw(); await f.ready; } }
  await evenRows();
  for (const say of ALONE ? CLICKS : []) { // a picture of a view in another state
    const able = seen.flatMap(f => [...f.box.querySelectorAll('button,summary,label,option,a,[role=button],[tabindex]')]).filter(e => e.getClientRects().length || e.tagName === 'OPTION'), said = e => (e.textContent.trim() || e.title || e.getAttribute('aria-label') || '').toLowerCase();
    const hit = able.find(e => said(e) === say.toLowerCase()) ?? able.find(e => said(e).includes(say.toLowerCase()));
    if (!hit) problems.push(`there is nothing to click with the text "${say}"`);
    else if (hit.tagName === 'OPTION') { hit.selected = true; for (const what of ['input', 'change']) hit.closest('select').dispatchEvent(new Event(what, {bubbles: true})); }
    else hit.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true}));
    await wait(200);
  }
  if (!CHECK && !ALONE) { jump(); if (width_ && /^(thing|code)=/.test(HASH)) scrollTo(0, 0); }
  if (!CHECK && !ALONE) {
    const watch = new IntersectionObserver(() => { // the chapter that is being read is marked in the bar
      const now = [...document.querySelectorAll('.chapter')].filter(c => c.getBoundingClientRect().top < innerHeight * .4).at(-1);
      for (const a of nav.children) a.classList.toggle('now', !!now && a.hash === '#' + encodeURIComponent(now.id) || a.getAttribute('href') === '#' + now?.id);
      const here = nav.querySelector('.now');
      if (here && nav.scrollWidth > nav.clientWidth) nav.scrollLeft = here.offsetLeft - 30;
    }, {threshold: [0, .1, .5, 1], rootMargin: '0px 0px -60% 0px'});
    document.querySelectorAll('.chapter').forEach(c => watch.observe(c));
    return;
  }
  await wait(350);
  const spots = (targets ?? [...frames.values()].map(f => f.box)).filter(e => e.offsetParent).map(e => { const r = e.getBoundingClientRect(); return {id: e.id, title: frames.get(e.id)?.name, top: Math.floor(r.top + scrollY), height: Math.ceil(r.height), left: Math.floor(r.left), width: Math.ceil(r.width)}; });
  const result = {problems: CHECK ? [...problems, ...inspect()] : problems, hints: better, parts: spots, height: Math.ceil(document.documentElement.scrollHeight), theme: document.documentElement.dataset.theme};
  if (CHECK || HASH.includes('&measure')) document.documentElement.innerHTML = `<body><pre id="result">${esc(JSON.stringify(result))}</pre></body>`;
})();
