// Do both routers find the same? Gives random routes and requests to the two routers of model.js and compares what they return.
//   node compare.js [rounds] [seed]
// The routes are made of fixed words, `:id`, `*` and simple patterns. The same rounds, with Hono's own two routers in place of model.js, gave the same numbers.
const fs = require('fs'), path = require('path')
const Model = new Function(fs.readFileSync(path.join(__dirname, 'model.js'), 'utf8') + '\nreturn Model')()
const rounds = +(process.argv[2] || 200000)
let seed = +(process.argv[3] || 1)
const random = n => { // mulberry32
  seed = (seed + 0x6D2B79F5) | 0
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
  return Math.floor(((t ^ (t >>> 14)) >>> 0) / 4294967296 * n)
}
const pick = list => list[random(list.length)]
const PARTS = ['a', 'ab', 'b', 'x', '1', 'x*', 'a*', '*', ':p', ':q', ':n{[0-9]+}', ':w{[a-z]+}'], ASKED = ['a', 'ab', 'b', 'x', 'xy', '1', '12', '']
const route = () => {
  if (random(12) === 0) return '*'
  let r = '/' + Array.from({length: 1 + random(3)}, () => pick(PARTS)).join('/')
  if (random(6) === 0) r += '/*'
  return random(12) === 0 && /:[^/]*$/.test(r) ? r + '?' : r
}
const plain = found => JSON.stringify(found.list.map(x => [x.route, Object.entries(x.params).filter(p => p[1] !== undefined).sort()]))

const sets = new Set(), differ = new Set()
let requests = 0, found = 0, refused = 0
for (let i = 0; i < rounds; i++) {
  const routes = Array.from({length: 1 + random(4)}, () => [pick(['GET', 'GET', 'GET', 'ALL', 'POST']), route()]), key = routes.join(' | ')
  const made = Model.decide(routes)
  if (made.name !== 'RegExpRouter') { refused++; continue } // only TrieRouter takes them, so there is nothing to compare
  const trie = new Model.TrieRouter()
  routes.forEach(([method, p], n) => trie.add(method, p, n))
  sets.add(key)
  for (let k = 0; k < 6; k++) {
    const asked = '/' + Array.from({length: 1 + random(4)}, () => pick(ASKED)).join('/'), method = pick(['GET', 'GET', 'POST', 'PUT'])
    const one = Model.find(made, method, asked), other = Model.find({router: trie}, method, asked)
    requests++
    if (other.list.length) found++
    if (one.broken || plain(one) !== plain(other)) { if (!differ.has(key)) console.log(`${key}: ${method} ${asked}: ${plain(one)}, but ${plain(other)}`); differ.add(key) }
  }
}
console.log({rounds, refused, 'sets of routes': sets.size, requests, 'requests that find something': found, 'sets that differ': differ.size})
