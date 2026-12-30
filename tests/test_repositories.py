"""Offline shelf tests for the pinned repository performances."""

import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from souls import catalog, repository
from tests.test_player import get


TITLES = {
    "google_uuid": "Google UUID",
    "gson": "Gson",
    "cjson": "cJSON",
    "nlohmann_json": "nlohmann/json",
    "newtonsoft_json": "Newtonsoft.Json",
    "alamofire": "Alamofire",
}


def fixture():
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for path in (
            "src/main.py",
            "tests/test.py",
            "examples/demo.py",
            "tools/generate.py",
            "vendor/lib.py",
            "docs/index.html",
            "assets/bundle.min.js",
            ".git/secret.py",
        ):
            archive.writestr("release/" + path, "def step(x): return x + 1")
        link = zipfile.ZipInfo("release/linked.py")
        link.external_attr = 0o120777 << 16
        archive.writestr(link, "elsewhere")
    return output.getvalue()


class RepositoryRecordings(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("souls.catalog.BUILD", root / "cache"))
        self.enterContext(patch("souls.catalog.RENDERS", root / "renders"))
        self.enterContext(patch("souls.server.RENDERS", root / "renders"))

    def test_six_independent_releases_and_no_network_at_startup(self):
        ids = list(TITLES)
        self.assertEqual(catalog.BUILTINS[:6], ids)
        for name, title in TITLES.items():
            release = catalog.REPOSITORIES[name]
            self.assertEqual(release.title, title)
            self.assertRegex(release.checksum, r"^[0-9a-f]{64}$")
            self.assertNotIn("HEAD", release.tag)
            self.assertIn(name, catalog.TRACK_IDS)
            self.assertEqual(get("/api/source/" + name), (200, b"{}"))
        with (
            patch("souls.catalog.TRACK_IDS", ids),
            patch("souls.catalog.download_archive") as fetch,
        ):
            catalog.build_examples()
            fetch.assert_not_called()
        self.assertEqual(list(catalog.catalog()), [])

    def test_tagged_snapshot_covers_tests_and_examples_and_is_cached(self):
        data = fixture()
        release = replace(catalog.REPOSITORIES["gson"], checksum=hashlib.sha256(data).hexdigest())
        with (
            patch.dict(catalog.REPOSITORIES, gson=release),
            patch("souls.catalog.download_archive", return_value=data) as fetch,
        ):
            files = catalog.example("gson", download=True)
            self.assertEqual(
                set(files),
                {"src/main.py", "tests/test.py", "examples/demo.py", "tools/generate.py"},
            )
            self.assertEqual(catalog.example("gson"), files)
            self.assertEqual(json.loads(get("/api/source/gson")[1]), files)
            fetch.assert_called_once_with("google/gson", "refs/tags/gson-parent-2.11.0")
            next(catalog.BUILD.rglob("*.zip")).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "checksum"):
                catalog.example("gson")
            self.assertEqual(get("/api/source/gson")[0], 409)

    def test_bad_download_is_never_cached_or_unpacked(self):
        with patch("souls.catalog.download_archive", return_value=fixture()):
            with self.assertRaisesRegex(ValueError, "checksum"):
                catalog.example("google_uuid", download=True)
        self.assertFalse(list(catalog.BUILD.rglob("*.zip")))
        with patch.object(repository, "MAX_FILES", 2):
            with self.assertRaisesRegex(ValueError, "smaller"):
                repository.archive_sources(fixture())
        with patch.object(repository, "MAX_BYTES", 16):
            with self.assertRaisesRegex(ValueError, "smaller"):
                repository.archive_sources(fixture())

    def test_tracks_are_listed_playable_and_exportable_offline(self):
        def render(score, path, replace=False):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"ID3sample")
            path.with_suffix(".mid").write_bytes(b"MThd")
            meta = dict(score.metadata(), notes=score.notes, bytes=path.stat().st_size)
            path.with_suffix(".json").write_text(json.dumps(meta))
            return meta

        with (
            patch("souls.catalog.TRACK_IDS", list(TITLES)),
            patch(
                "souls.catalog.repository_files",
                return_value={"a.py": "def f(x): return x * x\n" * 4},
            ),
            patch("souls.albums.export", side_effect=render) as write,
        ):
            catalog.build_examples(include_repositories=True)
            catalog.build_examples(include_repositories=True)
            # One symphony and a one-track album per release. A second run reuses both.
            self.assertEqual(write.call_count, 12)
            cache = catalog.RENDERS / "editions/gson/symphony.json"
            cache.write_text('{"compiler":"outdated"}')
            catalog.build_examples(include_repositories=True)
            self.assertEqual(write.call_count, 14)
        status, result = get("/api/tracks")
        self.assertEqual(status, 200)
        items = json.loads(result)
        self.assertEqual({t["sourceId"]: t["title"] for t in items}, TITLES)
        for track in items:
            self.assertNotIn("notes", track)
            self.assertNotIn("classic", track)
            self.assertEqual(len(track["album"]["tracks"]), 1)
            name = track["sourceId"]
            self.assertEqual(track["id"], f"editions/{name}/symphony")
            self.assertFalse((catalog.RENDERS / (name + ".mp3")).exists())
            self.assertEqual(track["repository"], catalog.REPOSITORIES[name].repo)
            self.assertTrue(track["version"])
            self.assertTrue(track["primaryLanguage"])
            base = "/music/" + track["id"]
            self.assertEqual(get(base + ".mp3", "Range: bytes=0-2\r\n"), (206, b"ID3"))
            self.assertEqual(get(base + ".mid"), (200, b"MThd"))
            self.assertEqual(get(base + ".json")[0], 200)
            self.assertEqual(get(base + "/2-minor-jazz-15.mid")[0], 200)
        playlist = (catalog.RENDERS / "Repository-Symphonies.m3u8").read_text()
        self.assertEqual(
            [s for s in playlist.splitlines() if s.endswith(".mp3")],
            [f"editions/{n}/symphony.mp3" for n in TITLES],
        )

    def test_retired_files_do_not_reappear_as_a_second_recording(self):
        catalog.RENDERS.mkdir()
        for ext in ("mp3", "json", "mid"):
            (catalog.RENDERS / f"gson.{ext}").write_text("{}")
        self.assertEqual(list(catalog.catalog()), [])
        self.assertEqual(get("/music/gson.mp3")[0], 404)
        self.assertEqual(get("/music/gson/2-major.mid")[0], 404)
