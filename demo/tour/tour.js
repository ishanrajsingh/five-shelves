import { $, el, call, day, lines, table } from '/static/common.js'

const data = await call('/api/demo').catch(() => {
  $('#step').replaceChildren(el('p', { textContent: 'The demo is waking up. ' }), el('button', { className: 'main', textContent: 'Try again', onclick: () => location.reload() }))
  $('#move').hidden = true
  throw new Error('no data')
})
const state = { step: 0, shop: data.shops[0].id, day: data.last, picked: new Set(), looked: false, week: 0, reveal: false, turn: 0 }
const found = (empty) => el('span', { className: 'found ' + (empty ? 'empty' : 'full'), textContent: empty ? '✕ Empty' : '✓ Not empty' })
const total = (list) => list.filter((s) => s.empty).length
const p = (text, className = '') => el('p', { textContent: text, className })
const shopName = () => data.shops.find((s) => s.id === state.shop).name
const average = (v) => Math.round(v.reduce((a, b) => a + b) / v.length)
const later = [average(data.ours.slice(3)), average(data.rule.slice(3))]

const shelfList = (list, reveal) => el('ul', { className: 'shelves' }, ...list.map((s) => el('li', { className: 'shelf' }, el('h3', { textContent: s.item }), el('p', { textContent: s.reason }), ...(reveal ? [found(s.empty)] : []))))
const chooser = (id, text, options, value, change) => el('span', { className: 'row' }, el('label', { htmlFor: id, textContent: text }), el('select', { id, onchange: (e) => change(e.target.value) }, ...options.map(([v, t]) => el('option', { value: v, textContent: t, selected: String(v) === String(value) }))))

const steps = [
  ['The problem', async () => [
    el('h1', { textContent: 'The computer says 12 in stock. The shelf is empty.' }),
    p('An item gets stolen, damaged or put in the wrong place. Nobody tells the computer.'),
    el('div', { className: 'pair' },
      el('div', {}, el('h2', { textContent: 'What the computer sees' }), el('div', { className: 'count', textContent: '12 in stock' }), p('No need to order more.', 'soft')),
      el('div', {}, el('h2', { textContent: 'What the shopper sees' }), el('div', { className: 'board', role: 'img', ariaLabel: 'Two empty shelves' }, el('i'), el('i')), p('They leave without it.', 'soft'))),
    p('So nobody orders more, and the shelf stays empty until a person happens to look.')]],

  ['Your turn', async () => {
    const list = await call('/api/demo/twelve?shop=' + state.shop), out = el('p', { className: 'answer', role: 'status' })
    const look = el('button', { className: 'main', textContent: 'Look at the shelves' })
    const cards = list.map((s, i) => {
      const b = el('button', { ariaPressed: String(state.picked.has(i)) }, el('b', { textContent: s.item }), el('span', { textContent: s.reason }))
      b.onclick = () => { state.picked.has(i) ? state.picked.delete(i) : state.picked.size < 5 && state.picked.add(i); draw() }
      return b
    })
    const draw = () => {
      cards.forEach((b, i) => {
        b.ariaPressed = String(state.picked.has(i)); b.disabled = state.looked
        if (state.looked && !b.querySelector('.found')) b.append(found(list[i].empty))
      })
      look.hidden = state.looked; look.disabled = state.picked.size < 5
      const mine = [...state.picked].filter((i) => list[i].empty).length
      out.textContent = state.looked ? `You found ${mine}. ${total(list)} of the 12 were really empty.` : `${state.picked.size} of 5 chosen`
    }
    look.onclick = () => { state.looked = true; draw() }
    draw()
    return [el('h1', { textContent: 'You have time to check 5 shelves. Which ones?' }),
      p(`You work at the ${shopName()} shop. It is 3 pm. All you know is what has sold. Tap the 5 shelves you think are empty.`),
      out, look, el('ul', { className: 'shelves twelve' }, ...cards.map((c) => el('li', {}, c)))]
  }],

  ['The usual rule', async () => {
    const list = (await call(`/api/demo/lists?shop=${state.shop}&day=${data.first}`)).rule
    const box = el('div', {}, shelfList(list, false)), out = el('p', { className: 'answer', role: 'status' }), look = el('button', { className: 'main', textContent: 'Look at the shelves' })
    look.onclick = () => { box.replaceChildren(shelfList(list, true)); look.hidden = true; out.textContent = `${total(list)} of 5 were empty. Across all ten shops over seven weeks, this rule finds ${average(data.rule)} in every 100.` }
    return [el('h1', { textContent: 'Most tools use one rule: “it should have sold by now”' }),
      p('They compare today with a normal day, and list the items that have missed the most sales. Here are its five for the same shop and day.'), look, out, box,
      p('The rule never finds out if it was right, so it makes the same mistakes tomorrow.')]
  }],

  ['Let it learn', async () => {
    const chart = el('div', { className: 'chart' }), labels = data.ours.map((_, i) => 'Week ' + (i + 1)), out = el('p', { className: 'answer', role: 'status' })
    const play = el('button', { className: 'main', textContent: 'Play seven weeks' })
    const draw = () => {
      lines(chart, labels, [{ name: 'Five Shelves', kind: 'ours', values: data.ours }, { name: 'Usual rule', kind: 'rule', values: data.rule }], state.week)
      const w = state.week - 1
      out.textContent = w < 0 ? '' : w < data.ours.length - 1 ? `Week ${w + 1}: Five Shelves ${data.ours[w]}, usual rule ${data.rule[w]}` : `From week 4 on, Five Shelves finds ${later[0]} in every 100 checks. The rule finds ${later[1]}.`
    }
    play.onclick = () => {
      play.disabled = true; state.week = 0
      const tick = () => { state.week++; draw(); if (state.week < data.ours.length && chart.isConnected) setTimeout(tick, 700); else play.disabled = false }
      tick()
    }
    requestAnimationFrame(draw)
    return [el('h1', { textContent: 'Five Shelves learns every day' }),
      p('It has two teachers. The evening: if a shelf sells again after 3 pm, it was not empty. That is free, and it starts before anyone has checked a shelf.'),
      p('The staff: they tap “Empty” or “Not empty” for each shelf they check. Their answers are few but certain, so they count for more.'),
      play, out, el('p', { className: 'small soft', textContent: 'Empty shelves found in every 100 checks, ten shops' }), chart]
  }],

  ['Side by side', async () => {
    const lists = await call(`/api/demo/lists?shop=${state.shop}&day=${state.day}`)
    const days = Array.from({ length: 28 }, (_, i) => { const d = new Date(data.last + 'T12:00Z'); d.setUTCDate(d.getUTCDate() - i); return d.toISOString().slice(0, 10) })
    const look = el('button', { className: 'main', textContent: state.reveal ? 'Hide the answers' : 'Look at the shelves', onclick: () => { state.reveal = !state.reveal; show() } })
    const side = (name, list) => el('div', {}, el('h2', { textContent: name }), ...(state.reveal ? [el('div', { className: 'count', textContent: `${total(list)} of 5` })] : []), shelfList(list, state.reveal))
    return [el('h1', { textContent: 'Same shop, same day, two lists' }),
      p('Choose any shop and any of the last 28 days. On some days the rule wins; what counts is the average.'),
      el('div', { className: 'row' }, chooser('shop', 'Shop', data.shops.map((s) => [s.id, s.name]), state.shop, (v) => { state.shop = +v; state.picked.clear(); state.looked = false; show() }),
        chooser('day', 'Day', days.map((d) => [d, day(d)]), state.day, (v) => { state.day = v; show() }), look),
      el('div', { className: 'pair' }, side('Usual rule', lists.rule), side('Five Shelves', lists.ours))]
  }],

  ['Does it work?', async () => [
    el('h1', { textContent: 'Tested on shops it had never seen' }),
    p('The sales and the empty shelves are real: 90 days from a grocery chain. The method was chosen on one half of the shops and measured on the other half.'),
    table(['Out of 100 checks, after three weeks', 'Empty shelves found'], RESULTS),
    el('h2', { textContent: 'What this does not prove' }),
    p('These are fresh-food shelves the chain’s own system knew were empty. The test shows that sales alone can give an empty shelf away. It has not yet been tried in a shop with wrong stock counts.'),
    el('h2', { textContent: 'See the real app' }),
    el('p', {}, el('a', { href: '/list', textContent: 'The list staff see on their phone' }), el('br'), el('a', { href: '/manager', textContent: 'The page managers see' }), ...(data.source ? [el('br'), el('a', { href: data.source, textContent: 'The code' })] : [])),
    el('p', { className: 'small soft' }, 'Shop and item names are invented, because the data hides the real ones. Data: ', el('a', { href: 'https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K', textContent: 'FreshRetailNet-50K' }), ' by Dingdong, CC BY 4.0.')]],
]
const RESULTS = [['Checking shelves at random', 16], ['The usual rule', 44], ['Five Shelves', 57]]

const show = async (move = false) => {
  const now = state.step
  $('#steps').replaceChildren(...steps.map(([name], i) => { const b = el('button', { textContent: name, className: i < now ? 'done' : '', onclick: () => go(i) }); b.setAttribute('aria-label', `Step ${i + 1}: ${name}`); if (i === now) b.setAttribute('aria-current', 'step'); return el('li', {}, b) }))
  $('#where').textContent = `Step ${now + 1} of ${steps.length}: ${steps[now][0]}`
  $('#back').hidden = !now
  $('#next').textContent = now === steps.length - 1 ? 'Start again' : 'Next: ' + steps[now + 1][0].toLowerCase()
  const turn = ++state.turn
  if (move) $('#step').replaceChildren(p('Loading…', 'soft'))
  let content
  try { content = await steps[now][1]() } catch {
    content = [el('h1', { textContent: 'That did not load' }), el('button', { className: 'main', textContent: 'Try again', onclick: () => show(true) })]
  }
  if (turn !== state.turn) return
  $('#step').replaceChildren(...content)
  if (move) { const h = $('#step h1'); h.tabIndex = -1; h.focus({ preventScroll: true }); scrollTo({ top: 0 }) }
}
const go = (i) => { state.step = i; history.replaceState(null, '', '#' + (i + 1)); show(true) }
$('#next').onclick = () => go((state.step + 1) % steps.length)
$('#back').onclick = () => go(state.step - 1)
if (data.source) Object.assign($('#code'), { href: data.source, hidden: false })
state.step = Math.min(Math.max((parseInt(location.hash.slice(1)) || 1) - 1, 0), steps.length - 1)
show()
