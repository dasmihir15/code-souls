"""Run with python3 -m souls --help."""

import argparse
import subprocess
from pathlib import Path

from .albums import render_album
from .catalog import build_editions, build_examples
from .collection import album_tracks
from .compare import compare
from .compose import compile_score
from .history import history, portraits
from .render import export
from .repository import project_input
from .server import serve


def main():
    parser = argparse.ArgumentParser(description="Turn source into instrumental music.")
    commands = parser.add_subparsers(dest="command", required=True)
    listen = commands.add_parser("serve", help="Start the local player and compiler")
    listen.add_argument(
        "--watch", type=Path, help="Follow a local source directory for live playback"
    )
    listen.add_argument("--port", type=int, default=8765)
    album = commands.add_parser("examples", help="Render the listening shelf")
    album.add_argument(
        "--libraries", action="store_true", help="Download pinned Python packages from PyPI"
    )
    album.add_argument(
        "--repositories",
        action="store_true",
        help="Download and render six pinned GitHub releases as separate tracks",
    )
    album.add_argument("--replace", action="store_true", help="Rebuild existing examples")
    render = commands.add_parser("render", help="Compose from a file, folder, or public GitHub URL")
    render.add_argument("source")
    render.add_argument(
        "-o",
        "--output",
        required=True,
        type=Path,
        help="Output .mp3 (also saves MIDI and cues) or .mid",
    )
    render.add_argument("--mode", choices=["symphonic", "literal"], default="symphonic")
    render.add_argument("--title", help="Display title for the piece")
    render.add_argument("--bpm", type=int, help="Override tempo (72–128)")
    render.add_argument("--replace", action="store_true")
    pair = commands.add_parser("compare", help="Hear the most changed passage between two versions")
    pair.add_argument("before", type=Path)
    pair.add_argument("after", type=Path, nargs="?")
    pair.add_argument(
        "--revs", nargs=2, metavar=("OLD", "NEW"), help="Read two Git revisions from the first path"
    )
    pair.add_argument("--title", help="Shared project title")
    pair.add_argument("-o", "--output", type=Path, required=True)
    pair.add_argument("--replace", action="store_true")
    changes = commands.add_parser(
        "history", help="Follow a local repository from the first commit to HEAD"
    )
    changes.add_argument("repo", type=Path)
    changes.add_argument(
        "--steps", type=int, default=8, help="Number of first-parent snapshots (2–17)"
    )
    changes.add_argument("--title")
    changes.add_argument("-o", "--output", type=Path, required=True)
    changes.add_argument("--replace", action="store_true")
    authors = commands.add_parser(
        "contributors", help="A local album from line attribution at HEAD"
    )
    authors.add_argument("repo", type=Path)
    authors.add_argument("--limit", type=int, default=4)
    authors.add_argument("--title")
    compilation = commands.add_parser(
        "album", help="Score one project by subsystem or make a playlist from multiple projects"
    )
    compilation.add_argument("projects", nargs="+")
    compilation.add_argument(
        "--modules", action="store_true", help="Split one repository into a track per subsystem"
    )
    for command in (authors, compilation):
        command.add_argument("-o", "--output", type=Path, required=True, help="New album directory")
    args = parser.parse_args()
    try:
        if args.command == "serve":
            serve(args.port, args.watch)
        elif args.command == "compare":
            compare(args)
        elif args.command == "examples":
            build_examples(args.libraries, args.replace, include_repositories=args.repositories)
            if args.repositories:
                build_editions(args.replace)
        elif args.command == "history":
            score = history(args.repo, args.title or args.repo.resolve().stem, args.steps)
            export(score, args.output, args.replace)
            for cue in score.cues[:-1:4]:
                print(
                    f"{cue['time']:.1f}s · {cue['revision'][:8]} · {cue['date']} · {cue['lines']} lines"
                )
            for warning in score.project.warnings:
                print(warning)
            print(args.output.resolve())
        elif args.command == "contributors":
            album_tracks(
                portraits(args.repo, args.title or args.repo.resolve().stem, args.limit),
                args.output,
            )
        elif args.command == "album":
            if args.modules or len(args.projects) == 1:
                if len(args.projects) != 1:
                    parser.error("--modules takes one project.")
                name, files = project_input(args.projects[0], album=True)
                index = render_album(files, name, args.output)
                for warning in index["warnings"]:
                    print(warning)
                print(args.output.resolve() / "album.m3u8")
                return

            def pieces():
                for source in args.projects:
                    name, files = project_input(source)
                    yield name, compile_score(files, name)

            album_tracks(pieces(), args.output)
        else:
            default_name, files = project_input(args.source)
            name = args.title or default_name
            score = compile_score(files, name, args.mode, args.bpm)
            meta = export(score, args.output, args.replace)
            for warning in meta["warnings"]:
                print(warning)
            print(
                f"{name} · {meta['files']} files · {meta['lines']:,} lines · {meta['bpm']} BPM · {meta['key']} · {score.duration:.1f}s"
            )
            print(args.output.resolve())
    except (
        ValueError,
        SyntaxError,
        RecursionError,
        RuntimeError,
        OSError,
        subprocess.CalledProcessError,
    ) as exc:
        parser.error(str(exc))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
