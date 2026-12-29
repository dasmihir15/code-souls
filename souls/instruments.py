"""Voices shared by the score arranger, audio renderer and General MIDI export."""

INSTRUMENTS = {"p": "Piano", "h": "Harp", "s": "Strings", "b": "Celesta"}

# One letter identifies a sound in the renderer. Each melodic sound has a
# General MIDI program. Drums instead share channel ten and use a drum key.
PROGRAMS = {
    "p": (INSTRUMENTS["p"], 0),
    "h": (INSTRUMENTS["h"], 46),
    "s": (INSTRUMENTS["s"], 48),
    "b": (INSTRUMENTS["b"], 8),
    "c": ("Cello", 42),
    "e": ("Electric piano", 4),
    "u": ("Upright bass", 32),
    "a": ("Bass guitar", 33),
    "g": ("Clean guitar", 27),
    "v": ("Blues guitar", 29),
    "l": ("Lead guitar", 30),
    "w": ("Rhythm guitar", 30),
    "o": ("Organ", 16),
    "z": ("Lead synth", 81),
    "d": ("Synth pad", 89),
    "q": ("Plucked synth", 87),
    "x": ("Sub bass", 38),
}

# Each language colours a melody chosen independently from the program's logic.
# The gain balances the different attacks of plucked, struck and sustained parts.
LEADS = {
    "Python": ("p", "Piano", 1.0),
    "JavaScript": ("h", "Harp", 0.91),
    "TypeScript": ("b", "Celesta", 0.91),
    "Rust": ("p", "Piano + strings", 0.73),
    "Go": ("e", "Electric piano", 0.85),
    "Java": ("c", "Cello", 0.56),
    "C": ("g", "Clean guitar", 1.04),
    "C++": ("q", "Plucked synth", 0.66),
    "C#": ("o", "Organ", 0.57),
    "Swift": ("s", "Bowed strings", 1.08),
}
DRUMS = {
    "K": 36,  # Kick
    "D": 36,  # Electronic kick
    "F": 35,  # Feathered kick
    "N": 38,  # Snare
    "J": 40,  # Brushes
    "A": 39,  # Clap
    "H": 42,  # Closed hi-hat
    "O": 46,  # Open hi-hat
    "R": 51,  # Ride
    "C": 49,  # Crash
    "T": 45,  # Tom
}

# Layer order is also the order of the four switches in the player.
STYLES = {
    "classical": {
        "Piano": "p",
        "Strings": "s",
        "Cello": "c",
        "Harp": "h",
    },
    "jazz": {
        "Piano": "p",
        "Electric piano": "e",
        "Upright bass": "u",
        "Drums": "FRJH",
    },
    "blues": {
        "Lead guitar": "v",
        "Rhythm & keys": "go",
        "Bass guitar": "a",
        "Drums": "KNHJT",
    },
    "rock": {
        "Lead guitar": "l",
        "Power chords": "w",
        "Bass guitar": "a",
        "Drums": "KNHOCT",
    },
    "edm": {
        "Lead synth": "z",
        "Pad & plucks": "dq",
        "Sub bass": "x",
        "Beat": "DANHOCT",
    },
}

# Classical follows the original conductor. The other bands use the tempi of
# the Fibonacci arrangement study, keeping a common four beats in every bar.
TEMPO = {"classical": None, "jazz": 120, "blues": 96, "rock": 120, "edm": 120}


def presets():
    return {
        name: {
            "title": "EDM" if name == "edm" else name.title(),
            "bpm": TEMPO[name],
            "layers": list(parts),
        }
        for name, parts in STYLES.items()
    }
