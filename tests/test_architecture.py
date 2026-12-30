"""Small offline checks for the repository player and subsystem albums."""

import io
import json
import shutil
import tempfile
import unittest
import zipfile
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from souls import albums, catalog
from souls.architecture import phrase_count
from souls.compose import compile_score
from tests.test_player import get

FILES = {
    "reader/run.py": "def run(x): return decode(x) + 2\ndef check(x): return decode(x) < 10",
    "codec/bits.py": "def decode(x): return x >> 4\ndef encode(x): return x << 4",
    "tests/test_codec.py": "def test_bits(x): assert decode(encode(x)) == x",
}


class Architecture(unittest.TestCase):
    def test_core_leads_and_shared_dependency(self):
        score = compile_score(FILES)
        stats = score.metadata()["architecture"]
        self.assertEqual(stats["primaryVoices"], 4)
        self.assertEqual(stats["links"], 2)
        self.assertEqual(stats["roles"], {"Source": 4, "Tests": 1})
        self.assertEqual({c["section"] for c in score.cues[:-1]}, {"Reader", "Codec"})
        self.assertTrue(all(not c["file"].startswith("tests/") for c in score.cues))
        self.assertTrue(
            any(
                c.get("relation") == "Shared call" and c["support"]["name"] == "decode"
                for c in score.cues
            )
        )
        self.assertEqual(sum(c["voices"] + c["background"] for c in score.cues[:-1]), 5)
        renamed = {k: v.replace("decode", "read_back") for k, v in reversed(list(FILES.items()))}
        self.assertEqual(score.notes, compile_score(renamed, "New title").notes)
        edited = {k: v.replace("x >> 4", "x * 4") for k, v in FILES.items()}
        changed = compile_score(edited, home=score.home)
        self.assertNotEqual(score.notes, changed.notes)
        self.assertNotEqual([c["melody"] for c in score.cues], [c["melody"] for c in changed.cues])

    def test_duration_curve_and_band_limits(self):
        for bpm in range(72, 129):
            sizes = [100, 1000, 5000, 10000, 50000, 100000, 500000, 1000000]
            counts = [phrase_count(n, bpm) for n in sizes]
            self.assertEqual(sorted(counts), counts)
            self.assertGreater(counts[5], counts[3])
            self.assertLessEqual((counts[-1] + 1) * 480 / min(bpm, 96) + 3, 480)

    def test_albums_partition_large_trees_and_keep_roles(self):
        sources = {f"lib_{n}/impl.py": "pass\n" * 20000 for n in range(50)}
        tree = albums.tracks(sources)
        self.assertEqual(len(tree), 50)
        self.assertEqual(sum(t.lines for t in tree), 1_000_000)
        self.assertEqual(Counter(f for t in tree for f in t.paths), Counter(sources.keys()))
        self.assertEqual([p.role for p in albums.tracks(FILES)], ["Source", "Source", "Tests"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("c++"), "needs audio tools")
    def test_compose_reopen_download_and_remove_album(self):
        def post(path, data):
            return get(path, method="POST", payload=json.dumps(data).encode())

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("souls.server.RENDERS", Path(tmp)),
            patch.object(catalog, "RENDERS", Path(tmp)),
        ):
            status, result = post("/api/compose", dict(files=FILES, title="Reader", mode="album"))
            self.assertEqual(status, 200, result[:100])
            entry = json.loads(result)
            index = entry["album"]
            self.assertEqual(index["files"], 3)
            self.assertEqual(index["tracks"][-1]["role"], "Tests")
            self.assertEqual(json.loads(get("/api/tracks")[1])[0]["album"], index)
            for item in index["tracks"]:
                base = "/music/" + item["id"]
                self.assertEqual(get(base + ".mp3", "Range: bytes=0-2\r\n"), (206, b"ID3"))
                self.assertEqual(get(base + "/9-major-edm-15.mid")[1][:4], b"MThd")
                self.assertNotIn("notes", json.loads(get("/api/track/" + item["id"])[1]))
            status, body = get("/music/" + index["id"] + "/album.zip")
            self.assertEqual(status, 200)
            with zipfile.ZipFile(io.BytesIO(body)) as z:
                self.assertEqual(len(z.namelist()), 10)
                self.assertIsNone(z.testzip())
                self.assertIn(b"03.mp3", z.read("album.m3u8"))
            self.assertEqual(post("/api/delete", index["id"])[0], 200)
            self.assertEqual(get("/api/tracks")[1], b"[]")
            self.assertEqual(get("/api/track/" + entry["id"])[0], 404)
