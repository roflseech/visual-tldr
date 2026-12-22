// "Your routes, and what Hono makes of them": draws what model.js works out. `data` has the examples.
const {h, s, state} = viz
const MONO = 'ui-monospace,"Cascadia Code",Consolas,monospace', PLAIN = 'system-ui,sans-serif'
const PARAM = 'color-mix(in srgb,var(--s3) 26%,var(--surface))', END = 'color-mix(in srgb,var(--s4) 34%,var(--surface))'
const pen = document.createElement('canvas').getContext('2d')
const wide = (text, font) => { pen.font = font; return pen.measureText(text).width }
const say = text => String(text).split(/(`[^`]+`|\*\*[^*]+\*\*)/).filter(Boolean).map(p => p[0] === '`' ? h('code', {}, p.slice(1, -1)) : p.startsWith('**') ? h('b', {}, p.slice(2, -2)) : p)

const load = key => {
  const e = data.examples[key]
  Object.assign(state, {key, routes: e.routes.map(([verb, path, name]) => ({verb, path, name})), method: 'GET', ask: e.ask[0]})
}
if (!state.routes) load(data.start)

root.append(h('style', {}, `
.hr{display:grid;grid-template-columns:minmax(290px,430px) minmax(0,1fr);gap:0 42px;align-items:start}
.hr.slim{grid-template-columns:minmax(0,1fr)}
.hr section{min-width:0;padding:16px 0 18px}
.hr:not(.slim) section:nth-child(n+3){border-top:1px solid var(--line)}
.hr h4{position:relative;font-size:14.5px;margin:0 0 11px}
.hr h4 small{font-weight:400;font-size:13px;color:var(--ink-2)}
.hr h4 i{position:absolute;left:-31px;font-style:normal;font-weight:400;color:var(--ink-2)}
.hr.slim h4 i{display:none}
.hr code,.hr .mono{font:13px/1.5 ${MONO};font-variant-ligatures:none}
.hr p{margin:0;font-size:14px;line-height:1.5;max-width:92ch}
.hr p code{background:var(--chip);border-radius:4px;padding:1px 5px;font-size:12.5px}
.hr .row{display:flex;align-items:center;gap:3px;margin-bottom:5px;font:13px/1.5 ${MONO};color:var(--ink-2)}
.hr input,.hr select{font:13px/1.5 ${MONO};color:var(--ink);background:var(--page);border:1px solid var(--line);border-radius:6px;padding:3px 7px;min-width:0}
.hr select{padding:3px 2px;width:76px;flex:none}
.hr .row input{flex:1}
.hr.tiny .row{gap:1px}
.hr.tiny .app{display:none}
.hr.tiny .row select{width:64px}
.hr .row.bad input{border-color:var(--critical)}
.hr .row b{color:var(--ink);font-weight:400;white-space:nowrap}
.hr .x{width:22px;text-align:center;color:var(--ink-2);border-radius:5px}
.hr .x:hover{background:var(--chip);color:var(--ink)}
.hr .no{flex:none;width:21px;height:21px;border-radius:50%;display:inline-grid;place-items:center;font:600 12px/1 ${PLAIN};background:var(--chip);color:var(--ink);margin-right:5px}
.hr .no.bad{background:var(--critical);color:#fff}
.hr .asks{display:flex;flex-wrap:wrap;gap:5px;margin-top:9px}
.hr .asks button{font:12.5px/1.5 ${MONO};border:1px solid var(--line);border-radius:6px;padding:2px 8px;color:var(--ink-2)}
.hr .asks button:hover{border-color:var(--axis);color:var(--ink)}
.hr .asks button[aria-pressed=true]{border-color:var(--s1);color:var(--ink)}
.hr .who{display:flex;gap:11px;align-items:baseline;margin-bottom:13px}
.hr .who>b{white-space:nowrap;font-size:14px;border-radius:6px;padding:2px 9px;border:1px solid var(--s1)}
.hr .who.other>b{border-color:var(--s2)}
.hr .who.none>b{border-color:var(--critical)}
.hr svg{display:block;max-width:100%;height:auto}
.hr .exp{display:flex;flex-wrap:wrap;align-items:flex-start;row-gap:6px;margin-top:12px;font:15px/1.35 ${MONO};font-variant-ligatures:none}
.hr .exp span{white-space:pre;color:var(--ink-2);border-bottom:2px solid transparent}
.hr .exp .on{color:var(--ink);border-bottom-color:var(--s1)}
.hr .exp .g{display:inline-flex;flex-direction:column;align-items:center;margin:0 1px}
.hr .exp .g>span{border-radius:4px;padding:0 3px;color:var(--ink);border-bottom:0;margin-bottom:2px}
.hr .exp .param>span{background:${PARAM}}
.hr .exp .end>span{background:${END}}
.hr .exp .names{align-items:flex-start;margin-right:10px}
.hr .exp small{font:11.5px/1.35 ${PLAIN};color:var(--ink-2);white-space:nowrap}
.hr .exp .now>small{color:var(--ink);font-weight:600}
.hr .exp .now>span{box-shadow:0 0 0 2px var(--s1)}
.hr .exp .wrong small{color:var(--down);font-weight:600}
.hr .exp .cut{text-decoration:line-through 2px var(--critical);color:var(--down)}
.hr .run{display:flex;flex-wrap:wrap;gap:8px 6px;align-items:stretch;margin-top:12px}
.hr .step{display:flex;gap:4px 10px;align-items:center;border:1px solid var(--line);border-radius:9px;padding:7px 13px 7px 9px;background:var(--page)}
.hr .step .no{margin:0}
.hr .step div{font-size:13px;line-height:1.45}
.hr .step div span{color:var(--ink-2)}
.hr .step .val{color:var(--ink);background:${PARAM};border-radius:4px;padding:1px 6px;margin-left:8px}
.hr .step.answers{border-color:var(--s1);box-shadow:inset 0 0 0 1px var(--s1)}
.hr .step.answers .no{background:var(--s1);color:#fff}
.hr .step.idle{opacity:.5;border-style:dashed}
.hr .step.wrong{border-color:var(--critical);box-shadow:inset 0 0 0 1px var(--critical)}
.hr .to{align-self:center;color:var(--ink-2)}
.hr .differ{border-left:3px solid var(--critical);padding:1px 0 1px 11px;margin-top:13px}
.hr .signs{display:flex;flex-wrap:wrap;gap:3px 20px;color:var(--ink-2);font-size:12.5px;margin-top:9px}
.hr .signs span{display:inline-flex;gap:6px;align-items:center}
.hr .signs code{font-size:12.5px}
`))

const tell = h('p', {class: 'hint', style: {margin: '0 0 4px', fontSize: '14px', maxWidth: '125ch'}})
const left = h('section'), built = h('section'), asked = h('section'), runs = h('section')
root.append(tell, h('div', {class: 'hr' + (viz.width < 860 ? ' slim' : '') + (viz.width < 480 ? ' tiny' : '')}, left, built, asked, runs))
const head = (title, more, result) => h('h4', {}, result && h('i', {'aria-hidden': 'true'}, '→'), title, more && ' ', more && h('small', {}, more))
const no = (n, bad) => h('span', {class: 'no' + (bad ? ' bad' : '')}, n)

// ---------- on the left: what the reader changes ----------

const verbs = ['use', 'get', 'post', 'put', 'delete', 'all']
const picks = h('span', {class: 'pick', role: 'group', style: {flexWrap: 'wrap'}})
viz.tools(picks)
const showPicks = () => picks.replaceChildren(...Object.entries(data.examples).map(([key, e]) =>
  h('button', {'aria-pressed': String(key === state.key), onclick: () => { load(key); showRoutes(); showAsk(); update() }}, e.name)))

const showRoutes = () => {
  const longest = Math.max(0, ...state.routes.map(r => r.name.length)) + 3
  const rows = state.routes.map((r, i) => {
    r.row = h('div', {class: 'row'}, no(i + 1), h('span', {class: 'app'}, 'app.'),
      h('select', {'aria-label': `Method of route ${i + 1}`, onchange: e => { r.verb = e.target.value; edited() }}, verbs.map(v => h('option', {value: v, selected: v === r.verb}, v))),
      '(', h('input', {'aria-label': `Path of route ${i + 1}`, value: r.path, title: r.path, spellcheck: 'false', oninput: e => { r.path = e.target.title = e.target.value; edited() }}), h('b', {style: {minWidth: longest + 'ch'}}, `, ${r.name})`),
      h('button', {class: 'x', 'aria-label': `Remove route ${i + 1}`, title: 'Remove', onclick: () => { state.routes.splice(i, 1); showRoutes(); edited() }}, '×'))
    return r.row
  })
  const add = h('button', {class: 'plain', style: {marginTop: '4px'}, onclick: () => {
    let n = state.routes.length + 1
    while (state.routes.some(r => r.name === `handler${n}`)) n++
    state.routes.push({verb: 'get', path: '/', name: `handler${n}`}); showRoutes(); edited()
    const field = state.routes.at(-1).row.querySelector('input'); field.focus(); field.setSelectionRange(1, 1)
  }}, 'Add a route')
  left.replaceChildren(head('Your routes', 'change them'), ...rows, add)
}

const showAsk = () => {
  const field = h('input', {'aria-label': 'Path of the request', value: state.ask, spellcheck: 'false', oninput: x => { state.ask = x.target.value; mark(); update() }})
  const quick = (data.examples[state.key]?.ask ?? []).map(path => h('button', {onclick: () => { state.ask = field.value = path; mark(); update() }}, path))
  const mark = () => quick.forEach(b => b.setAttribute('aria-pressed', String(b.textContent === state.ask)))
  mark()
  asked.replaceChildren(head('A request comes in', 'change it'),
    h('div', {class: 'row'}, h('select', {'aria-label': 'Method of the request', onchange: x => { state.method = x.target.value; update() }}, ['GET', 'POST', 'PUT', 'DELETE', 'HEAD'].map(m => h('option', {value: m, selected: m === state.method}, m))), field),
    h('div', {class: 'asks'}, quick))
}
const edited = () => { state.key = null; update() }

// the path as Hono reads it from a request: without `?` and `#`, and decoded but for `%25` and signs such as `%2F` (utils/url.ts:108-152)
const decoded = (text, decode) => { try { return decode(text) } catch { return text.replace(/(?:%[0-9A-Fa-f]{2})+/g, m => { try { return decode(m) } catch { return m } }) } }
const full = path => '/' + path.replace(/^\//, '') // Hono puts the base path in front (hono-base.ts:323), so `*` is `/*`
const asPath = text => decoded(full(text.split(/[?#]/)[0]), x => decodeURI(x.replace(/%25/g, '%2525')))
const nameOf = i => state.routes[i].name
const numbers = list => [...new Set(list)].map(i => i + 1)

// ---------- above on the right: what Hono makes of the routes ----------

const why = r => {
  const it = `\`${r.message}\``, other = `\`${r.other}\``
  const what = node => node.key.length === 1 && !node.names ? 'fixed text' : node.names ? 'a parameter' : 'a `*`' // of a node of the tree, and of a piece of a path
  const mine = r.token?.[0] === ':' ? 'a parameter' : r.token === '*' || r.token === '/*' ? 'a `*`' : 'fixed text', theirs = r.beside && what(r.beside)
  return {
    beside: `${it} does not fit beside ${other}: ${mine === theirs ? `at the same place they have ${mine === 'a parameter' ? 'parameters' : 'stars'} of different kinds` : `where one has ${mine}, the other has ${theirs}`}, and an expression goes only one way.`,
    same: `${it} ends exactly where ${other} ends, and an end can belong to one path only.`,
    empty: `The pattern in ${it} may match nothing at all. But an empty group is the sign for “a route ends here”, so a parameter must never be empty.`,
    group: `The pattern in ${it} has brackets of its own. They would upset the count of the groups.`,
    caret: `The pattern in ${it} starts with \`^\`, which can't hold in the middle of an expression.`,
    meta: `The pattern in ${it} is a single sign that can't be told from a fixed character.`,
    afterStar: `In ${it} an optional parameter follows a \`*\`.`,
    proto: `The name \`__proto__\` in ${it} is not allowed.`,
  }[r.why]
}

// both trees in one shape: {text, kind, nodes, end, kids}
const lettersOf = matcher => {
  const fixed = n => n.key.length === 1 && n.varIndex === undefined
  const make = node => {
    const nodes = [node]
    let text = node.key, last = node
    while (fixed(node) && last.index === undefined && Object.keys(last.children).length === 1) { // letters in a row become one word
      const next = Object.values(last.children)[0]
      if (!fixed(next)) break
      text += next.key; nodes.push(next); last = next
    }
    const param = node.varIndex !== undefined
    if (param) text = ':' + [...node.names].join(' :') + (node.key === Model.LABEL ? '' : `{${node.key}}`)
    else if ([Model.LABEL, Model.PREFIXED, Model.ONLY].includes(node.key)) text = '*'
    else if (node.key === Model.TAIL) text = '/*'
    const kids = last.sorted().map(make)
    if (last.index !== undefined) kids.unshift({end: true, node: last, fixed: last.index === -1, path: last.path, kids: []})
    return {text, kind: param ? 'param' : fixed(node) ? 'text' : 'wild', nodes, kids}
  }
  return {kids: matcher.trie.root.sorted().map(make)}
}
const partsOf = (first, method) => {
  const make = node => {
    const kids = Object.values(node.children).map(make), here = node.methods.filter(m => m.method === method || m.method === 'ALL')
    if (here.length) kids.unshift({end: true, node, routes: here.map(m => m.handler), kids: []})
    return {text: '/' + node.key, kind: Array.isArray(node.pattern) ? 'param' : node.pattern ? 'wild' : 'text', nodes: [node], kids}
  }
  return {kids: Object.values(first.children).map(make)}
}

const drawTree = (tree, on, labelOf, room) => {
  const ROW = 36, GAP = 32, HIGH = 26, R = 11.5, WORD = `14px ${MONO}`, SAY = `13px ${PLAIN}`
  let rows = 0, far = 0
  const place = (n, x) => {
    n.x = x
    if (n.end) { n.label = labelOf(n); n.w = n.label.marks.length * (2 * R + 3) - 3; far = Math.max(far, x + n.w + 9 + wide(n.label.text, SAY)) }
    else n.w = n.text === undefined ? 10 : wide(n.text, WORD) + 20
    if (!n.kids.length) { n.y = rows++ * ROW + ROW / 2; far = Math.max(far, x + n.w) }
    n.kids.forEach(k => place(k, x + n.w + (k.end ? 22 : GAP)))
    if (n.kids.length) n.y = n.kids[0].y
  }
  place(tree, 1)
  const lit = n => on.size > 0 && (n.end ? on.has(n.node) && n.label.on : n.nodes ? on.has(n.nodes.at(-1)) : true)
  const lines = [], boxes = []
  const paint = n => {
    for (const k of n.kids) {
      const a = n.x + n.w, b = k.x, mid = a + (b - a) / 2, hot = lit(n) && lit(k)
      lines[hot ? 'push' : 'unshift'](s('path', {d: n.y === k.y ? `M${a} ${n.y}H${b}` : `M${a} ${n.y}C${mid} ${n.y} ${mid} ${k.y} ${b} ${k.y}`, fill: 'none', stroke: hot ? 'var(--s1)' : 'var(--axis)', 'stroke-width': hot ? 2.5 : 1.4, 'stroke-dasharray': k.end && k.fixed && !hot ? '3 3' : null}))
      paint(k)
    }
    const hot = lit(n)
    if (n.end) {
      n.label.marks.forEach((m, i) => { const x = n.x + R + i * (2 * R + 3); boxes.push(
        s('circle', {cx: x, cy: n.y, r: R - .5, fill: n.fixed ? 'var(--surface)' : END, stroke: hot ? 'var(--s1)' : n.fixed ? 'var(--ink-2)' : 'var(--s4)', 'stroke-width': hot ? 2.6 : 1.2, 'stroke-dasharray': n.fixed && !hot ? '3 2.4' : null}),
        s('text', {x, y: n.y + 4.5, 'text-anchor': 'middle', style: {font: `600 13px ${PLAIN}`}, fill: 'var(--ink)'}, m)) })
      boxes.push(s('text', {x: n.x + n.w + 9, y: n.y + 4.6, style: {font: SAY}, fill: hot ? 'var(--ink)' : 'var(--ink-2)'}, n.label.text))
    } else if (n.text === undefined) boxes.push(s('circle', {cx: n.x + 5, cy: n.y, r: 5, fill: hot ? 'var(--s1)' : 'var(--axis)'}))
    else boxes.push(
      s('rect', {x: n.x, y: n.y - HIGH / 2, width: n.w, height: HIGH, rx: n.kind === 'text' ? 5 : HIGH / 2, fill: n.kind === 'param' ? PARAM : 'var(--chip)', stroke: hot ? 'var(--s1)' : 'none', 'stroke-width': 2}),
      s('text', {x: n.x + 10, y: n.y + 4.8, style: {font: WORD, whiteSpace: 'pre', fontVariantLigatures: 'none'}, fill: 'var(--ink)'}, n.text))
  }
  paint(tree)
  const w = far + 6, tall = rows * ROW
  return s('svg', {viewBox: `0 0 ${w} ${tall}`, width: Math.min(w, room), role: 'img', 'aria-label': 'The tree that is made of the routes'}, lines, boxes)
}

// the expression in pieces, in the same order in which Node.write() puts it together; `mark` is what Hono writes for a while
const piecesOf = node => {
  const list = node.sorted().map(c => {
    const rest = piecesOf(c)
    if (!rest) return null
    const own = c.varIndex !== undefined ? [{t: `(${c.key})`, mark: `@${c.varIndex}`, kind: 'param', node: c}]
      : [...(Model.META.has(c.key) ? '\\' : '') + c.key].map(t => ({t, kind: 'text', node: c}))
    return [...own, ...rest]
  }).filter(Boolean)
  if (node.index !== undefined && node.index !== -1) list.unshift([{t: '', mark: `#${node.index}`, kind: 'end', node}])
  if (!list.length) return null
  if (list.length === 1) return list[0]
  const join = t => ({t, kind: 'text', join: true, node})
  return [join('(?:'), ...list.flatMap((l, i) => i ? [join('|'), ...l] : l), join(')')]
}
// Hono looks for its marks in the whole text, so it can also find something that a route brings along. That is cut out too.
const spoil = pieces => {
  let at = 0
  for (const p of pieces) { p.at = at; p.cut = new Set(); at += p.t.length + (p.mark ?? '').length }
  const text = pieces.map(p => p.t + (p.mark ?? '')).join('')
  let any = false
  for (const {0: hit, index} of text.matchAll(/#(\d+)|@(\d+)|\.\*\$/g)) {
    if (pieces.some(p => p.mark === hit && p.at + p.t.length === index)) continue // Hono's own
    any = true
    for (const p of pieces) for (let i = 0; i < p.t.length; i++) if (p.at + i >= index && p.at + i < index + hit.length) p.cut.add(i)
  }
  return any
}
const routeOf = (m, index) => numbers(m.own(Object.keys(m.trie.paths).find(p => m.trie.paths[p][0] === index))).join(', ')
const showExpression = (m, pieces, on, group) => {
  const crossed = p => [...p.t].map((t, i) => p.cut.has(i) ? h('span', {class: 'cut'}, t) : t)
  const out = [h('span', {class: 'g names'}, h('span', {}, ' '), h('small', {}, 'group')), h('span', {class: on.size ? 'on' : ''}, '^')]
  let n = 0, run = null
  for (const p of pieces) {
    if (p.kind === 'text') {
      const cls = p.cut.size ? 'cut' : on.has(p.node) && !p.join ? 'on' : ''
      if (!run || run.className !== cls) out.push(run = h('span', {class: cls}))
      run.textContent += p.t
      continue
    }
    run = null
    n++
    const end = p.kind === 'end', now = m.ends[n], wrong = end ? now !== p.node.index : m.params[p.node.varIndex] !== n
    const text = !end ? `${n}: ${[...p.node.names].join(', ')}` : now === undefined ? `${n}: no route` : `${n}: route ${routeOf(m, now)}`
    out.push(h('span', {class: `g ${p.kind}${n === group ? ' now' : ''}${wrong ? ' wrong' : ''}`}, h('span', {}, end ? '$()' : crossed(p)), h('small', {}, text)))
  }
  return h('div', {class: 'exp'}, out)
}

// ---------- below on the right: what the request finds ----------

const showRun = (made, method, path, spoiled, miscounted) => {
  const out = [head('What it finds, and what runs', 'for every request', true)]
  if (!made.name) return [...out, h('p', {}, say('Nothing. Every request fails with “Fatal error”, whatever its path.'))]
  const f = Model.find(made, method, path), it = `\`${path}\``
  const none = 'so the answer is **404 Not Found**.'
  out.push(h('p', {}, say(
    f.how === 'fixed' ? `${it} stands in the table of fixed paths, so the expression is not needed. The list for it is ready:`
    : f.how === 'nothing' ? `${it} is not in the table, ${f.matcher.ends.length ? 'and the expression does not match it' : 'and there is no expression'}. The list is empty, ${none}`
    : f.how === 'walk' ? `The tree is walked part by part: ${path.split('/').slice(1).map(p => `\`${p || '(empty)'}\``).join(', then ')}. ${f.list.length ? 'What fits the whole path is collected, and sorted into your order:' : `No route fits the whole path, ${none}`}`
    : f.broken ? `The expression ends at group ${f.group}, but by Hono's count no route ends there. There is no list, and the request fails with a TypeError.`
    : `${it} is not in the table, so the expression runs, once. Its first empty group is number **${f.group}**, ${miscounted ? `the end of route ${miscounted[0]}. But by Hono's count that is route ${miscounted[1]}, so the wrong list runs:` : 'and the list for that end is ready:'}`)))
  const valuesOf = x => { // `id = "42"`, in the order of the path
    const at = k => full(state.routes[x.route].path).search(new RegExp(`:${k.replace(/\W/g, '\\$&')}(?!\\w)`))
    return Object.entries(x.params).sort((a, b) => at(a[0]) - at(b[0])).map(([k, v]) => `${k} = ${v === undefined ? 'undefined' : JSON.stringify(decoded(v, decodeURIComponent))}`)
  }
  const plain = list => JSON.stringify(list.map(x => [x.route, Object.entries(x.params).sort()]))
  const other = made.name === 'RegExpRouter' ? Model.find({router: made.other}, method, path) : f
  let done = false
  const steps = f.list.map((x, i) => {
    const r = state.routes[x.route], passes = r.verb === 'use', idle = done, stray = spoiled && !other.list.some(o => o.route === x.route)
    if (!passes) done = true
    const kind = idle ? ' idle' : stray ? ' wrong' : passes ? '' : ' answers'
    const params = valuesOf(x).map(text => h('code', {class: 'val'}, text))
    return [i > 0 && h('span', {class: 'to'}, '→'), h('div', {class: 'step' + kind}, no(x.route + 1), h('div', {}, h('code', {}, r.name), params, h('br'), h('span', {}, idle ? 'not reached' : passes ? 'calls next()' : 'answers')))]
  })
  if (steps.length && !done) steps.push([h('span', {class: 'to'}, '→'), h('div', {class: 'step'}, h('div', {}, 'nobody answers', h('br'), h('span', {}, '404 Not Found')))])
  if (steps.length) out.push(h('div', {class: 'run'}, steps))
  if (f.broken || plain(other.list) !== plain(f.list)) out.push(h('p', {class: 'differ'}, say(`The two routers disagree here. TrieRouter would find ${other.list.map(x => `\`${nameOf(x.route)}\`` + valuesOf(x).map((v, i) => `${i ? ', ' : ' with '}\`${v}\``).join('')).join(', then ') || 'nothing'}.`)))
  return out
}

// ---------- everything again after each change ----------

const update = () => {
  showPicks()
  tell.replaceChildren(...say(data.examples[state.key]?.say ?? data.own))
  const routes = state.routes.map(r => [r.verb === 'use' || r.verb === 'all' ? 'ALL' : r.verb.toUpperCase(), full(r.path)])
  const path = asPath(state.ask), method = state.method === 'HEAD' ? 'GET' : state.method // hono-base.ts:348-355
  const top = head('What Hono makes of them', 'once, at the first request', true)
  const wideOpen = state.routes.find(r => (r.path.match(/\{.+\}/)?.[0].match(/\\.|\[(?:\\.|[^\]])*\]|[./]/g) ?? []).some(sign => { try { return new RegExp(`^${sign}$`).test('/') } catch { return false } }))
  const blame = bad => state.routes.forEach((r, i) => { r.row.classList.toggle('bad', i === bad); r.row.querySelector('.no').classList.toggle('bad', i === bad) })
  let made
  if (wideOpen) {
    blame(state.routes.indexOf(wideOpen))
    built.replaceChildren(top, h('p', {}, say(`This page does not repeat patterns that may contain a \`/\`, as in \`${wideOpen.path}\`.`)))
    runs.replaceChildren(head('What it finds, and what runs', 'for every request', true), h('p', {}, 'Not shown for such a pattern.'))
    return
  }
  try { made = Model.decide(routes) } catch (e) {
    blame(e.route)
    built.replaceChildren(top, h('p', {class: 'differ'}, say(`A pattern is not a valid regular expression, so every request fails: ${e.message}`)))
    runs.replaceChildren(head('What it finds, and what runs', 'for every request', true), h('p', {}, 'Nothing.'))
    return
  }
  blame(made.refused?.route)
  const room = Math.max(280, built.clientWidth)
  const who = (kind, name, id, text) => h('div', {class: 'who ' + kind}, viz.press(h('b', {title: 'More about this router'}, name), () => viz.openThing(id)), h('p', {}, say(text)))
  let spoiled = false, miscounted = null
  if (!made.name) built.replaceChildren(top, who('none', 'No router', 'smart', `${why(made.refused)} No router takes such a path, and nothing says so before the first request.`))
  else if (made.name === 'TrieRouter') {
    const f = made.router.match(method, path), found = new Set(f.result[0].map(x => x[0]))
    built.replaceChildren(top, who('other', 'TrieRouter', 'trie', `takes the whole app, because RegExpRouter refuses. ${why(made.refused)}`),
      drawTree(partsOf(made.router.root, method), new Set(f.walked), n => ({marks: numbers(n.routes), text: n.routes.map(nameOf).join(', '), on: n.routes.some(i => found.has(i))}), room),
      h('div', {class: 'signs'}, h('span', {}, 'One tree of path parts. No lists are made: every request walks through it anew, along the marked parts.')))
  } else {
    made.other = new Model.TrieRouter(); routes.forEach(([m, p], i) => made.other.add(m, p, i))
    const f = made.router.match(method, path), m = f.matcher, on = new Set()
    m.own = p => made.router.handlers[made.router.matchers[method] ? method : 'ALL'].filter(x => x[1] === p).map(x => x[0])
    const listOf = n => (n.fixed ? m.fixed[n.path][0] : m.lists[m.ends.indexOf(m.trie.paths[n.path][0])] ?? []).map(x => nameOf(x[0]))
    const pieces = piecesOf(m.trie.root), some = Object.keys(m.trie.paths).length > 0, runsNow = f.how === 'expression'
    const end = f.how === 'fixed' ? m.trie.paths[path][2].reduce((n, k) => n.children[k], m.trie.root) : runsNow ? pieces.filter(p => p.mark)[f.group - 1].node : null
    for (let n = end; n?.up; n = n.up) on.add(n)
    spoiled = !!pieces && spoil(pieces)
    if (runsNow && f.result[0] && end.index !== m.ends[f.group]) miscounted = [end.index, m.ends[f.group]].map(i => routeOf(m, i))
    const which = made.router.matchers[method] ? `\`${method}\`` : `methods without a route of their own, like \`${method}\`,`
    const has = !state.routes.length ? 'has nothing to do yet. Add a route.' : !some ? `takes them all, but for ${which} there is no route.`
      : `takes them all. For ${which} it has this tree and ${pieces ? 'one expression' : 'needs no expression, because every path is fixed'}:`
    const dot = (fill, stroke, dash) => s('svg', {width: 16, height: 16}, s('circle', {cx: 8, cy: 8, r: 6.5, fill, stroke, 'stroke-width': 1.2, 'stroke-dasharray': dash}))
    built.replaceChildren(...[top, who('', 'RegExpRouter', 'regexp', has),
      some ? drawTree(lettersOf(m), on, n => ({marks: numbers(m.own(n.path)), text: `runs ${listOf(n).join(', ')}`, on: n.node === end}), room) : null,
      pieces && showExpression(m, pieces, runsNow ? on : new Set(), runsNow ? f.group : 0),
      some && h('div', {class: 'signs'}, pieces && h('span', {}, dot(END, 'var(--s4)'), 'ends in the expression, at a ', h('code', {}, '$()')),
        Object.keys(m.fixed).length > 0 && h('span', {}, dot('var(--surface)', 'var(--ink-2)', '3 2.4'), pieces ? 'fixed path, kept in a table instead' : 'fixed path, kept in a table'))].filter(Boolean))
  }
  runs.replaceChildren(...showRun(made, method, path, spoiled, miscounted))
}

showRoutes()
showAsk()
update()
