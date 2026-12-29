"""Read a public GitHub archive in memory, without cloning, unpacking or running it."""

import io
import re
import urllib.request
import zipfile
from pathlib import Path

from .source import ALBUM_BYTES, ALBUM_FILES, MAX_BYTES, MAX_FILES, sources, supported


def github_name(url):
    match = re.fullmatch(
        r"https://github\.com/([A-Za-z0-9_-]{1,80})/([A-Za-z0-9_.-]{1,120})/?", url
    )
    if not match:
        raise ValueError("Use a public https://github.com/owner/repository URL.")
    name = match[2].removesuffix(".git")
    if not name.strip("."):
        raise ValueError("Missing repository name.")
    return match[1] + "/" + name


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Use the repository's current public URL.")


def download_archive(repo, ref="HEAD", *, album=False):
    archive = "https://codeload.github.com/" + repo + "/zip/" + ref
    limit = (96 if album else 32) * 1024**2
    with urllib.request.build_opener(NoRedirect).open(archive, timeout=25) as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"Archive exceeds {limit // 1024**2} MiB. Try a local folder.")
    return data


def archive_sources(data, *, album=False):
    """Apply the same limits and filters to a release snapshot and a live URL."""
    result = {}
    size = 0
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for item in z.infolist():
                path = item.filename.partition("/")[2]
                if not supported(path) or item.is_dir() or item.external_attr >> 28 == 10:
                    continue
                size += item.file_size
                if size > (ALBUM_BYTES if album else MAX_BYTES) or len(result) >= (
                    ALBUM_FILES if album else MAX_FILES
                ):
                    raise ValueError("Select a smaller local folder.")
                result[path] = z.read(item).decode("utf-8-sig")
    except zipfile.BadZipFile as exc:
        raise ValueError("Unable to read the repository archive.") from exc
    if not result:
        raise ValueError("No supported source in this repository.")
    return result


def github(url, *, album=False):
    return archive_sources(download_archive(github_name(url), album=album), album=album)


def project_input(path, *, album=False):
    if path.startswith("https://"):
        return github_name(path).split("/")[1], github(path, album=album)
    root = Path(path)
    return root.absolute().stem.replace("_", " ").title(), sources(root, album=album)
