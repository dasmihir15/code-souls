"""One repository, many independent scores. Only publish completed albums."""

import json
import tempfile
from pathlib import Path
from zipfile import ZipFile

from .compose import arrange_project, compile_score
from .modules import Part, parts
from .render import export
from .source import ALBUM_BYTES, ALBUM_FILES, MAX_BYTES, analyze


def tracks(files):
    if not 1 <= len(files) <= ALBUM_FILES:
        raise ValueError(f"Choose 1 to {ALBUM_FILES:,} source files.")
    lengths = {p: len(text.encode()) for p, text in files.items()}
    if sum(lengths.values()) > ALBUM_BYTES:
        raise ValueError("Albums take up to 64 MiB of source.")
    lines = {p: len(t.splitlines()) for p, t in files.items()}
    result = []
    for part in parts(lines):
        batches = [[]]
        size = 0
        for p in part.paths:
            if lengths[p] > MAX_BYTES:
                raise ValueError(f"{p} exceeds the 12 MiB limit for an individual source file.")
            if size + lengths[p] > MAX_BYTES:
                batches.append([])
                size = 0
            batches[-1].append(p)
            size += lengths[p]
        for i, paths in enumerate(batches, 1):
            label = part.title if len(batches) == 1 else f"{part.title} · Part {i}"
            result.append(Part(label, part.role, paths, sum(lines[p] for p in paths)))
    return result


def release_info(release, source):
    return dict(
        repository=release.repo,
        tag=release.tag,
        version=release.version,
        primaryLanguage=release.language,
        sourceId=source,
    )


def render_album(
    files, title, directory, bpm=None, *, release=None, source=None, replace=False, progress=print
):
    """Write the MP3s, MIDI, cue sheets, lightweight index and portable playlist."""
    directory = Path(directory).absolute()
    if directory.is_symlink() or (directory.exists() and not replace):
        raise ValueError("Choose a new directory for this album.")
    if directory.exists() and not (directory / "index.json").is_file():
        raise ValueError("Choose a new directory for this album.")
    if directory.exists():
        owned = {directory / "index.json", *album_files(directory)}
        if release:
            owned.update(directory / f"symphony.{ext}" for ext in ("mp3", "mid", "json"))
        if any(f not in owned or not f.is_file() or f.is_symlink() for f in directory.iterdir()):
            raise ValueError("The album directory contains extra files. Choose a new directory.")
    sections = tracks(files)
    directory.parent.mkdir(parents=True, exist_ok=True)
    playlist = ["#EXTM3U"]
    items, warnings = [], []
    with tempfile.TemporaryDirectory(dir=directory.parent) as tmp:
        root = Path(tmp) / "album"
        root.mkdir()
        if release:
            progress(f"{title} · Symphony")
            score = compile_score(files, title, bpm=bpm)
            score.details.update(release_info(release, source))
            export(score, root / "symphony.mp3")
        for i, part in enumerate(sections, 1):
            progress(f"{i} of {len(sections)} · {part.title}")
            try:
                project = analyze({p: files[p] for p in part.paths})
            except ValueError as exc:
                if len(sections) == 1:
                    raise
                warnings.append(f"{part.title} · {exc}")
                continue
            number = len(items) + 1
            name = f"{number:02}"
            score = arrange_project(project, f"{title} · {part.title}", bpm=bpm, part=part)
            score.details.update(
                trackNumber=number, trackTitle=part.title, albumTitle=title, role=part.role
            )
            if release:
                info = release_info(release, source)
                if not any(v.language == release.language for v in project.voices):
                    info.pop("primaryLanguage")
                score.details.update(info)
            meta = export(score, root / (name + ".mp3"))
            items.append(
                {
                    k: meta[k]
                    for k in (
                        "trackNumber",
                        "trackTitle",
                        "role",
                        "duration",
                        "files",
                        "lines",
                        "key",
                        "bpm",
                        "style",
                        "bytes",
                    )
                }
            )
            clean = " ".join(score.title.splitlines())
            playlist.extend((f"#EXTINF:{round(score.duration)},{clean}", name + ".mp3"))
        if not items:
            raise ValueError(warnings[0] if warnings else "No playable source in this album.")
        index = dict(
            title=title,
            tracks=items,
            warnings=warnings,
            **{
                k: round(sum(t[k] for t in items), 3)
                for k in ("duration", "lines", "files", "bytes")
            },
        )
        (root / "index.json").write_text(json.dumps(index, ensure_ascii=False) + "\n")
        (root / "album.m3u8").write_text("\n".join(playlist) + "\n")
        old = Path(tmp) / "previous"
        if directory.exists():
            directory.rename(old)
        try:
            root.rename(directory)
        except OSError:
            if old.exists():
                old.rename(directory)
            raise
    return index


def read_album(directory, name):
    if directory.is_symlink() or not (directory / "index.json").is_file():
        return None
    album = json.loads((directory / "index.json").read_bytes())
    album["id"] = name
    for item in album["tracks"]:
        item["id"] = f"{name}/{item['trackNumber']:02}"
    return album


def album_files(directory):
    """Only audio, scores, and relative playlist entries generated by this renderer."""
    if directory.is_symlink() or not (directory / "index.json").is_file():
        raise FileNotFoundError("Album unavailable.")
    index = json.loads((directory / "index.json").read_bytes())
    yield directory / "album.m3u8"
    for i in range(1, len(index["tracks"]) + 1):
        for ext in ("mp3", "mid", "json"):
            yield directory / f"{i:02}.{ext}"


def album_zip(directory, destination):
    with ZipFile(destination, "w") as archive:
        for path in album_files(directory):
            if path.is_symlink() or not path.is_file():
                raise FileNotFoundError("Missing album file.")
            archive.write(path, path.name)
