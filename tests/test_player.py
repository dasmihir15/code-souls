"""Exercise the local HTTP handler in memory, without network access."""

import io
import json
import shutil
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from souls.compose import compile_score
from souls.render import FRAME, RATE, export, midi, waveform
from souls.server import Player
from souls.styles import arrange
from souls.tonality import legacy_notes, transpose


def get(path, headers="", *, method="GET", live=None, payload=b""):
    if payload:
        headers += f"Content-Type: application/json\r\nContent-Length: {len(payload)}\r\n"
    data = f"{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:8765\r\n{headers}\r\n".encode()
    data += payload
    response = io.BytesIO()
    connection = SimpleNamespace(makefile=lambda *_: io.BytesIO(data), sendall=response.write)
    Player(connection, ("127.0.0.1", 1234), SimpleNamespace(server_port=8765, live=live))
    head, body = response.getvalue().split(b"\r\n\r\n", 1)
    return int(head.split()[1]), body


class LocalPlayer(unittest.TestCase):
    def test_navigation_and_access(self):
        remote = "Sec-Fetch-Site: cross-site\r\n"
        self.assertEqual(get("/", remote)[0], 200)
        self.assertEqual(get("/api/tracks", remote)[0], 403)
        self.assertEqual(get("/api/live")[1], b"{}")
        self.assertEqual(get("/api/source/../../README.md")[0], 404)

    def test_downloads_and_seek(self):
        with tempfile.TemporaryDirectory() as tmp, patch("souls.server.RENDERS", Path(tmp)):
            (Path(tmp) / "requests.json").write_text('{"tempo":80}')
            (Path(tmp) / "requests.mp3").write_bytes(b"abcde")
            (Path(tmp) / "requests.mid").write_bytes(b"MThd")
            self.assertEqual(json.loads(get("/music/requests.json")[1]), {"tempo": 80})
            self.assertEqual(get("/music/requests.mp3", "Range: bytes=2-3\r\n"), (206, b"cd"))
            self.assertEqual(get("/music/requests.mp3", "Range: bytes=7-9\r\n")[0], 416)
            self.assertEqual(get("/music/requests.mid"), (200, b"MThd"))

    def test_only_known_tracks_and_keys(self):
        with tempfile.TemporaryDirectory() as tmp, patch("souls.server.RENDERS", Path(tmp)):
            score = compile_score({"x.py": "x = 1"}, mode="literal")
            meta = dict(score.metadata(), notes=score.notes)
            (Path(tmp) / "fibonacci.json").write_text(json.dumps(meta))
            self.assertEqual(get("/music/fibonacci/0-major.mid")[0], 200)
            for name in (
                "fibonacci/12-major.mid",
                "fibonacci/1-blues.wav",
                "fibonacci/-1-minor.mid",
                "fibonacci/4-minor-metal-15.mid",
                "fibonacci/2-major-edm-0.wav",
                "fibonacci/2-major-rock-16.json",
                "fibonacci/2-major-blues.mp3",
                "../1-major.json",
                "local/abc/1-major.mid",
                "flask/2-minor.mp3",
            ):
                self.assertEqual(get("/music/" + name)[0], 404)
            remote = "Sec-Fetch-Site: cross-site\r\n"
            self.assertEqual(get("/music/fibonacci/2-minor.wav", remote)[0], 403)

    def test_style_menu_and_live_mix(self):
        status, body = get("/api/styles")
        self.assertEqual(status, 200)
        presets = json.loads(body)
        self.assertEqual(list(presets), ["classical", "jazz", "blues", "rock", "edm"])
        self.assertTrue(all(len(preset["layers"]) == 4 for preset in presets.values()))
        name = "e" * 24
        source = compile_score({"x.py": "x = 1"})
        meta = dict(source.metadata(), notes=source.notes)
        live = SimpleNamespace(takes={name: (meta, {"json": json.dumps(meta).encode()})})
        path = f"/music/live/{name}/5-major-rock-13.mid"
        mix = arrange(transpose(meta, 5, "major"), "rock", 13)
        status, data = get(path, live=live)
        self.assertEqual((status, data), (200, midi(mix)))
        self.assertIn(b"Lead guitar", data)
        self.assertIn(b"Bass guitar", data)
        self.assertNotIn(b"Rhythm guitar", data)
        self.assertIn(b"Drums", data)
        self.assertIn(b"\x99\x24", data)  # General MIDI channel 10, kick.
        self.assertIn(b"\xff\x51\x03\x07\xa1\x20", data)  # 120 BPM.

    def test_retuned_live_and_legacy_tracks(self):
        score = compile_score({"x.py": "x = 1"}, mode="literal")
        meta = score.metadata()
        payload = {"json": json.dumps(meta).encode(), "mid": midi(score)}
        name = "a" * 24
        live = SimpleNamespace(takes={name: (meta, payload)})
        path = f"/music/live/{name}/11-major.mid"
        expected = midi(transpose(meta, 11, "major", lambda: payload["mid"]))
        self.assertEqual(get(path, live=live), (200, expected))
        live.takes.clear()
        self.assertEqual(get(path, live=live)[0], 404)
        with tempfile.TemporaryDirectory() as tmp, patch("souls.server.RENDERS", Path(tmp)):
            for ext, data in payload.items():
                (Path(tmp) / ("previous." + ext)).write_bytes(data)
            self.assertEqual(get("/music/previous/11-major.mid"), (200, expected))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("c++"), "FFmpeg and C++ required")
class KeyPlayback(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("souls.server.RENDERS", root))
        self.enterContext(patch("souls.catalog.RENDERS", root))
        self.track = "local/" + "0" * 24
        self.base = f"/music/{self.track}/4-major."
        self.file = root / (self.track + ".mp3")
        score = compile_score({"x.py": "x = 1\n" * 20}, "Small study", mode="literal")
        self.meta = export(score, self.file)

    def test_stream_and_sample_accurate_seeks(self):
        url = self.base + "wav"
        self.assertEqual(get(url, method="HEAD"), (200, b""))
        status, audio = get(url)
        self.assertEqual(status, 200)
        with wave.open(io.BytesIO(audio)) as clip:
            self.assertEqual((clip.getnchannels(), clip.getsampwidth()), (2, 2))
            self.assertEqual(clip.getframerate(), RATE)
            self.assertEqual(clip.getnframes(), int(self.meta["duration"] * RATE))
        for start, end in [(0, 43), (38, 48), (403, 705), (len(audio) - 3, len(audio) + 9)]:
            result = get(url, f"Range: bytes={start}-{end}\r\n")
            self.assertEqual(result, (206, audio[start : end + 1]))
        # A late seek reconstructs ringing notes and room reflections with bounded pre-roll.
        start = 44 + 10 * RATE * FRAME
        status, part = get(url, f"Range: bytes={start}-{start + 4095}\r\n")
        self.assertEqual(status, 206)
        self.assertEqual(len(part), 4096)
        expected = memoryview(audio)[start : start + len(part)].cast("h")
        self.assertTrue(any(expected))
        error = max(abs(a - b) for a, b in zip(memoryview(part).cast("h"), expected))
        self.assertLessEqual(error, 1)
        self.assertEqual(get(url, f"Range: bytes={len(audio)}-\r\n")[0], 416)

    def test_exports_match_the_selected_key_and_leave_no_copies(self):
        original = {p.name: p.read_bytes() for p in self.file.parent.iterdir()}
        [listing] = json.loads(get("/api/tracks")[1])
        self.assertNotIn("notes", listing)
        expected = transpose(self.meta, 4, "major")
        status, data = get(self.base + "mid")
        self.assertEqual((status, data), (200, midi(expected)))
        self.assertEqual([n[2] for n in legacy_notes(data)], [n[2] for n in expected.notes])
        status, mp3 = get(self.base + "mp3")
        self.assertEqual(status, 200)
        self.assertNotEqual(mp3, self.file.read_bytes())
        status, score = get(self.base + "json")
        self.assertEqual(status, 200)
        score = json.loads(score)
        self.assertEqual(score["key"], "E major")
        self.assertEqual(score["notes"], expected.notes)
        self.assertEqual(score["bytes"], len(mp3))
        saved = self.file.parent.parent / "export.mp3"
        saved.write_bytes(mp3)
        self.assertEqual(score["wave"], waveform(saved))
        self.assertEqual(original, {p.name: p.read_bytes() for p in self.file.parent.iterdir()})

    def test_style_stream_matches_downloaded_arrangement(self):
        base = f"/music/{self.track}/4-major-edm-7."
        status, body = get(base + "json")
        self.assertEqual(status, 200)
        info = json.loads(body)
        self.assertEqual((info["style"], info["bpm"], info["key"]), ("EDM", 120, "E major"))
        self.assertEqual(info["instruments"], ["Lead synth", "Pad & plucks", "Sub bass"])
        self.assertTrue(all(n[1] in "zqdx" for n in info["notes"]))
        self.assertEqual(info["noteCount"], len(info["notes"]))
        self.assertEqual(get(base + "mid"), (200, midi(SimpleNamespace(**info))))
        status, mp3 = get(base + "mp3")
        self.assertEqual(status, 200)
        self.assertEqual(info["bytes"], len(mp3))
        self.assertNotEqual(mp3, self.file.read_bytes())
        status, body = get(base + "wav")
        self.assertEqual(status, 200)
        with wave.open(io.BytesIO(body)) as clip:
            self.assertEqual(clip.getnframes(), int(info["duration"] * RATE))
        self.assertEqual(
            get(base + "wav", "Range: bytes=50001-60000\r\n"), (206, body[50001:60001])
        )
        self.assertEqual(len(list(self.file.parent.iterdir())), 3)
