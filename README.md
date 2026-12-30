# Code Souls

**What does a refactor sound like?** Code Souls turns source code into instrumental music. Play a repository, follow the function behind a phrase, or let the music change as you edit.

**[Listen in your browser](https://codesouls.alchemistmkd.com/)** · [Hear cJSON on guitar](https://codesouls.alchemistmkd.com/#cjson) · [Explore the Gson album](https://codesouls.alchemistmkd.com/#gson/album)

**Code Souls runs locally on your machine.** Your source code and generated music are never uploaded by Code Souls. No account, cloud processing or AI API is required. [Where your code goes](#where-your-code-goes)

In [Sorting Variations](https://codesouls.alchemistmkd.com/#sorting), two ways to write merge sort share eight of their nine opening notes. At 0:48, quicksort borrows the first function’s name and gets a different melody. [Compare the source](examples/sorting).

![Three melodies from Sorting Variations. The merge sort rewrite raises the seventh note from A to B. Quicksort follows a different contour.](docs/sorting.svg)

[Quick start](#quick-start) · [Listening guide](docs/guide.md) · [How the music works](docs/guide.md#how-the-music-works) · [Contribute](CONTRIBUTING.md)

## Quick start

The website plays pre-recorded examples. To compose music from your own code, run the player locally.

Use **Python 3.14**, Git, a C++17 compiler available as `c++`, and FFmpeg with the `libmp3lame` encoder. The following commands work in a macOS or Linux shell. On macOS the Xcode Command Line Tools provide the compiler. On Ubuntu the `g++` and `ffmpeg` packages provide the audio tools.

```sh
git clone https://github.com/dasmihir15/code-souls.git
cd code-souls
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary=:all: -r requirements.txt
python -m souls serve
```

Open [127.0.0.1:8765](http://127.0.0.1:8765/) once the address appears in the terminal. The first run builds the synthesizer and records the examples. Press **Play** on [Sorting Variations](http://127.0.0.1:8765/#sorting), then **View score**. Jump to **0:24** for the rewrite and **0:48** for quicksort. Stop the server with Ctrl+C.

For your own piece, choose **New composition** and select a folder, paste code, or enter a public GitHub URL. Use **Style** to hear the same music as classical, jazz, blues, rock or EDM. Change the key during playback or mute individual layers. Export MP3, MIDI or a timed JSON score.

**Python only?** Skip the pip step. You can make a MIDI file with the standard library alone, even without a C++ compiler or FFmpeg.

```sh
python3.14 -m souls render examples/fibonacci -o out/fibonacci.mid
```

## Pick a listening mode

| To hear | Run from the repository root |
| --- | --- |
| A single symphony of up to eight minutes | `python -m souls render examples/sorting -o out/sorting.mp3` |
| A separate track for each subsystem | `python -m souls album /path/to/project -o out/album` |
| A changing soundtrack as you save files | `python -m souls serve --watch /path/to/project` and select **Live** |
| The difference between two implementations | `python -m souls compare examples/iterative.py examples/recursive.py -o out/change.mp3` |
| A Git project growing over time | `python -m souls history /path/to/repo -o out/history.mp3` |

Replace the example paths with your own. Stop an existing server before starting Live on the same port. A minute of stereo MP3 takes about 0.96 MB. Albums include separate MIDI files, scores and a playlist.

To play six open-source libraries, including Gson and Alamofire, run `python -m souls examples --repositories` before starting the player. This optional download renders one symphony and a subsystem album per release. Allow several minutes and extra disk space. See the [listening notes](docs/guide.md#listen-to-six-repositories) for timings and coverage.

## How does code become music?

- **Melody** comes from operations, branches and how values move through a function. Rename the variables consistently and the theme can stay intact. Change a recursive step and a single note can move. In larger projects the opening notes return over changing chords.
- **Arrangement** gives related functions parts to play together. Shared helpers can answer callers. Loops can become harp patterns.
- **Form** groups a large project into passages. A symphony selects representative voices. An album gives each subsystem room for its own track.

Python uses its built-in syntax tree. The optional parsers add JavaScript, TypeScript, Rust, Go, Java, C, C++, C# and Swift. Try [one algorithm in all ten languages](docs/guide.md#hear-one-algorithm-in-ten-languages).

The same inputs, settings and compiler environment produce the same score. Similar melodies do not prove equivalent behavior. The [guide](docs/guide.md) explains the mapping, file limits and what the compiler can miss.

## Where your code goes

When you choose local files or paste code, the browser sends the source to the Code Souls server on your own computer (`127.0.0.1`). The compiler reads the code without running your project and generates the music locally. Keep the server local.

Once installed, you can compose from local files offline. Importing a public GitHub repository or downloading optional examples uses the network. When reading history from a partial clone, Git may fetch missing data from the remote.

Saved scores and MIDI markers can include file paths, function names and token values. Review exports before sharing them. See [data and limits](docs/guide.md#data-and-limits).

## Contribute

[Issues](https://github.com/dasmihir15/code-souls/issues) and pull requests are welcome. For a musical change, a short before-and-after example with timestamps helps us hear what you hear. See [Contributing](CONTRIBUTING.md), the [code of conduct](CODE_OF_CONDUCT.md) and [security reporting](SECURITY.md).

## License

The original Code Souls software and documentation are available under the [MIT License](LICENSE) © 2026 Mihir Kumar Das. See [third-party notices](THIRD_PARTY_NOTICES.md) for optional tools, example projects and the scope of this license.
