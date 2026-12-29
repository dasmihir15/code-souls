import { $, icon } from './ui.js'

// Only the active player drives the timeline. A silent second player can load,
// seek and start while the first one is still audible.
function ready(audio, signal) {
  signal.throwIfAborted()
  if (audio.error) throw new Error('Audio unavailable')
  if (audio.readyState >= 3 && !audio.seeking) return Promise.resolve()
  return new Promise((resolve, reject) => {
    const cleanup = () => {
      clearTimeout(timeout)
      audio.removeEventListener('canplay', loaded)
      audio.removeEventListener('seeked', loaded)
      audio.removeEventListener('error', failed)
      signal.removeEventListener('abort', failed)
    }
    const loaded = () => {
      if (audio.seeking || audio.readyState < 3) return
      cleanup()
      resolve()
    }
    const failed = () => {
      cleanup()
      reject(new Error('Audio unavailable'))
    }
    const timeout = setTimeout(failed, 12000)
    audio.addEventListener('canplay', loaded)
    audio.addEventListener('seeked', loaded)
    audio.addEventListener('error', failed)
    signal.addEventListener('abort', failed)
  })
}

export function discard(audio) {
  audio.pause()
  audio.removeAttribute('src')
  audio.load()
  audio.remove()
}

export function createTransition(current, bind) {
  let pending, fade, context, master
  const channels = new WeakMap()
  let volume = Number($('volume').value)
  let muted = false

  // Both players feed one output. Muting it keeps both media clocks running
  // at normal resolution, even while a new player is being cued silently.
  function connect(audio, initial) {
    if (!window.AudioContext || channels.has(audio)) return
    try {
      if (!context) {
        context = new window.AudioContext()
        master = context.createGain()
        master.gain.value = muted ? 0 : volume
        master.connect(context.destination)
      }
      const gain = context.createGain()
      gain.gain.value = initial
      const source = context.createMediaElementSource(audio)
      source.connect(gain).connect(master)
      channels.set(audio, { source, gain })
      audio.volume = 1
      audio.muted = false
    } catch {
      // Plain media playback still works if Web Audio is unavailable.
    }
  }
  function play() {
    connect(current(), 1)
    if (context?.state === 'suspended') context.resume().catch(() => {})
    return current().play()
  }
  function release(audio) {
    const channel = channels.get(audio)
    channel?.source.disconnect()
    channel?.gain.disconnect()
    channels.delete(audio)
    discard(audio)
  }
  function mix() {
    const active = current()
    if (master) master.gain.value = muted ? 0 : volume
    if (!channels.has(active)) {
      active.muted = muted
      active.volume = volume
    }
  }
  function levels() {
    mix()
    icon($('mute'), muted || !volume ? 'mute' : 'volume')
    $('mute').setAttribute('aria-label', muted || !volume ? 'Unmute' : 'Mute')
    $('volume').value = muted ? 0 : volume
  }
  $('volume').oninput = () => {
    volume = Number($('volume').value)
    muted = false
    levels()
  }
  $('mute').onclick = () => {
    muted = volume ? !muted : false
    if (!volume) volume = 0.8
    levels()
  }
  levels()

  function finish() {
    if (!fade) return
    clearTimeout(fade.timer)
    release(fade.old)
    fade = null
    const gain = channels.get(current()).gain.gain
    gain.cancelScheduledValues(context.currentTime)
    gain.value = 1
  }
  function cancel() {
    pending?.abort()
    finish()
  }
  function crossfade(old, milliseconds) {
    const from = channels.get(old)?.gain.gain
    const to = channels.get(current())?.gain.gain
    if (!from || !to || old.paused) {
      if (to) to.value = 1
      release(old)
      mix()
      return
    }
    const start = context.currentTime
    const end = start + milliseconds / 1000
    from.setValueAtTime(1, start)
    from.linearRampToValueAtTime(0, end)
    to.setValueAtTime(0, start)
    to.linearRampToValueAtTime(1, end)
    fade = { old, timer: setTimeout(finish, milliseconds + 50) }
  }

  async function swap(incoming, position = null, milliseconds = 140) {
    pending?.abort()
    const job = new AbortController()
    const old = current()
    pending = job
    job.signal.addEventListener('abort', () => release(incoming), { once: true })
    const target = () =>
      typeof position === 'function' ? position(old.currentTime) : (position ?? old.currentTime)
    try {
      incoming.volume = 0
      incoming.preload = 'auto'
      incoming.loop = old.loop
      incoming.currentTime = target()
      await ready(incoming, job.signal)
      job.signal.throwIfAborted()
      if (channels.has(old)) connect(incoming, 0)
      if (!old.paused) await incoming.play()
      job.signal.throwIfAborted()
      // The old song can advance, loop, or be scrubbed during a network seek.
      // Correct after loading, rather than returning to the time of the click.
      for (let i = 0; i < 3 && Math.abs(incoming.currentTime - target()) > 0.035; i++) {
        incoming.currentTime = target()
        await ready(incoming, job.signal)
        job.signal.throwIfAborted()
      }
      if (!old.paused && incoming.paused) {
        await incoming.play()
        job.signal.throwIfAborted()
      }
      if (old.paused) {
        incoming.pause()
        if (incoming.currentTime !== target()) incoming.currentTime = target()
      }
      incoming.loop = old.loop
      finish()
      bind(incoming)
      crossfade(old, milliseconds)
      return true
    } catch (error) {
      if (job.signal.aborted) return false
      release(incoming)
      throw error
    } finally {
      if (pending === job) pending = null
    }
  }
  return { play, swap, cancel, finish }
}
