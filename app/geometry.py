"""The geometry picture of a benchmark.

benchmantic keeps a copy of the picture next to the general metadata
(platformMetadata.benchmark.geometry_figure, with where it is from, its author
and license); the run profile puts it into each result's RO-Crate under
metadata/. It is taken from there when the crate is read and kept on disk,
like the rest of a published crate: it never changes.

Metadata from before the picture was kept as a file only names the web
address of the original (geometry_image). That picture is downloaded once by
the server -- only from Wikimedia Commons or GitHub -- so no page loads it
from the source.
"""

from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from collections import OrderedDict
from pathlib import Path
from typing import Any

from . import cache

MAX_BYTES = 8 * 1024 * 1024
ALLOWED_HOSTS = {"upload.wikimedia.org", "raw.githubusercontent.com"}
USER_AGENT = "benchmark-dashboard (https://github.com/Simulation-Benchmarks/benchmark-dashboard)"
SUFFIXES = {".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp"}
#: Sent with every picture: an SVG may not run scripts or load anything.
HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:",
}

_memory: "OrderedDict[str, tuple[bytes, str]]" = OrderedDict()  # when the disk cache is off


def media_type(data: bytes) -> str | None:
    """The picture's media type, from its first bytes; None if it is none we show."""
    head = data[:512]
    if head.startswith(b"\x89PNG"):
        return "image/png"
    if head.startswith(b"\xff\xd8"):
        return "image/jpeg"
    if head.startswith(b"GIF8"):
        return "image/gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if b"<svg" in data[:4096].lower():
        return "image/svg+xml"
    return None


def _folder() -> Path:
    return Path(os.getenv("DASHBOARD_CACHE_DIR") or cache.DEFAULT_DIR) / "geometry"


def _name(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]


def store(key: str, data: bytes, kind: str) -> None:
    if not cache._enabled():
        _memory[key] = (data, kind)
        while len(_memory) > 32:
            _memory.popitem(last=False)
        return
    folder = _folder()
    try:
        folder.mkdir(parents=True, exist_ok=True)
        tmp = folder / (_name(key) + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, folder / (_name(key) + ".bin"))
        (folder / (_name(key) + ".json")).write_text(json.dumps({"key": key, "type": kind}), encoding="utf-8")
    except OSError:
        _memory[key] = (data, kind)


def load(key: str) -> tuple[bytes, str] | None:
    if key in _memory:
        return _memory[key]
    if not cache._enabled():
        return None
    folder = _folder()
    try:
        meta = json.loads((folder / (_name(key) + ".json")).read_text(encoding="utf-8"))
        if meta.get("key") != key:
            return None
        return (folder / (_name(key) + ".bin")).read_bytes(), meta["type"]
    except (OSError, ValueError, KeyError):
        return None


def figure_name(benchmark: dict[str, Any]) -> str | None:
    name = benchmark.get("geometry_figure")
    if not isinstance(name, str) or not name.strip() or name.startswith("‹"):
        return None
    name = Path(name).name
    return name if Path(name).suffix.lower() in SUFFIXES else None


def keep_from_crate(run_id: str, directory: Path, metadata: dict[str, Any]) -> bool:
    """Keep the picture the metadata names, if the unpacked crate has it.
    `metadata` is what collect_platform_metadata read from the crate."""
    name = figure_name(((metadata.get("benchmark") or {}).get("benchmark")) or {})
    if not name:
        return False
    for path in sorted(directory.rglob(name)):
        if not path.is_file() or path.stat().st_size > MAX_BYTES:
            continue
        data = path.read_bytes()
        kind = media_type(data)
        if kind:
            store(f"crate:{run_id}", data, kind)
            return True
    return False


def from_crate(run_id: str) -> tuple[bytes, str] | None:
    return load(f"crate:{run_id}")


def allowed(url: Any) -> bool:
    if not isinstance(url, str):
        return False
    parts = urllib.parse.urlsplit(url)
    return parts.scheme == "https" and parts.hostname in ALLOWED_HOSTS


def from_url(url: str) -> tuple[bytes, str] | None:
    """The picture at an allowed web address, downloaded once."""
    if not allowed(url):
        return None
    kept = load(f"url:{url}")
    if kept:
        return kept
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310 (host checked above)
            if not allowed(response.geturl()):
                return None
            data = response.read(MAX_BYTES + 1)
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None
    kind = media_type(data) if len(data) <= MAX_BYTES else None
    if not kind:
        return None
    store(f"url:{url}", data, kind)
    return data, kind
