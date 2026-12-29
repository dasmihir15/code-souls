export const $ = (id) => document.getElementById(id)
export const time = (n) => Math.floor(n / 60) + ':' + String(Math.floor(n % 60)).padStart(2, '0')
export function label(node, text) {
  node.replaceChildren(document.createTextNode(text))
  if (node.dataset.icon) icon(node, node.dataset.icon)
}
const paths = {
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M9 9a3 3 0 1 1 5 2c-2 1-2 2-2 3m0 3h.01',
  plus: 'M12 4v16M4 12h16',
  close: 'M5 5l14 14M5 19L19 5',
  download: 'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
  down: 'M5 9l7 7 7-7',
  right: 'm9 5 7 7-7 7',
  code: 'm7 6-6 6 6 6m10-12 6 6-6 6M14 4l-4 16',
  file: 'M6 2h8l5 5v15H5V2h1Zm8 0v6h5M8 13h7m-7 4h5',
  folder: 'M2 6V4h8l3 3h9v13H2V6Z',
  lines: 'M3 6h18M3 12h14M3 18h17',
  music: 'M9 17V5l12-2v12M9 17a3.5 3 0 1 1-7 0 3.5 3 0 1 1 7 0M21 15a3.5 3 0 1 1-7 0 3.5 3 0 1 1 7 0',
  tempo: 'M10 4h4l5 17H5l5-17ZM12 17l8-13M8 16h8',
  previous: 'M4 4h2v16H4zM19 4 7 12l12 8z',
  next: 'M18 4h2v16h-2zM5 4l12 8-12 8z',
  play: 'M6 3.8Q6 2 7.6 3L21 11.1q1.4.9 0 1.8L7.6 21Q6 22 6 20.2z',
  pause: 'M5 4h5v16H5zM14 4h5v16h-5z',
  repeat: 'M17 2l4 4-4 4m4-4H7a4 4 0 0 0-4 4v1m4 11-4-4 4-4m-4 4h14a4 4 0 0 0 4-4v-1',
  restore: 'M3 5v6h6m-6 0a9 9 0 1 1 2.3 7.1',
  volume: 'M3 9h4l5-5v16l-5-5H3zM16 8a6 6 0 0 1 0 8m3-11a10 10 0 0 1 0 14',
  mute: 'M3 9h4l5-5v16l-5-5H3zM16 9l6 6m-6 0 6-6',
  grid: 'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z',
  list: 'M4 6h1m4 0h11M4 12h1m4 0h11M4 18h1m4 0h11',
  keys: 'M2 5h20v14H2zM7 5v9M12 5v9M17 5v9',
  styles: 'M4 3v6m0 4v8M12 3v11m0 4v3M20 3v3m0 4v11M1 9h6v4H1zM9 14h6v4H9zM17 6h6v4h-6z',
  trash: 'M3 6h18M6 6l1 15h10l1-15M9 6V3h6v3M10 10v7m4-7v7',
}
export function icon(node, name) {
  node.querySelector(':scope > svg')?.remove()
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
  const path = document.createElementNS(svg.namespaceURI, 'path')
  svg.setAttribute('viewBox', '0 0 24 24')
  svg.setAttribute('aria-hidden', 'true')
  if (['play', 'pause', 'previous', 'next'].includes(name)) svg.classList.add('solid')
  path.setAttribute('d', paths[name])
  svg.append(path)
  node.prepend(svg)
  node.dataset.icon = name
}
document.querySelectorAll('[data-icon]').forEach((node) => icon(node, node.dataset.icon))
document
  .querySelectorAll('dialog .close,dialog .cancel')
  .forEach((b) => (b.onclick = () => b.closest('dialog').close()))
$('about').onclick = () => $('guide').showModal()
export async function request(path, data) {
  const response = await fetch(
    '/api/' + path,
    data === undefined
      ? {}
      : {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(data),
        },
  )
  const result = await response.json()
  if (!response.ok) throw new Error(result.error || 'Could not load this track.')
  return result
}
export function problem(message) {
  $('error').hidden = false
  $('error').textContent = message
}
