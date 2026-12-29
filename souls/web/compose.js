import { $, request, label } from './ui.js'

export function setupComposer(add) {
  let selection = null
  const dialog = $('composer'),
    form = $('form')
  const warn = (message) => {
    $('problem').textContent = message
    $('problem').hidden = !message
  }
  function hint() {
    $('hint').textContent =
      $('method').value === 'literal'
        ? 'One Python file, up to 200 lines and 3,000 tokens. No import statements.'
        : $('method').value === 'album'
        ? 'One track per subsystem. Choose up to 16,000 files and 64 MiB of code. MP3 audio uses about 58 MB per hour.'
        : 'Choose up to 12 MiB of code. Longer projects share phrases to keep the music under eight minutes.'
  }
  hint()
  $('method').onchange = hint
  function switchSource(files, active) {
    selection = files
    const git = active === 'github'
    $('remote').hidden = !git
    $('syntax').hidden = !!files || git
    for (const tab of ['paste', 'choose', 'folder', 'github'])
      $(tab).setAttribute('aria-pressed', tab === active)
    $('selection').hidden = !files
    $('code').hidden = !!files || git
    warn('')
  }
  $('new').onclick = () => dialog.showModal()
  $('paste').onclick = () => {
    switchSource(null, 'paste')
    $('code').focus()
  }
  $('github').onclick = () => {
    switchSource(null, 'github')
    $('repo').focus()
  }
  $('choose').onclick = () => $('files').click()
  $('folder').onclick = () => $('directory').click()
  function pick(e) {
    const dir = e.target.id === 'directory'
    const extensions = $('files').accept.split(',')
    const ignore =
      /^(\.|venv$|env$|build$|dist$|vendor$|target$|obj$|DerivedData$|Pods$|node_modules$|site-packages$|__pycache__$)/
    const files = [...e.target.files].filter(
      (f) =>
        extensions.some((suffix) => f.name.endsWith(suffix)) &&
        !/\.(min\.js|d\.ts)$/.test(f.name) &&
        !f.webkitRelativePath
          .split('/')
          .slice(1)
          .some((d) => ignore.test(d)),
    )
    e.target.value = ''
    if (!files.length)
      return warn('Choose Python, JavaScript, TypeScript, Rust, Go, Java, C, C++, C# or Swift.')
    if (files.length > 16000 || files.reduce((n, f) => n + f.size, 0) > 64 * 1024 * 1024)
      return warn('Choose up to 16,000 files and 64 MiB of code.')
    if (files.length > 3000 || files.reduce((n, f) => n + f.size, 0) > 12 * 1024 * 1024) {
      $('method').value = 'album'
      hint()
    }
    switchSource(files, dir ? 'folder' : 'choose')
    $('name').value = (
      dir ? files[0].webkitRelativePath.split('/')[0] : files[0].name.replace(/\.[^.]+$/, '')
    ).slice(0, 80)
    $('selection').textContent =
      files.length +
      ' source file' +
      (files.length === 1 ? '' : 's') +
      ' selected\n\n' +
      files
        .slice(0, 10)
        .map((f) => f.webkitRelativePath || f.name)
        .join('\n') +
      (files.length > 10 ? '\n…' : '')
  }
  $('files').onchange = pick
  $('directory').onchange = pick
  $('code').onkeydown = (e) => {
    if (
      e.key === 'Tab' &&
      !e.shiftKey &&
      e.currentTarget.selectionStart !== e.currentTarget.selectionEnd
    ) {
      e.preventDefault()
      const field = e.currentTarget
      field.setRangeText(
        field.value.slice(field.selectionStart, field.selectionEnd).replace(/^/gm, '    '),
        field.selectionStart,
        field.selectionEnd,
        'select',
      )
    }
  }
  dialog.oncancel = (e) => {
    if ($('create').disabled) e.preventDefault()
  }
  form.onsubmit = async (e) => {
    e.preventDefault()
    const files = {}
    const git = !$('remote').hidden
    const title = $('name').value.trim() || (git ? '' : 'Untitled')
    warn('')
    const buttons = [...form.elements, dialog.querySelector('.close')]
    let polling
    try {
      buttons.forEach((b) => (b.disabled = true))
      label($('create'), 'Composing…')
      if (git) {
        if (!$('repo').value.trim()) throw new Error('Enter a public GitHub URL.')
      } else if (!selection) {
        if (!$('code').value.trim()) throw new Error('Paste an algorithm or choose files to begin.')
        files['main.' + $('syntax').value] = $('code').value
      } else {
        for (const file of selection) {
          const name = file.webkitRelativePath.split('/').slice(1).join('/') || file.name
          if (Object.hasOwn(files, name))
            throw new Error('Duplicate filename. Try choosing the folder instead.')
          files[name] = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer())
        }
      }
      if ($('method').value === 'album') {
        const text = $('progress')
        text.textContent = 'Finding subsystems…'
        text.hidden = false
        polling = setInterval(async () => {
          try {
            const { message } = await request('progress')
            if (message && !text.hidden) text.textContent = message
          } catch { /* The compose request reports connection errors. */ }
        }, 800)
      }
      const track = await request('compose', {
        files,
        github: git ? $('repo').value.trim() : undefined,
        title,
        mode: $('method').value,
        bpm: Number($('speed').value) || null,
      })
      dialog.close()
      const { remote, ...metadata } = track
      add(metadata, remote || files)
      form.reset()
      hint()
      switchSource(null, 'paste')
    } catch (err) {
      warn(err.message)
    } finally {
      clearInterval(polling)
      $('progress').hidden = true
      buttons.forEach((b) => (b.disabled = false))
      label($('create'), 'Compose')
    }
  }
}
