"""Opt-in local watch. Publish only complete takes and retain at most two."""

import hashlib
import json
import os
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path
from subprocess import CalledProcessError

from .compose import compile_score, groups
from .render import export, midi
from .source import MAX_FILES, SKIP, sources, supported


def stamp(root):
    all_files = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP)
        for name in sorted(files):
            if not supported(name):
                continue
            path = Path(folder) / name
            if path.is_symlink():
                continue
            info = path.stat()
            all_files.append((path, info.st_mtime_ns, info.st_size))
            if len(all_files) > MAX_FILES:
                raise ValueError("Select a smaller folder to watch.")
    return tuple(all_files)


def accents(score):
    if "architecture" in score.details:
        # These scores already carry an aggregate response for every package.
        return
    # Give each group a brief harp response, including functions compressed
    # out of the lead. Whitespace and comment edits leave it alone.
    for i, group in enumerate(groups(score.project)):
        # A small edit in a large group can change the dynamics without
        # scrambling the pitches. Identifier spellings never enter either.
        dynamics = hashlib.blake2s(b"".join(v.shape for v in group)).digest()
        pool = score.pools[i * 2 + 1]
        for k, slot in enumerate((1, 4, 7)):
            step = sum(v.theme.steps[slot] for v in group) / len(group)
            score.note(
                "h", i * 8 + 4.5 + k * 0.5, pool[round(step)], 0.79, 0.34 + dynamics[k] / 2500, 0.52
            )
    score.notes.sort()


def changed_phrase(previous, notes, tempo):
    if not previous:
        return 0
    delta = (Counter(notes) - Counter(previous)) + (Counter(previous) - Counter(notes))
    changes = Counter(max(0, int((note[0] + 0.25) // 8)) for note in delta)
    if not changes:
        return 0
    return changes.most_common(1)[0][0] * 480 / tempo


class Live:
    def __init__(self, root, delay=2.5):
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise ValueError("Choose a local directory to watch.")
        self.title = self.root.name.replace("_", " ").replace("-", " ").title() or "Live"
        self.delay = delay
        self.state = "Reading files"
        self.current = None
        self.takes = {}
        self.home = None
        self.last = None
        self.notes = None
        self.rejected = None
        self.known_warnings = set()
        self.pending = None
        self.changed_at = 0
        self.stop = threading.Event()

    def status(self):
        return {"title": self.title, "state": self.state, "current": self.current}

    def step(self):
        snapshot = stamp(self.root)
        if self.rejected == snapshot:
            return
        self.rejected = None
        if self.last == snapshot:
            self.pending = None
            self.state = "Following changes"
            return
        if self.pending != snapshot:
            self.pending = snapshot
            self.changed_at = time.monotonic()
            self.state = "Waiting for saves"
        if self.current and time.monotonic() - self.changed_at < self.delay:
            return
        try:
            files = sources(self.root)
            score = compile_score(files, self.title, home=self.home)
        except (ValueError, SyntaxError, RecursionError):
            self.rejected = snapshot
            self.state = "Waiting for valid source"
            return
        accents(score)
        # An already reported macro or skipped file should not block unrelated
        # edits. Keep the last good take when a new error appears during a save.
        warnings = set(score.project.warnings)
        if self.current and warnings - self.known_warnings:
            self.rejected = snapshot
            self.state = "Waiting for valid source"
            return
        # A merge or save which leaves all note events unchanged is silent.
        version = hashlib.blake2s(repr(score.notes).encode(), digest_size=12).hexdigest()
        if version not in self.takes:
            self.state = "Composing"
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "live.mp3"
                meta = export(score, path)
                payload = {
                    ext: path.with_suffix("." + ext).read_bytes() for ext in ("mp3", "mid", "json")
                }
            if stamp(self.root) != snapshot and self.current:
                return
            old = self.current["id"].split("/")[1] if self.current else None
            takes = {old: self.takes[old]} if old else {}
            takes[version] = (meta, payload)
            self.takes = takes
        else:
            # A rename can change cue names, source locations and MIDI
            # markers with no audio change. Reuse the MP3 and waveform.
            saved, payload = self.takes[version]
            meta = dict(saved, **score.metadata())
            self.takes[version] = (
                meta,
                dict(payload, mid=midi(score), json=json.dumps(meta).encode()),
            )
        if self.home is None:
            self.home = score.home
        change = changed_phrase(self.notes, score.notes, score.bpm)
        self.notes = score.notes
        self.current = {
            "id": "live/" + version,
            "title": self.title,
            "generation": version,
            "fingerprint": score.project.fingerprint,
            "change": change,
        }
        self.last = snapshot
        self.known_warnings = warnings
        self.pending = None
        self.state = "Following changes"

    def run(self):
        while not self.stop.is_set():
            try:
                self.step()
            except (
                ValueError,
                SyntaxError,
                RecursionError,
                OSError,
                RuntimeError,
                CalledProcessError,
            ) as exc:
                self.state = "Waiting · " + str(exc)[:110]
            self.stop.wait(1)
