# Contributing to Code Souls

Issues and pull requests are welcome. A report about a passage that sounds wrong is useful even if you have never written Python.

## Tell us what you heard

Use [Issues](https://github.com/dasmihir15/code-souls/issues) for bugs and ideas. Include a small example you can share, a timestamp, the style and key, the expected behavior and what you heard instead. For a crash, include your OS and the relevant Python, compiler and FFmpeg versions. Remove private paths and tokens from logs. Use [private security reporting](SECURITY.md) for sensitive issues.

## Send a change

1. Fork the repository, create a branch and follow the [quick start](README.md#quick-start) in your fork.
2. Keep the change focused. For a new mapping, describe which programming pattern it represents and why the music should change. Include one example where the theme should stay stable.
3. Run the checks below. Open the player for changes that affect playback. Try pausing, seeking and changing the mix mid-phrase.
4. Open a pull request against `main`. Explain what changed, how you verified it, and any limits or skipped checks. Link related issues. A maintainer reviews changes before merging.

```sh
python -m unittest discover -s tests -v
node --test tests/player.test.mjs
```

Use Python 3.14 with the optional parsers, a C++17 compiler and FFmpeg for full coverage. Some tests skip if tools are missing. Node.js 22.7 or later is only needed for the browser controller tests.

## Where to start

| Question | Files |
| --- | --- |
| How is a function described? | [Python](souls/source.py), [other languages](souls/languages.py), [value relationships](souls/logic.py) |
| What makes a motif or a movement? | [Themes](souls/themes.py), [architecture](souls/architecture.py), [orchestration](souls/orchestra.py) |
| Where do the instruments come from? | [Renderer](souls/synth.cpp), [band](souls/band.h), [styles](souls/styles.py) |
| How does playback follow an edit? | [Watcher](souls/live.py), [player](souls/web/player.js) |

Use synthetic fixtures or code you have permission to contribute. Keep generated audio, downloaded repositories, local notes and credentials out of commits. By submitting code or documentation, you agree to contribute it under the [MIT License](LICENSE). Please follow the [code of conduct](CODE_OF_CONDUCT.md).
