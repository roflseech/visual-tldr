// A drawing of its own: gets the element to draw into, the data given in the report, and the page's helpers.
const {h, s, slot} = viz;
root.append(h('div', {style: {display: 'flex', gap: 24}}, data.map((d, i) => s('svg', {width: 110, height: 110, viewBox: '0 0 110 110'},
  s('circle', {cx: 55, cy: 55, r: 44, fill: 'none', stroke: 'var(--none)', 'stroke-width': 10}),
  s('circle', {cx: 55, cy: 55, r: 44, fill: 'none', stroke: slot(i + 1), 'stroke-width': 10, pathLength: 100, 'stroke-dasharray': `${d.done} 100`, transform: 'rotate(-90 55 55)'}),
  s('text', {x: 55, y: 53, 'text-anchor': 'middle', class: 'strong'}, d.done + '%'), s('text', {x: 55, y: 70, 'text-anchor': 'middle', class: 'dim'}, d.name)))));
