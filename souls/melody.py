"""Fit the program's nine positions to a singable line over an eight-bar period."""

from dataclasses import dataclass
from functools import cached_property

from .compose import RHYTHMS

# Scale positions are measured from the tonic. Use the same degree numbers in
# either mode, so switching key or mode in the player preserves the phrasing.
SCALE = (62, 64, 65, 67, 69, 70, 72, 74)
TARGET = (0, 2, 3, 4, 6)


@dataclass(frozen=True)
class Chord:
    bass: int
    piano: tuple
    strings: tuple

    @cached_property
    def tones(self):
        classes = {p % 12 for p in self.strings}
        return tuple(i for i, note in enumerate(SCALE) if note % 12 in classes)


# The upper three voices keep common tones and move by as little as a step
# between neighbouring chords. Leave the low register open for the bass.
CHORDS = {
    "d": Chord(38, (45, 53, 57), (50, 53, 57)),
    "B": Chord(34, (41, 50, 53), (50, 53, 58)),
    "F": Chord(29, (41, 48, 57), (48, 53, 57)),
    "g": Chord(31, (43, 50, 58), (50, 55, 58)),
    "a": Chord(33, (40, 48, 55), (48, 52, 57)),
    "C": Chord(36, (43, 52, 55), (48, 52, 55)),
}
# Each period has room for a statement, an answer, a varied return and
# a cadence. The first and fifth bars share harmony for the returning motif.
PERIODS = ("dBFCdgBa", "dFgadBFg", "dCBFdBga", "FBdgFCgC", "BdgaBFCg", "gBFdgBda")
LILT = (0, 2 / 3, 4 / 3, 2, 10 / 3, 4, 16 / 3, 6, 20 / 3)
BROKEN = (0, 0.75, 1.5, 2.25, 3.5, 4, 4.75, 5.5, 7)


def harmony(home, phrases):
    """Choose a progression by branch density. Reprises start on the tonic."""
    result = []
    for offset in range(0, len(phrases), 4):
        block = phrases[offset : offset + 4]
        decisions = sum(min(4, v.branches) for p in block for v in p.group)
        density = decisions / max(1, sum(len(p.group) for p in block))
        choice = home.form + offset // 4 + block[0].family + round(3 * density)
        forms = PERIODS[:3] if offset % 12 == 0 else PERIODS
        period = forms[choice % len(forms)]
        if home.quality == "major":
            period = period.replace("C", "a")
        result.extend(CHORDS[c] for c in period[: 2 * len(block)])
    result[-2:] = CHORDS["g"], CHORDS["a"]
    return result


def rhythm(phrase, position):
    # Keep the triplet pulse across the answer, even when the lead rests.
    if phrase.color == "Ostinato":
        if position % 2:
            return (0, 2 / 3, 4 / 3, 8 / 3, 10 / 3, 4, 14 / 3, 6, 20 / 3)
        return LILT
    if position == 3:
        return (0, 1, 1.5, 2.5, 3, 4, 4.5, 5, 6)
    if position == 1:
        return RHYTHMS[1]
    if phrase.color == "Toccata":
        return BROKEN
    return RHYTHMS[(0, 2, 1, 0)[phrase.lead.theme.rhythm]]


def motion(past, note, direction):
    """Rate intervals in scale steps, including the approach to this one."""
    if not past:
        return 0
    delta = note - past[-1]
    cost = (5, 0, 1, 3, 6, 13, 20, 30)[abs(delta)]
    if direction * delta < 0:
        cost += 4
    if len(past) == 2:
        last = past[-1] - past[-2]
        if abs(last) >= 3 and (delta * last >= 0 or abs(delta) > 1):
            cost += 5
        if delta == last == 0:
            cost += 12
    return cost


def line(voice, beats, chords, previous, motif, swell):
    """Least-cost path through the scale, retaining the last two notes per path.

    Strong beats belong to the chord. Between them prefer the contour of
    the source, allow passing tones, and turn back by step after a leap.
    """
    # Phrases that pass control straight on start a third higher.
    # This keeps a chain of delegating functions distinct from a loop body.
    lift = int(swell)
    if voice.calls and not (voice.branches or voice.loops):
        lift += 2
    targets = [min(len(SCALE) - 1, TARGET[s] + lift) for s in voice.theme.steps]
    slots = [k for k, t in enumerate(beats) if t is not None]
    paths = {previous: (0, ())}
    for index, k in enumerate(slots):
        t = beats[k]
        next_t = beats[slots[index + 1]] if index + 1 < len(slots) else 8
        chord = chords[int(t // 4)]
        tones = chord.tones
        strong = t % 4 == 0 or next_t - t > 1.1 or k == slots[-1]
        candidates = tones if strong else range(len(SCALE))
        if index < len(motif):
            candidates = (motif[index],)
        target = targets[k]
        direction = target - targets[slots[index - 1]] if index else 0
        following = {}
        for note in candidates:
            attraction = 4 * abs(note - target) + 2 * (note not in tones)
            if note not in tones and any(abs(SCALE[note] - SCALE[c]) == 1 for c in tones):
                attraction += 3
            for past, (cost, path) in paths.items():
                total = cost + attraction + motion(past, note, direction)
                if index == 1 and note == past[-1]:
                    total += 4
                key = (*past[-1:], note)
                if key not in following or total < following[key][0]:
                    following[key] = total, (*path, note)
        paths = following
    _, best = min(paths.values())
    melody = [None] * len(beats)
    for k, note in zip(slots, best, strict=True):
        melody[k] = note
    return melody
