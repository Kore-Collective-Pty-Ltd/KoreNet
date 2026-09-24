"""SharePoint-first delivery for generated KoreNet documents.

Generators stage files outside the repository, publish them to the Docs
SharePoint library, and return a source-linked receipt. Publication failures
raise and leave the caller responsible for cleanup; there is no silent local
fallback.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True)
class PublishedDocument:
    local_name: str
    sha256: str
    bytes: int
    sharepoint_url: str
    sharepoint_item_id: str
    sharepoint_folder: str


@dataclass(frozen=True)
class PublicationReceipt:
    correlation_id: str
    published_at_utc: str
    docs_portal_url: str
    documents: tuple[PublishedDocument, ...]

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2) + "\n"


def staging_directory(prefix: str) -> tempfile.TemporaryDirectory[str]:
    """Create a generated-document staging directory outside the repository."""
    return tempfile.TemporaryDirectory(prefix=f"korenet-{prefix}-")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def publish_files(
    files: Iterable[Path],
    *,
    doc_type: str,
    sharepoint_folder: str,
    correlation_id: str | None = None,
    service: Any | None = None,
) -> PublicationReceipt:
    """Publish files and fail closed unless every upload succeeds."""
    paths = tuple(files)
    if not paths:
        raise ValueError("at least one generated document is required")
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"generated documents missing: {missing}")

    cid = correlation_id or str(uuid.uuid4())
    if service is None:
        from korenet_infrastructure.services.sharepoint_document_service import (
            SharePointDocumentService,
        )

        uploader = SharePointDocumentService()
    else:
        uploader = service
    published: list[PublishedDocument] = []
    for path in paths:
        result = uploader.upload_file(
            path,
            doc_type,
            sp_folder=sharepoint_folder,
            remote_filename=path.name,
            correlation_id=cid,
        )
        if not result.get("success") or not result.get("spUrl"):
            raise RuntimeError(f"SharePoint did not confirm publication of {path.name}")
        published.append(
            PublishedDocument(
                local_name=path.name,
                sha256=sha256(path),
                bytes=path.stat().st_size,
                sharepoint_url=str(result["spUrl"]),
                sharepoint_item_id=str(result.get("spItemId") or ""),
                sharepoint_folder=str(result.get("folder") or sharepoint_folder),
            )
        )

    return PublicationReceipt(
        correlation_id=cid,
        published_at_utc=datetime.now(timezone.utc).isoformat(),
        docs_portal_url="https://docs.korenet.cloud",
        documents=tuple(published),
    )