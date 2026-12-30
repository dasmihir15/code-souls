"""Audible contracts shared by the repository, Live and subsystem arrangers."""

import unittest
from pathlib import Path

from souls.architecture import plan
from souls.compose import arrange_project, compile_score
from souls.instruments import STYLES
from souls.melody import harmony
from souls.source import analyze, sources
from souls.styles import arrange
from souls.themes import Setting
from souls.tonality import SCALES, transpose

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "architecture"


def lead(score):
    return [(t, pitch) for t, _, pitch, _, _, pan in score.notes if pan == 0.1]


class RepositoryMelody(unittest.TestCase):
    def test_same_named_functions_give_distinct_lines_in_the_same_key_and_tempo(self):
        openings = set()
        for path in EXAMPLES.glob("*.py"):
            score = compile_score(sources(path), home=Setting(80, 0, 0))
            openings.add(tuple(p for t, p in lead(score) if t < 8 - 0.02))
        self.assertEqual(len(openings), 3)

    def test_the_performed_melody_matches_the_cues_in_both_modes(self):
        project = analyze(sources(EXAMPLES))
        for quality in ("major", "minor"):
            setting = Setting(86, 2, 0, quality)
            score = arrange_project(project, "Example", home=setting)
            _, phrases, _, _ = plan(project, setting)
            chords = harmony(setting, phrases)
            scale = (*SCALES[quality], 12)
            expected = []
            for i, cue in enumerate(score.cues):
                for t, note in zip(cue["beats"], cue["melody"], strict=True):
                    self.assertEqual(t is None, note is None)
                    if note is None:
                        continue
                    expected.append((8 * i + t, 64 + scale[note]))
                    if t in (0, 4) and i < len(phrases):
                        self.assertIn(note, chords[2 * i + int(t / 4)].tones)
            for (t, key), (played, pitch) in zip(expected, lead(score), strict=True):
                self.assertAlmostEqual(t, played, delta=0.012)
                self.assertEqual(key, pitch)

    def test_replies_have_their_own_beats_and_are_in_the_chord(self):
        for path in EXAMPLES.glob("*.py"):
            score = compile_score(sources(path), home=Setting(80, 0, 0))
            _, phrases, _, _ = plan(score.project, score.home)
            chords = harmony(score.home, phrases)
            replies = [row for row in score.notes if row[-1] == 0.54]
            self.assertTrue(replies)
            for t, _, key, duration, *_ in replies:
                i = int(t // 4)
                self.assertIn(key % 12, {p % 12 for p in chords[i].strings})
                self.assertLess(t + duration, 4 * (i + 1))
                self.assertGreater(min(abs(t - start) for start, _ in lead(score)), 0.4)

    def test_opening_returns_in_the_period_reprise_and_coda(self):
        files = {"main.py": "def f(x): return x + 1\n" * 1200}
        score = compile_score(files, bpm=86)
        opening = score.cues[0]
        for i in (2, 12):
            self.assertEqual(opening["melody"][:3], score.cues[i]["melody"][:3])
            self.assertEqual(opening["beats"][:3], score.cues[i]["beats"][:3])
        coda = score.cues[-1]
        self.assertEqual(coda["melody"][:5], opening["melody"][:5])
        self.assertEqual(coda["beats"][:5], opening["beats"][:5])
        self.assertIn(coda["melody"][5], (0, 7))
        self.assertLessEqual(abs(coda["melody"][5] - coda["melody"][4]), 3)

    def test_each_band_retains_the_transposed_repository_line(self):
        score = compile_score(sources(EXAMPLES))
        saved = dict(score.metadata(), notes=score.notes)
        for quality in ("major", "minor"):
            tuned = transpose(saved, 8, quality)
            expected = [p for _, p in lead(tuned)]
            for style, layers in STYLES.items():
                voice = next(iter(layers.values()))
                band = arrange(tuned, style)
                played = [n[2] for n in band.notes if n[1] == voice and n[-1] == 0.1]
                self.assertEqual(played, expected, style)
