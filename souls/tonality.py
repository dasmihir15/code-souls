"""Change the key of a saved performance without needing its source files."""

import io
import struct
from types import SimpleNamespace

from .compose import PITCHES
from .instruments import INSTRUMENTS

SCALES = {"minor": (0, 2, 3, 5, 7, 8, 10), "major": (0, 2, 4, 5, 7, 9, 11)}
LEGACY_PAN = {"p": 0.0, "h": -0.42, "s": 0.04, "b": 0.53}


def transpose(meta, root, mode, read_midi=None):
    """Map each scale degree from the original, including bass, harmony and echoes."""
    if type(root) is not int or not 0 <= root < 12 or mode not in SCALES:
        raise ValueError("Choose a key and either major or minor.")
    tonic, scale = meta["key"].split()
    source = PITCHES.index(tonic)
    # Take the closest route around the octave. Always start from the saved
    # notes so switching keys repeatedly cannot cause pitch or timing drift.
    distance = (root - source + 5) % 12 - 5
    steps = dict(zip(SCALES[scale], SCALES[mode]))
    notes = meta.get("notes")
    if notes is None:
        if read_midi is None:
            raise ValueError("This track has no saved notes.")
        notes = legacy_notes(read_midi())

    def pitch(note):
        degree = (note - source) % 12
        key = note + distance + steps.get(degree, degree) - degree
        return key + 12 if key < 21 else key - 12 if key > 100 else key

    tuned = [
        [time, voice, pitch(key), duration, level, pan]
        for time, voice, key, duration, level, pan in notes
    ]
    return SimpleNamespace(
        **dict(meta, notes=tuned, noteCount=len(tuned), key=PITCHES[root] + " " + mode)
    )


def legacy_notes(data):
    """Read the explicit MIDI events written by Code Souls before JSON stored notes."""
    stream = io.BytesIO(data)

    def read(n):
        value = stream.read(n)
        if len(value) != n:
            raise ValueError("Incomplete MIDI score.")
        return value

    def variable():
        n = 0
        for _ in range(4):
            byte = read(1)[0]
            n = n * 128 + (byte & 127)
            if byte < 128:
                return n
        raise ValueError("Invalid event time.")

    magic, size, kind, count, ticks = struct.unpack(">4sIHHH", read(14))
    if (magic, size, kind) != (b"MThd", 6, 1):
        raise ValueError("Expected a Code Souls MIDI score.")
    if not ticks or ticks > 32767:
        raise ValueError("Invalid MIDI timebase.")
    notes = []
    voices = tuple(INSTRUMENTS)
    for _ in range(count):
        if read(4) != b"MTrk":
            raise ValueError("Missing instrument track.")
        length = int.from_bytes(read(4), "big")
        end = stream.tell() + length
        pos, active = 0, {}
        while stream.tell() < end:
            pos += variable()
            event = read(1)[0]
            channel = event & 15
            if event == 255:
                read(1)
                read(variable())
            elif event >> 4 == 12:
                read(1)
            elif event >> 4 in (8, 9) and channel < len(voices):
                key, volume = read(2)
                if event >> 4 == 9 and volume:
                    active[key] = (pos, volume)
                elif key in active:
                    start, level = active.pop(key)
                    # Old MIDI retains dynamics but does not encode stereo position.
                    voice = voices[channel]
                    duration = (pos - start) / ticks
                    notes.append(
                        (start / ticks, voice, key, duration, level / 92, LEGACY_PAN[voice])
                    )
            else:
                raise ValueError("Unsupported MIDI score.")
        if stream.tell() != end or active:
            raise ValueError("Incomplete MIDI track.")
    if not notes:
        raise ValueError("Empty MIDI score.")
    return sorted(notes)
