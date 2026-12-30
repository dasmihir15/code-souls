// Exercise the real player controllers with controllable media events.
// Run with Node 22.7+ using node --test tests/player.test.mjs.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

class Element {
  dataset = {}
  children = []
  classList = { toggle() {} }
  setAttribute(name, value) {
    this[name] = String(value)
  }
  removeAttribute(name) {
    delete this[name]
  }
  replaceChildren(...children) {
    this.children = children
  }
  matches() {
    return false
  }
  closest() {
    return this
  }
  querySelector(selector) {
    return selector === 'small' ? {} : null
  }
  prepend() {}
  append(...children) {
    this.children.push(...children)
  }
}

const controls = new Map()
globalThis.document = {
  getElementById(id) {
    if (!controls.has(id)) controls.set(id, new Element())
    return controls.get(id)
  },
  createElementNS: () => new Element(),
  createElement: () => new Element(),
  querySelectorAll: () => [],
}
globalThis.window = {}

class Audio extends EventTarget {
  paused = true
  currentTime = 0
  readyState = 0
  constructor(src) {
    super()
    this.src = src
    Audio.latest = this
  }
  ready() {
    this.readyState = 4
    this.dispatchEvent(new Event('canplay'))
  }
  async play() {
    this.paused = false
  }
  pause() {
    this.paused = true
  }
  removeAttribute(name) {
    delete this[name]
  }
  load() {}
  remove() {
    this.removed = true
  }
}
globalThis.Audio = Audio
const { $ } = await import('../souls/web/ui.js')
const { createTransition } = await import('../souls/web/transition.js')
const { createTuning } = await import('../souls/web/tuning.js')
const { createScore } = await import('../souls/web/score.js')
const { setupComposer } = await import('../souls/web/compose.js')
const { performance: arrangeBand } = await import('../souls/web/styles.js')
const { livePlayer } = await import('../souls/web/live.js')

const track = {
  id: 'fibonacci',
  key: 'D minor',
  title: 'Fibonacci',
  bytes: 900000,
  bpm: 80,
  bars: 18,
  duration: 57,
  cues: [{ time: 24, detail: 'Opening theme · piano' }],
}

test('the score follows the nine positions in beats, including rests, rewrites and older files', () => {
  controls.clear()
  $('score').hidden = false
  const subject = {
    name: 'one', file: '1.py', line: 1, end: 1, kind: 'function', time: 0,
    theme: [0, 1, 3, 4, 3, 4, 2, 1, 0],
    beats: [0, 0.75, 1.5, null, null, 4, null, null, 6.5],
    reason: 'Two paths meet again.', detail: 'Theme',
  }
  const view = createScore(() => {})
  const piece = {
    ...track, warnings: [], instruments: ['Piano'], id: 'local/a', bpm: 120,
    cues: [
      subject,
      { ...subject, name: 'two', time: 4, theme: [0, 1, 3, 4, 3, 4, 3, 1, 0] },
      { ...subject, name: 'two', time: 8, theme: [0, 1, 3, 4, 3, 4, 3, 1, 0] },
    ],
  }
  view.mount(piece, { '1.py': 'pass' })
  assert.equal($('subject').hidden, false)
  assert.equal($('reason').textContent, subject.reason)
  assert.equal($('points').children.length, 9)
  view.update(1.3)
  assert.equal($('points').children[2]['aria-current'], 'true')
  view.update(2.1)
  assert.equal($('points').children[5]['aria-current'], 'true')
  assert.equal($('points').children[2]['aria-current'], undefined)
  view.update(8.1)
  assert.match($('variation').textContent, /Note 7/)
  view.update(0)
  assert.equal($('variation').textContent, '')
  view.mount({ ...piece, cues: [{ name: 'x', time: 0, file: '1.py' }] })
  assert.equal($('subject').hidden, true)
})

test('paste, file and directory input agree on all ten languages and exclude generated code', () => {
  controls.clear()
  const page = readFileSync(new URL('../souls/web/index.html', import.meta.url), 'utf8')
  const options = page.match(/<select id="syntax"[^>]*>(.*?)<\/select>/s)[1]
  const inputs = [...options.matchAll(/<option value="(\w+)">([^<]+)<\/option>/g)]
  assert.deepEqual(inputs.map(m => m[2]), [
    'Python', 'JavaScript', 'TypeScript', 'Rust', 'Go', 'Java', 'C', 'C++', 'C#', 'Swift',
  ])
  $('files').accept = page.match(/accept="([^"]+)"/)[1]
  const names = inputs.map(m => 'fib.' + m[1]).concat('support.h', 'support.hpp', 'test.cc')
  setupComposer(() => {})
  for (const id of ['files', 'directory']) {
    const target = $(id)
    target.id = id
    const extra = ['a.d.ts', 'b.min.js', 'app.css']
    if (id === 'directory') extra.push('obj/A.cs', 'DerivedData/b.swift', 'vendor/a.go')
    target.files = names.concat(extra).map(path => ({
      name: path.split('/').at(-1), size: 10,
      webkitRelativePath: id === 'directory' ? 'main/' + path : '',
    }))
    target.onchange({ target })
    assert.match($('selection').textContent, /^13 source files selected/)
  }
})

test('language jumps track the first phrase and compare all nine positions to the opening', () => {
  controls.clear()
  $('score').hidden = false
  const base = {
    name: 'fib', file: 'a.py', language: 'Python', lead: 'Piano',
    line: 1, end: 1, kind: 'function', time: 0, theme: [0,3,1,4,3,0,2,2,3],
    beats: [0,.75,1.5,2.5,3.5,4,5.5,6,6.5], detail: 'Opening theme · piano',
  }
  const second = { ...base, language: 'Go', lead: 'Electric piano', file: 'b.go', time: 12 }
  const third = { ...base, language: 'Java', lead: 'Cello', file: 'c.java', time: 24 }
  const local = {
    ...track, id: 'local/test', languageStudy: true, warnings: [], instruments: ['Piano'],
    cues: [base, { ...base, time: 6 }, second, { ...second, time: 18 }, {
      ...third, theme: [0,3,1,4,3,0,2,1,3],
    }, { ...base, time: 36, lead: undefined, detail: 'Return to the opening theme' }],
  }
  let start
  const view = createScore(pos => { start = pos })
  view.mount(local, { 'b.go': 'func fib() {}' })
  const jumps = $('passages')
  assert.equal(jumps.hidden, false)
  assert.equal(jumps.children.length, 3)
  assert.match(jumps.children[1]['aria-label'], /Go.*0:12/)
  jumps.children[1].onclick()
  assert.equal(start, 12)
  view.update(18)
  assert.equal(jumps.children[1]['aria-current'], 'true')
  assert.match($('variation').textContent, /9 of 9 match Python/)
  assert.equal($('snippet').textContent, 'func fib() {}')
  view.update(24)
  assert.match($('variation').textContent, /8 of 9 match Python/)
  view.update(36)
  assert.ok(jumps.children.every(b => !b['aria-current']))
  assert.equal($('variation').textContent, '')
  const jazz = arrangeBand(local, { bpm: 120, title: 'Jazz', layers: ['Piano'] }, 15)
  view.mount(jazz)
  jumps.children[1].onclick()
  assert.equal(start, 8)
  assert.equal(jazz.cues[2].lead, 'Piano')
  view.mount({ ...local, languageStudy: false })
  assert.equal(jumps.hidden, true)
})

test('Live updates the timed score after a silent rename without replacing the audio', async (t) => {
  controls.clear()
  t.mock.timers.enable({ apis: ['setTimeout'] })
  const before = { ...track, id: 'live/one', fingerprint: 'a' }
  const after = { ...before, fingerprint: 'b' }
  t.mock.method(globalThis, 'fetch', async (path) => ({
    ok: true,
    json: async () => path === '/api/live'
      ? { title: 'Example', current: after, state: 'Following changes' }
      : after,
  }))
  const select = t.mock.fn()
  const audio = Audio.latest
  livePlayer({ getTrack: () => before, select, tuning: { busy: () => false } })
  await new Promise((resolve) => setImmediate(resolve))
  assert.equal(select.mock.calls.length, 1)
  const args = select.mock.calls[0].arguments
  assert.equal(args[0].fingerprint, 'b')
  assert.equal(args[3], true)
  assert.equal(Audio.latest, audio)
})
function player(presets = {}) {
  controls.clear()
  $('volume').value = '0.7'
  $('key').options = 'C C♯ D E♭ E F F♯ G A♭ A B♭ B'.split(' ').map((value) => ({ value }))
  let playing = new Audio('/music/fibonacci.mp3')
  playing.currentTime = 15.94
  const current = () => playing
  const transition = createTransition(current, (next) => {
    playing = next
  })
  const tuning = createTuning(transition, () => {}, presets)
  tuning.mount(track)
  function key(value) {
    $('key').value = value
    return $('key').onchange()
  }
  return { current, transition, tuning, key }
}

test('repository exports use the correct release with a safe, recognizable filename', () => {
  const { tuning } = player()
  const repo = {
    ...track, id: 'nlohmann_json', repository: 'nlohmann/json', title: 'nlohmann/json',
    version: '3.11.3', primaryLanguage: 'C++', files: 463,
    warnings: ['file.hpp · Partial C++ parse. Kept 5 complete functions.'],
    instruments: ['Piano', 'Plucked synth'], cues: [{time: 0, name: 'main', file: 'a.cpp'}],
  }
  tuning.mount(repo)
  for (const ext of ['mp3', 'mid', 'json']) {
    assert.equal($(ext).href, '/music/nlohmann_json.' + ext)
    assert.equal($(ext).download, 'nlohmann-json 3.11.3.' + ext)
  }
  $('score').hidden = true
  const score = createScore(() => {})
  score.mount(repo)
  assert.match($('origin').textContent, /nlohmann\/json · v3.11.3 · 463 files/)
  assert.match($('warnings').textContent, /Partial C\+\+ parse/)
})

test('a playing track follows a seek during loading and retains mute, volume and loop', async () => {
  const { current, transition, key } = player()
  const original = current()
  await transition.play()
  const changing = key('F♯')
  assert.equal($('export').disabled, true)
  original.currentTime = 41.25
  original.loop = true
  $('mute').onclick()
  Audio.latest.ready()
  await changing
  assert.equal(original.removed, true)
  assert.equal(current().currentTime, 41.25)
  assert.equal(current().paused, false)
  assert.equal(current().loop, true)
  assert.equal(current().muted, true)
  assert.equal(current().volume, 0.7)
  assert.equal(current().src, '/music/fibonacci/6-minor.wav')
})

test('a pause while loading leaves both the new key and the playhead paused', async () => {
  const { current, transition, key } = player()
  await transition.play()
  const change = key('C')
  current().currentTime = 16.75
  current().pause()
  Audio.latest.ready()
  await change
  assert.equal(current().paused, true)
  assert.equal(current().currentTime, 16.75)
  assert.equal($('key-status').textContent, 'C minor')
})

test('Web Audio crossfades under one volume control without unmuting the output', async (t) => {
  const gains = []
  const node = () => ({ connect: (to) => to, disconnect() {} })
  window.AudioContext = class {
    currentTime = 5
    createMediaElementSource = node
    createGain() {
      const gain = {
        setValueAtTime(value) {
          this.value = value
        },
        linearRampToValueAtTime(value, time) {
          this.ramp = [value, time]
        },
        cancelScheduledValues() {},
      }
      gains.push(gain)
      return { ...node(), gain }
    }
  }
  t.after(() => delete window.AudioContext)
  const { current, transition, key } = player()
  const old = current()
  $('mute').onclick()
  await transition.play()
  const changing = key('A')
  Audio.latest.ready()
  await changing
  const [master, from, to] = gains
  assert.equal(master.value, 0)
  assert.deepEqual(from.ramp, [0, 5.14])
  assert.deepEqual(to.ramp, [1, 5.14])
  $('mute').onclick()
  assert.equal(master.value, 0.7)
  transition.finish()
  assert.equal(old.removed, true)
  assert.equal(to.value, 1)
  assert.equal(current().paused, false)
})

test('only the latest choice wins and Reset returns to the untouched recording', async () => {
  const { current, key } = player()
  const first = key('B♭')
  const superseded = Audio.latest
  superseded.ready()
  const second = $('major').onclick()
  Audio.latest.ready()
  await Promise.all([first, second])
  assert.equal(superseded.removed, true)
  assert.equal(current().paused, true)
  assert.equal(current().currentTime, 15.94)
  assert.equal($('key-status').textContent, 'B♭ major')
  assert.equal($('export').disabled, false)
  for (const ext of ['mp3', 'mid', 'json'])
    assert.equal($(ext).href, '/music/fibonacci/10-major.' + ext)
  const reset = $('restore-key').onclick()
  Audio.latest.ready()
  await reset
  assert.equal(current().src, '/music/fibonacci.mp3')
  assert.equal(current().currentTime, 15.94)
  assert.equal($('restore-key').disabled, true)
})

test('failure and cancellation keep the original audio and exports usable', async () => {
  const { current, key, tuning } = player()
  const original = current()
  const failed = key('G')
  Audio.latest.dispatchEvent(new Event('error'))
  await failed
  assert.equal(current(), original)
  assert.match($('key-status').textContent, /Still in D minor/)
  assert.equal($('key').value, 'D')
  const loading = key('A')
  await $('restore-key').onclick()
  await loading
  assert.equal(tuning.busy(), false)
  assert.equal(current(), original)
  assert.equal($('key-status').textContent, 'D minor')
  assert.equal($('mp3').href, '/music/fibonacci.mp3')
})

test('comparison releases and successive Live takes each share their own selection', async () => {
  const { tuning } = player()
  for (const [id, next] of [
    ['previous', 'requests'],
    ['live/one', 'live/two'],
  ]) {
    const first = { ...track, id }
    assert.equal(tuning.mount(first), '/music/' + id + '.mp3')
    const change = $('major').onclick()
    Audio.latest.ready()
    await change
    assert.equal(tuning.mount({ ...track, id: next }), '/music/' + next + '/2-major.wav')
    assert.equal(tuning.mount(track), '/music/fibonacci.mp3')
  }
})

const styles = {
  edm: { title: 'EDM', bpm: 120, layers: ['Lead synth', 'Pad & plucks', 'Sub bass', 'Beat'] },
  blues: {
    title: 'Blues',
    bpm: 96,
    layers: ['Lead guitar', 'Rhythm & keys', 'Bass guitar', 'Drums'],
  },
}
const press = (row, label) =>
  $(row)
    .children.find((button) => button.textContent === label)
    .onclick()
async function swap(row, label) {
  const job = press(row, label)
  Audio.latest.ready()
  await job
}

test('a style change moves the playhead and cues together, including during a seek', async () => {
  const { current, tuning, transition } = player(styles)
  await transition.play()
  const change = press('styles', 'EDM')
  current().currentTime = 24
  Audio.latest.ready()
  await change
  assert.equal(current().currentTime, 16)
  assert.equal(current().paused, false)
  assert.equal(tuning.perform(track).duration, 39)
  assert.equal(tuning.perform(track).cues[0].time, 16)
  assert.equal(tuning.perform(track).cues[0].detail, 'Opening theme')
  await swap('styles', 'Blues')
  assert.equal(current().currentTime, 20)
  current().currentTime = 46.5 // 1.5 seconds into the final reverb tail
  await swap('styles', 'Original')
  assert.equal(current().currentTime, 55.5)
  assert.equal(tuning.perform(track), track)
})

test('key, style and selected layers apply to all exports and the next live take', async () => {
  const { tuning, key } = player(styles)
  const live = { ...track, id: 'live/first' }
  tuning.mount(live)
  await swap('styles', 'EDM')
  await swap('layers', 'Beat')
  const first = key('E')
  const second = $('major').onclick()
  Audio.latest.ready()
  await Promise.all([first, second])
  assert.equal($('key-status').textContent, 'EDM · E major · Lead synth + Pad & plucks + Sub bass')
  for (const ext of ['mp3', 'mid', 'json']) {
    assert.equal($(ext).href, '/music/live/first/4-major-edm-7.' + ext)
    assert.match($(ext).download, /EDM · E major/)
  }
  const next = { ...track, id: 'live/second', change: 24 }
  assert.equal(tuning.perform(next).change, 16)
  assert.equal(tuning.mount(next), '/music/live/second/4-major-edm-7.wav')
  await swap('layers', 'Sub bass')
  await swap('layers', 'Pad & plucks')
  await press('layers', 'Lead synth')
  assert.deepEqual(tuning.perform(next).instruments, ['Lead synth'])
  await swap('styles', 'Original')
  assert.equal(tuning.url(next), '/music/live/second/4-major.wav')
  assert.equal($('layers').hidden, true)
})

test('a failed style change restores the current mix, tempo and export links', async () => {
  const { tuning, current } = player(styles)
  await swap('styles', 'Blues')
  await swap('layers', 'Drums')
  const before = current()
  const failed = press('styles', 'EDM')
  Audio.latest.dispatchEvent(new Event('error'))
  await failed
  assert.equal(current(), before)
  assert.equal(tuning.perform(track).bpm, 96)
  assert.equal($('mp3').href, '/music/fibonacci/2-minor-blues-7.mp3')
  assert.equal($('export').disabled, false)
  assert.match($('key-status').textContent, /Still in Blues/)
})

test('waveform refresh ignores stale mixes and avoids rendering hidden or rapid choices', async (t) => {
  const { createMixWaves } = await import('../souls/web/art.js')
  t.mock.timers.enable({ apis: ['setTimeout'] })
  const requests = [],
    drawn = []
  const read = (url) => new Promise((resolve) => requests.push({ url, resolve }))
  const waves = createMixWaves((levels) => drawn.push(levels), read, 500)
  waves.select('rock')
  waves.select('jazz')
  t.mock.timers.tick(500)
  assert.deepEqual(
    requests.map((r) => r.url),
    ['jazz'],
  )
  waves.select('edm')
  t.mock.timers.tick(500)
  requests[0].resolve([40, 80])
  await Promise.resolve()
  assert.deepEqual(drawn, [])
  assert.equal(requests[1].url, 'edm')
  requests[1].resolve([95, 45])
  await Promise.resolve()
  assert.deepEqual(drawn, [[95, 45]])
  waves.select('jazz')
  assert.deepEqual(drawn.at(-1), [40, 80])
  assert.equal(requests.length, 2)
  document.hidden = true
  waves.select('blues')
  t.mock.timers.tick(500)
  assert.equal(requests.length, 2)
  document.hidden = false
  const loading = waves.resume()
  waves.select(null)
  requests[2].resolve([55, 75])
  await loading
  assert.equal(drawn.length, 2)
})

const { resolveRecording, locationOf } = await import('../souls/web/editions.js')

test('a release has one symphony and direct links to its album tracks', () => {
  const second = { id: 'editions/gson/02', trackNumber: 2 }
  const album = { id: 'editions/gson', tracks: [{ trackNumber: 1 }, second] }
  const owner = { id: 'editions/gson/symphony', sourceId: 'gson', album }
  assert.equal(resolveRecording([owner], 'gson').track, owner)
  assert.equal(resolveRecording([owner], 'gson/old').track, owner)
  assert.equal(locationOf(owner, owner), 'gson')
  assert.equal(resolveRecording([owner], 'gson/album').item.trackNumber, 1)
  assert.equal(resolveRecording([owner], locationOf(owner, second)).item, second)
})

test('the repository contour plots the performed scale degrees and follows the answer', () => {
  controls.clear()
  $('score').hidden = false
  const view = createScore(() => {})
  const cue = {
    time: 0, file: 'a.py', name: 'run', line: 1, end: 1, detail: 'Theme',
    theme: [0, 1, 3, 4, 3, 4, 2, 1, 0],
    melody: [0, 2, 3, null, null, 7, 4, null, null],
    pulse: [0, 0.5, 1.5, 2, 3, 4, 4.5, 5.5, 7],
    beats: [0, 0.5, 1.5, null, null, 4, 4.5, null, null],
  }
  view.mount({ ...track, id: 'local/a', warnings: [], instruments: ['Piano'], bpm: 120, cues: [cue] },
    { 'a.py': 'pass' })
  assert.equal($('points').children[5].cy, '8')
  assert.equal($('points').children[3].class, 'rest')
  assert.match($('contour')['aria-label'], /1, 3, 4, rest, rest, 8/)
  assert.equal($('melody').points.split(' ').length, 5)
  view.update(1.1)
  assert.equal($('points').children[3]['aria-current'], 'true')
  view.update(2.1)
  assert.equal($('points').children[5]['aria-current'], 'true')
})

test('album track list follows a new band and lets every track keep its own key', async () => {
  const { tuning } = player(styles)
  const first = { ...track, id: 'local/album/01', trackNumber: 1 }
  const next = { ...track, id: 'local/album/02', trackNumber: 2, key: 'C minor', bpm: 96, duration: 48 }
  tuning.mount(first)
  await swap('styles', 'EDM')
  const summary = tuning.summary(next)
  assert.equal(summary.style, 'EDM')
  assert.equal(summary.key, 'C minor')
  assert.equal(summary.bpm, 120)
  assert.equal(summary.duration, 39)
  assert.equal(tuning.mount(next), '/music/local/album/02/0-minor-edm-15.wav')
})
