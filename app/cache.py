"""Disk cache for what never changes once it is published.

A published result's RO-Crate on RoHub is not edited afterwards; a new run
gets a new research object with a new IRI. So everything read for one result
(its values, its metadata files, its software parameters) and for one
benchmark research object (its description) can be kept for good, under that
IRI. Only the lists of benchmarks and results change; they are not cached
here.

The folder is DASHBOARD_CACHE_DIR (default: .cache/ in the repository);
DASHBOARD_CACHE=off turns the cache off. Deleting the folder is always safe.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Callable, TypeVar

T = TypeVar("T")
DEFAULT_DIR = Path(__file__).resolve().parents[1] / ".cache"
MISSING = object()


def _enabled() -> bool:
    return os.getenv("DASHBOARD_CACHE", "on").lower() not in {"off", "0", "false", "no"}


def _path(namespace: str, key: str) -> Path:
    folder = Path(os.getenv("DASHBOARD_CACHE_DIR") or DEFAULT_DIR) / namespace
    return folder / (hashlib.sha256(key.encode("utf-8")).hexdigest()[:32] + ".json")


def get(namespace: str, key: str) -> Any:
    """The stored value, or MISSING."""
    if not _enabled():
        return MISSING
    path = _path(namespace, key)
    try:
        entry = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return MISSING
    return entry.get("value", MISSING) if entry.get("key") == key else MISSING


def put(namespace: str, key: str, value: Any) -> None:
    """Store a value; a cache that cannot be written is not an error."""
    if not _enabled():
        return
    path = _path(namespace, key)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, suffix=".tmp",
                                         encoding="utf-8") as handle:
            json.dump({"key": key, "value": value}, handle, ensure_ascii=False)
        os.replace(handle.name, path)
    except OSError:
        pass


def stored(namespace: str, key: str, compute: Callable[[], T]) -> T:
    """The stored value for key, or compute it once and store it. Errors are
    not stored, so a failed download is tried again next time."""
    value = get(namespace, key)
    if value is MISSING:
        value = compute()
        put(namespace, key, value)
    return value
