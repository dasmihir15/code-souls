import { $, time, request, problem } from './ui.js'

const number = n => String(n).padStart(2, '0')
export const nameOf = t => t.album?.title || t.title
export const baseId = t => t.sourceId || t.album?.id || t.id
export const albumTime = seconds => {
  const n = Math.round(seconds)
  return n < 3600 ? time(n) : Math.floor(n / 3600) + ':' + number(Math.floor(n / 60) % 60) + ':' + number(n % 60)
}

export function locationOf(track, take) {
  const base = baseId(track)
  if (take.trackNumber) return base + '/album/' + take.trackNumber
  return base + (track.classic === take ? '/old' : '')
}

export function resolveRecording(tracks, link) {
  const track = tracks.find(t => [baseId(t), t.id, baseId(t) + '/old', baseId(t) + '/album'].includes(link)
    || link.startsWith(baseId(t) + '/album/'))
  if (!track) return null
  const n = link.split('/album/')[1]
  const album = track.album && (link.endsWith('/album') || n !== undefined)
  const item = album && track.album.tracks.find(t => t.trackNumber === Number(n || 1))
  return { track, take: link.endsWith('/old') && track.classic || track, item }
}

// Two symphonies can have different tempi and numbers of bars. Keep the same
// fraction of the music when comparing, and the same offset into the decay.
export function compareTime(seconds, from, to) {
  const a = from.duration - 3, b = to.duration - 3
  return seconds <= a ? seconds * b / a : Math.min(to.duration, b + seconds - a)
}

export function createEditions(change) {
  let track, take, album, pending = 0
  const cache = new Map()
  const list = $('tracklist')
  const busy = value => $('editions').setAttribute('aria-busy', value)
  function cancel() {
    pending++
    busy(false)
  }
  async function playItem(item, play) {
    if (!item) return
    const job = ++pending
    busy(true)
    try {
      const next = cache.get(item.id) || await request('track/' + item.id)
      if (job !== pending) return
      cache.set(item.id, next)
      await change(next, play)
    } catch (error) {
      if (job === pending) problem(error.message)
    } finally {
      if (job === pending) busy(false)
    }
  }

  $('latest').onclick = () => change(track)
  $('classic').onclick = () => change(track.classic)
  $('open-album').onclick = () => {
    if (take.trackNumber) $('album-view').scrollIntoView({ block: 'nearest' })
    else playItem(track.album.tracks[0])
  }

  function build(next) {
    album = next
    $('album-label').textContent = album.title
    const zip = $('album-zip')
    zip.href = '/music/' + album.id + '/album.zip'
    zip.download = album.title.replace(/[\\/]/g, '-') + ' — Album.zip'
    zip.title = 'Original MP3s, MIDI, scores and playlist · ' + (album.bytes / 1e6).toFixed(1) + ' MB of audio'
    $('album-warnings').hidden = !album.warnings.length
    $('album-warnings').textContent = album.warnings.join(' · ')
    list.replaceChildren(...album.tracks.map(item => {
      const button = document.createElement('button')
      const values = [
        number(item.trackNumber), item.trackTitle, item.style,
        item.key, item.bpm + ' BPM', time(item.duration),
      ]
      for (const value of values) {
        const cell = document.createElement('span')
        cell.textContent = value
        button.append(cell)
      }
      button.title = item.files + ' files · ' + item.lines.toLocaleString() + ' lines · ' + item.role
      button.onclick = () => playItem(item, true)
      return button
    }))
  }

  function updateMix(summary) {
    if (!take?.trackNumber) return
    let duration = 0, changed = false
    album.tracks.forEach((item, i) => {
      const { style, key, bpm, duration: seconds } = summary(item)
      duration += seconds
      if (style !== item.style || key !== item.key) changed = true
      const cells = list.children[i].children
      cells[2].textContent = style
      cells[3].textContent = key
      cells[4].textContent = bpm + ' BPM'
      cells[5].textContent = time(seconds)
    })
    $('album-stats').textContent = album.tracks.length + (album.tracks.length === 1 ? ' track' : ' tracks')
      + ' · ' + albumTime(duration) + ' · ' + album.files.toLocaleString() + (album.files === 1 ? ' file' : ' files')
    const zip = $('album-zip')
    zip.lastChild.textContent = changed ? 'Download original album' : 'Download album'
    $('album-stats').textContent += ' · ' + (album.bytes / 1e6).toFixed(1) +
      (changed ? ' MB of original MP3s' : ' MB of MP3s')
  }

  function mount(parent, current) {
    if (parent !== track) cache.clear()
    track = parent
    take = current
    const open = !!take.trackNumber
    $('editions').hidden = !track.album || !!track.trackNumber
    $('now-track').hidden = !open
    $('album-view').hidden = !open
    if (!track.album) return
    $('latest').setAttribute('aria-pressed', !open && take === track)
    $('classic').hidden = !track.classic
    $('classic').setAttribute('aria-pressed', take === track.classic)
    $('open-album').textContent = 'Album · ' + track.album.tracks.length
    $('open-album').setAttribute('aria-pressed', open)
    if (!open) return
    cache.set(take.id, take)
    if (album !== track.album) build(track.album)
    $('now-track').textContent = number(take.trackNumber) + ' / ' + number(album.tracks.length) + '   ' + take.trackTitle
    for (const [i, button] of [...list.children].entries()) {
      if (i === take.trackNumber - 1) button.setAttribute('aria-current', 'true')
      else button.removeAttribute('aria-current')
    }
  }
  return { mount, playItem, cancel, updateMix }
}
