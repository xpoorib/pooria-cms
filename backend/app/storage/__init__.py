"""Storage abstraction: a pluggable file backend for media.

A :class:`StorageBackend` writes and reads files under a root, returning a
relative ``storage_path`` that is stored on the :class:`MediaItem`. The default
:class:`LocalStorage` writes to the configured ``storage_root``. Future backends
(S3, etc.) implement the same interface.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import IO

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger("app.storage")


class StorageBackend:
    def save(self, rel_path: str, stream: IO[bytes]) -> str:  # pragma: no cover - interface
        raise NotImplementedError

    def open(self, rel_path: str) -> IO[bytes]:  # pragma: no cover - interface
        raise NotImplementedError

    def delete(self, rel_path: str) -> None:  # pragma: no cover - interface
        raise NotImplementedError

    def exists(self, rel_path: str) -> bool:  # pragma: no cover - interface
        raise NotImplementedError

    def abspath(self, rel_path: str) -> str:  # pragma: no cover - interface
        raise NotImplementedError


class LocalStorage(StorageBackend):
    """Filesystem storage rooted at ``settings.storage_root``.

    All paths are normalized and confined to the root to prevent traversal.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.root = Path(self.settings.storage_root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _safe(self, rel_path: str) -> Path:
        # Strip leading slashes and resolve within root; reject traversal.
        candidate = (self.root / rel_path).resolve()
        if not str(candidate).startswith(str(self.root)):
            raise ValueError("Path escapes storage root")
        return candidate

    def save(self, rel_path: str, stream: IO[bytes]) -> str:
        target = self._safe(rel_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "wb") as fh:
            shutil.copyfileobj(stream, fh)
        logger.info("Stored file %s", rel_path)
        return rel_path

    def open(self, rel_path: str) -> IO[bytes]:
        return open(self._safe(rel_path), "rb")

    def delete(self, rel_path: str) -> None:
        target = self._safe(rel_path)
        if target.exists():
            target.unlink()

    def exists(self, rel_path: str) -> bool:
        return self._safe(rel_path).exists()

    def abspath(self, rel_path: str) -> str:
        return str(self._safe(rel_path))


_default: LocalStorage | None = None


def get_storage() -> LocalStorage:
    global _default
    if _default is None:
        _default = LocalStorage()
    return _default


def reset_storage() -> None:
    global _default
    _default = None
