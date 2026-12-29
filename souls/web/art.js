// Seeded, screen-printed landscapes. The soundtrack envelope bends each ridge.
const palettes = [
  ['#191a22', '#49332e', '#ff6a3f', '#ffebac', '#ff905b', '#f56541', '#b94335'],
  ['#0b202a', '#234a54', '#91e4ce', '#fff1bc', '#f4db9f', '#57cebc', '#279e95'],
  ['#251c39', '#52325a', '#f0a3bd', '#ffd4c8', '#ecb8ee', '#b696ea', '#8869bd'],
  ['#332335', '#803733', '#ffab36', '#fff5b5', '#ffd164', '#fa7039', '#eb4564'],
  ['#172a24', '#405636', '#e8d589', '#ffffdd', '#f5e9b1', '#b4da92', '#5eac86'],
  ['#141f37', '#2e4260', '#8eafff', '#feedf2', '#ffd7b0', '#9cbff1', '#6082dc'],
]
const order = ['fibonacci', 'requests', 'flask', 'rich', 'merge_sort', 'literal']
// Keep neighbouring covers in the six-repository set distinct.
const releases = ['gson', 'google_uuid', 'newtonsoft_json', 'alamofire', 'nlohmann_json', 'cjson']
function generator(seed) {
  return () => {
    seed = (Math.imul(1664525, seed) + 1013904223) >>> 0
    return seed / 4294967296
  }
}
export function cover(track, size) {
  const a = document.createElement('canvas')
  a.width = a.height = size
  const c = a.getContext('2d')
  const seed = parseInt(track.fingerprint.slice(0, 8), 16)
  const rand = generator(seed)
  const index = (track.repository ? releases : order).indexOf(track.sourceId || track.id)
  const [sky, haze, sun, light, ...lines] = palettes[index < 0 ? seed % palettes.length : index]
  c.scale(size / 800, size / 800)
  const x = index === 0 ? 423 : 198 + rand() * 396
  const y = index === 0 ? 305 : 190 + rand() * 137
  const radius = index === 0 ? 168 : 90 + rand() * 100
  const bg = c.createRadialGradient(x, y, radius * 0.6, x, y, 510)
  bg.addColorStop(0, haze)
  bg.addColorStop(1, sky)
  c.fillStyle = bg
  c.fillRect(0, 0, 800, 800)
  const circle = (x, y, r) => {
    c.beginPath()
    c.arc(x, y, r, 0, Math.PI * 2)
  }
  for (let i = 0; i < 640; i++) {
    const sx = rand() * 800,
      sy = rand() * 530
    c.globalAlpha = 0.2 + rand() * 0.72
    c.fillStyle = light
    const r = 0.2 + rand() ** 4 * 1.5
    circle(sx, sy, r)
    c.fill()
    if (i % 49 === 0) {
      c.fillRect(sx - 0.6, sy - 7, 1.2, 14)
      c.fillRect(sx - 5, sy - 0.6, 10, 1.2)
    }
  }
  c.lineWidth = 1
  c.strokeStyle = light
  for (const ring of [1.14, 1.18, 1.78]) {
    c.globalAlpha = ring === 1.18 ? 0.16 : 0.34
    circle(x, y, radius * ring)
    c.stroke()
  }
  c.globalAlpha = 1
  const fill = c.createLinearGradient(x, y - radius, x, y + radius * 0.62)
  fill.addColorStop(0, light)
  fill.addColorStop(0.46, lines[0])
  fill.addColorStop(1, sun)
  c.fillStyle = fill
  circle(x, y, radius)
  c.fill()
  if (index === 2 || index === 5) {
    c.fillStyle = sky
    circle(x + radius * 0.27, y - radius * 0.28, radius * 0.91)
    c.fill()
  }
  c.save()
  circle(x, y, radius)
  c.clip()
  for (let i = 0; i < 27; i++) {
    c.globalAlpha = 0.15 + i * 0.02
    c.fillStyle = sky
    c.fillRect(x - radius, y + radius * (0.04 + i * 0.036), radius * 2, 1 + i * 0.085)
  }
  c.restore()
  c.globalAlpha = 1
  // Overlapping wave families change direction from ridge to ridge.
  const drift = rand() * Math.PI
  const samples = Array.from(
    { length: 14 },
    (_, i) => track.wave[Math.floor((i * track.wave.length) / 14)] / 100,
  )
  for (let layer = 0; layer < 4; layer++) {
    const phase = drift + layer * 2.6
    const base = 400 + layer * 109
    const line = (u, f) => {
      const t = u / 800,
        v = t * 12,
        n = Math.floor(v)
      const amp =
        samples[n] + (samples[n + 1] - samples[n]) * (1 - Math.cos(Math.PI * (v - n))) * 0.5
      return (
        base +
        f * 156 +
        Math.sin(phase + t * 7 + f * 1.9) * 68 +
        Math.sin(1.7 * phase + t * 11 - f * 1.67) * 32 +
        Math.sin(phase + t * 21 - f) * 14 +
        Math.sin(phase + t * 5 + f * 2) * amp * 40
      )
    }
    for (let k = 0; k <= 31; k++) {
      c.beginPath()
      for (let u = 0; u <= 800; u += 2) c.lineTo(u, line(u, k / 31))
      c.lineTo(800, 1000)
      c.lineTo(0, 1000)
      c.closePath()
      c.fillStyle = ['#1e1a20', '#191a1f', '#13161a', '#111317'][layer]
      c.fill()
      c.strokeStyle = [light, lines[0], lines[1], lines[2]][layer]
      c.lineWidth = k === 0 ? 2.5 : 1.35
      c.globalAlpha = 1 - (0.46 * k) / 31
      c.stroke()
      c.globalAlpha = 1
    }
  }
  const pix = c.getImageData(0, 0, size, size)
  for (let i = 0; i < pix.data.length; i += 4) {
    const noise = (rand() + rand() - 1) * 29
    for (let j = 0; j < 3; j++) pix.data[i + j] += noise
  }
  c.putImageData(pix, 0, 0)
  return a
}

export function waveform(canvas, track, progress) {
  const dpr = window.devicePixelRatio || 1
  const width = canvas.clientWidth,
    height = canvas.clientHeight
  canvas.width = width * dpr
  canvas.height = height * dpr
  const g = canvas.getContext('2d')
  g.scale(dpr, dpr)
  const count = Math.max(1, Math.floor(width / 4.5))
  const wave = track.wave
  for (let i = 0; i < count; i++) {
    const value = wave[Math.floor((i / count) * wave.length)]
    const h = Math.max(3, Math.round(((height - 5) * value) / 100))
    g.fillStyle = i / count <= progress ? '#ff9568' : '#85847f'
    g.fillRect((i * width) / count, (height - h) / 2, 2.4, h)
  }
  g.fillStyle = '#ff9568'
  g.fillRect(Math.round((width - 2) * progress), 0, 2, height)
}

async function readWave(url) {
  const response = await fetch(url)
  if (!response.ok) return
  return (await response.json()).wave
}

// Reuse the exported waveform once the listener settles on a mix. Only one
// background render may run at a time. Keep just the levels in the tab.
export function createMixWaves(draw, read = readWave, delay = 950) {
  const cache = new Map()
  let wanted, loading, timer
  async function resume() {
    if (!wanted || timer || loading || document.hidden) return
    const url = wanted
    loading = url
    let values
    try {
      values = await read(url)
    } catch {
      // A live take can expire here. The original waveform remains usable.
    }
    loading = null
    if (values?.length) {
      cache.set(url, values)
      if (cache.size > 16) cache.delete(cache.keys().next().value)
    }
    if (wanted !== url) return resume()
    wanted = null
    if (values?.length) draw(values)
  }
  function select(url) {
    clearTimeout(timer)
    timer = null
    wanted = url
    if (!url || url === loading) return
    if (cache.has(url)) {
      wanted = null
      return draw(cache.get(url))
    }
    timer = setTimeout(() => {
      timer = null
      resume()
    }, delay)
  }
  return { select, resume }
}
