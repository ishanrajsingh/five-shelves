import { $, el, call, lines, percent, table, orSignIn } from './common.js'

orSignIn(async () => {
  const p = await call('/api/progress')
  if (!p.days.length) { $('#content').replaceChildren(el('h1', { textContent: 'No answers yet' }), el('p', { textContent: 'Progress appears here once staff have checked some shelves.' })); return }
  const weeks = []
  p.days.forEach((d) => {
    const n = Math.floor((new Date(d.day) - new Date(p.days[0].day)) / 6048e5)
    const w = weeks[n] ??= { checks: 0, empty: 0 }
    w.checks += d.checks; w.empty += d.empty
  })
  const labels = Object.keys(weeks).map((n) => 'Week ' + (+n + 1)), rates = Object.values(weeks).map((w) => percent(w.empty, w.checks))
  const sum = (k) => p.shops.reduce((a, s) => a + s[k], 0), chart = el('div', { className: 'chart' })
  $('#content').replaceChildren(
    el('h1', { textContent: `${sum('empty')} empty shelves found in the last 7 days` }),
    el('p', { textContent: `Out of ${sum('checks')} checks. ` }, el('a', { href: '/api/found-empty.csv', download: 'found-empty.csv', textContent: 'Download them to correct the stock counts' })),
    el('h2', { textContent: 'Share of checks that found an empty shelf' }), chart,
    el('h2', { textContent: 'Shops, last 7 days' }), table(['Shop', 'Checked', 'Found empty', 'Not answered'], p.shops.map((s) => [s.name, s.checks, s.empty, s.waiting])),
    el('h2', { textContent: 'Often empty: order more?' }),
    p.often.length ? table(['Item', 'Shop', 'Checked', 'Found empty'], p.often.map((o) => [o.item, o.shop, o.checks, o.empty])) : el('p', { textContent: 'No shelf has been empty again and again in the last 28 days.' }),
    el('h2', { textContent: 'What the tool has learned' }),
    el('p', { className: 'soft', textContent: 'The first model learns from evening sales: a shelf that sells again was not empty. After that, each new model is compared with the live one on answers neither has seen, and is blocked if it is clearly worse. The score is how often it ranks an empty shelf above a full one: 50 is guessing, 100 is perfect.' }),
    p.models.length ? table(['Trained on answers up to', 'Answers', 'New score', 'Live score', 'Result'], p.models.map((m) => [m.day, m.answers, ...[m.new, m.old].map((s) => s === null ? '–' : Math.round(100 * s)), m.live ? 'Went live' : 'Kept the old one'])) : el('p', { textContent: 'Still using the usual rule. The first model needs five weeks of sales or a few days of answers.' }))
  lines(chart, labels, [{ name: 'Found empty', kind: 'ours', values: rates }])
})
