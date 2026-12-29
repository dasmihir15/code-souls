"""Perform the package plan. A two-bar dialogue stays in one harmonic palette."""

from math import sin, pi

from .architecture import plan
from .compose import ACCENT, CHORDS, FORMS, RHYTHMS, Score, coda
from .instruments import LEADS, PROGRAMS

# A section has a soloist and a partner. Keep at least half the phrases
# in the native instrument. Let another player take over at package boundaries.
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
    "q": 0.65,
    "c": 0.54,
    "s": 1.0,
    "o": 0.57,
}
# Rests leave space for the second instrument to be heard.
SPACE = ((), (3, 4, 6, 7), (2, 7), (3, 6, 7, 8))
BROKEN = (0, 0.75, 1.5, 2.25, 3.5, 4, 4.75, 5.5, 7)
LILT = (0, 2 / 3, 4 / 3, 2, 10 / 3, 4, 16 / 3, 6, 20 / 3)


def contour(voices, position):
    """Voices without a solo contribute to the moving inner line and its level."""
    if not voices:
        return 2, 0.0
    value = sum(v.theme.steps[position] for v in voices) / len(voices)
    return round(value), value / 4


def harmony(home, phrases):
    """A four-phrase arc. Decisions and changes of package redirect the chords."""
    result = []
    for offset in range(0, len(phrases), 4):
        block = phrases[offset : offset + 4]
        decisions = sum(min(4, v.branches) for p in block for v in p.group)
        chord_index = (
            home.form
            + offset // 4
            + block[0].family
            + round(3 * decisions / max(1, sum(len(p.group) for p in block)))
        )
        progression = FORMS[chord_index % len(FORMS)]
        result.extend(progression[j * 2 : j * 2 + 2] for j in range(len(block)))
    result[-1] = "ga"
    return result


def accompaniment(play, phrase, t, root, chord, pool, level, sparse, swell):
    """Bass and harmony stay identifiable to the five optional band arrangers."""
    kind = phrase.color
    released = kind in ("Nocturne", "Counterpoint", "Antiphony")
    play("p", t, root, 3.95, level * 0.94, -0.26)
    for k, note in enumerate(chord):
        delay = ((0.04, 0.82, 1.50) if released else (0.03, 0.08, 0.14))[k]
        play("p", t + delay, note, 3.84 - delay, level * (0.48 if k != 2 else 0.34), -0.27)
    if not sparse:
        for k, note in enumerate((root + 12, chord[1], chord[2])):
            play(
                "s",
                t - 0.13 + k * 0.035,
                note,
                4.06,
                level * (0.57, 0.53, 0.39)[k],
                (0.24, -0.18, 0.40)[k],
            )
    if swell:
        play("s", t - 0.08, root, 4.12, level * 0.58, -0.13)
    if kind == "Toccata" and not sparse:
        # A short bouncing left hand underneath indexed and bit-level work.
        play("u", t, root, 1.35, level * 0.76, -0.24)
        play("u", t + 2.5, chord[0], 0.74, level * 0.55, -0.24)
    elif kind == "Nocturne" and not sparse:
        play("s", t - 0.06, chord[1] + 12, 3.9, level * 0.47, 0.36)
    # A loop makes a pitched pattern. Its variable reuse and nesting set
    # direction and meter. The left hand only uses the current chord.
    if not sparse and (kind in ("Ostinato", "Étude", "Toccata") or phrase.lead.loops):
        times = (0, 0.5, 1.5, 2, 3, 3.5)
        if kind == "Ostinato":
            times = (0, 2 / 3, 4 / 3, 2, 8 / 3, 10 / 3)
        elif phrase.lead.depth > 1:
            times = (0, 0.75, 1.5, 2.5, 3)
        notes = (chord[0], chord[1], chord[2], chord[1] + 12)
        loop = phrase.lead.loop or (0, 1, 0, 1)
        for k, when in enumerate(times):
            index = (0, 0, 2, 2, 0, 2)[k] + loop[k % len(loop)]
            play("h", t + when, notes[index], 0.93, level * (0.8 if k % 3 == 0 else 0.61), -0.43)
    position = 2 if t == 0 else 7
    step, amount = contour(phrase.group, position)
    # Keep this short line below the lead. The combined figure is audible even
    # when the melody comes from one function among several hundred.
    play("h", t + 2.5, pool[step] - 12, 1.24, level * (0.44 + amount * 0.35), -0.39)
    if phrase.background:
        step, amount = contour(phrase.background, position)
        play("p", t + 3.25, pool[step] - 12, 0.67, level * (0.25 + amount * 0.17), -0.23)


def soloist(phrase, local):
    solo = LEADS[phrase.lead.language][0]
    partners = [voice for voice in PARTNERS[phrase.color] if voice != solo]
    other = partners[phrase.family % len(partners)]
    # Respond in the new section's colour, then pass the theme back.
    if (phrase.family and local % 4 == 0) or local % 8 == 5:
        return other, solo
    return solo, other


def dialogue(play, pair, subject, voice, kind, level):
    # Harmony moves under the answering motif. A shared callee retains its
    # relative intervals across callers instead of repeating absolute pitches.
    if kind in ("Parallel", "Counterpoint"):
        times = (0.75, 2.0, 3.25, 4.75, 5.5, 7)
    elif kind == "Recursion":
        delay = min(subject.answers[0], 2)
        times = (delay, delay + 0.75, 4 + delay, 4 + delay + 0.75)
    elif kind == "Exchange":
        times = (2.5, 3.25, 5.5, 6.25, 7)
    else:
        times = (4.75, 5.5, 6.5)
    for k, t in enumerate(times):
        pool = CHORDS[pair[int(t // 4)]][2]
        note = pool[subject.theme.steps[k]]
        if voice in ("b", "h", "p", "e") and kind not in ("Parallel", "Counterpoint"):
            note += 12
        if voice in ("s", "c"):
            note -= 12
        play(voice, t, note, min(0.97, 4 - t % 4), LEVEL[voice] * level * (0.62 - 0.032 * k), 0.54)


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
        details={"compiler": "architecture-2", "architecture": stats},
    )
    opening = phrases[0].lead
    chords = harmony(home, phrases)
    heard = set()
    for i, (p, pair) in enumerate(zip(phrases, chords, strict=True)):
        if not i or p.family != phrases[i - 1].family:
            local = 0
        v = p.lead
        heard.add(id(v))
        play = score.performer(i)
        solo, other = soloist(p, local)
        subject, kind = p.reply, p.relation
        if graph.recursive(v):
            subject, kind = v, "Recursion"
        elif v.asynchronous:
            subject, kind = subject or v, "Parallel"
        elif i and (i % 12 == 0 or i == len(phrases) - 1):
            subject, kind = opening, "Reprise"
        opening_phrase = local == 0
        sparse = (opening_phrase and i == 0) or i % 16 in (8, 9)
        swell = i % 8 in (5, 6) and not sparse
        energy = (0.86 + 0.20 * sin(pi * i / len(phrases))) * (0.88, 0.97, 1.02, 0.91)[i % 4]
        if i == 0:
            subject, kind = None, "Opening"
        elif subject:
            heard.add(id(subject))
        rhythm = RHYTHMS[v.theme.rhythm]
        if p.color == "Ostinato" and i % 4 in (0, 1):
            rhythm = LILT
        elif p.color == "Toccata" and i % 4 in (0, 2):
            rhythm = BROKEN
        rests = SPACE[local % 4]
        answer = kind
        if subject and kind not in ("Parallel", "Recursion", "Reprise"):
            if p.color == "Counterpoint" and local % 3 == 1:
                answer = "Counterpoint"
            elif p.color == "Antiphony" and local % 2 == 1:
                answer = "Exchange"
                rests = (3, 4, 6, 7, 8)
        if answer in ("Parallel", "Counterpoint"):
            rests = (1, 3, 6, 8)
        beats = [None if k in rests else t for k, t in enumerate(rhythm)]
        detail = {
            "Opening": "Opening theme",
            "Recursion": "Recursive echo",
            "Parallel": "Overlapping lines",
            "Reprise": "Opening theme returns",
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
            lead=PROGRAMS[solo][0],
            section=p.section,
            texture=p.color,
            voices=len(p.group),
            background=len(p.background),
            relation=kind,
            support=subject.reference() if subject and subject is not v else None,
            response=PROGRAMS[other][0] if subject else None,
        )
        for side, code in enumerate(pair):
            root, chord, pool = CHORDS[code]
            score.pools[2 * i + side] = pool
            level = energy * ((0.6 if opening_phrase else 0.78) + 0.09 * side)
            accompaniment(play, p, side * 4, root, chord, pool, level, sparse, swell)
        if subject:
            dialogue(play, pair, subject, other, answer, energy)
        attacks = [(k, t) for k, t in enumerate(beats) if t is not None]
        for idx, (k, t) in enumerate(attacks):
            next_t = attacks[idx + 1][1] if idx + 1 < len(attacks) else 8
            pool = CHORDS[pair[int(t // 4)]][2]
            pitch = pool[v.theme.steps[k]]
            duration = min(
                4 - t % 4, 1.86, (next_t - t) * (0.94 if solo in ("o", "c", "s") else 1.42)
            )
            strength = ACCENT[k] * energy * LEVEL[solo]
            play(solo, t, pitch, duration, strength, 0.1)
            if solo in ("s", "g", "q") or swell and k in (0, 3, 5):
                play("p" if solo == "s" else "e", t + 0.014, pitch, duration, strength * 0.34, 0.34)
        local += 1
    stats["featuredVoices"] = len(heard)
    coda(score, opening)
    score.cues[-1].update(section="Coda", texture="Piano")
    score.notes.sort()
    return score
