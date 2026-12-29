"""Stream the score to a local instrument renderer and write standard MIDI."""

import array
import json
import os
import shutil
import struct
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .compose import PITCHES
from .instruments import DRUMS, PROGRAMS

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / ".build"
SYNTH = BUILD / "synth"
RATE = 44100
FRAME = 4  # stereo, two little-endian 16-bit samples
WAVE_HEADER = struct.Struct("<4sI4s4sIHHIIHH4sI")


def prepare():
    """Build the shared renderer on demand, including for in-memory playback."""
    src = ROOT / "souls/synth.cpp"
    BUILD.mkdir(exist_ok=True)
    latest = max(p.stat().st_mtime for p in (src, src.with_name("band.h")))
    if not SYNTH.exists() or SYNTH.stat().st_mtime < latest:
        compiler = shutil.which("c++")
        if not compiler:
            raise RuntimeError("Install a C++17 compiler for the first render.")
        with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
            exe = Path(tmp) / "synth"
            subprocess.run([compiler, "-O3", "-std=c++17", str(src), "-o", str(exe)], check=True)
            os.replace(exe, SYNTH)


def variable(n):
    data = [n & 127]
    while n >= 128:
        n >>= 7
        data.insert(0, 128 | (n & 127))
    return bytes(data)


def midi(score):
    # Format 1. A retrigger explicitly releases the previous key on this channel.
    ticks = 480
    tracks = []

    def track(events):
        data = bytearray()
        cursor = 0
        for tick, msg in sorted(events, key=lambda pair: pair[0]):
            data.extend(variable(tick - cursor) + msg)
            cursor = tick
        data.extend(b"\x00\xff\x2f\x00")
        tracks.append(b"MTrk" + len(data).to_bytes(4, "big") + data)

    tempo = round(60000000 / score.bpm)
    markers = [(0, b"\xff\x51\x03" + tempo.to_bytes(3, "big"))]
    if hasattr(score, "key"):
        tonic, mode = score.key.split()
        # MIDI stores the number of sharps (positive) or flats (negative).
        fifths = (7 * PITCHES.index(tonic) - 3 * (mode == "minor") + 5) % 12 - 5
        markers.append((0, b"\xff\x59\x02" + struct.pack("bb", fifths, mode == "minor")))
    for cue in score.cues:
        label = cue["name"].encode()
        markers.append(
            (
                round(cue["time"] * score.bpm / 60 * ticks),
                b"\xff\x06" + variable(len(label)) + label,
            )
        )
    track(markers)
    parts = {}
    for t, kind, key, length, energy, _ in score.notes:
        voice = "drums" if kind in DRUMS else kind
        notes = parts.setdefault(voice, {})
        notes[max(0, round(t * ticks)), key] = (
            round(length * ticks),
            max(1, min(127, int(energy * 92))),
        )
    # Keep the original four channels stable for older scores. All percussion
    # shares General MIDI channel ten, independently of which layers are muted.
    channels = (i for i in range(4, 16) if i != 9)
    for index, instrument in enumerate([*PROGRAMS, "drums"]):
        if instrument not in parts:
            continue
        notes = parts[instrument]
        if instrument == "drums":
            name, program, i = "Drums", None, 9
        else:
            name, program = PROGRAMS[instrument]
            i = index if index < 4 else next(channels)
        events = [(0, b"\xff\x03" + variable(len(name.encode())) + name.encode())]
        if program is not None:
            events.append((0, bytes([192 + i, program])))
        releases = {}
        for (start, key), (duration, volume) in sorted(notes.items()):
            if key in releases:
                off = releases[key]
                events[off] = (min(start, events[off][0]), events[off][1])
            events.append((start, bytes([144 + i, key, volume])))
            releases[key] = len(events)
            events.append((start + duration, bytes([128 + i, key, 0])))
        track(events)
    return struct.pack(">4sIHHH", b"MThd", 6, 1, len(tracks), ticks) + b"".join(tracks)


@contextmanager
def synthesizer(score, *frames):
    rows = "".join(" ".join(map(str, n)) + "\n" for n in score.notes)
    with subprocess.Popen(
        [str(SYNTH), str(score.bpm), str(score.duration), *map(str, frames)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as synth:
        synth.stdin.write(rows.encode())
        synth.stdin.close()
        try:
            yield synth.stdout
        finally:
            # A cancelled key change or seek closes the pipe immediately.
            synth.stdout.close()
        if synth.wait():
            raise RuntimeError("The instrument renderer stopped unexpectedly.")


def wave_size(duration):
    return WAVE_HEADER.size + int(duration * RATE) * FRAME


def stream_wave(score, start, end, write):
    """Stream the half-open byte range [start, end), even for unaligned seeks."""
    size = wave_size(score.duration)
    header = WAVE_HEADER.pack(
        b"RIFF", size - 8, b"WAVE", b"fmt ", 16, 1, 2, RATE,
        RATE * FRAME, FRAME, 16, b"data", size - WAVE_HEADER.size,
    )
    if start < len(header):
        write(header[start:end])
    if end <= len(header):
        return
    offset = max(start - len(header), 0)
    first, skip = divmod(offset, FRAME)
    remaining = end - len(header) - offset
    stop = (end - len(header) + FRAME - 1) // FRAME
    with synthesizer(score, first, stop) as samples:
        samples.read(skip)
        while remaining:
            chunk = samples.read(min(65536, remaining))
            if not chunk:
                raise RuntimeError("Incomplete audio stream.")
            write(chunk)
            remaining -= len(chunk)
        samples.read(stop * FRAME - (end - len(header)))


def encode(score, path):
    if not shutil.which("ffmpeg"):
        raise RuntimeError("Install FFmpeg with libmp3lame to render MP3 audio.")
    prepare()
    with synthesizer(score) as samples:
        result = subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-y",
                "-f",
                "f32le",
                "-ar",
                str(RATE),
                "-ac",
                "2",
                "-i",
                "pipe:0",
                "-c:a",
                "libmp3lame",
                "-b:a",
                "128k",
                "-metadata",
                "artist=Code Souls",
                "-metadata",
                "title=" + score.title,
                str(path),
            ],
            check=False,
            stdin=samples,
        )
        if result.returncode:
            raise RuntimeError("Audio rendering failed. Check FFmpeg and disk space.")


def waveform(path):
    mono = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-ac",
            "1",
            "-ar",
            "4000",
            "-f",
            "s16le",
            "pipe:1",
        ]
    )
    values = array.array("h", mono)
    size = max(1, len(values) // 480)
    levels = []
    for start in range(0, len(values), size):
        chunk = values[start : start + size]
        levels.append((sum(x * x for x in chunk) / len(chunk)) ** 0.5)
    peak = max(levels) or 1
    return [round(100 * (x / peak) ** 0.68) for x in levels]


def export(score, path, replace=False):
    path = Path(path)
    if path.suffix not in (".mp3", ".mid"):
        raise ValueError("Use .mp3 or .mid for the output path.")
    path.parent.mkdir(parents=True, exist_ok=True)
    targets = [path.with_suffix(".mid")]
    if path.suffix == ".mp3":
        targets.extend([path, path.with_suffix(".json")])
    if not replace and any(f.exists() for f in targets):
        raise ValueError("Output exists. Choose a new name or use --replace.")
    meta = score.metadata()
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        temp = Path(tmp) / path.name
        temp.with_suffix(".mid").write_bytes(midi(score))
        if path.suffix == ".mp3":
            encode(score, temp)
            # The local player can revoice the performance without keeping source code.
            meta.update(
                bytes=temp.stat().st_size, wave=waveform(temp), notes=[list(n) for n in score.notes]
            )
            temp.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False) + "\n")
        for target in targets:
            os.replace(temp.with_suffix(target.suffix), target)
    return meta
