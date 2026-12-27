import { $, el, call, day, clock, orSignIn } from './common.js'

const show = async (shops, shop) => {
  const list = await call('/api/list?shop=' + shop)
  const choose = el('select', { id: 'shop', onchange: (e) => show(shops, e.target.value) }, ...shops.map((s) => el('option', { value: s.id, textContent: s.name, selected: s.id == shop })))
  const left = el('p', { role: 'status' }), message = el('p', { id: 'message', role: 'alert' })
  const count = () => {
    const open = list.checks.filter((c) => c.empty === null).length, empty = list.checks.filter((c) => c.empty).length
    left.textContent = open ? `${open} left to check.` : `All done. ${empty} of ${list.checks.length} were empty.`
  }
  const card = (c) => {
    const buttons = [[true, 'Empty'], [false, 'Not empty']].map(([value, text]) => {
      const b = el('button', { textContent: text, ariaPressed: String(c.empty === value) })
      b.setAttribute('aria-label', `${c.item}: ${text}`)
      b.onclick = async () => {
        message.textContent = ''
        try { if (list.can_answer) await call('/api/checks/' + c.id, { empty: value }) } catch (error) { message.textContent = error.message; return }
        c.empty = value
        buttons.forEach((x) => { x.ariaPressed = String(x === b) })
        count()
      }
      return b
    })
    return el('li', { className: 'shelf' }, el('h3', { textContent: c.item }), el('p', { textContent: c.reason }), el('div', { className: 'row' }, ...buttons))
  }
  count()
  $('#content').replaceChildren(
    el('h1', { textContent: list.checks.length ? `Check these ${list.checks.length} shelves` : 'No list yet' }),
    el('p', { className: 'soft', textContent: list.day ? `${day(list.day)}, from sales up to ${clock(list.hour)}` : 'The next list appears here when it is made.' }),
    ...(shops.length > 1 ? [el('div', { className: 'row' }, el('label', { htmlFor: 'shop', textContent: 'Shop' }), choose)] : []),
    ...(list.can_answer ? [] : [el('p', { className: 'small soft', textContent: 'Practice mode: tap freely, nothing is saved.' })]),
    ...(list.checks.length ? [left] : []), message, el('ul', { className: 'shelves' }, ...list.checks.map(card)))
}
orSignIn(async () => { const shops = await call('/api/shops'); if (shops.length) await show(shops, shops[0].id); else $('#content').replaceChildren(el('p', { textContent: 'No shops yet. Load some sales first.' })) })
