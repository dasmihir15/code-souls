"""Reproducible local listening shelf. Third-party examples are opt-in."""

import hashlib
import json
import os
import tempfile
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

from .albums import read_album, render_album
from .compare import differences, score_pair
from .compose import compile_score
from .languages import MissingGrammar
from .render import BUILD, ROOT, export
from .repository import archive_sources, download_archive
from .source import sources

RENDERS = ROOT / "renders"
PACKAGES = {
    "requests": ("2.32.4", "27babd3cda2a6d50b30443204ee89830707d396671944c998b5975b031ac2b2c"),
    "flask": ("3.1.2", "ca1d8112ec8a6158cc29ea4858963350011b5c846a414cdb7a954aa9e967d03c"),
    "rich": ("14.1.0", "536f5f1785986d6dbdea3c75205c473f970777b4a0d6c6dd1b696aa05a3fa04f"),
}


@dataclass(frozen=True)
class Release:
    title: str
    repo: str
    tag: str
    language: str
    checksum: str

    @property
    def version(self):
        return self.tag.removeprefix("gson-parent-").removeprefix("v")


REPOSITORIES = {
    "google_uuid": Release(
        "Google UUID",
        "google/uuid",
        "v1.6.0",
        "Go",
        "975e03ba59248e3f27317a32e3801e67de49bec37eef2005fd327b0f0a41631f",
    ),
    "gson": Release(
        "Gson",
        "google/gson",
        "gson-parent-2.11.0",
        "Java",
        "3b515a7b071d6da1662ca198f35f3714ddc5f068c013ef1458b088a30ec5e0de",
    ),
    "cjson": Release(
        "cJSON",
        "DaveGamble/cJSON",
        "v1.7.18",
        "C",
        "cc6d93cc3b659037c34193ecc7be5a874a18c2ac67b24efe82db6a759b486b5d",
    ),
    "nlohmann_json": Release(
        "nlohmann/json",
        "nlohmann/json",
        "v3.11.3",
        "C++",
        "04022b05d806eb5ff73023c280b68697d12b93e1b7267a0b22a1a39ec7578069",
    ),
    "newtonsoft_json": Release(
        "Newtonsoft.Json",
        "JamesNK/Newtonsoft.Json",
        "13.0.3",
        "C#",
        "a71f1236c1e521976481d657524abb489561edde5f68e24f29ac3a5ce481eb05",
    ),
    "alamofire": Release(
        "Alamofire",
        "Alamofire/Alamofire",
        "5.10.2",
        "Swift",
        "58fab7ce137a5b6ba9c64361b713c71da231f28e6779c3f72bc3c9326202a850",
    ),
}

BUILTINS = [
    *REPOSITORIES,
    "fibonacci",
    "ten_languages",
    "sorting",
    *PACKAGES,
    "merge_sort",
    "literal",
    "polyglot",
    "history",
]
PACKAGES["previous"] = (
    "2.32.3",
    "70761cfe03c773ceb22aa2f671b4757976145175cdfca038c02654d061d6dcc6",
)
TRACK_IDS = BUILTINS + ["previous"]


def package(key, download=False):
    name = "requests" if key == "previous" else key
    version, checksum = PACKAGES[key]
    wheel = BUILD / "packages" / (key + ".whl")
    if download and not wheel.exists():
        wheel.parent.mkdir(exist_ok=True, parents=True)
        with urllib.request.urlopen(
            f"https://pypi.org/pypi/{name}/{version}/json", timeout=30
        ) as response:
            release = json.load(response)
        url = next(f["url"] for f in release["urls"] if f["digests"]["sha256"] == checksum)
        if not url.startswith("https://files.pythonhosted.org/"):
            raise ValueError("Unexpected package origin.")
        with urllib.request.urlopen(url, timeout=30) as response:
            data = response.read(4 * 1024 * 1024)
        if hashlib.sha256(data).hexdigest() != checksum:
            raise ValueError("Unexpected package checksum.")
        wheel.write_bytes(data)
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != checksum:
        raise ValueError("Package checksum mismatch for " + name)
    with zipfile.ZipFile(wheel) as z:
        return {
            file[len(name) + 1 :]: z.read(file).decode()
            for file in z.namelist()
            if file.startswith(name + "/") and file.endswith(".py")
        }


def repository_files(name, download=False):
    """Keep the precise release used for the recording available to View score."""
    release = REPOSITORIES[name]
    path = BUILD / "repositories" / f"{name}-{release.tag}.zip"
    fetch = download and not path.exists()
    data = (
        download_archive(release.repo, "refs/tags/" + release.tag) if fetch else path.read_bytes()
    )
    if hashlib.sha256(data).hexdigest() != release.checksum:
        raise ValueError("Repository checksum mismatch for " + release.title)
    files = archive_sources(data)
    if fetch:
        path.parent.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            saved = Path(tmp) / path.name
            saved.write_bytes(data)
            os.replace(saved, path)
    return files


def example(name, download=False):
    if name == "history":
        return {}
    if name in PACKAGES:
        return package(name, download)
    if name in REPOSITORIES:
        return repository_files(name, download)
    root = ROOT / "examples"
    return sources(
        root
        / (
            {
                "literal": "fibonacci/02_recursive.py",
                "merge_sort": "merge_sort.py",
                "sorting": "sorting",
                "polyglot": "polyglot",
                "ten_languages": "ten_languages",
            }
        ).get(name, "fibonacci")
    )


def complete(path):
    return all(path.with_suffix(ext).is_file() for ext in [".mp3", ".json", ".mid"])


def build_examples(include_packages=False, replace=False, *, include_repositories=False):
    for name in TRACK_IDS:
        if name == "history" or (name in PACKAGES and not include_packages):
            continue
        if name in REPOSITORIES and not include_repositories:
            continue
        output = RENDERS / (name + ".mp3")
        if complete(output) and not replace:
            continue
        title = "Fibonacci · Literal" if name == "literal" else name.replace("_", " ").title()
        if name in REPOSITORIES:
            title = REPOSITORIES[name].title
        if name == "polyglot":
            title = "Three Languages"
        if name == "sorting":
            title = "Sorting Variations"
        if name == "previous":
            score, current = score_pair(example(name, True), example("requests", True), "Requests")
            matches, changes = differences(score, current)
            block = max(changes, key=lambda c: c[1])[0]
            score.title = "Requests 2.32.3"
        else:
            try:
                score = compile_score(
                    example(name, True),
                    title,
                    "literal" if name == "literal" else "symphonic",
                    legacy=name in REPOSITORIES,
                )
            except MissingGrammar:
                # The local studies need no network. A Python-only installation
                # can still render the other examples without any extra setup.
                if name in ("ten_languages", "polyglot"):
                    continue
                raise
        print(f"Rendering {title} ({score.duration:.0f}s)", flush=True)
        meta = export(score, output, replace=True)
        if name in REPOSITORIES:
            release = REPOSITORIES[name]
            meta.update(
                repository=release.repo,
                tag=release.tag,
                version=release.version,
                primaryLanguage=release.language,
            )
        if name == "previous":
            meta.update(
                change=block * 32 * 60 / score.bpm,
                matched=matches,
                current=current.project.fingerprint,
            )
        if name == "previous" or name in REPOSITORIES:
            output.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False) + "\n")
    if include_repositories:
        write_repository_playlist()


def write_repository_playlist():
    entries = ["#EXTM3U"]
    for name, release in REPOSITORIES.items():
        path = RENDERS / (name + ".mp3")
        if complete(path):
            duration = json.loads(path.with_suffix(".json").read_bytes())["duration"]
            entries.extend(
                (f"#EXTINF:{round(duration)},{release.title} {release.version}", path.name)
            )
    if len(entries) > 1:
        (RENDERS / "Repository-Symphonies.m3u8").write_text("\n".join(entries) + "\n")


def build_editions(replace=False):
    playlist = ["#EXTM3U"]
    for name, release in REPOSITORIES.items():
        folder = RENDERS / "editions" / name
        album = read_album(folder, "editions/" + name)
        if (
            replace
            or not album
            or not complete(folder / "symphony")
            or any(not complete(RENDERS / t["id"]) for t in album["tracks"])
        ):
            render_album(
                repository_files(name, download=True),
                release.title,
                folder,
                release=release,
                source=name,
                replace=folder.exists(),
            )
        duration = json.loads((folder / "symphony.json").read_bytes())["duration"]
        playlist.extend(
            (
                f"#EXTINF:{round(duration)},{release.title} {release.version} · New score",
                f"editions/{name}/symphony.mp3",
            )
        )
    (RENDERS / "New-Symphonies.m3u8").write_text("\n".join(playlist) + "\n")


def recording(name):
    path = RENDERS / (name + ".json")
    if path.is_symlink() or path.parent.is_symlink() or not complete(path):
        raise FileNotFoundError("Track unavailable.")
    meta = json.loads(path.read_bytes())
    meta.pop("notes", None)
    return dict(id=name, **meta)


def personal_album(name):
    album = read_album(RENDERS / name, name)
    if not album or not album["tracks"]:
        raise FileNotFoundError("Album unavailable.")
    return dict(recording(album["tracks"][0]["id"]), album=album)


def catalog():
    personal = sorted(
        [*(RENDERS / "local").glob("*.json"), *(RENDERS / "local").glob("*/index.json")],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    tracks = [(name, RENDERS / (name + ".json")) for name in BUILTINS]
    tracks.extend(
        ("local/" + (path.parent.name if path.name == "index.json" else path.stem), path)
        for path in personal
    )
    for name, path in tracks:
        if name in REPOSITORIES:
            label = "editions/" + name
            album = read_album(RENDERS / label, label)
            if album and complete(RENDERS / label / "symphony"):
                meta = recording(label + "/symphony")
                if complete(path):
                    original = recording(name)
                    if original["fingerprint"] == meta["fingerprint"]:
                        meta["classic"] = original
                yield dict(meta, album=album)
                continue
        if path.name == "index.json":
            try:
                yield personal_album(name)
            except FileNotFoundError:
                continue
            continue
        if complete(path):
            meta = json.loads(path.read_bytes())
            # Playback loads the note events on the server, never in a library listing.
            meta.pop("notes", None)
            if name in PACKAGES:
                meta["version"] = PACKAGES[name][0]
            previous = RENDERS / "previous.json"
            if name == "requests" and complete(previous):
                old = json.loads(previous.read_bytes())
                old.pop("notes", None)
                if old.get("current") == meta["fingerprint"]:
                    meta["earlier"] = dict(id="previous", version=PACKAGES["previous"][0], **old)
            yield dict(id=name, **meta)
