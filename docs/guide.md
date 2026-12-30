# Code Souls listening guide

[Quick start](../README.md#quick-start) · [Command line](#command-line) · [How it works](#how-the-music-works) · [Data and limits](#data-and-limits)

Listen to a codebase as an instrumental. Follow the function behind each phrase, compare two releases, or let the music change as you work. The compiler reads syntax without importing or running the submitted project.

## Listen

From the repository root, use Python 3.14, a C++17 compiler named `c++`, and FFmpeg with `libmp3lame`. Git is needed for history features. The renderer builds itself on the first MP3 export. Python scores and MIDI export work with the standard library alone.

```sh
# In the activated Python 3.14 environment, install all nine optional parsers. Python has a built-in parser.
python -m pip install --only-binary=:all: -r requirements.txt

# Optional. Download four pinned Python package versions.
python -m souls examples --libraries

# Optional. Build one symphony and a subsystem album per release.
python -m souls examples --repositories

# Watch this project. Omit --watch . to use the player without the watcher.
python -m souls serve --watch .
```

Visit [the local player](http://127.0.0.1:8765/). Press Ctrl+C in the server terminal to stop it. Use `--port 8766` for another player. The default server binds to the loopback interface. It is designed for a single user on a trusted computer.

The player builds missing examples on first use. A Python-only setup gets Fibonacci, Sorting Variations, Merge Sort and a literal token study. With the parsers installed, the two multilingual studies also build offline. To regenerate the bundled examples after a compiler upgrade, use `python -m souls examples --replace`. Add `--libraries` for the Python packages, `--repositories` for the six repository recordings, or both. Your personal recordings stay untouched.

### Listen to six repositories

After building with `--repositories`, open [Google UUID](http://127.0.0.1:8765/#google_uuid) and press **Play**. With repeat off, the player advances through the repositories in order. Choose a listening mode under the title.

- **Symphony** gives related files their own passages. Open **View score** to follow the lead and its replies. In [cJSON](http://127.0.0.1:8765/#cjson), listen for the guitar’s first three notes at 0:00 and again at 0:10. The second time, the line climbs higher. At 4:12 the piano brings the opening back to close the piece.
- **Album** starts a sequence of standalone tracks. The transport moves within that album and stops at the end. Choose a track in the list, or select **Download album** for an offline ZIP with the original MP3s, MIDI files, cue sheets and playlist. **Export** saves the individual track with your current mix.

| Release | Source files | Partial | Symphony | Album | Tracks |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Google UUID 1.6.0](https://github.com/google/uuid/tree/v1.6.0) | 21 | 0 | [2:14](http://127.0.0.1:8765/#google_uuid) | [4:24](http://127.0.0.1:8765/#google_uuid/album) | 3 |
| [Gson 2.11.0](https://github.com/google/gson/tree/gson-parent-2.11.0) | 249 | 0 | [5:19](http://127.0.0.1:8765/#gson) | [22:33](http://127.0.0.1:8765/#gson/album) | 9 |
| [cJSON 1.7.18](https://github.com/DaveGamble/cJSON/tree/v1.7.18) | 101 | 38 | [4:20](http://127.0.0.1:8765/#cjson) | [8:24](http://127.0.0.1:8765/#cjson/album) | 3 |
| [nlohmann/json 3.11.3](https://github.com/nlohmann/json/tree/v3.11.3) | 463 | 138 | [6:29](http://127.0.0.1:8765/#nlohmann_json) | [39:03](http://127.0.0.1:8765/#nlohmann_json/album) | 12 |
| [Newtonsoft.Json 13.0.3](https://github.com/JamesNK/Newtonsoft.Json/tree/13.0.3) | 933 | 0 | [6:43](http://127.0.0.1:8765/#newtonsoft_json) | [44:46](http://127.0.0.1:8765/#newtonsoft_json/album) | 12 |
| [Alamofire 5.10.2](https://github.com/Alamofire/Alamofire/tree/5.10.2) | 98 | 0 | [5:09](http://127.0.0.1:8765/#alamofire) | [17:33](http://127.0.0.1:8765/#alamofire/album) | 8 |

Together these releases contain 1,865 eligible files under the [usual source filters](#data-and-limits). Partial C and C++ reads are marked in the score. Play the six symphonies in sequence with `renders/Repository-Symphonies.m3u8`. Each `renders/editions/<id>/album.m3u8` uses relative paths. Keep the MP3s next to their playlist. The tagged archives are checked against SHA-256 digests and cached in `.build/repositories/` for offline rebuilds and source viewing.

### Make your own album

Choose **New composition → Folder** or **GitHub**, then **Album by subsystem**. The compiler groups source by package or translation unit. Tests, tools, examples, documentation code and bundled implementations get their own tracks when detected. Tiny files can share a track and large packages split at file boundaries. A single source file stays together. Each track has its own tempo, key, cast and ending. The album has no total time limit.

Each track is a musical summary. Functions in another track do not compete for the lead. The full symphony can capture calls across packages that a standalone track cannot resolve. To hear all sections with one band, change style on the first album track. The next tracks follow that choice. To restore the composed keys, use **Reset**.

The album is rendered locally before it appears on the shelf. At 128 kbps, budget roughly 58 MB of MP3 audio per hour plus MIDI and scores. Only the active track's data is needed for playback. The ZIP is made when you download it.

For scale, a local run on one million synthetic Python lines across 50 equal-sized modules produced 3 hours 32 minutes of music. Its 50 MP3s occupied 203.78 MB. The ZIP with MIDI, JSON scores and a playlist was 210.53 MB. Package boundaries affect both the number of tracks and the final size.

### Hear different computations in the same language

Choose the [architecture example folder](../examples/architecture) in Album mode. The three Python files use the same four function names. The range scan repeats a figure to follow its loops. The asynchronous request and response take turns in the same phrase. The bouncing ball uses the intervals associated with multiplication and subtraction. Set the tempo to 80 BPM and select D minor to compare their rhythms and melodies on the same terms.

### Hear one algorithm in ten languages

Open [Ten Languages](http://127.0.0.1:8765/#ten_languages), choose **Original** and press **Play**. Jump between language buttons under the player. **View score** shows the function currently playing and compares its nine theme positions to Python. The [ten source files](../examples/ten_languages) all compute recursive Fibonacci, using different names and syntax.

| Start | Language | Lead | Start | Language | Lead |
| --- | --- | --- | --- | --- | --- |
| 0:00 | Python | Piano | 1:00 | Java | Cello |
| 0:12 | JavaScript | Harp | 1:12 | C | Clean guitar |
| 0:24 | TypeScript | Celesta | 1:24 | C++ | Plucked synth |
| 0:36 | Rust | Piano with strings | 1:36 | C# | Organ |
| 0:48 | Go | Electric piano | 1:48 | Swift | Bowed strings |

Each opening plays **D–A–F–C–A–D–G–G–A** in D minor at 80 BPM. At six seconds the echoes enter. The next translation starts at twelve seconds. The piano returns at 2:00 and the track ends at 2:09. All ten openings have the same nine pitches and attack times. Switching bands gives every language the band's lead and adjusts the jump times to the new tempo.

To make your own comparison, choose **New composition → Folder**. Give each language a separate file containing one named function. Number the files to choose their order. Symphonic mode gives each translation four bars when the project has 4–10 distinct languages, one function per file, and at most 350 lines. The first subject sets the home key and tempo. The comparison counts matching positions in the theme, including rests in later phrases. It cannot establish that two programs are equivalent.

Try changing the second recursive call from `n - 2` to `n - 3` and giving the function three base cases. In the same key, only the eighth note of the opening moves, from G to A. The second echo also arrives a beat later.

### Hear a rewrite

Open [Sorting Variations](http://127.0.0.1:8765/#sorting) and choose **View score**. Press Play, or click the time of a phrase to jump to it. The piece is in E minor at 80 BPM. All three passages come from the files in [examples/sorting](../examples/sorting).

| Original | What to listen for |
| --- | --- |
| 0:00 | `order` divides a list in half and merges the results using two indices. The opening rises from E to D and returns to E. |
| 0:06 | Harp and celesta start on the same pitch, move apart, and meet on the next chord. |
| 0:24 | `weave` reverses the two halves and pops values from their ends. Eight of nine notes stay the same. The seventh moves up from A to B. |
| 0:48 | Quicksort uses the original name `order`. Its comparisons around a pivot produce a new opening. |
| 1:12 | The first five notes of the original theme return over the closing chords. |

In **Main theme**, the dots show the five positions used in short studies. For repository symphonies and album tracks they show the actual scale degrees of the lead, from the tonic up to the octave. Filled dots mark notes. Hollow dots mark spaces for a reply or a rest. Older recordings without theme data still play and show their original cues.

Choose a **Style** under the track title. Each band plays the melody and harmonic progression of the selected codebase. Switch while playing or paused. You stay on the same beat, so the time in seconds can change. Try switching Fibonacci from Classical at 0:24 to EDM. You will hear the same recursive function at 0:16.

| Style | Tempo | Four layers you can switch on or off |
| --- | --- | --- |
| Classical | Source tempo | Piano, strings, cello, harp |
| Jazz | 120 BPM | Piano, electric piano, upright bass, drums |
| Blues | 96 BPM | Lead guitar, rhythm guitar and keys, bass guitar, drums |
| Rock | 120 BPM | Lead guitar, power chords, bass guitar, drums |
| EDM | 120 BPM | Lead synth, pad and plucks, sub bass, beat |

Tap the **Layers** buttons to change the mix. To hear one instrument on its own, switch off the other three. Selecting a different band starts with all its layers on. **Original** restores the saved arrangement and keeps your chosen key.

Use **Key** to pick one of 12 notes, then choose **Minor** or **Major**. Changing the key keeps the tempo and position. **Reset** restores the original key. The player remembers each track's mix until you reload the page. Both Requests releases share one selection for a like-for-like comparison.

The listening times below use **Original**. Requests requires the optional `--libraries` build. The multilingual studies require the optional parsers.

| Listen for | Where to find it |
| --- | --- |
| The loop and the recursive echoes | **Fibonacci** introduces the loop at 0:06. The melody returns at 0:24 and the echoes enter at 0:30. |
| A change between releases | Select **Requests**, then **Hear the change**. Switch between 2.32.3 and 2.32.4 at 0:11 to compare the melody of `super_len`. |
| A single algorithm in three languages | **Three Languages** starts with Python, changes to JavaScript at 0:24 and Rust at 0:48. |
| A short experiment | **Fibonacci · Literal** plays the tokens of the recursive file. A newline creates a rest. |

**New composition** takes pasted source, individual files, a directory, or a public GitHub repository URL. Select a cue in **View score** to seek to a phrase. Files with syntax errors are generally reported and skipped in a larger project. With a single file the editor asks you to fix the error. For C and C++ files with preprocessor directives, the parser can keep complete functions from a partial parse. If no complete function survives, intact declarations and statements can form a module voice. The score reports how many functions or fragments were kept. The compiler never runs a preprocessor or opens headers named in the source.

**Export** uses the selected style, layers, key and tempo while leaving your saved recording untouched. Choose stereo MP3 at 128 kbps, standard MIDI, or JSON containing notes, timings, source references and waveform data. At that bitrate a minute takes about 0.96 MB. Synthesized instruments, reverb and mixing are baked into the MP3. MIDI exports use General MIDI programs with drums on channel 10. Playback depends on the receiving instrument bank.

## Live listening

Run `python -m souls serve --watch /path/to/project`. Choose **Live**, then press **Play**. The first take sets the key, tempo and starting harmonic pattern for the session. Saved edits, checkouts and merges are observed through the files on disk. Unsaved editor buffers and remote branches do not trigger updates.

- The server checks metadata once a second, waits 2.5 seconds for saves to settle, and compiles a complete new score. If the notes stay identical after a rename, it updates the source labels and MIDI markers while the same audio continues playing.
- The browser preloads the next take and begins a roughly 1.1-second crossfade at a two-bar boundary, starting near the most changed phrase. Each take keeps the selected style, layers, tempo and key. Background tab throttling may delay a transition.
- Larger scores carry a response from the average note positions in the primary and supporting groups. In short studies Live adds a quiet three-note response from the average positions of notes 2, 5 and 8 in each group. A digest of the syntax subtly varies the dynamics. The original arrangement plays the response on harp. The selected band can pass it to another instrument, so changes to accompanying functions can affect the music too.
- Once a take is playing, a new syntax error leaves it in place. Warnings already present in the last accepted take allow edits elsewhere to keep playing.
- The two most recent distinct takes are held in memory. Export anything you want to keep. Choosing a library track leaves Live playback. Stopping the server stops watching.

## Command line

Run these commands from the Code Souls directory. Output paths are examples. Existing files are protected unless you specify `--replace`. New albums require an unused directory.

```sh
python -m souls render examples/fibonacci -o out/fibonacci.mp3
python -m souls render examples/sorting -o out/variations.mp3
python -m souls compare examples/sorting/01_merge.py examples/sorting/02_merge_rewritten.py -o out/rewrite.mp3
python -m souls render examples/fibonacci/02_recursive.py --mode literal -o out/tokens.mid
python -m souls render examples/polyglot -o out/languages.mp3 --bpm 80
python -m souls render examples/ten_languages -o out/ten-languages.mp3
python -m souls render https://github.com/expressjs/express -o out/express.mp3
python -m souls compare examples/iterative.py examples/recursive.py -o out/edit.mp3
python -m souls compare /path/to/repo --revs HEAD~1 HEAD -o out/merge.mp3
python -m souls history /path/to/repo --steps 8 -o out/history.mp3
python -m souls contributors /path/to/repo --limit 3 -o out/portraits
python -m souls album /path/to/repo -o out/subsystems
python -m souls album examples/fibonacci https://github.com/serde-rs/json -o out/album
```

- **compare** counts exact note events and selects the eight-bar block with the largest difference. It plays the older excerpt, then the newer one. A shared identity locks both arrangements to the same key and tempo. A score match means no audio change was found. It does not imply equivalent program behavior.
- **history** samples 2–17 evenly spaced snapshots along the first-parent path to HEAD. Each available snapshot gets eight bars. Git objects are read directly. There is no checkout or worktree change. To add a history piece to the player, use `-o renders/history.mp3` and reload the page. If that file exists, choose a fresh output name or back it up before replacing it.
- **contributors** groups each function or standalone module by the most frequently credited author on its nonblank lines in `git blame` at HEAD. The local terminal prints the mapping. Tracks use numbered aliases and shared tuning. This reflects surviving lines and Git identities. It cannot measure authorship, productivity or skill.
- **album** splits one project into subsystems. With two or more input paths, it renders one piece per project. Both forms write a relative M3U8 playlist. Keep the directory together when moving it.

## How the music works

### From syntax to a nine-note theme

1. **Read the structure.** The Python AST and optional Tree-sitter grammars describe operations, branches, loops, indexing, calls and nesting. Each named function gets a voice. Files without named functions get a module voice. The compiler never imports the source or runs its tests.
2. **Follow the values.** [The binding analysis](../souls/logic.py) tracks parameters by position, locals by order and simple copies by their source. It checks for updates that feed back into a loop and for values returned from a calculation. Identifier spelling helps resolve references and supplies the labels in the score. Renaming a function consistently with its calls can leave every audio event identical. MIDI markers and the source fingerprint still change.
3. **Compose the line.** [The theme generator](../souls/themes.py) assigns a nine-dimensional direction to each operation. Addition pulls up, subtraction pulls down, multiplication creates leaps and a loop adds a repeating pulse. For an operation seen `n` times, its weight is multiplied by `min(4, 1 + floor(log2(n)))`. The combined direction is divided by the square root of the sum of squared weights. The first 16 expression events nudge individual notes. Reversing operands in an order-sensitive calculation can invert part of the opening. The composer rounds to five positions, limits jumps and breaks up runs of identical notes.
4. **Listen for larger relationships.** Some patterns give the subject a stronger shape than individual operations. Two states feeding a sum and two smaller recursive inputs added together share a leaping theme. Repeated multiplication can keep the same opening in an accumulator loop and a recursive product. Two calls on a halved input can send a line outward and back. Repeated comparisons partitioning values around a pivot can give it a contrasting turn. The rules use syntax and value relationships, with no lookup by algorithm name.
5. **Arrange the ensemble.** In short studies [the arranger](../souls/compose.py) selects pitches from the current chord’s palette. Loop variables drive harp patterns. Simple decrements in recursive calls set up to two echo delays. A caller can quote the first three positions of a resolved helper’s theme. A unique definition in the same file takes precedence, followed by a unique definition in the project. Ambiguous targets are left open.

For Fibonacci, the additive recurrence gives the positions `0 3 1 4 3 0 2 2 3`, counted from zero. In D minor the opening is D–A–F–C–A–D–G–G–A. Both implementations play that line. Their loop and recursive accompaniments differ.

Try **D major** on Fibonacci. The opening becomes D–A–F♯–C♯–A–D–G–G–A. Moving from natural minor to major raises the third, sixth and seventh scale degrees across all instruments. The player always starts from the saved notes, preserving the phrasing, dynamics and stereo positions. Older tracks without saved notes use the accompanying MIDI file, which has coarser timing and dynamics and requires estimated stereo positions.

The style arranger reads the recorded bass, harmony, lead, loops and replies one bar at a time. It adapts the phrasing, articulation and backing to the selected band. For example, the jazz bass walks toward the next chord while the EDM bass leaves space for each kick. In a styled literal study each sounding token keeps its place in the lead over the backing. Choose Original for the bare token sequence.

The local renderer streams the new performance directly to the player, starting near the playhead. The player blends performances for about 140 milliseconds on a key change and 210 milliseconds on a style or layer change. There is no intermediate WAV or permanent library of alternate mixes.

While the new mix starts playing, the original waveform stays visible. A moment after your last change, the player requests the waveform of the selected mix from the local renderer. It skips this work in hidden tabs and remembers up to 16 recent waveforms in memory.

Short studies give each function up to eight bars. Literal mode takes a single Python file of at most 200 lines and 3,000 tokens without import statements.

For larger projects, the [architecture planner](../souls/architecture.py) first groups files by [role and package](../souls/modules.py). It ranks functions using distinct callers, cross-file references, outgoing connections, decisions, iteration, nesting, recursion and asynchronous work. It favours a variety of files and melodic contours. When production code is available, auxiliary code contributes a quieter inner part. The percentage of loops, bit operations, arithmetic, guards, asynchronous work and nested decisions shapes the tempo. The default range is 72–98 BPM. You can override it.

### A melody that returns

The [melody planner](../souls/melody.py) works in eight-bar periods. Each function still contributes a nine-position theme. The planner maps those positions to scale degrees and compares possible paths through each two-bar phrase. It keeps the best path for each pair of recent notes. This lets it account for both a leap and the way the next note answers it. The cost favours the shape of the source, small intervals and a step back after a leap. Downbeats land on the chord. Shorter notes can pass between chord tones.

Listen for the first three notes in bar five. They return over the same harmony, then another function continues the line. Longer pieces revisit the opening every twelve phrases. The final two bars quote the first five notes on piano and resolve to the nearest tonic. The closing cadence takes priority in a shortened period.

The [orchestra](../souls/orchestra.py) gives the caller and its helper separate beats within the same pulse. Loop variables turn the harp figure. The strings keep common tones while the bass changes. The JSON cue retains the function’s nine positions in `theme`, the played scale degrees in `melody` (zero is the tonic, seven is the octave), and the lead’s offsets in `beats`. A null marks a rest in the lead. The `pulse` also includes slots available to the answering instrument.

Duration targets follow a logarithmic curve between milestones, including 1:30 for 1,000 lines, 3:30 for 10,000 and 6:15 for 100,000. The compiler rounds to whole two-bar phrases, adds a two-bar return and leaves three seconds for the room to decay. It reserves enough headroom to keep a symphony within eight minutes at its original tempo and every available band tempo.

The C++ renderer models piano and harp strings with decaying partials, celesta with resonant modes and bowed strings with a small detuned ensemble. The other bands add guitar pickups and amplifier filters, electric keys, bass, synthesized percussion and detuned oscillators. A stereo feedback network adds room reflections. No generative service, training data or sampled instrument library is used.

The same source paths, contents, settings and compiler environment yield the same score. For small pieces the first subject sets key and tempo, with callers placed before their helpers. Larger pieces use the proportion of voices with loops, branches and calls. The title is only a display label. Literal mode still uses token spelling.

This is a static approximation of similarity. It cannot prove that two programs compute the same thing. Dynamic dispatch, indirect calls, complex aliases or new helper boundaries can change the analysis. Changes in line count and function order can regroup phrases. A small change may leave all nine positions unchanged. The exported JSON records the compiler family, the theme, its explanation and the beat offsets of the lead notes in each symphonic cue. Exact MP3 bytes may vary between compiler, processor and FFmpeg builds.

## Data and limits

- The scanner reads Python (`.py`), JavaScript (`.js`, `.mjs`, `.cjs`, `.jsx`), TypeScript (`.ts`, `.tsx`), Rust (`.rs`), Go (`.go`), Java (`.java`), C (`.c`, `.h`), C++ (`.cpp`, `.cc`, `.cxx`, `.hpp`, `.hh`, `.hxx`, `.C`, `.H`), C# (`.cs`) and Swift (`.swift`). Ambiguous `.h` files default to C, with a C++ retry for parse errors and namespace or class syntax. Use `.hpp` to select C++ explicitly.
- Folder scans ignore hidden directories, common generated and dependency folders, symbolic links, minified JavaScript and TypeScript declaration files. Browser input is UTF-8.
- A symphony takes up to 3,000 supported files and 12 MiB of source. A subsystem album takes up to 16,000 files and 64 MiB overall, with a limit of 12 MiB per source file. The GitHub importer downloads the default branch into memory with archive limits of 32 MiB and 96 MiB respectively. Use a local folder for a private repository or a specific revision.
- The compiler sends no pasted or local source to an external service. The web client sends source to the loopback server. Full custom source stays available for inspection in that tab until reload. Saved audio, MIDI and JSON in `renders/local` contain labels such as file paths, function names and some token values. Review them before sharing. Delete a custom composition from the library to remove those three local files.
- The optional `--libraries` command caches verified wheels from PyPI under `.build/packages`. It reads [Requests](https://pypi.org/project/requests/2.32.4/) at two versions, [Flask](https://pypi.org/project/Flask/3.1.2/) and [Rich](https://pypi.org/project/rich/14.1.0/). See [Third-party notices](../THIRD_PARTY_NOTICES.md).
- Git history is read from the repository you select. The history cue sheet stores revision metadata and labels, so inspect it before sharing.

## Verification

```sh
python -m unittest discover -s tests -v
# Optional player controller tests with Node.js 22.7 or later
node --test tests/player.test.mjs
```

The tests compare the actual note events of renamed functions, merge sort rewrites, quicksort, recursive and iterative reductions, operand swaps and cross-language examples. They also cover five bands across all 24 keys, layer isolation, tempo and cue alignment, control changes during playback, interrupted loads, input and duration limits, deterministic re-rendering, editable MIDI output, source filtering, Git snapshots, Live debounce and recovery, HTTP range seeking and downloads. Parser and renderer checks skip when their optional dependencies are unavailable.
