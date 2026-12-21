"""At-rest encrypted credential vault for Vector Zulu tenant onboarding.

Two payload kinds are wrapped here:

* **File credentials** — uploads with a sensitive extension (``.pfx``,
  ``.p12``, ``.key``, ``.jks``, ``.enc``, ``.asc``). The raw upload bytes
  are encrypted before they ever touch the PVC.
* **Pasted credentials** — secrets the tenant types directly into the
  portal (HMAC keys, API tokens, client secrets, passwords). Stored as
  Fernet-encrypted blobs alongside small JSON metadata sidecars.

Cryptography:

* Fernet (AES-128-CBC + HMAC-SHA256, key rotation friendly)
* Key sourced from ``KORENET_VECTOR_ZULU_CREDENTIAL_KEY`` (Azure Key Vault
  in AKS), or derived from the LICK secret as a non-production fallback.

Access:

* Tenants can list and **upload** their own credentials. They CANNOT
  decrypt them via the portal — that is a one-way deposit.
* Bank-side admin: ``processor`` sees metadata, ``owner`` can decrypt and
  reveal the cleartext. Every decrypt is appended to the tenant's
  ``audit.jsonl`` with the actor's username and a SHA-256 of the
  ciphertext (so reveals can be reconciled with deposits).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app.vector_zulu import config, intake
from cryptography.fernet import Fernet, InvalidToken

_LOCK = threading.Lock()

CREDENTIAL_TYPES: tuple[str, ...] = (
    "api_key",
    "client_secret",
    "hmac_key",
    "password",
    "private_key",
    "other",
)


# ---------------------------------------------------------------------------
# Key derivation
# ---------------------------------------------------------------------------
def _resolve_fernet_key() -> bytes:
    """Resolve the Fernet key. Prefers ``KORENET_VECTOR_ZULU_CREDENTIAL_KEY``;
    falls back to a deterministic derivation from the LICK secret."""
    raw = (config.CREDENTIAL_KEY or "").strip()
    if raw:
        # Accept either a Fernet-style urlsafe key or a 32-byte hex.
        try:
            decoded = base64.urlsafe_b64decode(raw)
            if len(decoded) == 32:
                return raw.encode()
        except (ValueError, TypeError):
            pass
        # Allow a longer secret to be hashed down.
        digest = hashlib.sha256(raw.encode()).digest()
        return base64.urlsafe_b64encode(digest)
    # Fallback: derive from LICK secret. Marked clearly as a dev/test path
    # in audit events so reviewers can spot non-rotated keys.
    digest = hashlib.sha256(
        b"vz-credential-vault\x00" + config.LICK_SECRET.encode()
    ).digest()
    return base64.urlsafe_b64encode(digest)


def _fernet() -> Fernet:
    return Fernet(_resolve_fernet_key())


def key_origin() -> str:
    return (
        "env:KORENET_VECTOR_ZULU_CREDENTIAL_KEY"
        if (config.CREDENTIAL_KEY or "").strip()
        else "derived:LICK_SECRET"
    )


# ---------------------------------------------------------------------------
# Storage layout
# ---------------------------------------------------------------------------
def _vault_dir(slug: str) -> Path:
    base = (config.current_intake_dir() / intake.slugify(slug)).resolve()
    root = config.current_intake_dir().resolve()
    if root not in base.parents and base != root:
        raise PermissionError(f"path escape blocked for slug={slug!r}")
    target = base / "_credentials"
    target.mkdir(parents=True, exist_ok=True)
    return target


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------
@dataclass
class CredentialRecord:
    cid: str  # short opaque ID
    slug: str
    kind: str  # "file" | "paste"
    name: str
    credential_type: str
    section: str
    deposited_at: str
    deposited_by: str
    ciphertext_sha256: str
    payload_size: int  # cleartext length (informational; safe to surface)
    original_filename: Optional[str] = None
    mime: Optional[str] = None
    notes: str = ""

    def to_record(self) -> dict:
        return self.__dict__.copy()


@dataclass
class _VaultIndex:
    records: dict[str, CredentialRecord] = field(default_factory=dict)


def _index_path(slug: str) -> Path:
    return _vault_dir(slug) / "index.json"


def _load_index(slug: str) -> _VaultIndex:
    path = _index_path(slug)
    if not path.exists():
        return _VaultIndex()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return _VaultIndex()
    out = _VaultIndex()
    for rec in data.get("credentials", []):
        try:
            r = CredentialRecord(**rec)
        except TypeError:
            continue
        out.records[r.cid] = r
    return out


def _save_index(slug: str, idx: _VaultIndex) -> None:
    path = _index_path(slug)
    payload = {
        "credentials": [r.to_record() for r in idx.records.values()],
    }
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def list_credentials(slug: str) -> list[CredentialRecord]:
    idx = _load_index(slug)
    return sorted(
        idx.records.values(),
        key=lambda r: r.deposited_at,
        reverse=True,
    )


# ---------------------------------------------------------------------------
# Deposit + reveal
# ---------------------------------------------------------------------------
def _new_cid() -> str:
    import secrets

    return "vzc-" + secrets.token_hex(10)


def _audit_event(slug: str, payload: dict) -> None:
    intake.append_audit(slug, payload)


def deposit_file(
    slug: str,
    section: str,
    name: str,
    original_filename: str,
    mime: str,
    payload: bytes,
    deposited_by: str,
    notes: str = "",
) -> CredentialRecord:
    if section not in config.SECTION_KEYS:
        raise ValueError(f"unknown section: {section!r}")
    if not payload:
        raise ValueError("empty payload")
    if len(payload) > config.MAX_UPLOAD_BYTES:
        raise ValueError(
            f"payload exceeds {config.MAX_UPLOAD_BYTES // 1024 // 1024} MiB cap"
        )
    cid = _new_cid()
    ct = _fernet().encrypt(payload)
    sha = hashlib.sha256(ct).hexdigest()
    blob_path = _vault_dir(slug) / f"{cid}.enc"
    with _LOCK:
        blob_path.write_bytes(ct)
        idx = _load_index(slug)
        rec = CredentialRecord(
            cid=cid,
            slug=intake.slugify(slug),
            kind="file",
            name=name.strip() or original_filename,
            credential_type="private_key",
            section=section,
            deposited_at=_now(),
            deposited_by=deposited_by,
            ciphertext_sha256=sha,
            payload_size=len(payload),
            original_filename=intake.safe_filename(original_filename),
            mime=mime,
            notes=notes.strip()[:1024],
        )
        idx.records[cid] = rec
        _save_index(slug, idx)
    _audit_event(
        slug,
        {
            "action": "credential_deposited",
            "actor": deposited_by,
            "kind": "file",
            "cid": cid,
            "section": section,
            "name": rec.name,
            "credential_type": rec.credential_type,
            "original_filename": rec.original_filename,
            "ciphertext_sha256": sha,
            "payload_size": rec.payload_size,
            "key_origin": key_origin(),
        },
    )
    return rec


def deposit_paste(
    slug: str,
    section: str,
    name: str,
    credential_type: str,
    value: str,
    deposited_by: str,
    notes: str = "",
) -> CredentialRecord:
    if section not in config.SECTION_KEYS:
        raise ValueError(f"unknown section: {section!r}")
    if credential_type not in CREDENTIAL_TYPES:
        raise ValueError(f"credential_type must be one of {CREDENTIAL_TYPES}")
    if not value:
        raise ValueError("credential value is required")
    payload = value.encode("utf-8")
    if len(payload) > 64 * 1024:
        raise ValueError("pasted credential exceeds 64 KiB cap")
    cid = _new_cid()
    ct = _fernet().encrypt(payload)
    sha = hashlib.sha256(ct).hexdigest()
    blob_path = _vault_dir(slug) / f"{cid}.enc"
    with _LOCK:
        blob_path.write_bytes(ct)
        idx = _load_index(slug)
        rec = CredentialRecord(
            cid=cid,
            slug=intake.slugify(slug),
            kind="paste",
            name=name.strip() or credential_type,
            credential_type=credential_type,
            section=section,
            deposited_at=_now(),
            deposited_by=deposited_by,
            ciphertext_sha256=sha,
            payload_size=len(payload),
            notes=notes.strip()[:1024],
        )
        idx.records[cid] = rec
        _save_index(slug, idx)
    _audit_event(
        slug,
        {
            "action": "credential_deposited",
            "actor": deposited_by,
            "kind": "paste",
            "cid": cid,
            "section": section,
            "name": rec.name,
            "credential_type": rec.credential_type,
            "ciphertext_sha256": sha,
            "payload_size": rec.payload_size,
            "key_origin": key_origin(),
        },
    )
    return rec


def reveal(
    slug: str,
    cid: str,
    actor: str,
    actor_role: str,
    reason: str = "",
) -> tuple[CredentialRecord, bytes]:
    """Decrypt a credential. Only callable by the route layer once it has
    verified the caller's role is ``owner``. The caller MUST log the role
    check; this function additionally writes an audit event with the
    actor's username and the ciphertext sha so reveals can be reconciled
    with deposits."""
    if actor_role != "owner":
        raise PermissionError(
            f"role {actor_role!r} cannot reveal credentials; owner required"
        )
    idx = _load_index(slug)
    rec = idx.records.get(cid)
    if not rec:
        raise FileNotFoundError(cid)
    blob_path = _vault_dir(slug) / f"{cid}.enc"
    if not blob_path.exists():
        raise FileNotFoundError(blob_path.name)
    ct = blob_path.read_bytes()
    sha = hashlib.sha256(ct).hexdigest()
    if not hmac.compare_digest(sha, rec.ciphertext_sha256):
        # Index → blob mismatch ⇒ tampering or partial write. Refuse.
        raise PermissionError("ciphertext hash mismatch — refusing to decrypt")
    try:
        pt = _fernet().decrypt(ct)
    except InvalidToken as exc:
        raise PermissionError(
            "Fernet key mismatch — credential cannot be decrypted"
        ) from exc
    _audit_event(
        slug,
        {
            "action": "credential_revealed",
            "actor": actor,
            "actor_role": actor_role,
            "cid": cid,
            "name": rec.name,
            "credential_type": rec.credential_type,
            "section": rec.section,
            "reason": reason.strip()[:512],
            "ciphertext_sha256": sha,
            "key_origin": key_origin(),
        },
    )
    return rec, pt


def get(slug: str, cid: str) -> Optional[CredentialRecord]:
    idx = _load_index(slug)
    return idx.records.get(cid)


def revoke(
    slug: str,
    cid: str,
    actor: str,
    actor_role: str,
    reason: str = "",
) -> bool:
    """Mark a credential as revoked. The ciphertext is removed; the audit
    trail and metadata are kept (so reviewers can see *that* the
    credential existed even after revocation). ``owner`` only."""
    if actor_role != "owner":
        raise PermissionError(
            f"role {actor_role!r} cannot revoke credentials; owner required"
        )
    # Load + mutate + persist the index under the lock to avoid a race
    # against a concurrent ``deposit_*`` on the same tenant slug — the
    # deposits also hold ``_LOCK`` across their load/save pair, so this
    # serialises all credential index mutations.
    with _LOCK:
        idx = _load_index(slug)
        rec = idx.records.get(cid)
        if not rec:
            return False
        blob_path = _vault_dir(slug) / f"{cid}.enc"
        if blob_path.exists():
            blob_path.unlink()
        rec.notes = (rec.notes + f"\nREVOKED {_now()} by {actor}: {reason}").strip()
        _save_index(slug, idx)
    _audit_event(
        slug,
        {
            "action": "credential_revoked",
            "actor": actor,
            "actor_role": actor_role,
            "cid": cid,
            "reason": reason.strip()[:512],
        },
    )
    return True
