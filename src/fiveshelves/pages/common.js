export const $ = (s) => document.querySelector(s)
export const el = (tag, props = {}, ...children) => {
  const e = Object.assign(document.createElement(tag), props)
  e.append(...children)
  return e
}
export class Refused extends Error { constructor(status, text) { super(text); this.status = status } }
export const call = async (path, body) => {
  const r = await fetch(path, body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  const data = await r.json().catch(() => ({}))
  if (!r.ok) throw new Refused(r.status, typeof data.detail === 'string' ? data.detail : 'Something went wrong. Try again.')
  return data
}
export const day = (iso) => new Date(iso + 'T12:00').toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' })
export const clock = (h) => `${(h + 11) % 12 + 1} ${h % 24 < 12 ? 'am' : 'pm'}`
export const percent = (part, all) => all ? Math.round(100 * part / all) : 0

/** Ask for a sign-in code, then run `start` again. */
export const orSignIn = async (start) => {
  try { await start() } catch (error) {
    if (!(error instanceof Refused)) throw error
    if (error.status !== 401) { $('#content').replaceChildren(el('p', { textContent: error.message })); return }
    const code = el('input', { id: 'code', autocomplete: 'off', required: true })
    const message = el('p', { id: 'message', role: 'status' })
    const form = el('form', {}, el('h1', { textContent: 'Sign in' }), el('p', { textContent: 'Your manager gives you a code.' }),
      el('div', { className: 'row' }, el('label', { htmlFor: 'code', textContent: 'Code' }), code, el('button', { className: 'main', textContent: 'Sign in' })), message)
    form.onsubmit = async (e) => {
      e.preventDefault()
      try { await call('/api/sign-in', { code: code.value }); location.reload() } catch (error) { message.textContent = error.message }
    }
    $('#content').replaceChildren(form)
    code.focus()
  }
}

/** Lines over time. `series` is [{name, kind, values}], values in percent. */
export const lines = (box, labels, series, shown = labels.length) => {
  const W = box.clientWidth < 560 ? 420 : 860, H = 300, L = 44, R = W - 128, T = 14, B = H - 34
  const top = Math.max(70, ...series.flatMap((s) => s.values)) 
  const x = (i) => L + (R - L) * (labels.length > 1 ? i / (labels.length - 1) : 0), y = (v) => B - (B - T) * v / top
  const ns = 'http://www.w3.org/2000/svg'
  const s = (tag, a, text) => { const e = document.createElementNS(ns, tag); for (const k in a) e.setAttribute(k, a[k]); if (text) e.textContent = text; return e }
  const svg = s('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': series.map((q) => `${q.name}: ${q.values.join(', ')} percent`).join('. ') })
  for (let v = 0; v <= top; v += 20) svg.append(s('line', { x1: L, x2: R, y1: y(v), y2: y(v), class: 'grid' }), s('text', { x: L - 8, y: y(v) + 5, 'text-anchor': 'end' }, v + '%'))
  const every = Math.ceil(labels.length / (W < 500 ? 4 : 8))
  labels.forEach((l, i) => i % every === 0 && svg.append(s('text', { x: x(i), y: H - 8, 'text-anchor': 'middle' }, l)))
  const ends = []
  for (const q of series) {
    const v = q.values.slice(0, shown)
    if (!v.length) continue
    svg.append(s('path', { class: q.kind, d: 'M' + v.map((a, i) => `${x(i)},${y(a)}`).join('L') }), s('circle', { class: q.kind, cx: x(v.length - 1), cy: y(v.at(-1)), r: 5 }))
    ends.push({ q, x: x(v.length - 1) + 11, y: y(v.at(-1)) + 5 })
  }
  ends.sort((a, b) => a.y - b.y)
  ends.forEach((e, i) => { if (i && e.y - ends[i - 1].y < 19) e.y = ends[i - 1].y + 19; svg.append(s('text', { x: e.x, y: e.y, class: 'name' }, e.q.name)) })
  const hair = s('line', { y1: T, y2: B, class: 'hair', visibility: 'hidden' }), tip = el('div', { className: 'tip', hidden: true })
  svg.append(hair)
  svg.onpointermove = (e) => {
    const r = svg.getBoundingClientRect(), i = Math.max(0, Math.min(shown - 1, Math.round(((e.clientX - r.left) / r.width * W - L) / (R - L) * (labels.length - 1))))
    hair.setAttribute('x1', x(i)); hair.setAttribute('x2', x(i)); hair.setAttribute('visibility', 'visible')
    tip.textContent = labels[i] + '\n' + series.map((q) => `${q.name}: ${q.values[i]}%`).join('\n')
    tip.style.left = Math.max(80, x(i) / W * r.width) + 'px'; tip.hidden = false
  }
  svg.onpointerleave = () => { tip.hidden = true; hair.setAttribute('visibility', 'hidden') }
  box.replaceChildren(svg, tip)
}
export const table = (head, rows) => el('div', { className: 'scroll' }, el('table', {}, el('thead', {}, el('tr', {}, ...head.map((h, i) => el('th', { textContent: h, scope: 'col', className: i && typeof rows[0]?.[i] === 'number' ? 'n' : '' })))),
  el('tbody', {}, ...rows.map((r) => el('tr', {}, ...r.map((c) => el('td', { textContent: c, className: typeof c === 'number' ? 'n' : '' })))))))
