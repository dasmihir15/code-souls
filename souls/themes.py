"""Turn a scope's operations into a two-bar subject in five tonal positions.

The numerical space is deliberately small and inspectable. Related operations
pull the melody in related directions. A small edit can move a passing note
without choosing a new tune for the rest of the phrase.
"""

from dataclasses import dataclass
from math import sqrt


@dataclass(frozen=True)
class Theme:
    steps: tuple
    rhythm: int
    motion: str
    reason: str


@dataclass(frozen=True)
class Setting:
    bpm: int
    shift: int
    form: int
    quality: str = "minor"


# Each row is a tendency relative to the middle of the five-note pool.
# The second bar answers the first. Inversion gives opposing operations
# opposite contours without taking them outside the current harmony.
RISE = (-2, -1, 0, 1, 2, 1, 0, 1, -1)
LEAP = (-2, 1, -1, 2, 0, 1, -1, 0, 1)
TURN = (1, -1, 0, 1, -1, 0, 1, -1, 0)
ARCH = (-1, 1, 2, 1, 0, -1, 0, 1, -1)
ECHO = (-2, 0, 1, -1, 0, -1, 1, 2, 0)
PULSE = (-1, 0, -1, 1, 0, -1, 0, -1, 1)
WAVE = (0, -1, -2, 0, 1, 2, 1, 0, 1)

# (musical direction, strength, explanation for the timed score)
GESTURES = {
    "+": (RISE, 4, "Addition draws the phrase upward."),
    "-": (RISE, -4, "Subtraction pulls the phrase downward."),
    "neg": (RISE, -2, "A sign change turns the line downward."),
    "*": (LEAP, 4, "Multiplication opens the intervals."),
    "/": (LEAP, -4, "Division turns the wide intervals upside down."),
    "**": (LEAP, 5, "Exponentiation stretches the leaps."),
    "%": (TURN, 4, "Remainders bring the line back around a central note."),
    "<": (ARCH, 3, "A less-than comparison bends the line into an arch."),
    "<=": (ARCH, 3, "A comparison bends the line into an arch."),
    ">": (ARCH, -3, "A greater-than comparison turns the arch upside down."),
    ">=": (ARCH, -3, "A comparison turns the arch upside down."),
    "==": (TURN, 3, "An equality test turns around a central note."),
    "!=": (TURN, -3, "An inequality test reverses the central turn."),
    "logic": (PULSE, 2, "Logical tests create a repeated pulse."),
    "bits": (TURN, 3, "Bit operations alternate around the middle of the scale."),
    "branch": (ARCH, 3, "A decision lifts the line, then brings it back."),
    "loop": (PULSE, 4, "The loop repeats a short figure with a changing ending."),
    "call": (ECHO, 2, "Calls give the first idea a rising answer."),
    "recur": (ECHO, 5, "A recursive call brings the opening idea back a step higher."),
    "index": (WAVE, 3, "Indexing sends the melody through the low and high registers."),
    "slice": (WAVE, -3, "Slicing reverses the motion between registers."),
    "field": (WAVE, 1, "Accessing fields moves the line between registers."),
    "group": (LEAP, 1, "Grouped values widen the intervals."),
    "suspend": (WAVE, -4, "A pause in execution turns the line back on itself."),
    "guard": (PULSE, -3, "An assertion or exception interrupts the pulse."),
}
KINDS = {op: "logic" for op in ("&&", "||", "!", "??")}
KINDS.update({op: "bits" for op in ("<<", ">>", ">>>", "&", "|", "^", "~")})
KINDS["//"] = "/"

# Closely related operations keep their common contour. A passing note
# distinguishes the inclusive comparison, rounding or logical alternative.
INFLECTIONS = {
    "<=": (6, 1),
    ">=": (6, -1),
    "//": (7, 1),
    "**": (7, -1),
    "||": (6, 1),
    "!": (6, -1),
    "??": (7, 1),
    "|": (6, -1),
    "^": (7, -1),
    "<<": (6, 1),
    ">>": (7, 1),
    "~": (8, 1),
}


def quantize(targets):
    """Prefer steps near each target, avoid octave jumps and stuck notes."""
    result = []
    for target in targets:
        pitch = max(0, min(4, round(target)))
        if result and abs(pitch - result[-1]) > 3:
            pitch = 3 if pitch == 4 else 1
        if len(result) >= 2 and pitch == result[-1] == result[-2]:
            pitch += 1 if pitch < 2 else -1
        result.append(pitch)
    return tuple(result)


def projection(v):
    """Project a compressed histogram onto nine pitches, then add local inflections."""
    logic = v.logic
    counts = logic.operations.copy()
    counts["branch"] = v.branches
    counts["loop"] = v.loops
    for op, kind in KINDS.items():
        counts[kind] += counts[op]
    weights = {
        kind: weight * min(4, counts[kind].bit_length())
        for kind, (_, weight, _) in GESTURES.items()
        if counts[kind]
    }
    # Normalize by energy instead of by the sum, so busy functions keep
    # their dynamic range. Each feature saturates after eight occurrences.
    norm = sqrt(sum(w * w for w in weights.values()))
    if norm:
        targets = [
            2 + sum(w * GESTURES[k][0][i] for k, w in weights.items()) / norm for i in range(9)
        ]
        reason = GESTURES[max(weights, key=lambda k: abs(weights[k]))][2]
    else:
        targets = [2 + x for x in ECHO]
        reason = "Input positions and values shape a short call and answer."

    # A term affects a particular note, rather than reseeding the whole bar.
    # The strong beats retain the broad structure of the computation.
    for i, (event, value) in enumerate(logic.trace):
        slot = (1, 2, 4, 6, 7, 8)[i % 6]
        if event == "number":
            targets[slot] += (value - 3) * 0.48
        elif event in ("input", "local", "call"):
            targets[slot] += (min(value, 4) - 1) * 0.62
        else:
            gesture = GESTURES.get(KINDS.get(event, event))
            if gesture:
                direction, weight, _ = gesture
                targets[slot] += direction[slot] * (0.62 if weight > 0 else -0.62)

    for operation, (slot, delta) in INFLECTIONS.items():
        if counts[operation]:
            targets[slot] += delta
    if logic.reversed_inputs:
        targets[1:4] = [4 - n for n in targets[1:4]]
        reason = "Reversing the operands inverts part of the opening."
    rhythm = min(3, v.depth) if v.depth else min(3, len(logic.trace) // 4)
    return Theme(quantize(targets), rhythm, "phrase", reason)


def theme(v):
    """Recognise relations between operations before using individual operations."""
    flow = v.logic
    ops = flow.operations
    pair = len(v.answers) >= 2
    if flow.feedback or (pair and flow.decrements >= 2 and flow.recursive_sum):
        # Two states feeding an addition and two smaller recursive inputs
        # share the same leap and return, even across different languages.
        steps = (0, 3, 1, 4, 3, 0, 2, 2, 3)
        if pair:
            steps = (*steps[:6], min(4, v.answers[0] + 1), v.answers[1], 3)
        return Theme(
            steps,
            1 if pair else 2,
            "sum",
            (
                "Two smaller calls feed a sum. Their offsets set the echo delays."
                if pair
                else "Two changing values feed a sum. The leap returns over a repeating figure."
            ),
        )
    if pair and (flow.filters >= 2 or (v.loops and ops["<"] and ops[">"] and not ops["slice"])):
        return Theme(
            (3, 4, 2, 0, 1, 0, 2, 3, 1 if flow.filters > 1 else 2),
            3,
            "partition",
            "Comparisons separate the inputs. The melody swings to opposite sides of a pivot.",
        )
    if (pair and (flow.halves or ops["slice"] >= 2)) or (
        flow.doubles and v.loops >= 2 and (ops["slice"] >= 2 or ops["index"] >= 2)
    ):
        # The branches travel apart and then converge in retrograde. Local
        # implementation choices vary the turn and one passing note.
        arm = (0, 1, 3, 4)
        turn = 3 if v.loops else 2
        descending = flow.descending or (v.reply is not None and v.reply.logic.descending)
        back = (4, 2 if ops["index"] > 2 else 3, 2 if descending else 1, 0)
        reason = "Two recursive paths divide the input. The second bar retraces the first."
        if not pair:
            reason = "The span doubles inside nested loops. The second bar retraces the first."
        elif ops["index"] > 2:
            reason = (
                "The two halves reunite. Repeated indexing lowers the seventh note on the way back."
            )
        return Theme(
            (*arm, turn, *back),
            2 if ops["index"] else 1,
            "divide",
            reason,
        )
    if flow.reduction and not pair:
        # A returned accumulator and a recursive reduction use the same
        # operator as their subject. The answer varies with the control flow.
        shape, _, _ = GESTURES[flow.reduction]
        steps = [2 + x for x in shape]
        if v.answers:
            steps[6] += 1
        return Theme(
            quantize(steps),
            1 if v.answers else 2,
            "fold",
            "Repeated addition builds a staircase."
            if flow.reduction == "+"
            else "Repeated multiplication stretches the melody into wider leaps.",
        )
    return projection(v)


def setting(voices):
    """Choose a home register and tempo from the score, independently of labels."""
    if len(voices) <= 3:
        subject = voices[0].theme
        if subject.motion == "sum":
            return Setting(80, 0, 0)
        if subject.motion == "divide":
            return Setting(80, 2, 0)
        if subject.motion == "partition":
            return Setting(96, -2, 0)
        if subject.motion == "fold":
            return Setting(88, 1, 0)
        # A high opening gets a lower home register. Busier phrases breathe.
        return Setting((90, 88, 84, 80)[subject.rhythm], 2 - subject.steps[0], 0)
    n = len(voices)
    loops = sum(v.loops > 0 for v in voices)
    branches = sum(v.branches > 0 for v in voices)
    calls = sum(bool(v.calls) for v in voices)
    # Coarse bands keep a small edit from retuning a whole repository.
    return Setting(80 + 4 * (loops * 8 // n), 2 - branches * 6 // n, calls * 6 // n)
