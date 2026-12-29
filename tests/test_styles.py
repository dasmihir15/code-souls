"""Five orchestral arrangements stay anchored to the source score."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from souls.catalog import example
from souls.compose import PITCHES, compile_score
from souls.instruments import DRUMS, STYLES
from souls.render import encode, midi, waveform
from souls.styles import arrange, split_bars
from souls.tonality import transpose


def saved(score):
    return dict(score.metadata(), notes=[list(note) for note in score.notes])


class Styles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = saved(compile_score(example("fibonacci"), "Fibonacci"))
        cls.source = transpose(cls.meta, 2, "minor")

    def test_theme_harmony_and_beat_positions(self):
        expected = [62, 69, 65, 72, 69, 62, 67, 67, 69]
        before = json.dumps(vars(self.source))
        for style, parts in STYLES.items():
            with self.subTest(style=style):
                track = arrange(self.source, style)
                self.assertEqual(track.instruments, list(parts))
                self.assertEqual(track.fingerprint, self.source.fingerprint)
                self.assertEqual(track.bars, 18)
                self.assertEqual(track.duration, 18 * 240 / track.bpm + 3)
                self.assertEqual(track.notes, sorted(track.notes))
                lead = next(iter(parts.values()))
                theme = [p for t, voice, p, _, _, pan in track.notes
                         if voice == lead and t < 7.9 and pan == 0.1]
                self.assertEqual(theme, expected)
                for cue, orig in zip(track.cues, self.source.cues, strict=True):
                    self.assertEqual(cue["file"], orig["file"])
                    self.assertEqual(cue["line"], orig["line"])
                    self.assertAlmostEqual(cue["time"] * track.bpm, orig["time"] * 80)
                self.assertEqual(midi(track), midi(arrange(self.source, style)))
        self.assertEqual(json.dumps(vars(self.source)), before)

    def test_layer_solos_sum_to_full_mix(self):
        for style, parts in STYLES.items():
            with self.subTest(style=style):
                full = arrange(self.source, style)
                combined = []
                for i, (name, voices) in enumerate(parts.items()):
                    solo = arrange(self.source, style, 1 << i)
                    self.assertEqual(solo.instruments, [name])
                    self.assertTrue(solo.notes)
                    self.assertTrue(all(note[1] in voices for note in solo.notes))
                    combined.extend(solo.notes)
                self.assertEqual(sorted(combined), full.notes)
        for bad in (0, -1, 16, True, "all"):
            with self.assertRaises(ValueError):
                arrange(self.source, "rock", bad)
        with self.assertRaises(ValueError):
            arrange(self.source, "unknown")

    def test_harp_leaves_downbeats_clear_and_stays_in_the_chord(self):
        harp = arrange(self.source, "classical", 8).notes
        self.assertEqual([n[2] for n in harp[:8]], [57, 62, 65, 62, 53, 62, 65, 62])
        for i, bar in enumerate(split_bars(self.source)[:8]):
            pitches = {k % 12 for k in (bar.root, *bar.chord)}
            for t, _, pitch, length, *_ in harp:
                if int(t // 4) == i:
                    self.assertGreater(t % 4, 0.3)
                    self.assertLess(t % 4 + length, 4)
                    self.assertIn(pitch % 12, pitches)

    def test_all_keys_and_styles_keep_the_drums_unpitched(self):
        for name in STYLES:
            reference = [n for n in arrange(self.source, name).notes if n[1] in DRUMS]
            for root in range(len(PITCHES)):
                for mode in ("minor", "major"):
                    with self.subTest(style=name, root=root, mode=mode):
                        score = arrange(transpose(self.meta, root, mode), name)
                        drums = [n for n in score.notes if n[1] in DRUMS]
                        self.assertEqual(reference, drums)
                        self.assertTrue(all(21 <= n[2] <= 100 and n[3] > 0 for n in score.notes))
                        for _, instrument, pitch, *_ in drums:
                            self.assertEqual(pitch, DRUMS[instrument])

    def test_literal_keeps_one_lead_note_per_sounding_token(self):
        meta = saved(compile_score({"x.py": "def total(x):\n    return x + 2"}, mode="literal"))
        raw = transpose(meta, 5, "major")
        for style, parts in STYLES.items():
            score = arrange(raw, style)
            voice = next(iter(parts.values()))
            onsets = [n[0] for n in score.notes if n[1] == voice and n[-1] == 0.1]
            self.assertEqual(onsets, [n[0] for n in raw.notes])
            self.assertEqual([c["token"] for c in score.cues], [c["token"] for c in raw.cues])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("c++"), "Renderer required")
    def test_five_distinct_audio_renders(self):
        raw = saved(compile_score({"algo.py": "x = 2 + 3"}, mode="literal"))
        audio = set()
        with tempfile.TemporaryDirectory() as folder:
            for style in STYLES:
                path = Path(folder) / (style + ".mp3")
                encode(arrange(transpose(raw, 2, "minor"), style), path)
                self.assertGreater(max(waveform(path)), 80)
                audio.add(path.read_bytes())
            self.assertEqual(len(audio), 5)
