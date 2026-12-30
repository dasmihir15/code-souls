"""Local-only player. A client supplies text, never filesystem paths to open."""

import json
import mimetypes
import re
import secrets
import shutil
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from subprocess import CalledProcessError
from urllib.parse import urlsplit

from .albums import album_files, album_zip, render_album
from .catalog import (
    RENDERS,
    REPOSITORIES,
    TRACK_IDS,
    build_examples,
    catalog,
    example,
    personal_album,
    recording,
)
from .compose import compile_score
from .instruments import STYLES, presets
from .live import Live
from .render import ROOT, encode, export, midi, prepare, stream_wave, wave_size, waveform
from .repository import github, github_name
from .source import ALBUM_BYTES, EXTENSIONS, LANGUAGE_HINT, limits
from .styles import arrange
from .tonality import transpose

WEB = ROOT / "souls/web"
BUSY = threading.BoundedSemaphore(1)
LOCAL = r"local/[0-9a-f]{24}"
EDITION = rf"editions/(?:{'|'.join(REPOSITORIES)})"
ALBUM = rf"(?:{EDITION}|{LOCAL})"
PART = rf"{ALBUM}/[0-9]{{2,5}}"
SINGLES = [name for name in TRACK_IDS if name not in REPOSITORIES]
SAVED = "|".join([*SINGLES, LOCAL, PART, EDITION + "/symphony"])
TUNED = re.compile(
    rf"/music/({SAVED}|live/[0-9a-f]{{24}})/([0-9]|1[01])-(minor|major)"
    rf"(?:-({'|'.join(STYLES)})-([1-9]|1[0-5]))?\.(wav|mp3|mid|json)"
)
PREVIEWS = threading.BoundedSemaphore(4)


def validate_input(data):
    if not isinstance(data, dict):
        raise TypeError("Expected a composition.")
    files = data.get("files")
    cap, _ = limits(data.get("mode") == "album")
    if not isinstance(files, dict) or not 1 <= len(files) <= cap:
        raise ValueError("Choose a supported file or folder.")
    for name, text in files.items():
        if (
            not isinstance(name, str)
            or not name.endswith(EXTENSIONS)
            or len(name) > 512
            or not isinstance(text, str)
        ):
            raise ValueError(LANGUAGE_HINT)
    title = data.get("title")
    if (
        not isinstance(title, str)
        or not title.strip()
        or len(title) > 80
        or not title.isprintable()
    ):
        raise ValueError("Choose a title with 1–80 printable characters.")
    return files, title.strip()


def validate(data):
    files, title = validate_input(data)
    return compile_score(files, title, data.get("mode"), data.get("bpm"))


class Player(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_body(self, body, kind="application/json", status=200):
        if kind == "application/json" and not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=True).encode()
        self.send_headers(len(body), kind, status)
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def send_headers(self, size, kind, status):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'",
        )
        if kind in ("audio/mpeg", "audio/wav"):
            self.send_header("Accept-Ranges", "bytes")
        if status == 206:
            self.send_header("Content-Range", self.content_range)
        self.end_headers()

    def allowed(self):
        port = self.server.server_port
        host = self.headers.get("Host")
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return False
        # Chrome may label top-level navigation from an extension cross-site.
        # Only expose the static shell there. APIs and music remain same-origin.
        if self.command == "GET" and urlsplit(self.path).path in ("/", "/index.html"):
            return True
        return (
            self.headers.get("Origin", "http://" + host) == "http://" + host
            and self.headers.get("Sec-Fetch-Site") != "cross-site"
        )

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self.allowed():
            return self.send_body({"error": "Local access only."}, status=403)
        path = urlsplit(self.path).path
        live = self.server.live
        if path == "/api/live":
            return self.send_body(live.status() if live else {})
        if path == "/api/tracks":
            return self.send_body(list(catalog()))
        if path == "/api/progress":
            return self.send_body({"message": getattr(self.server, "progress", "")})
        if match := re.fullmatch(rf"/api/track/({PART})", path):
            try:
                return self.send_body(recording(match[1]))
            except FileNotFoundError:
                return self.send_body({"error": "Missing album track."}, status=404)
        if match := re.fullmatch(rf"/music/({ALBUM})/album\.zip", path):
            try:
                with tempfile.TemporaryFile() as tmp:
                    album_zip(RENDERS / match[1], tmp)
                    self.send_headers(tmp.tell(), "application/zip", 200)
                    if self.command != "HEAD":
                        tmp.seek(0)
                        shutil.copyfileobj(tmp, self.wfile)
            except FileNotFoundError:
                return self.send_body({"error": "Missing album."}, status=404)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return
        if path == "/api/styles":
            return self.send_body(presets())
        if path.startswith("/api/source/") and path[12:] in TRACK_IDS:
            try:
                return self.send_body(example(path[12:]))
            except FileNotFoundError:
                return self.send_body({})
            except ValueError as exc:
                return self.send_body({"error": str(exc)}, status=409)
        if path == "/":
            path = "/index.html"
        variant = TUNED.fullmatch(path)
        if variant:
            return self.retuned(*variant.groups())
        live_file = re.fullmatch(r"/music/live/([0-9a-f]{24})\.(mp3|mid|json)", path)
        if live and live_file:
            take = live.takes.get(live_file[1])
            if not take:
                return self.send_body({"error": "Take expired."}, status=404)
            kind = {"mp3": "audio/mpeg", "mid": "audio/midi", "json": "application/octet-stream"}[
                live_file[2]
            ]
            return self.media(take[1][live_file[2]], kind)
        if re.fullmatch(r"/[a-z_-]+\.(html|js|css|svg|woff2)", path):
            file = WEB / path[1:]
        elif re.fullmatch(rf"/music/({SAVED})\.(mp3|mid|json)", path):
            file = RENDERS / path[7:]
        else:
            return self.send_body({"error": "Unknown track."}, status=404)
        if not file.is_file() or file.is_symlink() or file.parent.is_symlink():
            return self.send_body({"error": "File missing."}, status=404)
        kind = mimetypes.guess_type(str(file))[0] or "application/octet-stream"
        self.media(file.read_bytes(), kind)

    def audio_range(self, size):
        match = re.fullmatch(r"bytes=(\d{1,10})-(\d{0,10})", self.headers.get("Range", ""))
        if not match:
            return 0, size, 200
        start = int(match[1])
        end = min(int(match[2]) + 1, size) if match[2] else size
        if start >= end:
            return 0, 0, 416
        self.content_range = f"bytes {start}-{end - 1}/{size}"
        return start, end, 206

    def media(self, body, kind):
        if kind != "audio/mpeg":
            return self.send_body(body, kind)
        start, end, status = self.audio_range(len(body))
        self.send_body(body[start:end], kind, status)

    def retuned(self, name, root, mode, style, mix, ext):
        """Read a saved or live score. Never persist an extra copy of a track."""
        if name.startswith("live/"):
            live = self.server.live
            take = live and live.takes.get(name[5:])
            if not take:
                return self.send_body({"error": "Take expired."}, status=404)
            read = take[1].__getitem__
        else:

            def read(suffix):
                file = RENDERS / f"{name}.{suffix}"
                if file.is_symlink() or file.parent.is_symlink():
                    raise FileNotFoundError
                return file.read_bytes()

        if not PREVIEWS.acquire(timeout=2):
            return self.send_body({"error": "Player busy."}, status=503)
        sent = False
        try:
            meta = json.loads(read("json"))
            score = transpose(meta, int(root), mode, lambda: read("mid"))
            if style:
                score = arrange(score, style, int(mix))
            if ext == "mid":
                return self.send_body(midi(score), "audio/midi")
            if ext == "wav":
                start, end, status = self.audio_range(wave_size(score.duration))
                if status == 416:
                    return self.send_body({}, status=416)
                prepare()
                sent = True
                self.send_headers(end - start, "audio/wav", status)
                if self.command != "HEAD":
                    stream_wave(score, start, end, self.wfile.write)
                return
            # Only exports need the whole file, including its new waveform and byte count.
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "variation.mp3"
                encode(score, path)
                if ext == "mp3":
                    return self.media(path.read_bytes(), "audio/mpeg")
                return self.send_body(
                    dict(vars(score), wave=waveform(path), bytes=path.stat().st_size)
                )
        except (BrokenPipeError, ConnectionResetError):
            pass  # A seek or another key selection cancelled this stream.
        except FileNotFoundError:
            if not sent:
                self.send_body({"error": "Score missing."}, status=404)
        except (ValueError, TypeError, OSError, RuntimeError, CalledProcessError, KeyError) as exc:
            if not sent:
                self.send_body({"error": str(exc)}, status=500)
        finally:
            PREVIEWS.release()

    def do_POST(self):
        if not self.allowed() or self.headers.get_content_type() != "application/json":
            return self.send_body({"error": "Local JSON requests only."}, status=403)
        if not BUSY.acquire(blocking=False):
            return self.send_body(
                {"error": "Another piece is rendering. Try again in a moment."}, status=409
            )
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length < ALBUM_BYTES * 2:
                raise ValueError("Choose a smaller project.")
            data = json.loads(self.rfile.read(length))
            if self.path == "/api/compose":
                remote = None
                if isinstance(data, dict) and isinstance(data.get("github"), str):
                    link = data["github"]
                    default = github_name(link).split("/")[1]
                    data["title"] = data.get("title") or default
                    remote = data["files"] = github(link, album=data.get("mode") == "album")
                name = "local/" + secrets.token_hex(12)
                if isinstance(data, dict) and data.get("mode") == "album":
                    files, title = validate_input(data)
                    render_album(
                        files,
                        title,
                        RENDERS / name,
                        data.get("bpm"),
                        progress=lambda msg: setattr(self.server, "progress", msg),
                    )
                    return self.send_body(dict(personal_album(name), remote=remote))
                score = validate(data)
                meta = export(score, RENDERS / (name + ".mp3"))
                meta.pop("notes", None)
                return self.send_body(dict(id=name, remote=remote, **meta))
            if self.path == "/api/delete" and isinstance(data, str) and re.fullmatch(LOCAL, data):
                folder = RENDERS / data
                if folder.is_dir() and not folder.is_symlink():
                    for file in album_files(folder):
                        file.unlink(missing_ok=True)
                    (folder / "index.json").unlink()
                    folder.rmdir()
                    return self.send_body({"ok": True})
                for ext in (".json", ".mid", ".mp3"):
                    (RENDERS / (data + ext)).unlink(missing_ok=True)
                return self.send_body({"ok": True})
            self.send_body({}, status=404)
        except (TypeError, ValueError, RecursionError, OverflowError) as exc:
            self.send_body({"error": str(exc)}, status=400)
        except (OSError, RuntimeError, CalledProcessError) as exc:
            self.send_body({"error": str(exc)}, status=500)
        finally:
            self.server.progress = ""
            BUSY.release()


def serve(port, watch=None):
    build_examples()
    with ThreadingHTTPServer(("127.0.0.1", port), Player) as server:
        print(f"Code Souls   http://127.0.0.1:{server.server_port}", flush=True)
        server.live = Live(watch) if watch else None
        if server.live:
            print(f"Watching {server.live.root}", flush=True)
            threading.Thread(target=server.live.run, daemon=True).start()
        try:
            server.serve_forever()
        finally:
            if server.live:
                server.live.stop.set()
