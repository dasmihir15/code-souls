"""Divide a tree into playable subsystems without a list of known projects."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import PurePosixPath

ROLES = ("Source", "Tools", "Examples", "Documentation", "Tests", "Bundled")
_TEST = re.compile(r"(^|[._-])(tests?|specs?|testing|benchmarks?|fuzzing|fixtures?)([._-]|$)")


def role(path):
    """Classify by path conventions. Names never set pitches or choose genres."""
    p = PurePosixPath(path)
    dirs = [d.lower() for d in p.parts[:-1]]
    if any(_TEST.search(d) or d == "__tests__" or d.endswith(".testconsole") for d in dirs) or (
        _TEST.search(p.stem.lower())
        or re.search(r"(Tests?|Specs?|Benchmark)$", p.stem)
        or p.stem.startswith("Test")
        and p.stem[4:5].isupper()
    ):
        return "Tests"
    if any(d in {"docs", "doc", "documentation", "docsets"} for d in dirs):
        return "Documentation"
    if any(
        d in {"examples", "example", "samples", "sample", "demo", "demos"} or d.endswith(" example")
        for d in dirs
    ):
        return "Examples"
    if any(
        d in {"third_party", "third-party", "thirdparty", "single_include", "generated", "external"}
        for d in dirs
    ):
        return "Bundled"
    if any(d in {"scripts", "tools", "tooling", "bench", "metrics", "devtools"} for d in dirs) or (
        p.name == "Package.swift" or p.name.startswith("Package@swift-")
    ):
        return "Tools"
    return "Source"


@dataclass
class Part:
    title: str
    role: str
    paths: list
    lines: int


def _names(keys):
    """Shortest unambiguous package suffixes, even in deeply nested Java projects."""
    names = {}
    suffixes = Counter(k[-i:] for k in keys for i in range(1, len(k) + 1))
    for key in keys:
        if not key:
            names[key] = "Root"
            continue
        count = 1
        while count < len(key) and suffixes[key[-count:]] > 1:
            count += 1
        names[key] = " / ".join(
            d if not d.islower() else d[0].upper() + d[1:] for d in key[-count:]
        )
    return names


def _packages(paths, lines, category):
    dirs = defaultdict(list)
    for path in paths:
        dirs[PurePosixPath(path).parts[:-1]].append(path)
    if category != "Source" and sum(lines[p] for p in paths) <= 32000:
        return [(category, paths)]
    # Flat packages often have a few substantial translation units plus headers.
    # Pair the implementation and its header. Leave small, cohesive packages intact.
    flat = len(dirs) == 1 and category == "Source" and len(paths) > 1
    if flat:
        units = defaultdict(list)
        for path in paths:
            units[(PurePosixPath(path).stem,)].append(path)
        dirs = units
    volumes = {d: sum(lines[p] for p in group) for d, group in dirs.items()}
    # Keep independent packages in a small tree. In a big one, absorb tiny
    # leaves into a substantial ancestor or collect them as supporting files.
    floor = 0 if len(dirs) <= 5 else max(1, min(1800, sum(volumes.values()) / 16))
    if flat and len(dirs) > 5:
        floor = max(floor, 220)
    if category != "Source":
        floor = 10000
    anchors = {d: list(dirs[d]) for d in dirs if volumes[d] >= floor}
    if not anchors:
        if category == "Source" and not flat and len(dirs) <= 64:
            anchors = {d: list(group) for d, group in dirs.items()}
        else:
            return [("Core" if category == "Source" else category, paths)]
    extras = []
    for d, group in dirs.items():
        if d in anchors:
            continue
        parent = next((d[:i] for i in reversed(range(len(d))) if d[:i] in anchors), None)
        if parent is not None:
            anchors[parent].extend(group)
        else:
            extras.extend(group)
    names = _names(anchors)
    result = []
    for key, group in anchors.items():
        title = names[key]
        if flat and len(group) == 1:
            title = PurePosixPath(group[0]).name
        if category != "Source":
            title = category + " · " + title
        result.append((title, sorted(group)))
    if extras:
        title = "Supporting files" if flat else "Other modules"
        result.append((title if category == "Source" else category + " · Other", sorted(extras)))
    return result


def parts(lines):
    """Every file belongs to exactly one track. Bound a track, never the album."""
    by_role = defaultdict(list)
    for path in sorted(lines):
        by_role[role(path)].append(path)
    result = []
    for category in ROLES:
        paths = by_role[category]
        if not paths:
            continue
        for label, group in _packages(paths, lines, category):
            # Split outsized packages between files. A single file stays whole.
            batches = [[]]
            size = 0
            for path in group:
                if batches[-1] and (size + lines[path] > 32000 or len(batches[-1]) >= 600):
                    batches.append([])
                    size = 0
                batches[-1].append(path)
                size += lines[path]
            for i, batch in enumerate(batches, 1):
                name = label if len(batches) == 1 else f"{label} · {i}"
                result.append(Part(name, category, batch, sum(lines[p] for p in batch)))
    return result
