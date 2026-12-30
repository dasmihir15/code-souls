import { $, request, time } from './ui.js'

const sourceKey = t => t.sourceId || (t.trackNumber ? t.id.slice(0, t.id.lastIndexOf('/')) : t.id)

function drawTheme({ cues, languageStudy }, index) {
  const { theme, melody, beats, reason, file, name, line } = cues[index]
  $('subject').hidden = !theme || !beats
  if ($('subject').hidden) return
  $('reason').textContent = reason
  const previous = cues.slice(0, index).findLast((c) =>
    c.theme && (c.file !== file || c.name !== name || c.line !== line),
  )
  const differences = previous && !melody
    ? theme.flatMap((step, i) => step === previous.theme[i] ? [] : [i + 1])
    : []
  if (languageStudy) {
    const reference = cues[0]
    const same = theme.filter((step, i) => step === reference.theme[i]).length
    $('variation').textContent = cues[index].lead === undefined
      ? ''
      : cues[index].language === reference.language
        ? reference.language + ' reference'
        : same + ' of ' + theme.length + ' match ' + reference.language
  } else {
    $('variation').textContent = differences.length === 1 ? 'Note ' + differences[0] + ' changes' : ''
  }
  // Repository scores include the performed scale degrees. Older recordings
  // and small studies use the five positions of the source theme.
  const contour = melody || theme
  const points = contour.map((value, i) => [8 + 24 * i, 48 - (value ?? 0) * 40 / (melody ? 7 : 4)])
  const description = melody ? 'Lead scale degrees, ' : 'Theme positions out of five, '
  $('contour').setAttribute('aria-label', description +
    contour.map((v, i) => beats[i] === null ? 'rest' : v + 1).join(', '))
  const sounded = points.filter((_, i) => contour[i] !== null)
  $('melody').setAttribute('points', sounded.map((p) => p.join(',')).join(' '))
  $('points').replaceChildren(...points.map(([x, y], i) => {
    const dot = document.createElementNS('http://www.w3.org/2000/svg', 'circle')
    dot.setAttribute('cx', x)
    dot.setAttribute('cy', y)
    dot.setAttribute('r', 3.5)
    if (beats[i] === null) dot.setAttribute('class', 'rest')
    return dot
  }))
}

export function createScore(seek) {
  const sources = new Map()
  const jumps = new Map()
  let active = null,
    position = 0,
    currentDot,
    track
  function passages() {
    jumps.clear()
    const modules = track.architecture?.sections > 1
    $('passages').setAttribute('aria-label', modules ? 'Jump to a subsystem' : 'Jump to a language')
    $('passages').classList.toggle('modules', modules)
    if (track.languageStudy || modules) {
      for (const cue of track.cues) {
        const label = modules ? cue.section : cue.language
        if (cue.lead === undefined || jumps.has(label)) continue
        const button = document.createElement('button')
        const stamp = document.createElement('small')
        stamp.textContent = time(cue.time)
        button.textContent = label
        button.append(stamp)
        button.title = label + ' · ' + (cue.texture || cue.lead || 'Lead muted')
        button.setAttribute('aria-label', label + ' at ' + stamp.textContent + ' · ' + (cue.lead || 'Lead muted'))
        button.onclick = () => seek(cue.time)
        jumps.set(label, button)
      }
    }
    $('passages').replaceChildren(...jumps.values())
    $('passages').hidden = !jumps.size
  }
  function highlight(cue) {
    if (!cue.beats || $('subject').hidden) return
    const beat = ((position - cue.time) * track.bpm) / 60
    const i = (cue.pulse || cue.beats).findLastIndex((offset) => offset !== null && offset <= beat + 0.001)
    const dot = beat < 8 ? $('points').children[i] : null
    if (dot === currentDot) return
    currentDot?.removeAttribute('aria-current')
    dot?.setAttribute('aria-current', 'true')
    currentDot = dot
  }
  const show = (cue) => {
    if (!cue) return
    drawTheme(track, active)
    highlight(cue)
    const source = sources.get(sourceKey(track))?.[cue.file]
    const stats = track.architecture
    $('arrangement').hidden = !stats
    if (stats) {
      const detail = cue.lead === undefined ? 'Closing theme' :
        cue.section + ' · ' + (cue.lead || 'Lead muted') +
        (cue.support ? ' with ' + cue.support.name : '') + ' · ' + cue.texture
      $('arrangement').textContent = detail + '  /  ' + stats.featuredVoices + ' of ' +
        stats.voices.toLocaleString() + ' voices featured · ' + stats.links.toLocaleString() + ' resolved calls'
    }
    const start = cue.line,
      end = Math.min(cue.end, start + 119)
    $('context').textContent =
      cue.file + ' · ' + (cue.end === start ? 'L' + start : 'L' + start + '–' + cue.end)
    if (cue.support)
      $('context').textContent += ' · with ' + cue.support.name + ' in ' + cue.support.file
    $('context').title = $('context').textContent
    const fallback = track.id.startsWith('local/')
      ? 'The original source is available only in the tab where you composed this track.'
      : 'Source unavailable. The timed score still works.'
    $('snippet').textContent = source
      ? source
          .split('\n')
          .slice(start - 1, end)
          .join('\n') + (end < cue.end ? '\n…' : '')
      : cue.revision
        ? 'Snapshot · ' +
          cue.date +
          '\nCommit · ' +
          cue.revision.slice(0, 10) +
          '\n' +
          cue.lines.toLocaleString() +
          ' lines of code\n\n' +
          cue.detail
        : track.id.startsWith('live/')
          ? 'Live · ' +
            cue.name +
            '\n' +
            cue.detail +
            '\n\nOpen the file in your editor to follow along.'
          : fallback
    $('snippet').scrollTop = 0
  }
  const update = (pos) => {
    position = pos
    const i = Math.max(
      0,
      track.cues.findLastIndex((c) => c.time <= pos),
    )
    if (i === active) {
      if (!$('score').hidden) highlight(track.cues[i])
      return
    }
    const cue = track.cues[i]
    const file = cue.file.split('/').pop()
    $('file').textContent = file
    $('function').textContent = cue.token || cue.name + (cue.kind === 'function' ? '()' : '')
    for (const [language, jump] of jumps) {
      if (cue.lead !== undefined && language === (cue.section || cue.language)) jump.setAttribute('aria-current', 'true')
      else jump.removeAttribute('aria-current')
    }
    $('detail').textContent = track.languageStudy && cue.lead !== undefined
      ? cue.language + ' · ' + (cue.lead || 'Lead muted')
      : (cue.date ? cue.date + ' · ' : '') + cue.detail
    const cues = $('cues')
    if (active !== null) cues.children[active]?.removeAttribute('aria-current')
    active = i
    const button = cues.children[i]
    button.setAttribute('aria-current', 'true')
    if (!$('score').hidden) {
      if (!cues.matches(':hover, :focus-within'))
        cues.scrollTop = button.offsetTop - cues.clientHeight * 0.38
      show(cue)
    }
  }
  async function load() {
    const current = track
    const id = sourceKey(current)
    if (!id.includes('/') && !sources.has(id)) {
      $('snippet').textContent = 'Reading source…'
      try {
        sources.set(id, await request('source/' + id))
      } catch {
        sources.set(id, {})
      }
    }
    if (current === track) {
      show(track.cues[active])
      $('cues').scrollTop = $('cues').children[active].offsetTop - 20
    }
  }
  $('inspect').onclick = () => {
    const open = $('score').hidden
    $('score').hidden = !open
    $('inspect').setAttribute('aria-expanded', open)
    $('view').firstChild.textContent = open ? 'Hide score ' : 'View score '
    if (open) load()
  }
  function mount(next, files) {
    track = next
    active = null
    passages()
    if (files) sources.set(sourceKey(track), files)
    $('instrumentation').textContent = track.style + ' · ' + track.instruments.join(', ')
    $('origin').textContent =
      (track.repository ? track.repository + ' · ' : '') +
      (track.version ? 'v' + track.version + ' · ' : '') +
      track.files +
      ' file' +
      (track.files === 1 ? '' : 's') +
      ' · ' +
      track.functions +
      ' functions'
    $('warnings').hidden = !track.warnings.length
    $('arrangement').hidden = !track.architecture
    $('warnings').textContent =
      track.warnings.slice(0, 3).join(' · ') +
      (track.warnings.length > 3 ? ' · ' + (track.warnings.length - 3) + ' more in JSON' : '')
    $('cues').replaceChildren(
      ...track.cues.map((cue) => {
        const button = document.createElement('button')
        const stamp = document.createElement('small')
        stamp.textContent = time(cue.time)
        const name = document.createElement('span')
        const caption = cue.token || (cue.date ? cue.date.slice(0, 4) + ' · ' : '') + cue.name
        name.textContent = !track.languageStudy
          ? caption
          : cue.lead === undefined ? 'Coda' : cue.language + ' · ' + cue.detail.split(' · ')[0]
        button.append(stamp, name)
        button.title = cue.file + ' · ' + cue.detail
        if (cue.support) button.title += ' (' + cue.support.name + ')'
        button.onclick = () => seek(cue.time)
        return button
      }),
    )
    update(0)
    if (!$('score').hidden) load()
  }
  return { mount, update, forget: (id) => sources.delete(id) }
}
