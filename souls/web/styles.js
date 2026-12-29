import { $ } from './ui.js'

export const original = 'original'
export const fullMix = 15

// Convert the playhead through beats. The three-second release at the end
// belongs to the room and has the same duration at every tempo.
export function position(seconds, bars, from, to) {
  if (from === to) return seconds
  const end = (bars * 240) / from
  return seconds <= end ? (seconds * from) / to : (bars * 240) / to + (seconds - end)
}

export function layers(preset, mix) {
  return preset.layers.filter((_, i) => mix & (1 << i))
}

export function performance(track, preset, mix) {
  if (!preset) return track
  const bpm = preset.bpm || track.bpm
  const convert = (seconds) => position(seconds, track.bars, track.bpm, bpm)
  const duration = Number(((track.bars * 240) / bpm + 3).toFixed(3))
  const cues = track.cues.map((cue) => {
    const detail = cue.detail.split(' · ').at(track.mode === 'literal' ? -1 : 0)
    return {
      ...cue,
      time: Number(convert(cue.time).toFixed(3)),
      detail: detail === (cue.lead || 'Piano') + ' theme' ? 'Theme' : detail,
      ...(cue.lead ? { lead: mix & 1 ? preset.layers[0] : null } : {}),
    }
  })
  return {
    ...track,
    style: preset.title,
    instruments: layers(preset, mix),
    bpm,
    duration,
    cues,
    change: track.change == null ? undefined : convert(track.change),
    bytes: Math.round(duration * 16000),
  }
}

export function createStyles(presets, choose) {
  if (!Object.keys(presets).length) return () => {}
  const buttons = new Map()
  const row = $('styles')
  const mixer = $('layers')
  let choice
  for (const [id, title] of [
    [original, 'Original'],
    ...Object.entries(presets).map(([id, preset]) => [id, preset.title]),
  ]) {
    const button = document.createElement('button')
    button.textContent = title
    button.title = presets[id]?.layers.join(' · ') || 'Return to the original arrangement'
    button.onclick = () => {
      if (choice.style !== id) return choose({ style: id, mix: fullMix })
    }
    buttons.set(id, button)
    row.append(button)
  }
  const switches = [1, 2, 4, 8].map((bit) => {
    const button = document.createElement('button')
    button.onclick = () => {
      const mix = choice.mix ^ bit
      if (mix) return choose({ mix })
    }
    mixer.append(button)
    return button
  })

  return (selected, busy) => {
    choice = selected
    row.hidden = false
    row.setAttribute('aria-busy', busy)
    for (const [id, button] of buttons) {
      button.setAttribute('aria-pressed', id === selected.style)
    }
    const preset = presets[selected.style]
    mixer.hidden = !preset
    if (!preset) return
    switches.forEach((button, i) => {
      const bit = 1 << i
      const on = Boolean(selected.mix & bit)
      button.textContent = preset.layers[i]
      button.setAttribute('aria-pressed', on)
      button.setAttribute('aria-disabled', selected.mix === bit)
      button.title =
        selected.mix === bit
          ? 'Keep at least one layer playing'
          : (on ? 'Mute ' : 'Enable ') + preset.layers[i]
    })
  }
}
