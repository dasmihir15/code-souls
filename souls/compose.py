"""Arrange static program structure in two-bar phrases in a shared tonal space."""

import hashlib
import keyword
import math
import random
import tokenize
from dataclasses import dataclass, field

from .instruments import INSTRUMENTS, LEADS, PROGRAMS
from .source import Project, analyze

# Bass, middle voices and five steps for the melody. Transpose the ensemble
# together. All progressions start with a home chord or its relative major.
CHORDS = {
    "d": (38, (45, 53, 60), (62, 65, 67, 69, 72)),  # Dm7
    "B": (34, (41, 50, 57), (62, 65, 67, 69, 72)),  # Bbmaj7
    "g": (31, (43, 50, 58), (67, 70, 72, 74, 77)),  # Gm7
    "C": (36, (43, 52, 58), (64, 67, 69, 72, 76)),  # C7
    "F": (29, (41, 48, 57), (65, 69, 72, 74, 76)),  # Fmaj7
    "a": (33, (45, 52, 55), (64, 67, 69, 72, 76)),  # Am7
    "b": (31, (43, 50, 58), (62, 65, 67, 70, 74)),  # Gm7 (low)
    "D": (38, (45, 53, 57), (62, 65, 67, 69, 74)),  # Dm
    "c": (36, (43, 50, 55), (62, 64, 67, 69, 72)),  # Cadd9
}
FORMS = ("dBgCFBba", "dFacBgbC", "FBdcBgda", "dbCFBaBc", "dBadFCba", "FadbBcgC")
RHYTHMS = (
    (0, 0.75, 1.5, 2.5, 3.5, 4, 5.5, 6, 6.5),
    (0, 0.5, 1.5, 2, 3, 4, 4.5, 5.5, 7),
    (0, 1, 1.5, 2.5, 3, 4, 5, 5.5, 6.5),
    (0, 0.5, 1, 2.5, 3.5, 4.5, 5, 6, 7),
)
ACCENT = (1, 0.74, 0.86, 1.04, 0.72, 0.93, 0.64, 0.79, 0.92)
# Thin out the lead to make room for replies, then relax into the cadence.
RESTS = ((), (3, 4, 6, 7), (6,), (4, 6, 7, 8))
PITCHES = ("C", "C♯", "D", "E♭", "E", "F", "F♯", "G", "A♭", "A", "B♭", "B")


@dataclass
class Score:
    title: str
    project: Project
    bpm: int
    shift: int
    mode: str
    notes: list = field(default_factory=list)
    cues: list = field(default_factory=list)
    bars: int = 0
    style: str = "Chamber"
    pools: dict = field(default_factory=dict)
    quality: str = "minor"
    details: dict = field(default_factory=dict)
    home: object = None

    @property
    def duration(self):
        return round(self.bars * 240 / self.bpm + 3, 3)

    def cue(self, beat, v, detail, **extra):
        if self.mode != "literal":
            extra.update(theme=list(v.theme.steps), reason=v.theme.reason, language=v.language)
        self.cues.append(
            dict(time=round(beat * 60 / self.bpm, 3), **v.reference(), detail=detail, **extra)
        )

    def metadata(self):
        p = self.project
        return {
            "compiler": "structure-1" if self.mode != "literal" else "tokens-1",
            "title": self.title,
            "languages": sorted({v.language for v in p.voices}),
            "languageStudy": self.style == "Language study",
            "mode": self.mode,
            "style": self.style,
            "bpm": self.bpm,
            "bars": self.bars,
            "key": PITCHES[(2 + self.shift) % 12] + " " + self.quality,
            "duration": self.duration,
            "lines": p.lines,
            "files": p.files,
            "functions": p.functions,
            "fingerprint": p.fingerprint,
            "warnings": p.warnings,
            "cues": self.cues,
            "noteCount": len(self.notes),
            "instruments": [
                label for k, (label, _) in PROGRAMS.items() if any(n[1] == k for n in self.notes)
            ],
            **self.details,
        }

    def performer(self, index, seed=None):
        # Give each phrase stable timing and velocity offsets. Adding a note
        # in one phrase never advances the random stream of another.
        rng = random.Random(1000 + (index if seed is None else seed))

        def play(voice, time, pitch, length, level, pan=0):
            self.note(
                voice,
                index * 8 + time + rng.uniform(-0.011, 0.011),
                pitch,
                length,
                level * rng.uniform(0.96, 1.04),
                pan,
            )

        return play

    def note(self, voice, time, key, length, energy, pan=0):
        if self.quality == "major" and (key - 2) % 12 in (3, 8, 10):
            key += 1
        self.notes.append(
            (round(time, 5), voice, key + self.shift, round(length, 4), round(energy, 5), pan)
        )


def play_literal(score, bpm):
    score.style = "Token study"
    score.bpm = bpm
    score.shift = 0
    tokens = score.project.tokens
    score.bars = math.ceil(len(tokens) / 16)
    v = score.project.voices[0]
    depth = 0
    for i, t in enumerate(tokens):
        if t.type == tokenize.INDENT:
            depth += 1
        elif t.type == tokenize.DEDENT:
            depth -= 1
        if t.type == tokenize.NEWLINE:
            continue
        if t.type in (tokenize.INDENT, tokenize.DEDENT):
            voice = "s"
        elif t.type == tokenize.OP:
            voice = "h"
        elif t.type == tokenize.NAME and keyword.iskeyword(t.string):
            voice = "b"
        else:
            voice = "p"
        digest = hashlib.blake2s(t.string.encode()).digest()
        pitch = CHORDS["d"][2][digest[0] % 5] + {"s": -24, "b": 12, "h": -12, "p": 0}[voice]
        score.note(
            voice, i * 0.25, pitch, 0.88 if voice == "s" else 0.38, 0.66 + min(depth, 4) * 0.05
        )
        name = tokenize.tok_name[t.type]
        # Keep literal string contents out of the persistent cue sheet.
        display = t.string[:30] if t.type in (tokenize.NAME, tokenize.NUMBER, tokenize.OP) else name
        score.cue(i * 0.25, v, INSTRUMENTS[voice] + " · " + name, token=display)
        line = min(t.start[0], score.project.lines)
        score.cues[-1].update(line=line, end=line, name=name)


def groups(project):
    voices = project.voices
    if project.language_study:
        return [[v] for v in voices for _ in range(2)]
    if len(voices) <= 3 and project.lines < 350:
        return [[v] for v in voices for _ in range(4)]
    # Bound elapsed time independently of source size. Distribute remainders
    # across the timeline so even the last module gets a vote.
    size = max(2, min(17, math.ceil(project.lines / 560)))
    slots = 4 * size
    return [
        voices[
            i * len(voices) // slots : max(
                i * len(voices) // slots + 1, (i + 1) * len(voices) // slots
            )
        ]
        for i in range(slots)
    ]


def feature(group):
    # Prefer control flow and well-connected functions over boilerplate.
    return max(
        group,
        key=lambda v: (
            bool(v.answers),
            min(v.loops + v.branches, 5),
            min(v.incoming, 5),
            len(v.calls),
        ),
    )


def contrary_motion(play, t, root, chord, swell, returning):
    """Split at the root, walk apart by chord tones, then meet on the next root."""
    center = root + 24
    steps = sorted({(pitch - root) % 12 for pitch in chord} - {0})
    left = [center, center - 12 + steps[-1], center - 12 + steps[0]]
    right = [center, center + steps[0], center + steps[-1]]
    for i, beat in enumerate((0.5, 1.5, 2.5)):
        slot = 2 - i if returning else i
        play("h", t + beat, left[slot], 0.91, swell * 0.85, -0.53)
        play("b", t + beat + 0.5, right[slot], 0.87, swell * 0.65, 0.53)


def arrange(score, home, phrases=None):
    timeline = phrases is not None
    study = not timeline and score.project.language_study
    large = len(score.project.voices) > 3 and not study
    if not timeline:
        phrases = groups(score.project)
    lead = feature(phrases[0])
    if study:
        score.style = "Language study"
    if large:
        density = sum(v.loops for v in score.project.voices) / len(score.project.voices)
        if density >= 0.34:
            score.style = "Ostinato"
        elif density < 0.25:
            score.style = "Nocturne"
    width = 2 if study else 4
    movements = len(phrases) // width
    score.bars = 2 * len(phrases) + 2
    for movement in range(movements):
        section = phrases[movement * width : (movement + 1) * width]
        branches = sum(v.branches for group in section for v in group)
        progression = FORMS[(home.form + movement + branches) % len(FORMS)] if large else FORMS[0]
        energy = (
            (1, 0.79, 1.04, 0.92, 0.71, 1.08)[movement % 6] if movements > 2 and not study else 1
        )
        for j, group in enumerate(section):
            index = movement * width + j
            sparse = not study and movement % 4 == 1 and movements > 2
            intro = j == 0 and (movement == 0 or not large or sparse)
            flowing = score.style == "Ostinato" and not sparse
            quiet = score.style == "Nocturne"
            solo = feature(group)
            answer = next((v for v in group if v.answers), None)
            loop = next((v for v in group if v.loops), None)
            if not timeline and movement % 3 == 2 and j == 0 and large:
                solo = lead
            quote = solo.reply
            theme = solo.theme.steps
            divide = solo.theme.motion == "divide"
            language = solo.language
            instrument, lead_name, gain = LEADS[language]
            if intro:
                detail = "Opening theme · " + lead_name.lower()
            elif divide:
                detail = "Lines divide and reunite · harp and celesta"
            elif answer:
                detail = "Recursive echoes · celesta"
            elif loop:
                detail = "Repeating loop · harp"
            elif quote:
                detail = "Call to " + quote.name + " · reply"
            else:
                detail = "Branch variation" if solo.branches else lead_name + " theme"
            start = index * 8
            support = None if intro or divide else (answer or loop or quote)
            rhythm = RHYTHMS[0 if intro else solo.theme.rhythm]
            if flowing:
                rhythm = (0, 2 / 3, 4 / 3, 2, 10 / 3, 4, 14 / 3, 16 / 3, 20 / 3)
            beats = [None if k in RESTS[j] else beat for k, beat in enumerate(rhythm)]
            score.cue(
                start,
                solo,
                detail,
                beats=beats,
                lead=lead_name,
                voices=len(group),
                support=support.reference() if support and support != solo else None,
            )
            # The same human timing in every translation makes the study a
            # controlled comparison. Extra doublings get their own stream.
            play = score.performer(index, j if study else None)
            double = score.performer(index, 100 + j) if study else play
            for side in range(2):
                bar = j * 2 + side
                t = side * 4
                root, chord, pool = CHORDS[progression[bar]]
                score.pools[index * 2 + side] = pool
                swell = (0.54, 0.58, 0.72, 0.78, 0.94, 1, 0.86, 0.60)[bar] * energy
                if flowing:
                    play("h", t, root, 1.85, 1.08 * swell, -0.16)
                    play("p", t + 2, root + 12, 1.55, 0.78 * swell, -0.12)
                    for k, degree in enumerate((0, 1, 2, 1, 2, 1)):
                        play(
                            "h",
                            t + k * 2 / 3,
                            chord[degree],
                            1.24,
                            (0.74 - 0.07 * (k % 3)) * swell,
                            -0.36,
                        )
                else:
                    play("p", t, root, 3.96, 0.80 * swell, -0.27)
                    for k, p in enumerate(chord):
                        delay = (0, 0.66, 1.33)[k] if quiet else 0.022 * (k + 1)
                        play(
                            "p", t + delay, p, 3.65 - delay, (0.44 if k < 2 else 0.32) * swell, -0.2
                        )
                if quiet and not intro and j in (1, 2):
                    play("s", t - 0.15, pool[theme[0 if not side else 5]], 3.85, 0.76 * swell, 0.32)
                if not (intro and side == 0) and not (sparse and j == 1):
                    for k, p in enumerate([root + 12, chord[1], chord[2]]):
                        play(
                            "s",
                            t - 0.21 + k * 0.03,
                            p,
                            4.4,
                            swell * (0.73, 0.55, 0.47)[k],
                            (-0.20, 0.42, -0.46)[k],
                        )
                if intro:
                    continue
                if not sparse:
                    play("s", t - 0.08, root, 4.06, 0.65 * swell, 0.04)
                if divide:
                    contrary_motion(play, t, root, chord, swell, side)
                    continue
                if loop and not answer and not flowing:
                    pattern = (loop.loop or [0, 1, 0, 1, 1]) * 5
                    for k, ix in enumerate(pattern[:5]):
                        pitch = (chord[0], chord[1], chord[2], chord[1] + 12)[
                            ix + (2 if k >= 2 else 0)
                        ]
                        when = (0, 0.5, 1, 2, 2.5) if loop.depth < 2 else (0, 0.75, 1.5, 2.5, 3)
                        play(
                            "h",
                            t + when[k],
                            pitch,
                            1.15,
                            swell * (0.95, 0.84, 0.74, 0.86, 0.8)[k],
                            -0.42,
                        )
                if answer:
                    for k, delay in enumerate(answer.answers[:2]):
                        for m, step in enumerate(answer.theme.steps[: 1 if bar == 7 else 2]):
                            play(
                                "b" if k == 0 else "h",
                                t + delay + 0.75 * m,
                                pool[step] + (12 if not k else 0),
                                1.35,
                                (0.55 if k == 0 else 0.81) * swell,
                                0.53 if not k else -0.53,
                            )
                elif quote and side:
                    for k, step in enumerate(quote.theme.steps[:3]):
                        play(
                            "b",
                            t + 1 + k * (2 / 3 if flowing else 0.75),
                            pool[step] + 12,
                            1.2,
                            0.48 * swell,
                            0.51,
                        )
                elif not loop and not flowing:
                    for k in range(2):
                        play("h", t + 1.5 + k, chord[k + 1], 1.65, 0.64 * swell, -0.31)
            for i, (step, offset) in enumerate(zip(theme, beats, strict=True)):
                if offset is None:
                    continue
                pitches = CHORDS[progression[j * 2 + int(offset // 4)]][2]
                pitch = pitches[step]
                strength = (1, 0.94, 1.10, 0.96)[j] * ACCENT[i] * (0.67 + 0.33 * energy)
                length = min(4 - offset % 4, 1.67 if i != 8 else 1.45)
                if instrument in ("c", "o", "s"):
                    # Let sustained instruments release before the next attack.
                    following = next((b for b in beats[i + 1 :] if b is not None), 8)
                    length = min(length, (following - offset) * 0.96)
                if language != "Python":
                    play(instrument, offset, pitch, length, strength * gain, 0.1)
                    if language == "Rust" and i in (0, 2, 3, 5, 8):
                        double(
                            "s", offset - 0.08, pitch - 12, length * 1.22, strength * 0.83, -0.21
                        )
                    elif language == "Swift":
                        double("h", offset, pitch, length, strength * 0.32, 0.34)
                    elif language in ("C", "C++"):
                        # A soft unison carries the very short pick attack into the next note.
                        double("e", offset + 0.025, pitch, length, strength * 0.42, 0.34)
                    elif language in ("JavaScript", "TypeScript") and i in (0, 3, 5, 8):
                        double(
                            "b" if language == "JavaScript" else "p",
                            offset + 0.03,
                            pitch + 12,
                            length,
                            strength * 0.28,
                            0.34,
                        )
                elif quiet and not intro and j in (1, 3):
                    play("b", offset, pitch, length * 1.27, strength * 0.78, 0.24)
                else:
                    play("p", offset, pitch, length, strength, 0.12)
                if j == 2 and i in (0, 1, 2, 3, 5, 8) and not sparse:
                    play("p", offset + 0.024, pitch + 12, length, strength * 0.42, 0.25)
    coda(score, lead)


def coda(score, lead):
    # Bring the opening idea home, including on projects with a single phrase.
    start = (score.bars - 2) * 4
    score.cue(start, lead, "Return to the opening theme", beats=[*RHYTHMS[0][:5], *([None] * 4)])
    for side, c in enumerate("dD"):
        root, chord, pool = CHORDS[c]
        time = start + side * 4
        for k, p in enumerate([root, *chord]):
            score.note("p", time + 0.022 * k, p, 3.85, 0.41 if k == 0 else 0.26, -0.2)
            if k:
                score.note("s", time - 0.18, p, 4, 0.32 if not side else 0.22, 0.23)
    for i, step in enumerate(lead.theme.steps[:5]):
        score.note("p", start + RHYTHMS[0][i], CHORDS["d"][2][step], 1.4, 0.72 * ACCENT[i], 0.12)
    score.note("p", start + 4.04, 62, 3.6, 0.65, 0.11)
    score.note("b", start + 4.08, 74, 3.2, 0.21, 0.42)


def compile_score(files, title="Untitled", mode="symphonic", bpm=None, home=None, *, legacy=False):
    if mode not in ("symphonic", "literal"):
        raise ValueError("Choose symphonic or literal mode.")
    project = analyze(files, mode == "literal")
    return arrange_project(project, title, mode, bpm, home, legacy=legacy)


def arrange_project(
    project, title, mode="symphonic", bpm=None, home=None, phrases=None, *, legacy=False, part=None
):
    if bpm is not None and (type(bpm) is not int or not 72 <= bpm <= 128):
        raise ValueError("Tempo must be between 72 and 128 BPM.")
    if (
        not legacy
        and phrases is None
        and mode == "symphonic"
        and (
            part
            or (not project.language_study and (len(project.voices) > 3 or project.lines >= 350))
        )
    ):
        from .orchestra import symphony

        return symphony(project, title, home, bpm, part)
    home = home or project.home
    score = Score(
        title, project, bpm or home.bpm, home.shift, mode, home=home, quality=home.quality
    )
    if mode == "literal":
        play_literal(score, bpm or 108)
    else:
        arrange(score, home, phrases)
    score.notes.sort()
    return score
