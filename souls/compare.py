"""Audition changes using two local trees or two commits of a local repository."""

import io
import subprocess
import tokenize
from collections import Counter
from dataclasses import replace

from .compose import compile_score
from .source import EXTENSIONS, MAX_BYTES, MAX_FILES, sources, supported


def snapshot(root, revision):
    """Read Git blobs directly. Never change the working tree or run the code."""

    def git(*args, data=None):
        return subprocess.run(
            ["git", "-C", str(root), *args], input=data, stdout=subprocess.PIPE, check=True
        ).stdout

    commit = (
        git("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").strip().decode()
    )
    listing = git("ls-tree", "-rlz", commit).split(b"\0")
    selected = []
    size = 0
    for entry in listing:
        if not entry.endswith(tuple(ext.encode() for ext in EXTENSIONS)):
            continue
        info, name = entry.split(b"\t", 1)
        mode, kind, oid, length = info.split()
        path = name.decode()
        if kind != b"blob" or mode == b"120000" or not supported(path):
            continue
        size += int(length)
        selected.append((path, oid))
        if len(selected) > MAX_FILES or size > MAX_BYTES:
            raise ValueError("Select a smaller source subtree.")
    data = io.BytesIO(git("cat-file", "--batch", data=b"".join(oid + b"\n" for _, oid in selected)))
    files = {}
    for path, oid in selected:
        header = data.readline().split()
        if len(header) != 3 or header[:2] != [oid, b"blob"]:
            raise ValueError("Git could not read " + path)
        body = data.read(int(header[2]))
        data.read(1)
        encoding = (
            tokenize.detect_encoding(io.BytesIO(body).readline)[0]
            if path.endswith(".py")
            else "utf-8-sig"
        )
        files[path] = body.decode(encoding)
    return files


def score_pair(before, after, title):
    a = compile_score(before, title)
    b = compile_score(after, title, home=a.home)
    return a, b


def differences(a, b):
    # Quantize only the assignment to movements, so early strings and
    # humanized downbeats count toward the bar they anticipate.
    def movements(s):
        return [
            Counter(n for n in s.notes if int((n[0] + 0.25) // 32) == j)
            for j in range((s.bars + 7) // 8)
        ]

    a_blocks, b_blocks = movements(a), movements(b)
    matched = sum((Counter(a.notes) & Counter(b.notes)).values())
    count = max(len(a_blocks), len(b_blocks))

    def distance(i):
        old = a_blocks[i] if i < len(a_blocks) else Counter()
        new = b_blocks[i] if i < len(b_blocks) else Counter()
        return sum((old - new).values()) + sum((new - old).values())

    changes = [(i, delta) for i in range(count) if (delta := distance(i))]
    return matched, changes


def excerpt(a, b, block):
    """Pair up to eight bars per version with a beat of rest on each side."""
    span = 32
    width = span + 2
    pair = replace(a, notes=[], cues=[], bars=width // 2)
    for i, score in enumerate((a, b)):
        # On an added or deleted ending, compare the last available excerpt.
        start = min(block * span, max(0, score.bars * 4 - span))
        for t, kind, key, duration, velocity, pan in score.notes:
            pos = t - start
            if -0.25 <= pos < span - 0.25:
                pair.notes.append(
                    (i * width + pos + 0.3, kind, key, min(duration, span - pos), velocity, pan)
                )
    pair.notes.sort()
    return pair


def compare(args):
    from .render import encode

    if args.output.suffix != ".mp3":
        raise ValueError("Choose an MP3 output path.")
    if args.output.exists() and not args.replace:
        raise ValueError("Choose another output path or use --replace.")
    if args.revs:
        if args.after:
            raise ValueError("Use either two paths or one Git repository with --revs.")
        before, after = (snapshot(args.before, ref) for ref in args.revs)
    else:
        if not args.after:
            raise ValueError("Provide both versions or a repository with --revs OLD NEW.")
        before, after = sources(args.before), sources(args.after)
    a, b = score_pair(before, after, args.title or args.before.resolve().stem)
    for warning in a.project.warnings + b.project.warnings:
        print(warning)
    same, changes = differences(a, b)
    print(f"{len(a.notes)} → {len(b.notes)} notes · {same} exact matches")
    if not changes:
        print("Identical scores. No comparison audio needed.")
        return
    block = max(changes, key=lambda item: item[1])[0]
    for score in (a, b):
        start = min(block * 32, max(0, score.bars * 4 - 32))
        cues = [
            cue["name"]
            for cue in score.cues
            if start - 0.01 <= cue["time"] * a.bpm / 60 < start + 31.99
        ]
        print(f"{start * 60 / a.bpm:.1f}s · " + ", ".join(cues))
    print(f"After begins at {34 * 60 / a.bpm:.1f}s")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    encode(excerpt(a, b, block), args.output)
    print(args.output.resolve())
