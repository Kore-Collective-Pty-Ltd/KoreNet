"""KoreNet Sovereign Signing Portal — durable envelope store.

Atomic, thread-safe JSON store for signing envelopes so the portal is fully
functional without an external DB (same pattern as ncd_platform._Store). Every
mutation is appended to a hash-chained audit log inside each envelope so the
signing history is tamper-evident.

Storage location is ``SIGNING_STORE_PATH`` (default: a file next to this
module). For multi-replica deployments point it at a shared volume (Azure
Files PVC) or replace this module with a SQL-backed adapter exposing the
same interface — the app only talks to :class:`EnvelopeStore`.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import tempfile
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import approval_policy

log = logging.getLogger("signing-portal.store")

_LOCK = threading.RLock()


@contextmanager
def _interprocess_lock(lock_path: Path):
    """Cross-process advisory lock on a sidecar file.

    Gunicorn runs multiple workers against the same store file. A
    ``threading.RLock`` only serializes threads inside ONE process — without
    an OS-level lock, two workers can interleave read-modify-write and the
    later writer silently drops the earlier signature (lost update).
    ``fcntl.flock`` on POSIX / ``msvcrt.locking`` on Windows closes that gap.
    """
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(lock_path, "a+b")
    try:
        if os.name == "nt":  # pragma: no cover - windows dev only
            import msvcrt

            fh.seek(0)
            while True:
                try:
                    msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
                    break
                except OSError:
                    time.sleep(0.01)
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        try:
            if os.name == "nt":  # pragma: no cover
                import msvcrt

                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        finally:
            fh.close()


ENVELOPE_STATUSES = ("sent", "completed", "declined", "voided", "approved")
SIGNER_STATUSES = ("pending", "signed", "declined")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _new_id(prefix: str = "env") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def payload_digest(payload: str) -> str:
    """Canonical SHA-256 of the envelope payload (what signers attest to)."""
    return _sha256_text(payload or "")


def signature_digest(
    *, payload_sha256: str, signer_email: str, method: str, value: str, ts: str
) -> str:
    """Tamper-evident digest binding signer identity + signature to payload."""
    canonical = "|".join(
        [payload_sha256, signer_email.lower(), method, value or "", ts]
    )
    return _sha256_text(canonical)


def _chain_hash(prev_hash: str, event: Dict[str, Any]) -> str:
    return _sha256_text(prev_hash + json.dumps(event, sort_keys=True, default=str))


def _normalise_email(email: str) -> str:
    return (email or "").strip().lower()


def _valid_email(email: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", _normalise_email(email)))


class StoreError(Exception):
    """Raised on an invalid envelope operation (no silent failures)."""


class EnvelopeStore:
    """Atomic JSON-file store for signing envelopes.

    Document layout::

        {
          "version": 1,
          "envelopes": { "<env_id>": { ...envelope... } }
        }
    """

    def __init__(self, path: Optional[str] = None) -> None:
        default = Path(__file__).resolve().parent / "data" / "envelopes.json"
        self._path = Path(path or os.getenv("SIGNING_STORE_PATH") or default)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._lock_path = self._path.with_suffix(self._path.suffix + ".lock")
        if not self._path.exists():
            self._write({"version": 1, "envelopes": {}})

    def _write_lock(self):
        """Inter-process write lock covering read-modify-write of the store."""
        return _interprocess_lock(self._lock_path)

    # ------------------------------------------------------------- io
    def _read(self) -> Dict[str, Any]:
        try:
            with open(self._path, "r", encoding="utf-8") as fh:
                doc = json.load(fh)
            if not isinstance(doc, dict) or "envelopes" not in doc:
                raise StoreError(f"corrupt store document at {self._path}")
            return doc
        except FileNotFoundError:
            return {"version": 1, "envelopes": {}}
        except json.JSONDecodeError as exc:
            raise StoreError(f"store file is not valid JSON: {exc}") from exc

    def _write(self, doc: Dict[str, Any]) -> None:
        # Atomic replace: tmp file in same dir + os.replace keeps readers
        # from ever seeing a torn write.
        fd, tmp = tempfile.mkstemp(
            dir=str(self._path.parent), prefix=".envelopes-", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(doc, fh, indent=2, default=str)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self._path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    # ------------------------------------------------------------- audit
    @staticmethod
    def _audit(envelope: Dict[str, Any], actor: str, event: str, **detail: Any) -> None:
        trail = envelope.setdefault("audit", [])
        entry = {
            "ts": _now_iso(),
            "actor": actor,
            "event": event,
            "detail": detail,
        }
        entry["chainHash"] = _chain_hash(
            trail[-1]["chainHash"] if trail else "genesis", entry
        )
        trail.append(entry)

    # ------------------------------------------------------------- reads
    def list_envelopes(self) -> List[Dict[str, Any]]:
        with _LOCK:
            doc = self._read()
            envelopes = list(doc["envelopes"].values())
        envelopes.sort(key=lambda e: e.get("createdAt", ""), reverse=True)
        return envelopes

    def get(self, envelope_id: str) -> Optional[Dict[str, Any]]:
        with _LOCK:
            return self._read()["envelopes"].get(envelope_id)

    def outstanding_for(self, email: str) -> List[Dict[str, Any]]:
        """Envelopes where ``email`` is a signer still in ``pending`` state."""
        target = _normalise_email(email)
        out = []
        for env in self.list_envelopes():
            if env.get("status") != "sent":
                continue
            for s in env.get("signers", []):
                if (
                    _normalise_email(s.get("email")) == target
                    and s.get("status") == "pending"
                ):
                    out.append(env)
                    break
        return out

    def created_by(self, email: str) -> List[Dict[str, Any]]:
        target = _normalise_email(email)
        return [
            e
            for e in self.list_envelopes()
            if _normalise_email((e.get("createdBy") or {}).get("email")) == target
        ]

    # ------------------------------------------------------------- writes
    def create_envelope(
        self,
        *,
        subject: str,
        payload: str,
        created_by: Dict[str, str],
        signers: List[Dict[str, str]],
        message: str = "",
        creator_signature: Optional[Dict[str, Any]] = None,
        trusted_quorum_projection: bool = False,
        idempotency_key: Optional[str] = None,
        quorum_size: Optional[int] = None,
    ) -> Dict[str, Any]:
        if idempotency_key is not None and (
            not isinstance(idempotency_key, str)
            or not 1 <= len(idempotency_key.strip()) <= 200
        ):
            raise StoreError("idempotency_key must contain 1 to 200 characters")
        subject = (subject or "").strip()
        if not subject:
            raise StoreError("envelope subject is required")
        if not (payload or "").strip():
            raise StoreError("envelope payload is required")
        if not signers:
            raise StoreError("at least one signer is required")

        norm_signers = []
        seen = set()
        for i, s in enumerate(signers):
            email = _normalise_email(s.get("email"))
            if not _valid_email(email):
                raise StoreError(
                    f"signer {i + 1} has an invalid email: {s.get('email')!r}"
                )
            if email in seen:
                raise StoreError(f"duplicate signer: {email}")
            seen.add(email)
            norm_signers.append(
                {
                    "email": email,
                    "name": (s.get("name") or "").strip() or email,
                    "order": int(s.get("order") or i + 1),
                    "status": "pending",
                    "signedAt": None,
                    "signature": None,
                }
            )
        norm_signers.sort(key=lambda s: s["order"])

        envelope = {
            "id": _new_id(),
            "subject": subject,
            "message": (message or "").strip(),
            "payload": payload,
            "payloadSha256": payload_digest(payload),
            "createdBy": {
                "name": (created_by.get("name") or "").strip(),
                "email": _normalise_email(created_by.get("email")),
            },
            "createdAt": _now_iso(),
            "status": "sent",
            "signers": norm_signers,
            "audit": [],
        }
        if quorum_size is not None:
            qs = int(quorum_size)
            if qs < 1 or qs > len(norm_signers):
                raise StoreError("quorum_size must be between 1 and the signer count")
            envelope["quorumSize"] = qs
        actor = envelope["createdBy"]["email"] or "unknown"
        self._audit(
            envelope,
            actor,
            "envelope.created",
            subject=subject,
            payloadSha256=envelope["payloadSha256"],
            signers=[s["email"] for s in norm_signers],
        )
        # Only the privileged, offline projector passes this argument. Normal
        # HTTP envelope creation never accepts or sets it.
        if trusted_quorum_projection:
            envelope["trustedQuorumPayloadSha256"] = envelope["payloadSha256"]
            self._audit(
                envelope,
                actor,
                "quorum.projection_published",
                payloadSha256=envelope["payloadSha256"],
            )
        if creator_signature:
            envelope["creatorSignature"] = creator_signature
            self._audit(
                envelope,
                actor,
                "envelope.creator_signature_attached",
                signatureDigest=creator_signature.get("signatureDigest"),
                method=creator_signature.get("method"),
            )

        if idempotency_key is not None:
            envelope["submissionKey"] = _sha256_text(
                actor + "\n" + idempotency_key.strip()
            )
            envelope["submissionDigest"] = _sha256_text(
                json.dumps(
                    {
                        "subject": subject,
                        "payload": payload,
                        "message": envelope["message"],
                        "createdBy": envelope["createdBy"],
                        "signers": norm_signers,
                        "quorumSize": envelope.get("quorumSize"),
                        "creatorSignature": creator_signature,
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                )
            )
        with _LOCK, self._write_lock():
            doc = self._read()
            if idempotency_key is not None:
                for existing in doc["envelopes"].values():
                    if existing.get("submissionKey") == envelope["submissionKey"]:
                        if (
                            existing.get("submissionDigest")
                            != envelope["submissionDigest"]
                        ):
                            raise StoreError(
                                "idempotency key already used with a different request"
                            )
                        return existing
            doc["envelopes"][envelope["id"]] = envelope
            self._write(doc)
        log.info(
            json.dumps(
                {
                    "event": "signing.envelope.created",
                    "envelopeId": envelope["id"],
                    "actor": actor,
                    "signerCount": len(norm_signers),
                }
            )
        )
        return envelope

    def _mutate(self, envelope_id: str, fn) -> Dict[str, Any]:
        with _LOCK, self._write_lock():
            doc = self._read()
            envelope = doc["envelopes"].get(envelope_id)
            if envelope is None:
                raise StoreError(f"unknown envelope: {envelope_id}")
            fn(envelope)
            self._write(doc)
            return envelope

    def attest_trusted_quorum_projection(
        self, *, envelope_id: str, reviewed_spec: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Privileged offline projector only. Bind an existing exact legacy
        envelope to a reviewed request; never change signatures or status."""
        digest = payload_digest(reviewed_spec["payload"])
        creator = _normalise_email(reviewed_spec["created_by"]["email"])
        signers = {_normalise_email(row["email"]) for row in reviewed_spec["signers"]}

        def _apply(env: Dict[str, Any]) -> None:
            if (
                env.get("payloadSha256") != digest
                or payload_digest(env.get("payload") or "") != digest
                or env.get("subject") != reviewed_spec["subject"]
                or _normalise_email((env.get("createdBy") or {}).get("email"))
                != creator
                or {
                    _normalise_email(row.get("email")) for row in env.get("signers", [])
                }
                != signers
            ):
                raise StoreError("legacy projection differs from exact reviewed source")
            if env.get("trustedQuorumPayloadSha256") == digest:
                return
            env["trustedQuorumPayloadSha256"] = digest
            self._audit(
                env,
                "privileged-quorum-projector",
                "quorum.projection_attested",
                payloadSha256=digest,
            )

        return self._mutate(envelope_id, _apply)

    def _find_signer(self, envelope: Dict[str, Any], email: str) -> Dict[str, Any]:
        target = _normalise_email(email)
        for s in envelope.get("signers", []):
            if _normalise_email(s.get("email")) == target:
                return s
        raise StoreError(f"{target} is not a signer on envelope {envelope['id']}")

    def _complete_if_ready(self, envelope: Dict[str, Any], actor: str) -> None:
        signers = envelope["signers"]
        required = envelope.get("quorumSize", len(signers))
        if type(required) is not int or not 1 <= required <= len(signers):
            raise StoreError("invalid envelope quorum")
        signed_count = sum(s["status"] == "signed" for s in signers)
        if signed_count >= required:
            envelope["status"] = "completed"
            envelope["completedAt"] = _now_iso()
            self._audit(
                envelope,
                actor,
                "envelope.completed",
                signers=[s["email"] for s in signers],
                quorumSize=required,
                signedCount=signed_count,
            )

    def record_signature(
        self,
        *,
        envelope_id: str,
        signer_email: str,
        signature: Dict[str, Any],
        actor_ip: str = "",
        expected_revision: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Apply a signature and complete the envelope when its quorum is met."""

        def _apply(envelope: Dict[str, Any]) -> None:
            if (
                expected_revision is not None
                and approval_policy.envelope_revision(envelope) != expected_revision
            ):
                raise StoreError("Envelope changed since review")
            if envelope.get("status") != "sent":
                raise StoreError(f"envelope is {envelope.get('status')}, cannot sign")
            signer = self._find_signer(envelope, signer_email)
            if signer["status"] == "signed":
                raise StoreError("envelope already signed by this signer")
            if signer["status"] == "declined":
                raise StoreError("signer has declined this envelope")
            # Fail closed: the attested payload must be the current payload.
            if signature.get("payloadSha256") != envelope.get("payloadSha256"):
                raise StoreError("signature does not match current payload hash")

            signer["status"] = "signed"
            signer["signedAt"] = signature.get("signedAt") or _now_iso()
            signer["signature"] = signature
            self._audit(
                envelope,
                signer["email"],
                "envelope.signed",
                signatureDigest=signature.get("signatureDigest"),
                method=signature.get("method"),
                ip=actor_ip,
            )
            self._complete_if_ready(envelope, signer["email"])

        env = self._mutate(envelope_id, _apply)
        log.info(
            json.dumps(
                {
                    "event": "signing.envelope.signed",
                    "envelopeId": envelope_id,
                    "signer": _normalise_email(signer_email),
                    "envelopeStatus": env["status"],
                }
            )
        )
        return env

    def record_decline(
        self,
        *,
        envelope_id: str,
        signer_email: str,
        reason: str = "",
        actor_ip: str = "",
    ) -> Dict[str, Any]:
        def _apply(envelope: Dict[str, Any]) -> None:
            if envelope.get("status") != "sent":
                raise StoreError(
                    f"envelope is {envelope.get('status')}, cannot decline"
                )
            signer = self._find_signer(envelope, signer_email)
            if signer["status"] != "pending":
                raise StoreError(f"signer already {signer['status']}")
            signer["status"] = "declined"
            signer["declinedAt"] = _now_iso()
            signer["declineReason"] = (reason or "").strip()
            envelope["status"] = "declined"
            self._audit(
                envelope,
                signer["email"],
                "envelope.declined",
                reason=signer["declineReason"],
                ip=actor_ip,
            )

        env = self._mutate(envelope_id, _apply)
        log.info(
            json.dumps(
                {
                    "event": "signing.envelope.declined",
                    "envelopeId": envelope_id,
                    "signer": _normalise_email(signer_email),
                }
            )
        )
        return env

    def approve_pending(
        self, *, envelope_id, actor, revision, reason, correlation_id, evidence=None
    ):
        """Close an internal approval under lock. Preserve the actual signer records."""

        def apply(env):
            if (
                actor not in approval_policy.HUMANS | {approval_policy.AGENT}
                or not approval_policy.reviewable(env)
                or (actor == approval_policy.AGENT and not evidence)
                or any(
                    s["status"] == "pending" and s["email"] == actor
                    for s in env["signers"]
                )
                or not 0 < len(reason.strip()) <= 500
                or approval_policy.envelope_revision(env) != revision
                or payload_digest(env["payload"]) != env["payloadSha256"]
                or not self.verify_audit_chain(envelope_id)["ok"]
            ):
                raise StoreError(
                    "Approval refused. Refresh the item and review the current state."
                )
            env["status"] = "approved"
            env["approval"] = {
                "actor": actor,
                "reason": reason.strip(),
                "approvedAt": _now_iso(),
                "evidence": evidence,
                "revision": revision,
                "correlationId": correlation_id,
            }
            self._audit(
                env,
                actor,
                "envelope.approved",
                **{k: v for k, v in env["approval"].items() if k != "actor"},
            )

        return self._mutate(envelope_id, apply)

    def void_envelope(
        self, *, envelope_id: str, actor_email: str, reason: str = ""
    ) -> Dict[str, Any]:
        def _apply(envelope: Dict[str, Any]) -> None:
            creator = _normalise_email((envelope.get("createdBy") or {}).get("email"))
            if creator != _normalise_email(actor_email):
                raise StoreError("only the envelope creator can void it")
            if envelope.get("status") != "sent":
                raise StoreError(f"envelope is {envelope.get('status')}, cannot void")
            envelope["status"] = "voided"
            envelope["voidedAt"] = _now_iso()
            self._audit(
                envelope,
                creator,
                "envelope.voided",
                reason=(reason or "").strip(),
            )

        return self._mutate(envelope_id, _apply)

    def remove_signer(
        self, *, envelope_id: str, signer_email: str, actor_email: str, reason: str = ""
    ) -> Dict[str, Any]:
        """Withdraw a pending signer without reducing a configured quorum."""

        def _apply(envelope: Dict[str, Any]) -> None:
            if envelope.get("status") != "sent":
                raise StoreError(
                    f"envelope is {envelope.get('status')}, cannot remove signer"
                )
            signer = self._find_signer(envelope, signer_email)
            if signer["status"] != "pending":
                raise StoreError(f"signer already {signer['status']}, cannot remove")
            remaining = [s for s in envelope["signers"] if s is not signer]
            if not remaining:
                raise StoreError(
                    "cannot remove the only signer — void the envelope instead"
                )
            quorum = envelope.get("quorumSize")
            if quorum is not None and (
                type(quorum) is not int or not 1 <= quorum <= len(remaining)
            ):
                raise StoreError("removing signer would leave an invalid quorum")
            envelope["signers"] = remaining
            actor = _normalise_email(actor_email) or "unknown"
            self._audit(
                envelope,
                actor,
                "envelope.signer_removed",
                signer=signer["email"],
                reason=(reason or "").strip(),
            )
            self._complete_if_ready(envelope, actor)

        return self._mutate(envelope_id, _apply)

    def rename_signer(
        self, *, envelope_id: str, signer_email: str, name: str, actor_email: str
    ) -> Dict[str, Any]:
        """Correct a signer's display name. Identity (email) and any recorded
        signature are untouched."""
        new_name = (name or "").strip()
        if not new_name:
            raise StoreError("signer name is required")

        def _apply(envelope: Dict[str, Any]) -> None:
            signer = self._find_signer(envelope, signer_email)
            old_name = signer.get("name")
            if old_name == new_name:
                return
            signer["name"] = new_name
            self._audit(
                envelope,
                _normalise_email(actor_email) or "unknown",
                "envelope.signer_renamed",
                signer=signer["email"],
                previousName=old_name,
                name=new_name,
            )

        return self._mutate(envelope_id, _apply)

    def create_batch(self, actor: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not actor or not 0 < len(items) <= 100:
            raise StoreError("Select between 1 and 100 items")
        batch = {
            "id": str(uuid.uuid4()),
            "actor": actor,
            "items": items,
            "createdAt": time.time(),
            "status": "prepared",
            "results": [],
        }
        with _LOCK, self._write_lock():
            doc = self._read()
            doc.setdefault("batches", {})[batch["id"]] = batch
            self._write(doc)
        return batch

    def get_batch(self, batch_id: str, actor: str) -> Dict[str, Any]:
        batch = self._read().get("batches", {}).get(batch_id)
        if not batch or batch.get("actor") != actor:
            raise StoreError("Batch not found")
        return batch

    def claim_batch(self, batch_id: str, actor: str) -> Dict[str, Any]:
        with _LOCK, self._write_lock():
            doc = self._read()
            batch = doc.get("batches", {}).get(batch_id)
            if not batch or batch.get("actor") != actor:
                raise StoreError("Batch not found")
            if batch["status"] != "prepared" or time.time() - batch["createdAt"] > 600:
                raise StoreError(
                    "Batch already submitted or review expired; inspect results before retrying"
                )
            batch["status"] = "processing"
            batch["submittedAt"] = _now_iso()
            self._write(doc)
            return batch

    def record_batch_result(
        self, batch_id: str, actor: str, result: Dict[str, Any]
    ) -> None:
        with _LOCK, self._write_lock():
            doc = self._read()
            batch = doc.get("batches", {}).get(batch_id)
            if not batch or batch["actor"] != actor or batch["status"] != "processing":
                raise StoreError("Batch is not processing")
            batch["results"].append(result)
            if len(batch["results"]) == len(batch["items"]):
                batch["status"] = "complete"
            self._write(doc)

    def verify_audit_chain(self, envelope_id: str) -> Dict[str, Any]:
        envelope = self.get(envelope_id)
        if envelope is None:
            raise StoreError(f"unknown envelope: {envelope_id}")
        prev = "genesis"
        for i, entry in enumerate(envelope.get("audit", [])):
            stored = entry.get("chainHash")
            body = {k: v for k, v in entry.items() if k != "chainHash"}
            if _chain_hash(prev, body) != stored:
                return {"ok": False, "breakAt": i, "entries": len(envelope["audit"])}
            prev = stored
        return {"ok": True, "entries": len(envelope.get("audit", []))}
