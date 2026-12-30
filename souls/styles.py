"""Re-orchestrate a saved score without reading or executing its source again."""

from dataclasses import dataclass, field
from types import SimpleNamespace

from . import grooves
from .compose import PITCHES
from .instruments import DRUMS, STYLES, presets
from .tonality import SCALES

GROOVES = {
    "classical": grooves.classical,
    "jazz": grooves.jazz,
    "blues": grooves.blues,
    "rock": grooves.rock,
    "edm": grooves.edm,
}
# Balance the denser bands against the unmodified chamber recording.
GAIN = {"classical": 0.96, "jazz": 0.94, "blues": 1.0, "rock": 0.66, "edm": 0.71}


@dataclass
class Bar:
    root: int
    chord: list
    melody: list = field(default_factory=list)
    replies: list = field(default_factory=list)
    figure: list = field(default_factory=list)
    energy: float = 1.0


def split_bars(score):
    """Recover the conductor's bass, harmony, lead and answers from the performance."""
    tonic, mode = score.key.split()
    home = 32 + (PITCHES.index(tonic) - 32) % 12
    scale = SCALES[mode]
    literal = score.mode == "literal"
    buckets = [[] for _ in range(score.bars)]
    for onset, voice, pitch, duration, level, pan in score.notes:
        # The pianist can anticipate the downbeat by 11 thousandths of a beat.
        index = max(0, min(score.bars - 1, int((onset + 0.015) // 4)))
        buckets[index].append((onset - index * 4, voice, pitch, duration, level, pan))

    result = []
    for events in buckets:
        # The literal token study has no left hand. Supply a tonic pedal.
        bar = Bar(home, [home + i for i in (7, 12 + scale[2], 12 + scale[6])])
        result.append(bar)
        if literal:
            for t, _, key, length, level, _ in events:
                while key < 54:
                    key += 12
                bar.melody.append((t, key, length, level))
            continue

        # In flowing passages the harp takes the pianist's left hand.
        harmony = []
        for t, voice, key, length, level, pan in events:
            # Preserve bowed leads and replies, leaving out the string bed.
            if voice == "s" and pan != 0.1 and abs(pan) < 0.5:
                continue
            if (voice == "p" and length > 2 and pan <= 0) or (
                voice == "h" and pan in (-0.16, -0.36)
            ):
                harmony.append((key, level))
            elif voice == "h" and -0.5 < pan < 0:
                bar.figure.append(key)
            elif abs(pan) >= 0.5:
                bar.replies.append((t, key, length, level))
            elif pan >= 0 and pan not in (0.25, 0.34, 0.42):
                bar.melody.append((t, key, length, level))

        if harmony:
            root, level = min(harmony)
            bar.root = root
            bar.energy = min(1.12, max(0.56, level * 1.32))
            pitches = sorted({p for p, _ in harmony if p != root})
            if pitches:
                bar.chord = pitches
        # MIDI-only library entries lack the original stereo positions. Keep
        # the treble voice even in a bar where the left hand was ambiguous.
        if not bar.melody and bar.replies:
            bar.melody, bar.replies = bar.replies, []
    return result


class Band:
    """Write events in source beats. A mix only filters the finished parts."""

    def __init__(self, bpm, tonic):
        self.bpm = bpm
        self.tonic = tonic
        self.notes = []
        self.start = 0
        self.gain = 1

    def play(self, voice, beat, pitch, length, level, pan=0):
        while pitch > 100:
            pitch -= 12
        while pitch < 21:
            pitch += 12
        self.notes.append(
            [
                round(self.start + beat, 5),
                voice,
                pitch,
                round(length, 4),
                round(level * self.gain, 5),
                pan,
            ]
        )

    def chord(self, voice, beat, pitches, length, level, pan, spread=0.014):
        for i, pitch in enumerate(pitches):
            offset = spread * i
            self.play(voice, beat + offset, pitch, length - offset, level * 0.96**i, pan)

    def hit(self, voice, beat, level, pan=0):
        # Percussive decays have fixed lengths in seconds, independent of tempo.
        duration = {"R": 1.45, "C": 1.9, "H": 0.12, "O": 0.33}.get(voice, 0.52)
        self.play(voice, beat, DRUMS[voice], duration * self.bpm / 60, level, pan)


def swing(t, amount):
    """Delay the offbeat, keeping downbeats (and source cues) in place."""
    step = t % 1
    return t + amount * 2 * min(step, 1 - step)


def melody(band, bar, style, literal):
    # Preserve the code's pitches and the distinctive loop and recursion answers.
    lead, reply, hold, gain = {
        "classical": ("p", "h", 1.0, 0.95),
        "jazz": ("p", "e", 0.57, 0.95),
        "blues": ("v", "g", 0.59, 0.94),
        "rock": ("l", "l", 0.64, 0.91),
        "edm": ("z", "q", 0.56, 0.87),
    }[style]
    amount = 0 if literal else {"jazz": 0.16, "blues": 0.13}.get(style, 0)
    for t, key, length, level in bar.melody:
        when = swing(t, amount)
        band.play(lead, when, key, min(length * hold, 4 - when), level * gain, 0.1)
        if style in ("rock", "edm") and length > 1 and level > 0.8:
            band.play(lead, when + 0.017, key + 12, length * 0.4, level * 0.23, -0.19)
    for t, key, length, level in bar.replies:
        band.play(reply, swing(t, amount), key, min(0.85, length), level * 0.72, 0.47)


def arrange(score, style, mix=15):
    """Perform the same bars with a different band. Use the source as the only seed."""
    if style not in STYLES or type(mix) is not int or not 1 <= mix <= 15:
        raise ValueError("Select a style and at least one layer.")
    preset = presets()[style]
    band = Band(preset["bpm"] or score.bpm, PITCHES.index(score.key.split()[0]))
    bars = split_bars(score)
    literal = score.mode == "literal"
    for i, bar in enumerate(bars):
        band.start = 4 * i
        band.gain = GAIN[style] * (0.87 + 0.16 * bar.energy)
        melody(band, bar, style, literal)
        last = i == len(bars) - 1
        following = bars[i + 1] if not last else bar
        GROOVES[style](band, bar, following, i, last and not literal)

    layers = [name for i, name in enumerate(STYLES[style]) if mix & (1 << i)]
    voices = set("".join(STYLES[style][name] for name in layers))
    notes = sorted(n for n in band.notes if n[1] in voices)
    cues = []
    for cue in score.cues:
        detail = cue["detail"].split(" · ")[-1 if literal else 0]
        if detail == (cue.get("lead") or "Piano") + " theme":
            detail = "Theme"
        played = dict(cue, time=round(cue["time"] * score.bpm / band.bpm, 3), detail=detail)
        if "lead" in cue:
            played["lead"] = preset["layers"][0] if mix & 1 else None
        cues.append(played)
    result = dict(
        vars(score),
        notes=notes,
        noteCount=len(notes),
        bpm=band.bpm,
        cues=cues,
        duration=round(score.bars * 240 / band.bpm + 3, 3),
        style=preset["title"],
        instruments=layers,
        mix=mix,
    )
    if "change" in result:
        result["change"] = score.change * score.bpm / band.bpm
    return SimpleNamespace(**result)
