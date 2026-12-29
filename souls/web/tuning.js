import { $ } from './ui.js'
import { createStyles, fullMix, layers, original, performance, position } from './styles.js'

// Both sides of a release comparison and successive live takes share a mix.
function group(track) {
  if (track.id.startsWith('live/')) return 'live'
  if (track.trackNumber) return track.id.slice(0, track.id.lastIndexOf('/'))
  if (track.sourceId) return track.sourceId
  return track.id === 'previous' ? 'requests' : track.id
}

function same(a, b) {
  return a.key === b.key && a.style === b.style && a.mix === b.mix
}

export function createTuning(transition, refresh, presets = {}) {
  const key = $('key')
  const roots = Array.from(key.options, (option) => option.value)
  const choices = new Map()
  const panel = key.closest('.tuning')
  const showStyles = createStyles(presets, choose)
  let track,
    selected,
    active,
    revision = 0

  const preference = (t) => {
    const stored = choices.get(group(t))
    if (stored) return { ...stored, key: stored.key ?? t.key }
    return { key: t.key, style: original, mix: fullMix }
  }
  const busy = () => !same(selected, active)
  const perform = (t, choice = preference(t)) => performance(t, presets[choice.style], choice.mix)
  const tempo = (choice) => presets[choice.style]?.bpm || track.bpm

  function summary(item) {
    const choice = preference(item)
    const preset = presets[choice.style]
    const bpm = preset?.bpm || item.bpm
    const bars = Math.round((item.duration - 3) * item.bpm / 240)
    return {
      style: preset?.title || item.style,
      key: choice.key,
      bpm,
      duration: Number((bars * 240 / bpm + 3).toFixed(3)),
    }
  }

  function url(t, ext, choice = preference(t)) {
    const base = '/music/' + t.id
    const variant = choice.style === original ? '' : '-' + choice.style + '-' + choice.mix
    if (!variant && choice.key === t.key) return base + '.' + (ext || 'mp3')
    const [note, scale] = choice.key.split(' ')
    return base + '/' + roots.indexOf(note) + '-' + scale + variant + '.' + (ext || 'wav')
  }

  function describe(choice) {
    const preset = presets[choice.style]
    if (!preset) return choice.key
    const parts = choice.mix === fullMix ? '' : ' · ' + layers(preset, choice.mix).join(' + ')
    return preset.title + ' · ' + choice.key + parts
  }

  function downloads() {
    const version = (track.earlier || track.repository ? ' ' + track.version : '') +
      (track.classic ? ' — New score' : '')
    const unchanged = active.key === track.key && active.style === original
    const suffix = unchanged ? '' : ' — ' + describe(active)
    for (const ext of ['mp3', 'mid', 'json']) {
      $(ext).download = track.title.replace(/[\\/]/g, '-') + version + suffix + '.' + ext
      $(ext).href = url(track, ext, active)
    }
    $('mp3').querySelector('small').textContent =
      (perform(track, active).bytes / 1e6).toFixed(1) + ' MB'
    $('export').title = 'Export in ' + describe(active)
  }

  function display(error = '') {
    const [root, scale] = selected.key.split(' ')
    key.disabled = false
    key.value = root
    for (const mode of ['minor', 'major']) {
      $(mode).disabled = false
      $(mode).setAttribute('aria-pressed', scale === mode)
    }
    $('restore-key').disabled = selected.key === track.key
    $('restore-key').title = 'Restore ' + track.key
    panel.setAttribute('aria-busy', selected.key !== active.key)
    showStyles(selected, busy())
    $('key-status').classList.toggle('sr-only', !error)
    $('key-status').textContent =
      error || (busy() ? 'Changing to ' + describe(selected) : describe(active))
    $('export').disabled = busy()
    if (busy()) {
      $('downloads').hidden = true
      $('export').setAttribute('aria-expanded', false)
    } else downloads()
  }

  function mount(t) {
    revision++
    track = t
    active = selected = preference(t)
    display()
    return url(t)
  }

  async function choose(updates) {
    const next = { ...selected, ...updates }
    if (same(next, selected)) return
    const job = ++revision
    selected = next
    display()
    if (!busy()) {
      transition.cancel()
      return
    }
    const before = tempo(active)
    const after = tempo(next)
    const mapTime = (seconds) => position(seconds, track.bars, before, after)
    const newBand = next.style !== active.style || next.mix !== active.mix
    try {
      const changed = await transition.swap(
        new Audio(url(track, null, next)),
        mapTime,
        newBand ? 210 : 140,
      )
      if (job !== revision) return
      if (changed) {
        active = next
        if (next.key === track.key && next.style === original) choices.delete(group(track))
        else choices.set(group(track), { ...next, key: next.key === track.key ? null : next.key })
        refresh(newBand)
      }
    } catch {
      if (job !== revision) return
      selected = active
      display(
        'Could not switch to ' +
          describe(next) +
          '. Still in ' +
          describe(active) +
          '. Check the local server.',
      )
      return
    }
    selected = active
    display()
  }
  key.onchange = () => choose({ key: key.value + ' ' + selected.key.split(' ')[1] })
  $('minor').onclick = () => choose({ key: key.value + ' minor' })
  $('major').onclick = () => choose({ key: key.value + ' major' })
  $('restore-key').onclick = () => choose({ key: track.key })
  return { mount, busy, url, perform, summary }
}
