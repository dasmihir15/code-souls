"""Run with python3 -m unittest discover -s tests -v."""

import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from souls.catalog import example
from souls.compare import differences, excerpt, score_pair, snapshot
from souls.compose import compile_score
from souls.history import history, portraits
from souls.live import Live
from souls.render import export, midi
from souls.repository import github_name
from souls.server import validate
from souls.source import analyze, sources, supported

LOOP = "def fibonacci(n):\n    a, b = 0, 1\n    for _ in range(n):\n        a, b = b, a+b\n    return a"
RECURSION = "def fibonacci(n):\n    if n < 2: return n\n    return fibonacci(n-1) + fibonacci(n-2)"


class MusicTests(unittest.TestCase):
    def test_shared_motif_and_two_answers(self):
        loop, recur = score_pair({"a.py": LOOP}, {"b.py": RECURSION}, "fib")
        self.assertEqual(loop.cues[0]["theme"], [0, 3, 1, 4, 3, 0, 2, 2, 3])
        self.assertEqual(loop.project.voices[0].loop, [0, 1, 1, 0, 1])
        self.assertEqual(recur.project.voices[0].answers, [1, 2])
        self.assertEqual(
            [n for n in loop.notes if n[0] < 7.7], [n for n in recur.notes if n[0] < 7.7]
        )
        self.assertNotEqual(loop.notes, recur.notes)
        self.assertEqual(loop.duration, 33)
        self.assertIn("echoes", recur.cues[1]["detail"])
        self.assertTrue(excerpt(loop, recur, 0).notes)

    def test_order_and_title(self):
        files = example("fibonacci")
        a = compile_score(files, "Fibonacci")
        b = compile_score(dict(reversed(files.items())), "Other title")
        self.assertEqual(a.notes, b.notes)
        self.assertEqual(midi(a), midi(b))
        self.assertEqual(differences(a, b), (len(a.notes), []))
        self.assertEqual(a.duration, 57)
        self.assertEqual(a.cues[4]["time"], 24)

    def test_no_source_execution(self):
        text = "import missing_library\nraise RuntimeError('stop')\n"
        self.assertTrue(compile_score({"test.py": text}).notes)

    def test_scope_and_receiver(self):
        p = analyze({"a.py": "def f():\n def g():\n  return g()\n return obj.f()"})
        self.assertEqual([v.answers for v in p.voices], [[], [1]])

    def test_invalid_skipped_or_reported(self):
        p = analyze({"bad.py": "if:", "good.py": "x = 1"})
        self.assertEqual(p.files, 1)
        self.assertIn("bad.py", p.warnings[0])
        with self.assertRaisesRegex(ValueError, "line 1"):
            compile_score({"a.py": "def bad()"})
        for files in ({}, {"a.py": "# no notes"}, {"a.py": ""}):
            with self.assertRaises(ValueError):
                compile_score(files)

    def test_tempo_and_duration(self):
        # The legacy piece saturates here. The new curve still has room to grow.
        files = {"project.py": ("def main():\n    return 2\n" * 6000)}
        score = compile_score(files, bpm=72)
        legacy = compile_score(files, bpm=72, legacy=True)
        self.assertEqual(len(legacy.cues), 69)
        self.assertLess(score.duration, legacy.duration)
        self.assertLessEqual(score.duration, 480)
        self.assertEqual(len(score.cues), 33)
        self.assertTrue(
            all(21 <= key <= 100 and length > 0 for _, _, key, length, _, _ in score.notes)
        )
        self.assertEqual(sorted(score.notes), score.notes)
        for bpm in (True, 1, 150, "120"):
            with self.assertRaises(ValueError):
                compile_score({"a.py": LOOP}, bpm=bpm)

    def test_literal_rules(self):
        for files in (
            {"a.py": "import os"},
            {"x.py": "from x import y"},
            {"a.py": "x=1\n" * 201},
            {"a.py": "x=1", "b.py": "y=1"},
            {"x.py": "x=[" + "0," * 2000 + "]"},
            {"a.rs": "fn f(){}"},
        ):
            with self.assertRaises(ValueError):
                compile_score(files, mode="literal")
        score = compile_score({"x.py": "print('sensitive-content')\n"}, mode="literal")
        self.assertNotIn("sensitive-content", json.dumps(score.metadata()))
        self.assertEqual(len(score.notes), 4)

    def test_input_filters(self):
        for path in (
            "vendor/x.py",
            "dist/foo.js",
            "target/foo.rs",
            "a.min.js",
            "foo.d.ts",
            ".git/test.py",
        ):
            self.assertFalse(supported(path))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ok.py").write_text(LOOP)
            (root / "bad.py").symlink_to(root / "ok.py")
            (root / ".env").mkdir()
            (root / ".env/skip.py").write_text(RECURSION)
            self.assertEqual(sources(root), {"ok.py": LOOP})

    def test_host_validation(self):
        self.assertEqual(github_name("https://github.com/owner/name.git"), "owner/name")
        for url in (
            "http://github.com/owner/name",
            "https://example.org/test/a",
            "https://github.com/u/..",
            "https://github.com/user/name?key",
            "https://github.com/owner/name/sub",
        ):
            with self.assertRaises(ValueError):
                github_name(url)
        for data in ({"files": {"x.py": None}}, {"files": {"x.py": "pass"}, "title": ""}):
            with self.assertRaises(ValueError):
                validate(data)

    def test_live(self):
        with tempfile.TemporaryDirectory() as tmp, patch("souls.live.export") as encode:

            def fake(score, path):
                for ext in (".mp3", ".json", ".mid"):
                    path.with_suffix(ext).write_bytes(b"")
                return score.metadata()

            encode.side_effect = fake
            file = Path(tmp) / "main.py"
            file.write_text(LOOP)
            live = Live(tmp, delay=0)
            live.step()
            first = live.current["id"]
            self.assertEqual(encode.call_count, 1)
            for text in ("def broken(", LOOP + " # comment", LOOP.replace("n):", "n):   ")):
                file.write_text(text)
                live.step()
                self.assertEqual(live.current["id"], first)
            self.assertEqual(encode.call_count, 1)
            for text in (RECURSION, "def next_tune():return 2", "x=3"):
                file.write_text(text)
                live.step()
                self.assertNotEqual(live.current["id"], first)
                self.assertLessEqual(len(live.takes), 2)
            live.delay = 20
            file.write_text(LOOP)
            live.step()
            self.assertEqual(encode.call_count, 4)
            self.assertEqual(live.state, "Waiting for saves")

    def test_polyglot(self):
        try:
            score = compile_score(example("polyglot"))
        except RuntimeError as e:
            self.skipTest(str(e))
        self.assertEqual([v.answers for v in score.project.voices], [[1, 2]] * 3)
        self.assertEqual([c["time"] for c in score.cues[::4]], [0, 24, 48, 72])
        self.assertEqual(score.cues[8]["file"], "03_fibonacci.rs")
        ts = analyze(
            {"x.ts": "const sum = (a: number[]) => {for (const x of a) {if (x) return x}}"}
        )
        self.assertEqual(
            (ts.voices[0].name, ts.voices[0].loops, ts.voices[0].branches), ("sum", 1, 1)
        )

    @unittest.skipUnless(shutil.which("git"), "Git required")
    def test_git_snapshots(self):
        with tempfile.TemporaryDirectory() as tmp:

            def git(*args):
                subprocess.run(
                    [
                        "git",
                        "-C",
                        tmp,
                        "-c",
                        "user.name=Test",
                        "-c",
                        "user.email=test@example.invalid",
                        *args,
                    ],
                    check=True,
                    capture_output=True,
                )

            git("init", "-q")
            file = Path(tmp) / "math.py"
            for n, body in enumerate((LOOP, RECURSION)):
                file.write_text(body)
                git("add", "math.py")
                git("commit", "-qm", f"version {n}")
            file.write_text("unfinished =")
            self.assertEqual(snapshot(tmp, "HEAD~1"), {"math.py": LOOP})
            s = history(tmp, "math", 2)
            self.assertNotEqual(s.cues[0]["revision"], s.cues[4]["revision"])
            self.assertEqual(len(list(portraits(tmp, "math", 4))), 1)
            self.assertEqual(file.read_text(), "unfinished =")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("c++"), "FFmpeg and C++ required")
    def test_audio_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "clip.mp3"
            score = compile_score({"x.py": RECURSION}, "Example", mode="literal")
            meta = export(score, path)
            self.assertGreater(max(meta["wave"]), 80)
            self.assertLess(abs(meta["bytes"] - score.duration * 16000), 2000)
            self.assertTrue(path.with_suffix(".mid").read_bytes().startswith(b"MThd"))
            self.assertEqual(json.loads(path.with_suffix(".json").read_text()), meta)
            with self.assertRaises(ValueError):
                export(score, path)
            before = hashlib.sha256(path.read_bytes()).digest()
            export(score, path, replace=True)
            self.assertEqual(before, hashlib.sha256(path.read_bytes()).digest())
