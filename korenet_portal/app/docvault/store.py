"""Doc Vault store — document index + access grants, with SERVER-SIDE trimming.

This is the security boundary. Every read path filters by the caller's resolved
``(audience, bank_id)`` BEFORE returning anything. A document is never returned
— and its existence is never revealed — to an audience that is not entitled to
it. Folder "views" in the UI are cosmetic; this module is authoritative.

Backend: a JSON metadata index on the portal PVC (consistent with vector_zulu),
with file blobs under ``BLOBS_DIR/<doc_id>``. The metadata model matches
taxonomy.yaml's ``metadata_schema`` so a future SharePoint/Graph backend can
drop in behind the same trimming predicate.
"""
from __future__ import annotations

import json
import secrets
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app.docvault import config, taxonomy

_LOCK = threading.RLock()


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# Document records
# ---------------------------------------------------------------------------
@dataclass
class Document:
    doc_id: str
    folder_path: str
    name: str
    audiences: list[str]
    bank_scope: Optional[str] = None
    status: str = "draft"          # draft | published
    sensitivity: str = "internal"
    size: int = 0
    content_type: str = "application/octet-stream"
    sharepoint_item_id: Optional[str] = None
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)

    def visible_to(self, audience: str, bank_id: Optional[str]) -> bool:
        """The single authoritative entitlement check."""
        if audience == "staff":
            return True
        if audience not in (self.audiences or []):
            return False
        if audience == "public":
            return self.status == "published"
        if audience == "regulator":
            return True  # compliance subset spans all banks
        if audience == "bank":
            # Strict per-bank isolation: must be scoped to THIS bank.
            return bool(bank_id) and self.bank_scope == bank_id
        return False


def _load_index() -> list[dict]:
    if not config.INDEX_FILE.exists():
        return []
    try:
        data = json.loads(config.INDEX_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def _save_index(records: list[dict]) -> None:
    config.ensure_directories()
    tmp = config.INDEX_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(records, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(config.INDEX_FILE)


def list_documents(
    audience: str,
    bank_id: Optional[str],
    folder_path: Optional[str] = None,
) -> list[Document]:
    """Return documents visible to ``(audience, bank_id)``, optionally in a folder."""
    with _LOCK:
        out: list[Document] = []
        for rec in _load_index():
            try:
                doc = Document(**rec)
            except TypeError:
                continue
            if folder_path and doc.folder_path != folder_path:
                continue
            if doc.visible_to(audience, bank_id):
                out.append(doc)
        out.sort(key=lambda d: (d.folder_path, d.name.lower()))
        return out


def get_document(
    doc_id: str, audience: str, bank_id: Optional[str]
) -> Optional[Document]:
    """Return a single document ONLY if visible to this audience (else None)."""
    with _LOCK:
        for rec in _load_index():
            if rec.get("doc_id") != doc_id:
                continue
            try:
                doc = Document(**rec)
            except TypeError:
                return None
            return doc if doc.visible_to(audience, bank_id) else None
        return None


def blob_path(doc_id: str) -> Path:
    # doc_id is server-generated (token_hex) so it is safe as a filename; reject
    # anything that is not a pure hex token to be defensive against traversal.
    if not doc_id or any(c not in "0123456789abcdef" for c in doc_id):
        raise ValueError("invalid doc_id")
    return config.BLOBS_DIR / doc_id


def upsert_document(doc: Document, blob_bytes: Optional[bytes] = None) -> Document:
    """Create/update a document (staff/ingest path — not audience-trimmed).

    Validates the target folder exists in the taxonomy and that the document's
    audiences/bank_scope are consistent with that folder, so a document can
    never be filed somewhere it would leak.
    """
    node = taxonomy.load().folder(doc.folder_path)
    if node is None:
        raise ValueError(f"folder not in taxonomy: {doc.folder_path}")
    # A document may only target audiences the folder itself exposes (you cannot
    # widen exposure beyond the folder's tags), and must inherit the folder's
    # bank_scope for bank-scoped folders.
    if not set(doc.audiences).issubset(set(node.audiences)):
        raise ValueError(
            f"document audiences {doc.audiences} exceed folder {node.audiences}"
        )
    if node.bank_scope is not None:
        doc.bank_scope = node.bank_scope
    with _LOCK:
        records = _load_index()
        doc.updated_at = _now()
        if blob_bytes is not None:
            config.ensure_directories()
            blob_path(doc.doc_id).write_bytes(blob_bytes)
            doc.size = len(blob_bytes)
        replaced = False
        for i, rec in enumerate(records):
            if rec.get("doc_id") == doc.doc_id:
                records[i] = asdict(doc)
                replaced = True
                break
        if not replaced:
            records.append(asdict(doc))
        _save_index(records)
        return doc


def new_doc_id() -> str:
    return secrets.token_hex(16)


# ---------------------------------------------------------------------------
# Access grants (KoreNet-managed extranet logins for regulator / bank guests)
# ---------------------------------------------------------------------------
@dataclass
class Grant:
    token_hash: str          # sha256 of the issued secret (secret never stored)
    audience: str            # regulator | bank
    bank_id: Optional[str]
    label: str               # human note (e.g. "ABSA settlements team")
    created_at: str = field(default_factory=_now)
    created_by: str = ""
    disabled: bool = False


def _hash_token(secret: str) -> str:
    import hashlib

    return hashlib.sha256(secret.encode()).hexdigest()


def _load_grants() -> list[dict]:
    if not config.GRANTS_FILE.exists():
        return []
    try:
        data = json.loads(config.GRANTS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def _save_grants(records: list[dict]) -> None:
    config.ensure_directories()
    tmp = config.GRANTS_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(records, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(config.GRANTS_FILE)


def issue_grant(
    audience: str, bank_id: Optional[str], label: str, created_by: str
) -> str:
    """Create an access grant and return the ONE-TIME plaintext secret.

    The secret is shown once to the operator (to hand to the guest) and never
    stored — only its sha256 is persisted.
    """
    if audience not in ("regulator", "bank"):
        raise ValueError("grants are only for regulator or bank audiences")
    if audience == "bank" and not bank_id:
        raise ValueError("bank grant requires a bank_id")
    if audience == "bank":
        known = {b.get("id") for b in taxonomy.registered_banks()}
        if bank_id not in known:
            raise ValueError(f"unknown bank_id: {bank_id}")
    secret = secrets.token_urlsafe(32)
    grant = Grant(
        token_hash=_hash_token(secret),
        audience=audience,
        bank_id=bank_id,
        label=label,
        created_by=created_by,
    )
    with _LOCK:
        records = _load_grants()
        records.append(asdict(grant))
        _save_grants(records)
    return secret


def redeem_grant(secret: str) -> Optional[Grant]:
    """Resolve a presented secret to a (audience, bank_id) grant, or None."""
    if not secret:
        return None
    th = _hash_token(secret)
    with _LOCK:
        for rec in _load_grants():
            if rec.get("token_hash") == th and not rec.get("disabled"):
                try:
                    return Grant(**rec)
                except TypeError:
                    return None
    return None


def revoke_grant(token_hash: str) -> bool:
    with _LOCK:
        records = _load_grants()
        changed = False
        for rec in records:
            if rec.get("token_hash") == token_hash and not rec.get("disabled"):
                rec["disabled"] = True
                changed = True
        if changed:
            _save_grants(records)
        return changed
