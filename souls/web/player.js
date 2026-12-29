import { $, time, label, icon, request, problem } from './ui.js'
import { cover, createMixWaves, waveform } from './art.js'
import { setupComposer } from './compose.js'
import { createScore } from './score.js'
import { livePlayer } from './live.js'
import { createTransition } from './transition.js'
import { createTuning } from './tuning.js'
import { albumTime, compareTime, createEditions, locationOf, nameOf, resolveRecording } from './editions.js'

let audio = $('audio')
const covers = new Map()
const score = createScore(seek)
const transition = createTransition(() => audio, bind)
const presets = await request('styles').catch(() => ({}))
const tuning = createTuning(
  transition,
  (newBand) => {
    if (newBand) mountPerformance()
    else refreshWave()
    records.updateMix(tuning.summary)
    update()
    refreshTransport()
  },
  presets,
)
let tracks = [],
  track,
  edition,
  playing
const records = createEditions(changeRecording)
let switchNumber = 0

const mixWaves = createMixWaves((levels) => {
  playing.wave = levels
  waveform($('wave'), playing, audio.currentTime / playing.duration)
})
document.addEventListener('visibilitychange', mixWaves.resume)

function refreshWave() {
  const source = tuning.url(edition, 'json')
  playing.wave = edition.wave
  mixWaves.select(source === '/music/' + edition.id + '.json' ? null : source)
}
function mountPerformance(files) {
  playing = { ...tuning.perform(edition) }
  refreshWave()
  label($('bpm'), playing.bpm + ' BPM')
  $('duration').textContent = time(playing.duration)
  $('seek').max = playing.duration
  if (track.earlier)
    label($('change'), 'Hear the change · ' + time(tuning.perform(track.earlier).change))
  score.mount(playing, files)
}
function update() {
  if (!track) return
  const now = audio.currentTime
  $('elapsed').textContent = time(now)
  $('seek').value = now
  $('seek').setAttribute('aria-valuetext', time(now) + ' of ' + time(playing.duration))
  waveform($('wave'), playing, now / playing.duration)
  score.update(now)
}
function seek(seconds) {
  if (!track) return
  transition.finish()
  audio.currentTime = Math.max(0, Math.min(playing.duration, seconds))
  update()
}
function toggle() {
  if (!track) return
  if (audio.paused)
    transition.play().catch((err) => {
      if (err.name !== 'AbortError') problem(err.message)
    })
  else audio.pause()
}
function refreshTransport() {
  const on = !audio.paused
  document.body.classList.toggle('playing', on)
  icon($('play'), on ? 'pause' : 'play')
  $('play').setAttribute('aria-label', on ? 'Pause' : 'Play')
  for (const [i, button] of [...$('records').querySelectorAll('.record')].entries()) {
    const current = tracks[i] === track
    button.setAttribute('aria-current', current)
    const pause = current && on
    icon(button.querySelector('.over'), pause ? 'pause' : 'play')
    button.setAttribute('aria-label', (pause ? 'Pause ' : 'Play ') + nameOf(tracks[i]))
  }
}
function select(t, play = false, files = null, handoff = false, take = t) {
  switchNumber++
  records.cancel()
  track = t
  live.selected()
  if (t.earlier)
    $('change').title =
      t.earlier.matched.toLocaleString() +
      ' of ' +
      t.noteCount.toLocaleString() +
      ' notes match exactly. Switch between versions at the same position.'
  $('versions').hidden = !t.earlier
  if (t.earlier) {
    $('earlier').textContent = 'v' + t.earlier.version
    $('current').textContent = 'v' + t.version
  }
  $('art').getContext('2d').drawImage(cover(t, 860), 0, 0)
  loadEdition(take, play, 0, files, handoff)
}
async function changeRecording(t, play) {
  if (!t || tuning.busy()) return
  records.cancel()
  const job = ++switchNumber
  if (t.id === edition.id) {
    transition.cancel()
    if (play) toggle()
    return
  }
  const compare = !t.trackNumber && !edition.trackNumber
  if (!compare) {
    loadEdition(t, play ?? !audio.paused, 0)
    return
  }
  const from = playing
  const to = tuning.perform(t)
  try {
    const swapped = await transition.swap(new Audio(tuning.url(t)),
      seconds => compareTime(seconds, from, to), 260)
    if (swapped && job === switchNumber) loadEdition(t, false, 0, null, true)
  } catch {
    if (job === switchNumber) problem('Could not load that score. The current recording is still selected.')
  }
}
function loadEdition(t, play, position, files, handoff = false) {
  if (!handoff) {
    transition.cancel()
    audio.pause()
  }
  audio.loop = t.id.startsWith('live/') || repeat
  $('repeat').setAttribute('aria-pressed', audio.loop)
  $('repeat').disabled = t.id.startsWith('live/')
  edition = t
  records.mount(track, t)
  if (!t.id.startsWith('live/')) {
    const link = track.earlier ? track.id : locationOf(track, t)
    history.replaceState(null, '', '#' + link)
  }
  $('earlier').setAttribute('aria-pressed', t !== track)
  $('current').setAttribute('aria-pressed', t === track)
  $('error').hidden = true
  $('title').textContent = nameOf(track)
  $('title').title = nameOf(track)
  $('title').classList.toggle('long', nameOf(track).length > 14)
  document.title = t.title + ' — Code Souls'
  $('mode').textContent = t.id.startsWith('live/')
    ? 'Live'
    : t.trackNumber ? 'Album · ' + t.role
    : t.repository
      ? 'Repository · v' + t.version
      : t.id === 'ten_languages' ? 'Fibonacci · ' + t.mode : t.mode
  const languages = t.languages || ['Python']
  const all = languages.length === 1 ? languages[0] : languages.length + ' languages'
  const others = languages.length - 1
  label($('language'), t.primaryLanguage
    ? t.primaryLanguage + (others > 0 ? ' + ' + others : '')
    : all)
  $('language').title = languages.join(', ')
  label($('lines'), t.lines.toLocaleString('en-US') + ' lines')
  const source = tuning.mount(t)
  records.updateMix(tuning.summary)
  mountPerformance(files)
  if (!handoff) audio.src = source
  $('play').disabled = false
  if (!handoff) seek(position)
  else update()
  refreshTransport()
  if (play) toggle()
  if (t.warnings.length) {
    const message = t.repository && t.warnings.every((w) => w.includes(' · Partial '))
      ? t.warnings.length + ' of ' + t.files + ' files were read in part.'
      : 'Some source could only be read in part.'
    problem(message + ' Open the score for details.')
  }
}
function step(by, automatic = false) {
  if (!track) return
  const play = !audio.paused || audio.ended
  if (edition.trackNumber) {
    const items = track.album.tracks
    const index = edition.trackNumber - 1 + by
    if (automatic && index >= items.length) return
    if (items.length === 1) return seek(0)
    return records.playItem(items[(index + items.length) % items.length], play)
  }
  const next = tracks[(tracks.indexOf(track) + by + tracks.length) % tracks.length]
  select(next, play, null, false, track.classic === edition && next.classic ? next.classic : next)
}
function remove(t) {
  $('remove-message').textContent = 'Remove “' + nameOf(t) + '” and ' +
    (t.album ? 'all ' + t.album.tracks.length + ' tracks in this album?' : 'its local audio, MIDI and score?')
  $('remove').showModal()
  $('confirm').onclick = async () => {
    $('remove').close()
    try {
      await request('delete', t.album?.id || t.id)
      tracks = tracks.filter((item) => item !== t)
      covers.delete(t.id)
      score.forget(t.album?.id || t.id)
      shelf()
      if (track === t) select(tracks[0])
      else refreshTransport()
    } catch (err) {
      problem(err.message)
    }
  }
}
function shelf() {
  $('count').textContent = tracks.length
  $('records').replaceChildren(
    ...tracks.map((t) => {
      const card = document.createElement('div')
      const b = document.createElement('button')
      card.className = 'album'
      b.className = t.repository || t.album ? 'record repository' : 'record'
      if (t.repository) b.title = t.repository + ' · v' + t.version
      const name = document.createElement('span')
      name.textContent = nameOf(t)
      name.title = nameOf(t)
      const duration = document.createElement('small')
      duration.textContent = t.trackNumber
        ? t.album.tracks.length + ' tracks · ' + albumTime(t.album.duration)
        : (t.primaryLanguage ? t.primaryLanguage + ' · ' : '') + time(t.duration)
      const frame = document.createElement('div')
      frame.className = 'frame'
      if (!covers.has(t.id)) covers.set(t.id, cover(t, 360))
      const over = document.createElement('span')
      over.className = 'over'
      frame.append(covers.get(t.id), over)
      if (t.album) {
        const badge = document.createElement('span')
        badge.className = 'album-badge'
        badge.textContent = t.classic ? '2 scores + album' : 'Album'
        frame.append(badge)
      }
      b.append(frame, name, duration)
      b.onclick = () => {
        if (t === track) toggle()
        else {
          select(t, true)
          if ($('title').getBoundingClientRect().bottom < 0)
            $('title').scrollIntoView({ block: 'center' })
        }
      }
      card.append(b)
      if (t.id.startsWith('local/')) {
        const del = document.createElement('button')
        del.setAttribute('aria-label', 'Delete ' + nameOf(t))
        del.className = 'delete'
        icon(del, 'trash')
        del.onclick = () => remove(t)
        card.append(del)
      }
      return card
    }),
  )
}
setupComposer((t, files) => {
  tracks.unshift(t)
  shelf()
  select(t, false, files)
  $('play').focus()
})
$('grid').onclick = $('list').onclick = (e) => {
  const grid = e.currentTarget.id === 'grid'
  $('grid').setAttribute('aria-pressed', grid)
  $('list').setAttribute('aria-pressed', !grid)
  $('records').classList.toggle('rows', !grid)
}
$('earlier').onclick = () => {
  if (track === edition) loadEdition(track.earlier, !audio.paused, audio.currentTime)
}
$('current').onclick = () => {
  if (track !== edition) loadEdition(track, !audio.paused, audio.currentTime)
}
$('change').onclick = () => {
  seek(tuning.perform(track.earlier).change)
  if (audio.paused) toggle()
}
$('play').onclick = toggle
$('prev').onclick = () => step(-1)
$('next').onclick = () => step(1)
let repeat = false
$('repeat').onclick = () => {
  repeat = !audio.loop
  audio.loop = repeat
  $('repeat').setAttribute('aria-pressed', audio.loop)
}
$('seek').oninput = (e) => seek(Number(e.target.value))
function bind(incoming) {
  if (audio !== incoming) {
    audio.onplay = audio.onpause = audio.ontimeupdate = audio.onended = audio.onerror = null
    audio.removeAttribute('id')
    incoming.id = 'audio'
    audio.after(incoming)
    audio = incoming
  }
  audio.ontimeupdate = () => {
    update()
    live.advance()
  }
  audio.onplay = refreshTransport
  audio.onpause = () => {
    transition.finish()
    refreshTransport()
  }
  audio.onended = () => {
    if (edition.trackNumber || tracks.indexOf(track) < tracks.length - 1) step(1, true)
  }
  audio.onerror = () => problem('Unable to play this file. Check that the local server is running.')
}
const live = livePlayer({
  getAudio: () => audio,
  getTrack: () => track,
  select,
  transition,
  tuning,
})
bind(audio)
new ResizeObserver(update).observe($('wave'))
function downloads(open) {
  $('downloads').hidden = !open
  $('export').setAttribute('aria-expanded', open)
}
$('export').onclick = () => downloads($('downloads').hidden)
document.addEventListener('click', (e) => {
  if (!e.target.closest('#export')) downloads(false)
})
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') downloads(false)
  if (
    e.target.closest('input,textarea,button,select,dialog,a') ||
    e.metaKey ||
    e.altKey ||
    e.ctrlKey
  )
    return
  if (e.code === 'Space') {
    e.preventDefault()
    toggle()
  }
  if (e.key === 'ArrowLeft') seek(audio.currentTime - 5)
  if (e.key === 'ArrowRight') seek(audio.currentTime + 5)
})
try {
  tracks = await request('tracks')
  shelf()
  function openLink() {
    const linked = resolveRecording(tracks, location.hash.slice(1))
    if (!linked) return false
    select(linked.track, false, null, false, linked.take)
    if (linked.item && linked.item.id !== linked.take.id) records.playItem(linked.item, false)
    return true
  }
  window.addEventListener('hashchange', openLink)
  if (!openLink()) select(tracks.find((t) => t.id.startsWith('local/')) ||
    tracks.find((t) => t.classic) || tracks.find((t) => t.id === 'fibonacci') || tracks[0])
} catch (err) {
  problem('Could not load your library. ' + err.message)
}
