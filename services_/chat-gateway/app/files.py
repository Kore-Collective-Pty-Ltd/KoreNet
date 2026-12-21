"""File upload + creation for the Chat Gateway.

Files are stored under a configured root (a durable volume in cluster). All
paths are sanitized to the root — no traversal outside it. Upload enforces a
max size; create writes UTF-8 text content. Listing / reading / download are
provided for the chat to attach files and for the operator to retrieve
generated artifacts (e.g. images, PDFs).
"""
from __future__ import annotations

import re
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from .config import Settings

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass
class StoredFile:
    id: str
    name: str
    size: int
    contentType: str
    createdAt: str
    relPath: str


class FileStore:
    def __init__(self, settings: Settings) -> None:
        self._root = Path(settings.files_root)
        self._max = settings.max_upload_bytes
        self._root.mkdir(parents=True, exist_ok=True)

    def _safe_name(self, name: str) -> str:
        base = _SAFE_NAME.sub("_", (name or "file").strip()) or "file"
        return base[:180]

    def _resolve(self, rel_path: str) -> Path:
        candidate = (self._root / rel_path).resolve()
        root = self._root.resolve()
        if root not in candidate.parents and candidate != root:
            raise ValueError("path escapes the files root")
        return candidate

    def save_upload(self, name: str, data: bytes, content_type: str = "application/octet-stream") -> StoredFile:
        if len(data) > self._max:
            raise ValueError(f"file exceeds max upload size ({self._max} bytes)")
        file_id = uuid.uuid4().hex
        safe = self._safe_name(name)
        rel = f"{file_id}__{safe}"
        target = self._root / rel
        target.write_bytes(data)
        return StoredFile(
            id=file_id,
            name=safe,
            size=len(data),
            contentType=content_type,
            createdAt=datetime.now(timezone.utc).isoformat(),
            relPath=rel,
        )

    def create_text(self, name: str, content: str, content_type: str = "text/plain") -> StoredFile:
        data = content.encode("utf-8")
        return self.save_upload(name, data, content_type)

    def save_base64(self, name: str, b64: str, content_type: str) -> StoredFile:
        import base64

        return self.save_upload(name, base64.b64decode(b64), content_type)

    def list(self) -> list[dict]:
        out: list[dict] = []
        for p in sorted(self._root.glob("*")):
            if not p.is_file():
                continue
            stat = p.stat()
            file_id, _, name = p.name.partition("__")
            out.append(
                {
                    "id": file_id,
                    "name": name or p.name,
                    "size": stat.st_size,
                    "relPath": p.name,
                    "createdAt": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
                }
            )
        return out

    def read_bytes(self, rel_path: str) -> bytes:
        return self._resolve(rel_path).read_bytes()

    def read_text(self, rel_path: str) -> str:
        return self._resolve(rel_path).read_text(encoding="utf-8", errors="replace")
