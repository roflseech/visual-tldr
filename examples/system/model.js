// What Hono does with a list of routes, repeated step by step for this page.
// Written after src/router of honojs/hono at commit 602ee77 (5.0.5). Hono itself does not run here.
const Model = (() => {
  const LABEL = '[^/]+', ONLY = '[^]*', PREFIXED = '[^/]*', TAIL = '(?:|/[^]*)' // reg-exp-router/node.ts:3-7
  const META = new Set('.\\+*[^]$()')
  const bare = () => Object.create(null)

  // UnsupportedPathError, with the reason in words
  class Refused extends Error {
    constructor(path, why, more) { super(path); Object.assign(this, {path, why}, more) }
  }

  // router/utils.ts: `/animals/:type?` stands for two routes
  const spread = path => {
    if (!path.endsWith('?') || !path.includes(':')) return [path]
    const out = []
    let base = ''
    for (const part of path.split('/')) {
      if (!part) continue
      if (part.includes(':') && part.endsWith('?')) {
        if (base.endsWith('*')) throw new Refused(path, 'afterStar')
        out.push(!out.length && !base ? '/' : base)
        out.push(base += '/' + part.slice(0, -1))
      } else base += '/' + part
    }
    return [...new Set(out)]
  }
  const checkName = path => { if (/\/:__proto__(?!\w)/.test(path)) throw new Refused(path, 'proto') }

  // ---------- RegExpRouter: a tree of characters, from which one expression is written ----------

  class Node {
    constructor(key, by, up) { Object.assign(this, {key, by, up, children: bare(), index: undefined, varIndex: undefined}) }

    insert(tokens, index, params, context, keys, path) {
      let node = this
      tokens.forEach((token, i) => {
        const pattern = token.length === 1
          ? token !== '*' ? null
            : i === tokens.length - 1 ? ['', '', ONLY]
            : tokens[i + 1][0] !== '/' ? null
            : tokens[i - 1] === '/' ? ['', '', LABEL] : ['', '', PREFIXED]
          : token === '/*' ? ['', '', TAIL] : token.match(/^:([^{}]+)(?:\{(.+)\})?$/)
        let next
        if (pattern) {
          const name = pattern[1]
          let key = pattern[2] || LABEL
          if (name && pattern[2]) {
            if (key.startsWith('^')) throw new Refused(path, 'caret', {token})
            if (new RegExp(key).test('')) throw new Refused(path, 'empty', {token})
            key = key.replace(/^\((?!\?)(?=[^)]+\)$)/, '(?:')
            if (/\((?!\?:)/.test(key)) throw new Refused(path, 'group', {token})
            if (key.length === 1 && META.has(key)) throw new Refused(path, 'meta', {token})
          }
          keys.push(key)
          next = node.children[key]
          if (!next) {
            if (key !== ONLY && (key !== TAIL || node.children[PREFIXED])) {
              for (const k in node.children) {
                if ((key.length > 1 || k.length > 1) && k !== ONLY && (k !== TAIL || key === PREFIXED)) {
                  throw new Refused(path, 'beside', {token, other: node.children[k].by, beside: node.children[k]})
                }
              }
            }
            next = node.children[key] = new Node(key, path, node)
          }
          if (name !== '') {
            next.varIndex ??= context.varIndex++
            ;(next.names ??= new Set()).add(name)
            params.push([name, next.varIndex])
          }
        } else {
          keys.push(token)
          next = node.children[token]
          if (!next) {
            for (const k in node.children) {
              if (k.length > 1 && k !== ONLY && k !== TAIL) throw new Refused(path, 'beside', {token, other: node.children[k].by, beside: node.children[k]})
            }
            next = node.children[token] = new Node(token, path, node)
          }
        }
        node = next
      })
      if (node.index !== undefined) throw new Refused(path, 'same', {other: node.path})
      node.index = index
      node.path = path
    }

    sorted() { return Object.keys(this.children).sort(compareKey).map(k => this.children[k]) }

    // the expression as text, still with #handler and @parameter in it
    write() {
      const list = this.sorted().map(c => {
        const rest = c.write()
        return rest === '' ? '' : (c.varIndex !== undefined ? `(${c.key})@${c.varIndex}` : META.has(c.key) ? `\\${c.key}` : c.key) + rest
      }).filter(Boolean)
      if (this.index !== undefined && this.index !== -1) list.unshift(`#${this.index}`)
      return list.length < 2 ? list[0] ?? '' : `(?:${list.join('|')})`
    }
  }

  // literal, then a pattern of its own, then a plain parameter, then a wildcard
  const compareKey = (a, b) => {
    if (a.length === 1) return b.length === 1 ? (a < b ? -1 : 1) : -1
    if (b.length === 1) return 1
    if (a === ONLY || a === TAIL) return b === ONLY ? -1 : 1
    if (b === ONLY || b === TAIL) return -1
    if (a === LABEL) return 1
    if (b === LABEL) return -1
    return a.length === b.length ? (a < b ? -1 : 1) : b.length - a.length
  }

  class Trie {
    constructor() { Object.assign(this, {context: {varIndex: 0}, root: new Node(''), next: 0, paths: bare()}) }

    insert(path) {
      const keys = [], params = []
      if (!/\*|\/:/.test(path)) {
        this.root.insert(path.split(''), -1, params, this.context, keys, path)
        this.paths[path] = [-1, [], keys]
        return
      }
      const groups = []
      let marked = path
      for (let again = true; again;) {
        again = false
        marked = marked.replace(/\{(?:\{[\d,]+\}|[^}])+\}/g, m => {
          again = true
          groups.push([`@\\${groups.length}`, m])
          return groups.at(-1)[0]
        })
      }
      const tokens = marked.match(/(?::[^/]+)|(?:\/\*$)|./gs) || []
      for (let i = groups.length - 1; i >= 0; i--) {
        const j = tokens.findLastIndex(t => t.includes(groups[i][0]))
        if (j >= 0) tokens[j] = tokens[j].replace(groups[i][0], groups[i][1])
      }
      this.root.insert(tokens, this.next, params, this.context, keys, path)
      this.paths[path] = [this.next++, params, keys]
    }

    build() {
      const text = this.root.write()
      if (text === '') return {source: '^$', regexp: /^$/, ends: [], params: []}
      let group = 0
      const ends = [], params = []
      const source = '^' + text.replace(/#(\d+)|@(\d+)|\.\*\$/g, (_, end, param) => {
        if (end !== undefined) { ends[++group] = Number(end); return '$()' }
        if (param !== undefined) params[Number(param)] = ++group
        return ''
      })
      return {source, regexp: new RegExp(source), ends, params}
    }
  }

  const endsWithWildcard = keys => keys.at(-1) === ONLY || keys.at(-1) === TAIL
  // whether everything `target` can match also matches `wildcard`
  const covers = (wildcard, target) => {
    const last = wildcard.length - 1
    for (let i = 0; i < last; i++) {
      if (wildcard[i] !== target[i]) return i === last - 1 && wildcard[i] === PREFIXED && target.length === i
    }
    return wildcard[last] === ONLY || target.length === last || target[last] === '/'
  }

  class RegExpRouter {
    constructor() { this.handlers = {ALL: []}; this.tries = {ALL: new Trie()} }

    add(method, path, handler) {
      checkName(path)
      const {handlers, tries} = this
      if (!handlers[method]) {
        tries[method] = new Trie()
        handlers[method] = [...handlers.ALL]
        for (const p in tries.ALL.paths) tries[method].insert(p)
      }
      if (path === '/*') path = '*'
      for (const p of spread(path)) {
        for (const m of method === 'ALL' ? Object.keys(handlers) : [method]) {
          if (!tries[m].paths[p]) tries[m].insert(p)
          handlers[m].push([handler, p])
        }
      }
    }

    build() {
      this.matchers = bare()
      for (const method in this.handlers) this.matchers[method] = this.matcher(method)
      return this
    }

    matcher(method) {
      const handlers = this.handlers[method], trie = this.tries[method], made = trie.build()
      const own = bare(), fixed = bare(), lists = []
      const entries = handlers.map(([h, p], i) => {
        (own[p] ??= []).push(i)
        return [h, trie.paths[p][1].reduceRight((map, [key, v]) => { map[key] = made.params[v]; return map }, bare())]
      })
      const wildcards = Object.keys(own).filter(p => endsWithWildcard(trie.paths[p][2]))
      for (const path in trie.paths) {
        const [index, , keys] = trie.paths[path]
        const all = [...own[path]]
        for (const p of wildcards) if (p !== path && covers(trie.paths[p][2], keys)) all.push(...own[p])
        const data = all.sort((a, b) => a - b).map(i => entries[i])
        if (index === -1) {
          const last = Math.max(-1, ...data.flatMap(([, map]) => Object.values(map)))
          fixed[path] = [data, last === -1 ? [] : path.match(made.regexp).slice(0, last + 1)]
        } else lists[index] = data
      }
      return {...made, trie, fixed, lists: made.ends.map(i => lists[i])}
    }

    // what a request finds: `how` is fixed, expression or nothing
    match(method, path) {
      if (!this.matchers) this.build()
      const m = this.matchers[method] || this.matchers.ALL
      if (m.fixed[path]) return {how: 'fixed', matcher: m, result: m.fixed[path]}
      const match = path.match(m.regexp)
      if (!match) return {how: 'nothing', matcher: m, result: [[], []]}
      const group = match.indexOf('', 1)
      return {how: 'expression', matcher: m, group, match, result: [m.lists[group], match]}
    }
  }

  // ---------- TrieRouter: a tree of path parts that is walked again for every request ----------

  const splitPath = path => { const parts = path.split('/'); if (parts[0] === '') parts.shift(); return parts }
  const splitRoute = route => {
    const groups = []
    const parts = splitPath(route.replace(/\{(?:\{[\d,]+\}|[^}])+\}/g, (m, at) => { groups.push([`@${at}`, m]); return `@${at}` }))
    for (let i = groups.length - 1; i >= 0; i--) {
      const j = parts.findLastIndex(p => p.includes(groups[i][0]))
      if (j >= 0) parts[j] = parts[j].replace(groups[i][0], groups[i][1])
    }
    return parts
  }
  const patternOf = (label, next) => { // utils/url.ts:51-80
    if (label === '*') return '*'
    const m = label.match(/^:([^{}]+)(?:\{(.+)\})?$/)
    if (!m) return null
    if (!m[2]) return [label, m[1], true]
    if (next === '') return [`${label}#${next}`, m[1], new RegExp(`^(?:${m[2]})(?=/$)`)]
    if (next && next[0] !== ':' && next[0] !== '*') return [`${label}#${next}`, m[1], new RegExp(`^(?:${m[2]})(?=/${next})`)]
    return [label, m[1], new RegExp(`^(?:${m[2]})$`)]
  }

  class PartNode {
    constructor(key = '') { Object.assign(this, {key, methods: [], children: bare(), patterns: [], pattern: undefined, params: null}) }
  }

  class TrieRouter {
    constructor() { this.root = new PartNode(); this.order = 0 }

    add(method, path, handler) {
      checkName(path)
      for (const route of spread(path)) {
        let node = this.root
        const parts = splitRoute(route), names = new Set()
        parts.forEach((p, i) => {
          const pattern = patternOf(p, parts[i + 1]) || (p && p.indexOf('*') === p.length - 1 ? p : null)
          const isParam = Array.isArray(pattern), key = isParam ? pattern[0] : pattern || p
          const child = node.children[key] ||= new PartNode(p)
          if (pattern && !child.pattern) { child.pattern = pattern; node.patterns.push(child) }
          node = child
          if (isParam) names.add(pattern[1])
        })
        node.methods.push({method, handler, names: [...names], score: ++this.order})
      }
    }

    match(method, path) {
      const found = []
      const take = (node, nodeParams, params) => {
        for (const m of node.methods) {
          if (m.method !== method && m.method !== 'ALL') continue
          const values = bare()
          m.names.forEach((key, i) => { values[key] = params?.[key] && !i ? params[key] : nodeParams?.[key] ?? params?.[key] })
          m.params = values // the same object again, if a route is reached in two ways
          found.push(m)
        }
      }
      const star = (node, ...rest) => { walked.push(node.children['*']); take(node.children['*'], ...rest) } // `/a/*` also takes `/a`
      const parts = splitPath(path), queue = [], starts = []
      parts.reduce((at, p, i) => { starts[i] = at; return at + p.length + 1 }, path[0] === '/' ? 1 : 0)
      this.root.params = null
      let nodes = [this.root]
      const walked = []
      parts.forEach((part, i) => {
        const last = i === parts.length - 1, next = []
        for (const node of nodes) {
          const child = node.children[part]
          if (child && child.pattern === undefined) {
            child.params = node.params
            walked.push(child)
            if (last) {
              if (child.children['*']) star(child, node.params)
              take(child, node.params)
            } else next.push(child)
          }
          for (const child of node.patterns) {
            const pattern = child.pattern, params = {...node.params}
            if (typeof pattern === 'string') {
              if (pattern === '*' || part.startsWith(pattern.slice(0, -1))) {
                walked.push(child)
                take(child, node.params)
                if (pattern !== '*' || part !== '') {
                  if (last && child.children['*']) star(child, node.params)
                  child.params = params
                  next.push(child)
                }
              }
              continue
            }
            const [, name, matcher] = pattern
            if (!part && matcher === true) continue
            if (matcher !== true) {
              const rest = path.slice(starts[i]), m = matcher.exec(rest)
              if (m) {
                walked.push(child)
                if (!Object.hasOwn(params, name)) params[name] = m[0]
                take(child, node.params, params)
                if (m[0].length === rest.length && child.children['*']) star(child, node.params, params)
                if (Object.keys(child.children).length) {
                  child.params = params
                  ;(queue[(m[0].match(/\//g) || []).length] ||= []).push(child)
                }
                continue
              }
            }
            if (matcher === true || matcher.test(part)) {
              walked.push(child)
              if (!Object.hasOwn(params, name)) params[name] = part
              if (last) {
                take(child, params, node.params)
                if (child.children['*']) star(child, params, node.params)
              } else {
                child.params = params
                next.push(child)
              }
            }
          }
        }
        const more = queue.shift()
        nodes = more ? next.concat(more) : next
      })
      found.sort((a, b) => a.score - b.score)
      return {how: 'walk', walked, result: [found.map(({handler, params}) => [handler, params])]}
    }
  }

  // ---------- SmartRouter: the first router that takes every route gets the whole app ----------

  const decide = routes => {
    let refused
    for (const make of [RegExpRouter, TrieRouter]) {
      const router = new make()
      try {
        routes.forEach(([method, path], i) => { try { router.add(method, path, i) } catch (e) { throw Object.assign(e, {route: i}) } })
        return {name: make.name, router: router.build?.() ?? router, refused}
      } catch (e) {
        if (!(e instanceof Refused)) throw e
        refused = e
      }
    }
    return {name: null, refused}
  }

  // the list for a request: [{route, params}], in the order in which the routes were written
  const find = (made, method, path) => {
    const out = made.router.match(method === 'HEAD' ? 'GET' : method, path)
    const [list, stash] = out.result
    return {...out, broken: !list, list: (list || []).map(([route, map]) => ({
      route, params: Object.assign(bare(), stash ? Object.fromEntries(Object.entries(map).map(([k, at]) => [k, stash[at]])) : map),
    }))}
  }

  return {LABEL, ONLY, PREFIXED, TAIL, META, Refused, RegExpRouter, TrieRouter, decide, find, spread}
})()
