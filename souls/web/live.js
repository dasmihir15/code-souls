import { $, request, problem } from './ui.js'
import { discard } from './transition.js'

// Keep the active and incoming arrangements separate until the phrase boundary.
// The next take starts at the corresponding bar in the same key and tempo.
export function livePlayer({ getAudio, getTrack, select, transition, tuning }) {
  let latest = null,
    queued = null,
    pending = null,
    swapping = false,
    enabled = false
  const live = () => getTrack()?.id.startsWith('live/')
  const display = (text) => {
    $('live-status').textContent = text
  }
  function clearQueue() {
    if (queued) discard(queued.incoming)
    queued = null
  }
  async function poll() {
    try {
      const state = await request('live')
      if (!state.title) return
      enabled = true
      $('live').hidden = false
      $('live').disabled = !state.current
      $('live').title = 'Follow ' + state.title + ' · ' + state.state
      latest = state.current
      if (live() && latest && !tuning.busy()) {
        if (queued && queued.url !== tuning.url(queued.track)) clearQueue()
        if (latest.id === getTrack().id) {
          clearQueue()
          // A rename changes markers and source labels without a new performance.
          if (latest.fingerprint && latest.fingerprint !== getTrack().fingerprint) {
            const next = await fetchTrack(latest)
            if (next.id === getTrack()?.id && !tuning.busy() && !swapping)
              select(next, false, null, true)
          }
          display(state.state)
        } else if (queued?.track.id !== latest.id && !swapping) {
          display('Loading new arrangement')
          const next = await fetchTrack(latest)
          if (!live() || tuning.busy()) return
          clearQueue()
          const url = tuning.url(next)
          const incoming = new Audio(url)
          incoming.preload = 'auto'
          const now = getAudio().currentTime
          const phrase = 480 / tuning.perform(next).bpm
          const boundary = (Math.floor(now / phrase) + 1) * phrase
          queued = { track: next, incoming, url, boundary, previous: now }
          display('New arrangement · next phrase')
          advance()
        }
      }
    } catch {
      if (live()) display('Reconnecting…')
    } finally {
      if (enabled) setTimeout(poll, 2000)
    }
  }
  async function fetchTrack(data) {
    const response = await fetch('/music/' + data.id + '.json')
    if (!response.ok) throw new Error('The arrangement changed. Try Live again.')
    return { ...(await response.json()), id: data.id, change: data.change }
  }
  async function advance() {
    if (!live() || !queued || swapping || tuning.busy()) return
    if (queued.url !== tuning.url(queued.track)) return clearQueue()
    const old = getAudio(),
      now = old.currentTime
    if (old.paused) {
      const next = queued.track
      clearQueue()
      select(next)
      return
    }
    const looped = now < queued.previous
    queued.previous = now
    if (!looped && now < queued.boundary) return
    if (queued.incoming.error) {
      clearQueue()
      return
    }
    if (queued.incoming.readyState < 2) return
    const { track, incoming } = queued
    queued = null
    swapping = true
    const take = tuning.perform(track)
    const entry = take.change < take.duration - 3 ? take.change : 0
    try {
      if (await transition.swap(incoming, entry, 1100)) {
        select(track, false, null, true)
      }
    } catch {
      display('Retrying live playback…')
    } finally {
      swapping = false
    }
  }
  $('live').onclick = async () => {
    if (!latest || live()) return
    const job = (pending = latest.id)
    try {
      const track = await fetchTrack(latest)
      if (job === pending) select(track)
    } catch (err) {
      problem(err.message)
    }
  }
  function selected() {
    pending = null
    clearQueue()
    const on = live()
    $('live').setAttribute('aria-pressed', on)
    $('live-status').hidden = !on
    display('Following changes')
  }
  poll()
  return { advance, selected }
}
