"""Perform the package plan. A two-bar dialogue stays in one harmonic palette."""

from math import pi, sin

from .architecture import plan
from .compose import ACCENT, Score
from .instruments import LEADS, PROGRAMS
from .melody import CHORDS, SCALE, TARGET, harmony, line, rhythm

COMPILER = "architecture-3"

# Give each section a partner. Trade roles for a full period at a time
# so the listener can follow the same timbre across several functions.
PARTNERS = {
    "Toccata": ("g", "b", "p"),
    "Ostinato": ("h", "e", "g"),
    "Nocturne": ("c", "p", "s"),
    "Counterpoint": ("p", "e", "h"),
    "Antiphony": ("e", "g", "p"),
    "Étude": ("q", "p", "g"),
    "Chamber": ("p", "s", "h"),
}
LEVEL = {
    "p": 1.0,
    "h": 0.88,
    "b": 0.73,
    "g": 1.0,
    "e": 0.84,
    "q": 0.52,
    "c": 0.54,
    "s": 1.0,
    "o": 0.57,
}


def contour(voices, position):
    """Even unfeatured voices shape the inner line and its dynamics."""
    if not voices:
        return 0.5
    return sum(v.theme.steps[position] for v in voices) / (4 * len(voices))


def accompaniment(play, phrase, t, chord, level, opening, swell):
    """The pianist outlines the chord. The strings connect it to the next bar."""
    kind = phrase.color
    rolling = kind in ("Nocturne", "Counterpoint", "Antiphony")
    play("p", t, chord.bass, 3.95, level * 0.88, -0.26)
    for k, note in enumerate(chord.piano):
        delay = ((0.035, 0.67, 1.33) if rolling else (0.025, 0.05, 0.075))[k]
        play("p", t + delay, note, 3.78 - delay, level * (0.43 if k != 2 else 0.31), -0.25)
    if opening:
        for k, when in enumerate(opening[1:4]):
            play("h", t + when, chord.strings[k], 1.18, level * (0.70 - k * 0.07), -0.38)
        # Fade the string bed in before the first change of harmony.
        for k, note in enumerate(chord.strings):
            play("s", t + 1.5 + k * 0.1, note, 2.4, level * 0.39, 0.3 - 0.25 * k)
        return
    for k, note in enumerate(chord.strings):
        strength = level * (0.76, 0.59, 0.49)[k]
        play("s", t - 0.16 + k * 0.03, note, 4.13, strength, (-0.22, 0.37, -0.38)[k])
    play("s", t - 0.09, chord.bass, 4.05, level * (0.66 if swell else 0.46), 0.05)
    slot = 2 if t == 0 else 7
    center = contour(phrase.group, slot)
    # Reuse of loop variables turns the arpeggio. Stay below the lead,
    # rhythmically aligned to the same pulse, and stop before the chord change.
    if kind == "Ostinato":
        times = (2 / 3, 4 / 3, 8 / 3, 10 / 3)
    elif kind in ("Étude", "Toccata") or phrase.lead.loops:
        times = (0.75, 1.5, 2.25, 3)
    else:
        times = (1.5, 2.5)
    order = phrase.lead.loop or (0, 1, 1, 0)
    for k, when in enumerate(times):
        degree = order[k % len(order)] + (1 if k in (1, 2) else 0)
        if center > 0.5:
            degree = 2 - degree
        note = chord.strings[degree]
        play("h", t + when, note, min(0.96, 3.92 - when), level * (0.49 + center * 0.19), -0.4)
    if phrase.background:
        value = contour(phrase.background, slot)
        note = chord.strings[round(2 * value)]
        play("p", t + 3.25, note, 0.65, level * (0.22 + value * 0.15), -0.2)


def soloist(phrase, local):
    solo = LEADS[phrase.lead.language][0]
    partners = [voice for voice in PARTNERS[phrase.color] if voice != solo]
    other = partners[phrase.family % len(partners)]
    if (local // 4 + phrase.family) % 4 == 2:
        return other, solo
    return solo, other


def divide_beats(phrase, graph, index, pulse):
    """Give an answer some of the soloist's beats, rather than a second clock."""
    source = phrase.lead
    subject, kind = phrase.reply, phrase.relation
    if not index:
        return None, "Opening", list(pulse), ()
    if graph.recursive(source):
        subject, kind = source, "Recursion"
    elif source.asynchronous:
        subject, kind = subject or source, "Parallel"
    if not subject:
        gaps = ()
    elif kind == "Recursion":
        delay = min(source.answers[0], 2)
        gaps = (3, 4, 5 + delay, 6 + delay)
    elif kind == "Parallel" or (phrase.color == "Counterpoint" and index % 4 == 1):
        gaps = (3, 4, 6, 7)
    else:
        gaps = ((6, 7), (3, 4, 7, 8), (7, 8), (3, 4))[index % 4]
    rests = (6, 7) if index % 4 == 3 else ()
    beats = [None if k in gaps or k in rests else t for k, t in enumerate(pulse)]
    return subject, kind, beats, [pulse[k] for k in gaps]


def dialogue(play, chords, subject, voice, times, level):
    """A shared helper answers in chord tones near its original contour."""
    previous = None
    for k, t in enumerate(times):
        chord = chords[int(t // 4)]
        target = TARGET[subject.theme.steps[k]]
        anchor = target if previous is None else previous
        previous = min(
            chord.tones,
            key=lambda d: 2 * abs(d - target) + 3 * max(0, abs(d - anchor) - 2),
        )
        note = SCALE[previous] + (12 if voice in ("b", "h") else 0)
        strength = LEVEL[voice] * level * (0.62 - 0.04 * k)
        play(voice, t, note, min(0.8, 3.95 - t % 4), strength, 0.54)


def sing(play, solo, melody, beats, times, energy, swell):
    attacks = [t for t in beats if t is not None] + list(times) + [8]
    for k, t in enumerate(beats):
        if t is None:
            continue
        next_t = min(b for b in attacks if b > t)
        length = min(4 - t % 4, 2, (next_t - t) * (0.97 if solo in ("o", "c", "s") else 1.24))
        pitch = SCALE[melody[k]]
        strength = ACCENT[k] * energy * LEVEL[solo]
        play(solo, t, pitch, length, strength, 0.1)
        if solo in ("s", "g", "q"):
            doubling = "e" if solo == "g" else "p"
            play(doubling, t + 0.018, pitch, length, strength * 0.37, 0.34)
        if swell and k in (0, 2, 3, 5, 8):
            play("p", t + 0.023, pitch + 12, length, strength * 0.40, 0.25)


def close(score, opening):
    """Repeat the actual opening over the tonic and resolve the last note."""
    start = (score.bars - 2) * 4
    first = score.cues[0]
    beats = [*first["beats"][:5], 4, None, None, None]
    tonic = 7 if first["melody"][4] > 3 else 0
    melody = [*first["melody"][:5], tonic, None, None, None]
    score.cue(
        start, opening, "Return to the opening theme",
        beats=beats, melody=melody, section="Coda", texture="Piano",
    )
    chord = CHORDS["d"]
    for side in range(2):
        time = start + 4 * side
        for k, p in enumerate([chord.bass, *chord.piano]):
            score.note("p", time + 0.022 * k, p, 3.85, 0.41 if k == 0 else 0.26, -0.2)
        for p in chord.strings:
            score.note("s", time - 0.18, p, 4, 0.32 if not side else 0.22, 0.23)
    for k, t in enumerate(beats[:5]):
        score.note("p", start + t, SCALE[melody[k]], min(1.4, 4 - t), 0.72 * ACCENT[k], 0.1)
    score.note("p", start + 4, SCALE[tonic], 3.6, 0.65, 0.1)
    score.note("b", start + 4.04, 74, 3.2, 0.21, 0.42)


def symphony(project, title, home=None, bpm=None, part=None):
    home, phrases, graph, stats = plan(project, home, bpm, part)
    score = Score(
        title,
        project,
        bpm or home.bpm,
        home.shift,
        "symphonic",
        style=stats["character"],
        home=home,
        quality=home.quality,
        bars=2 * len(phrases) + 2,
        details={"compiler": COMPILER, "architecture": stats},
    )
    chords = harmony(home, phrases)
    heard = set()
    previous = ()
    for i, p in enumerate(phrases):
        if not i or p.family != phrases[i - 1].family:
            local = 0
        v = p.lead
        heard.add(id(v))
        play = score.performer(i)
        solo, other = soloist(p, local)
        pair = chords[2 * i : 2 * i + 2]
        swell = i % 4 == 2
        energy = (0.9 + 0.18 * sin(pi * i / len(phrases))) * (1, 0.9, 1.06, 0.9)[i % 4]
        # Return to the period's first three notes over the same harmony.
        motif = ()
        pulse = rhythm(p, i % 4)
        reprise = i > 0 and i % 12 == 0
        if (swell or reprise) and i + 1 < len(phrases):
            origin = 0 if reprise else i - 2
            motif = score.cues[origin]["melody"][:3]
            pulse = rhythm(phrases[origin], 0)
        subject, kind, beats, times = divide_beats(p, graph, i, pulse)
        if subject:
            heard.add(id(subject))
        melody = line(v, beats, pair, previous, motif, swell)
        previous = tuple(n for n in melody if n is not None)[-2:]
        detail = {
            "Opening": "Opening theme",
            "Recursion": "Recursive echo",
            "Parallel": "Interleaved lines",
            "Caller": "Answer from caller",
            "Call": "Call and answer",
            "Shared call": "Shared motif",
            "Ensemble": "Module duet",
            "": "Solo",
        }[kind]
        score.cue(
            i * 8,
            v,
            detail + " · " + PROGRAMS[solo][0],
            beats=beats,
            pulse=list(pulse),
            melody=melody,
            lead=PROGRAMS[solo][0],
            section=p.section,
            texture=p.color,
            voices=len(p.group),
            background=len(p.background),
            relation=kind,
            support=subject.reference() if subject and subject is not v else None,
            response=PROGRAMS[other][0] if subject else None,
        )
        if motif:
            label = "The opening returns." if reprise else "The first three notes return."
            score.cues[-1]["reason"] = f"{label} {v.theme.reason}"
        for side, chord in enumerate(pair):
            level = energy * (0.62, 0.72, 0.87, 0.73)[i % 4] * (1 + side * 0.08)
            opening = pulse if i % 12 == 0 and not side else None
            accompaniment(play, p, side * 4, chord, level, opening, swell)
        if subject:
            dialogue(play, pair, subject, other, times, energy)
        sing(score.performer(i, 2000 + i), solo, melody, beats, times, energy, swell)
        local += 1
    stats["featuredVoices"] = len(heard)
    close(score, phrases[0].lead)
    score.notes.sort()
    return score
