"""Tenant intake storage layer.

Owns the on-disk layout for Vector Zulu tenant submissions, enforces
per-tenant folder isolation, and writes the LICK-signed append-only audit
trail. Every public function takes a ``tenant_slug`` that is normalised
via :func:`slugify` before being joined into a path — the slug is derived
from the tenant's legal name at invite time, never from end-user input
at upload time, so path-traversal payloads cannot reach the filesystem.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import shutil
import threading
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Optional

from app.vector_zulu import config

_LOCK = threading.Lock()

# ---------------------------------------------------------------------------
# Slug + filename hardening
# ---------------------------------------------------------------------------
_SLUG_RE = re.compile(r"[^a-z0-9-]+")
_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def slugify(value: str) -> str:
    """Turn a free-text tenant legal name into a path-safe slug.

    NFKD-normalises, lowercases, drops non-ASCII, collapses any run of
    non ``[a-z0-9-]`` to a single ``-``. Guaranteed to never contain a
    path separator, parent reference, or null byte.
    """
    norm = (
        unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    )
    slug = _SLUG_RE.sub("-", norm.lower()).strip("-")
    return slug[:80] or "tenant"


def safe_filename(value: str) -> str:
    """Sanitise an uploaded filename. Replaces unsafe chars with ``_`` and
    enforces a hard length cap. Never returns ``""`` or a path traversal
    fragment."""
    base = value.replace("\\", "/").rsplit("/", 1)[-1]
    base = _FILENAME_RE.sub("_", base).strip("._-")
    if not base:
        base = "upload"
    return base[:120]


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------
@dataclass
class TenantSubmission:
    slug: str
    legal_name: str
    contact_email: str
    environment: str  # Production | UAT | Test
    effective_date: str  # ISO yyyy-mm-dd
    notes: str = ""
    created_at: str = ""
    created_by: str = ""
    submitted_at: Optional[str] = None
    submitted_by: Optional[str] = None
    folder: Optional[Path] = None
    files: dict[str, list["UploadedFile"]] = field(default_factory=dict)

    def to_metadata(self) -> dict:
        return {
            "slug": self.slug,
            "legal_name": self.legal_name,
            "contact_email": self.contact_email,
            "environment": self.environment,
            "effective_date": self.effective_date,
            "notes": self.notes,
            "created_at": self.created_at,
            "created_by": self.created_by,
            "submitted_at": self.submitted_at,
            "submitted_by": self.submitted_by,
        }


@dataclass
class UploadedFile:
    section: str
    filename: str
    sha256: str
    size: int
    mime: str
    uploaded_at: str
    uploaded_by: str
    submission_type: str

    @property
    def display_section(self) -> str:
        return config.section_label(self.section)


# ---------------------------------------------------------------------------
# Filesystem helpers
# ---------------------------------------------------------------------------
def _tenant_dir(slug: str) -> Path:
    """Resolve the tenant folder and assert it is inside the intake root."""
    slug = slugify(slug)
    root = config.current_intake_dir().resolve()
    target = (root / slug).resolve()
    # Defensive: refuse anything that resolves outside INTAKE_DIR even if
    # ``slugify`` is bypassed.
    if root not in target.parents and target != root:
        raise PermissionError(f"tenant path escapes intake root: {slug!r}")
    return target


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _lick_sign(payload: dict) -> str:
    canonical = json.dumps(
        {k: v for k, v in payload.items() if k != "lick"},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hmac.new(
        config.LICK_SECRET.encode(),
        canonical.encode(),
        hashlib.sha256,
    ).hexdigest()


# ---------------------------------------------------------------------------
# Audit trail
# ---------------------------------------------------------------------------
def append_audit(slug: str, event: dict) -> dict:
    """Append a LICK-signed event to ``<tenant>/audit.jsonl``.

    Returns the signed event so callers can echo it back in responses.
    """
    folder = _tenant_dir(slug)
    folder.mkdir(parents=True, exist_ok=True)
    e = dict(event)
    e.setdefault("ts", _now())
    e.setdefault("tenant_slug", slug)
    e["lick"] = _lick_sign(e)
    path = folder / "audit.jsonl"
    with _LOCK:
        with path.open("a", encoding="utf-8") as fp:
            fp.write(json.dumps(e, sort_keys=True) + "\n")
    return e


def read_audit(slug: str) -> list[dict]:
    folder = _tenant_dir(slug)
    path = folder / "audit.jsonl"
    if not path.exists():
        return []
    out: list[dict] = []
    with path.open("r", encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


# ---------------------------------------------------------------------------
# Submission CRUD
# ---------------------------------------------------------------------------
def create_submission(
    legal_name: str,
    contact_email: str,
    environment: str,
    effective_date: str,
    created_by: str,
    notes: str = "",
) -> TenantSubmission:
    if environment not in config.ENVIRONMENTS:
        raise ValueError(f"environment must be one of {config.ENVIRONMENTS}")
    slug = slugify(legal_name)
    folder = _tenant_dir(slug)
    if folder.exists():
        raise FileExistsError(f"tenant submission already exists: {slug}")
    folder.mkdir(parents=True, exist_ok=False)
    for key in config.SECTION_KEYS:
        (folder / key).mkdir(parents=True, exist_ok=True)
    sub = TenantSubmission(
        slug=slug,
        legal_name=legal_name.strip(),
        contact_email=contact_email.strip(),
        environment=environment,
        effective_date=effective_date,
        notes=notes.strip(),
        created_at=_now(),
        created_by=created_by,
        folder=folder,
    )
    (folder / "metadata.json").write_text(
        json.dumps(sub.to_metadata(), indent=2, sort_keys=True),
        encoding="utf-8",
    )
    append_audit(
        slug,
        {
            "action": "submission_created",
            "actor": created_by,
            "legal_name": legal_name,
            "environment": environment,
        },
    )
    return sub


def get_submission(slug: str) -> Optional[TenantSubmission]:
    slug = slugify(slug)
    folder = _tenant_dir(slug)
    meta = folder / "metadata.json"
    if not meta.exists():
        return None
    data = json.loads(meta.read_text(encoding="utf-8"))
    sub = TenantSubmission(
        slug=data["slug"],
        legal_name=data["legal_name"],
        contact_email=data["contact_email"],
        environment=data["environment"],
        effective_date=data["effective_date"],
        notes=data.get("notes", ""),
        created_at=data.get("created_at", ""),
        created_by=data.get("created_by", ""),
        submitted_at=data.get("submitted_at"),
        submitted_by=data.get("submitted_by"),
        folder=folder,
    )
    sub.files = _list_files(sub)
    return sub


def list_submissions() -> list[TenantSubmission]:
    root = config.current_intake_dir()
    if not root.exists():
        return []
    out: list[TenantSubmission] = []
    for child in sorted(root.iterdir()):
        if not child.is_dir():
            continue
        sub = get_submission(child.name)
        if sub:
            out.append(sub)
    return out


def mark_submitted(slug: str, submitted_by: str) -> TenantSubmission:
    sub = get_submission(slug)
    if not sub:
        raise FileNotFoundError(slug)
    sub.submitted_at = _now()
    sub.submitted_by = submitted_by
    (sub.folder / "metadata.json").write_text(
        json.dumps(sub.to_metadata(), indent=2, sort_keys=True),
        encoding="utf-8",
    )
    append_audit(
        slug,
        {"action": "submission_finalised", "actor": submitted_by},
    )
    return sub


# ---------------------------------------------------------------------------
# File uploads
# ---------------------------------------------------------------------------
def _ext(name: str) -> str:
    name = name.lower()
    return name[name.rfind(".") :] if "." in name else ""


def is_sensitive_extension(filename: str) -> bool:
    return _ext(filename) in config.SENSITIVE_EXTENSIONS


def store_upload(
    slug: str,
    section: str,
    submission_type: str,
    filename: str,
    payload: bytes,
    uploaded_by: str,
    mime: str = "application/octet-stream",
    remote_addr: str = "",
    user_agent: str = "",
) -> UploadedFile:
    """Store a *public* upload on the PVC under
    ``<tenant>/<section>/<filename>``.

    Callers that want to upload a sensitive (private-key) file should
    route through :mod:`app.vector_zulu.credentials.deposit_file` so the
    payload is encrypted at rest and the reveal flow is audit-logged.
    This function rejects sensitive extensions outright.
    """
    if section not in config.SECTION_KEYS:
        raise ValueError(f"unknown section: {section!r}")
    if len(payload) == 0:
        raise ValueError("empty upload")
    if len(payload) > config.MAX_UPLOAD_BYTES:
        raise ValueError(
            f"upload exceeds {config.MAX_UPLOAD_BYTES // 1024 // 1024} MiB cap"
        )
    fname = safe_filename(filename)
    ext = _ext(fname)
    if ext not in config.PUBLIC_EXTENSIONS:
        if ext in config.SENSITIVE_EXTENSIONS:
            raise ValueError(
                f"file type {ext!r} is a sensitive credential — upload via "
                "the encrypted credential vault, not the public folder"
            )
        raise ValueError(
            f"file type {ext!r} is not on the allow-list "
            f"({sorted(config.ALLOWED_EXTENSIONS)})"
        )
    folder = _tenant_dir(slug) / section
    folder.mkdir(parents=True, exist_ok=True)
    sha = hashlib.sha256(payload).hexdigest()
    target = folder / fname
    # Versioning: if a file with the same name exists, archive the old
    # copy as ``<name>.v<sha8>.bak`` so we never silently overwrite.
    if target.exists():
        old_sha = hashlib.sha256(target.read_bytes()).hexdigest()
        if old_sha != sha:
            backup = folder / f"{fname}.v{old_sha[:8]}.bak"
            shutil.copy2(target, backup)
            append_audit(
                slug,
                {
                    "action": "version_archived",
                    "actor": uploaded_by,
                    "section": section,
                    "filename": fname,
                    "previous_sha256": old_sha,
                    "backup_filename": backup.name,
                },
            )
    with _LOCK:
        target.write_bytes(payload)
    uf = UploadedFile(
        section=section,
        filename=fname,
        sha256=sha,
        size=len(payload),
        mime=mime,
        uploaded_at=_now(),
        uploaded_by=uploaded_by,
        submission_type=submission_type,
    )
    append_audit(
        slug,
        {
            "action": "upload",
            "actor": uploaded_by,
            "section": section,
            "submission_type": submission_type,
            "filename": fname,
            "sha256": sha,
            "size": len(payload),
            "mime": mime,
            "remote_addr": remote_addr,
            "user_agent": user_agent,
        },
    )
    return uf


def _list_files(sub: TenantSubmission) -> dict[str, list[UploadedFile]]:
    """Build the per-section file listing for the dashboard / admin view.

    The SHA-256, size and mime are taken from the append-only audit log
    (which records them at upload time) rather than re-hashing every
    file on disk on every page load. We fall back to ``os.stat`` for the
    size only if no audit event is found — in that case the sha is left
    empty so the UI clearly shows the file as un-audited.
    """
    out: dict[str, list[UploadedFile]] = {k: [] for k in config.SECTION_KEYS}
    audit_index: dict[tuple[str, str], dict] = {}
    for event in read_audit(sub.slug):
        if event.get("action") == "upload":
            audit_index[(event.get("section", ""), event.get("filename", ""))] = event
    folder = sub.folder
    if not folder:
        return out
    for section in config.SECTION_KEYS:
        sdir = folder / section
        if not sdir.exists():
            continue
        for path in sorted(sdir.iterdir()):
            if not path.is_file() or path.name.endswith(".bak"):
                continue
            ev = audit_index.get((section, path.name), {})
            sha = ev.get("sha256", "")
            size = ev.get("size")
            if size is None:
                try:
                    size = path.stat().st_size
                except OSError:
                    size = 0
            out[section].append(
                UploadedFile(
                    section=section,
                    filename=path.name,
                    sha256=sha,
                    size=int(size),
                    mime=ev.get("mime", "application/octet-stream"),
                    uploaded_at=ev.get("ts", ""),
                    uploaded_by=ev.get("actor", ""),
                    submission_type=ev.get("submission_type", ""),
                )
            )
    return out


def read_file(slug: str, section: str, filename: str) -> tuple[Path, str]:
    """Return ``(path, sha256)`` for a tenant's own upload — used by the
    secured download route. Raises ``PermissionError`` / ``FileNotFoundError``
    if the file does not belong to this tenant or does not exist."""
    if section not in config.SECTION_KEYS:
        raise PermissionError("unknown section")
    fname = safe_filename(filename)
    folder = _tenant_dir(slug) / section
    target = (folder / fname).resolve()
    if folder.resolve() not in target.parents and target != folder.resolve():
        raise PermissionError("path escape blocked")
    if not target.exists() or not target.is_file():
        raise FileNotFoundError(fname)
    sha = hashlib.sha256(target.read_bytes()).hexdigest()
    return target, sha


# ---------------------------------------------------------------------------
# Invitation tokens (bank-issued, one-time)
# ---------------------------------------------------------------------------
@dataclass
class InvitationToken:
    token_hash: str  # sha256 of raw token
    slug: str
    legal_name: str
    contact_email: str
    environment: str
    created_at: str
    created_by: str
    consumed_at: Optional[str] = None


def _tokens_path() -> Path:
    return config.current_tokens_dir() / "invitations.jsonl"


def issue_invitation(
    legal_name: str,
    contact_email: str,
    environment: str,
    created_by: str,
) -> tuple[str, InvitationToken]:
    """Mint a one-time invitation token for a tenant. Returns ``(raw_token,
    record)``. The raw token is only ever returned here; only its SHA-256
    hash is persisted."""
    config.ensure_directories()
    if environment not in config.ENVIRONMENTS:
        raise ValueError(f"environment must be one of {config.ENVIRONMENTS}")
    raw = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw.encode()).hexdigest()
    rec = InvitationToken(
        token_hash=token_hash,
        slug=slugify(legal_name),
        legal_name=legal_name.strip(),
        contact_email=contact_email.strip(),
        environment=environment,
        created_at=_now(),
        created_by=created_by,
    )
    with _LOCK:
        with _tokens_path().open("a", encoding="utf-8") as fp:
            fp.write(json.dumps(rec.__dict__, sort_keys=True) + "\n")
    return raw, rec


def _load_invitations() -> list[InvitationToken]:
    path = _tokens_path()
    if not path.exists():
        return []
    out: list[InvitationToken] = []
    with path.open("r", encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            out.append(InvitationToken(**data))
    return out


def _save_invitations_locked(records: Iterable[InvitationToken]) -> None:
    """Caller must hold ``_LOCK``."""
    tmp = config.current_tokens_dir() / "invitations.jsonl.tmp"
    with tmp.open("w", encoding="utf-8") as fp:
        for rec in records:
            fp.write(json.dumps(rec.__dict__, sort_keys=True) + "\n")
    tmp.replace(_tokens_path())


def _save_invitations(records: Iterable[InvitationToken]) -> None:
    with _LOCK:
        _save_invitations_locked(records)


def consume_invitation(raw_token: str) -> Optional[InvitationToken]:
    """Look up a raw token (one-time). Returns the invitation record on
    first use and marks it consumed; subsequent uses return ``None``.

    The load → mutate → persist sequence runs under ``_LOCK`` so two
    concurrent POSTs against the same raw token cannot both succeed.
    """
    if not raw_token:
        return None
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    with _LOCK:
        records = _load_invitations()
        out: Optional[InvitationToken] = None
        for rec in records:
            if hmac.compare_digest(rec.token_hash, token_hash):
                if rec.consumed_at is not None:
                    return None
                rec.consumed_at = _now()
                out = rec
                break
        if out is None:
            return None
        _save_invitations_locked(records)
    return out


def list_invitations() -> list[InvitationToken]:
    return _load_invitations()
