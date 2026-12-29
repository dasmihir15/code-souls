"""Compose from sampled Git history or a contributor's surviving code."""

import hashlib
import subprocess
from collections import Counter, defaultdict
from dataclasses import replace

from .compare import snapshot
from .compose import arrange_project
from .source import analyze


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, stdout=subprocess.PIPE
    ).stdout.decode("utf8", "replace")


def history(repo, title, steps=8):
    if not 2 <= steps <= 17:
        raise ValueError("Choose 2 to 17 snapshots.")
    commits = git(
        repo, "log", "--first-parent", "--reverse", "--format=%H %cs", "HEAD"
    ).splitlines()
    if not commits:
        raise ValueError("No Git commits to play.")
    count = min(steps, len(commits))
    scenes = []
    warnings = []
    for i in range(count):
        revision, date = commits[round((len(commits) - 1) * i / max(1, count - 1))].split()
        try:
            project = analyze(snapshot(repo, revision))
        except ValueError as exc:
            warnings.append(f"{revision[:8]} · {exc}")
            continue
        warnings.extend(f"{revision[:8]} · {msg}" for msg in project.warnings)
        scenes.append((revision, date, project))
    if not scenes:
        raise ValueError("No readable supported source in the sampled commits.")
    all_voices = []
    phrases = []
    digest = hashlib.blake2s()
    for revision, date, project in scenes:
        digest.update(revision.encode())
        voices = project.voices
        all_voices.extend(voices)
        for i in range(4):
            start = i * len(voices) // 4
            phrases.append(voices[start : max(start + 1, (i + 1) * len(voices) // 4)])
    summary = replace(
        scenes[-1][2], voices=all_voices, warnings=warnings, fingerprint=digest.hexdigest()
    )
    score = arrange_project(summary, title, mode="history", phrases=phrases)
    for i, cue in enumerate(score.cues):
        revision, date, project = scenes[i // 4 if i < len(phrases) else 0]
        cue.update(revision=revision, date=date, lines=project.lines)
    return score


def portraits(repo, title, limit):
    """Attribute a function to the plurality of its nonblank lines at HEAD."""
    if not 1 <= limit <= 12:
        raise ValueError("Choose 1 to 12 contributors.")
    rev = git(repo, "rev-parse", "HEAD").strip()
    files = snapshot(repo, rev)
    project = analyze(files)
    by_path = defaultdict(list)
    for v in project.voices:
        by_path[v.path].append(v)
    by_author = defaultdict(list)
    for path, voices in by_path.items():
        lines = []
        author = None
        for line in git(repo, "blame", "--line-porcelain", rev, "--", path).splitlines():
            if line.startswith("author "):
                author = line[7:]
            elif line.startswith("\t"):
                lines.append(author if line.strip() else None)
        for voice in voices:
            counts = Counter(n for n in lines[voice.line - 1 : voice.end] if n)
            if counts:
                by_author[counts.most_common(1)[0][0]].append(voice)
    if not by_author:
        raise ValueError("No authors found for these files.")
    for index, (author, voices) in enumerate(
        sorted(by_author.items(), key=lambda x: (-len(x[1]), x[0]))[:limit], 1
    ):
        digest = hashlib.blake2s()
        for v in voices:
            digest.update(v.name.encode() + v.shape)
        view = replace(
            project,
            voices=voices,
            files=len({v.path for v in voices}),
            lines=sum(v.end - v.line + 1 for v in voices),
            functions=sum(v.kind == "function" for v in voices),
            fingerprint=digest.hexdigest(),
        )
        name = f"{title} · Contributor {index:02d}"
        yield author, arrange_project(view, name, home=project.home)
