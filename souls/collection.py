"""A portable playlist with source-free cue sheets and editable scores."""

import re
import tempfile
from pathlib import Path

from .render import export


def album_tracks(tracks, directory):
    directory = Path(directory).absolute()
    if directory.exists():
        raise ValueError("Choose a new directory for this album.")
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as tmp:
        root = Path(tmp) / "album"
        root.mkdir()
        playlist = ["#EXTM3U"]
        for n, (label, score) in enumerate(tracks, 1):
            safe = re.sub(r"[^\w-]+", "-", score.title).strip("-")[:60]
            path = root / f"{n:02}-{safe}.mp3"
            print(f"{n:02} · {label!r} · {score.duration:.1f}s", flush=True)
            export(score, path)
            title = " ".join(score.title.splitlines())
            playlist.extend([f"#EXTINF:{round(score.duration)},{title}", path.name])
            for warning in score.project.warnings:
                print(warning)
        if len(playlist) == 1:
            raise ValueError("No tracks to play.")
        (root / "album.m3u8").write_text("\n".join(playlist) + "\n")
        root.rename(directory)
    print(directory / "album.m3u8")
