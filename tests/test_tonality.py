"""The whole ensemble changes key together, including older saved pieces."""

import unittest

from souls.catalog import example
from souls.compose import PITCHES, compile_score
from souls.render import midi
from souls.tonality import legacy_notes, transpose


class Tonality(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.score = compile_score(example("fibonacci"), "Fibonacci")
        cls.meta = dict(cls.score.metadata(), notes=[list(n) for n in cls.score.notes])

    def test_all_keys_keep_the_original_performance(self):
        original = self.meta["notes"]
        self.assertEqual(self.meta["key"], "D minor")
        self.assertEqual({n[1] for n in original}, {"p", "h", "s", "b"})
        for root, name in enumerate(PITCHES):
            for mode in ("minor", "major"):
                with self.subTest(key=name, mode=mode):
                    score = transpose(self.meta, root, mode)
                    self.assertEqual(score.key, name + " " + mode)
                    self.assertEqual(score.bpm, self.score.bpm)
                    self.assertEqual(score.duration, self.score.duration)
                    self.assertEqual(score.cues, self.score.cues)
                    self.assertEqual(len(score.notes), len(original))
                    for before, after in zip(original, score.notes):
                        self.assertEqual(after[:2] + after[3:], before[:2] + before[3:])
                        degree = (before[2] - 2) % 12
                        if mode == "major" and degree in (3, 8, 10):
                            degree += 1
                        self.assertEqual((after[2] - root) % 12, degree)
                        self.assertTrue(21 <= after[2] <= 100)
        self.assertEqual(self.meta["notes"], [list(n) for n in self.score.notes])
        self.assertEqual(transpose(self.meta, 2, "minor").notes, original)

    def test_fibonacci_in_major_and_back(self):
        major = transpose(self.meta, 2, "major")
        melody = [n[2] for n in major.notes if n[0] < 8 and n[-1] == 0.12]
        self.assertEqual(melody, [62, 69, 66, 73, 69, 62, 67, 67, 69])
        self.assertEqual(transpose(vars(major), 2, "minor").notes, self.meta["notes"])
        self.assertIn(b"\xff\x59\x02\x02\x00", midi(major))  # Two sharps, major.
        self.assertIn(b"\xff\x59\x02\xfd\x01", midi(transpose(self.meta, 0, "minor")))

    def test_register_limits_and_invalid_settings(self):
        meta = dict(key="D minor", notes=[[0, "s", 21, 1, 1, 0], [1, "b", 100, 1, 1, 0]])
        self.assertEqual(transpose(meta, 0, "minor").notes[0][2], 31)
        self.assertEqual(transpose(meta, 4, "minor").notes[1][2], 90)
        for root, mode in ((-1, "minor"), (12, "major"), (True, "minor"), (2, "other")):
            with self.assertRaises(ValueError):
                transpose(meta, root, mode)

    def test_legacy_recording_uses_midi_only_when_needed(self):
        old = self.score.metadata()
        raw = midi(self.score)
        restored = transpose(old, 7, "major", lambda: raw)
        exact = transpose(self.meta, 7, "major", lambda: self.fail("Unexpected MIDI read"))
        self.assertEqual(len(restored.notes), len(exact.notes))
        for n, expected in zip(restored.notes, exact.notes):
            self.assertEqual(n[1:3], expected[1:3])
            self.assertAlmostEqual(n[0], max(0, expected[0]), delta=1 / 480)
        for data in (b"", raw[:-1], raw.replace(b"MTrk", b"oops")):
            with self.assertRaises(ValueError):
                legacy_notes(data)
