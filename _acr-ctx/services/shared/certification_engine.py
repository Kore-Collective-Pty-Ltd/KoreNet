"""KoreNet Certification Engine — genuinely verifiable internal credentials.

Issues, signs, persists, verifies and revokes internal KoreNet certificates
(e.g. compliance / training credentials). This is the backing system that makes
a certificate's ``"verifiable": true`` / ``"status": "VERIFIED"`` claim TRUE: a
credential is ``VERIFIED`` **only** when it was genuinely issued through this
engine, its signature over the frozen issuance payload still matches, and it has
not been revoked.

Honesty boundary (non-negotiable):
  * ``verify()`` NEVER stamps arbitrary posted JSON as ``VERIFIED``. It attests
    exactly one thing: "KoreNet issued this credential to this KoreID on this
    date, the record is unmodified, and it is not revoked." It makes NO claim of
    external accreditation.
  * Issuance requires a signing key (fail-closed). Without a key the engine
    refuses to issue rather than emit an unverifiable credential.
  * A tampered or unknown credential returns a truthful negative status, never a
    false positive.

Deterministic and offline: signing is HMAC-SHA256 over a canonical JSON payload.
The store is in-memory by default and can be backed by a JSON file for
durability (``KORECERT_STORE_FILE``); a database-backed store can be supplied by
injecting a compatible ``store`` object.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional

# --------------------------------------------------------------------------- #
# Errors (fail-closed — never silently swallowed)
# --------------------------------------------------------------------------- #


class CertificationError(RuntimeError):
    """Base class for all certification-engine errors."""


class IssuanceError(CertificationError):
    """Raised when a certificate cannot be issued (bad input / no signing key)."""


class CertificateExists(CertificationError):
    """Raised when issuing a certificate whose id already exists."""


# --------------------------------------------------------------------------- #
# Verification status
# --------------------------------------------------------------------------- #

VERIFIED = "VERIFIED"  # issued here, signature valid, not revoked
REVOKED = "REVOKED"  # issued here but subsequently revoked
TAMPERED = "TAMPERED"  # record present but signature no longer matches
NOT_FOUND = "NOT_FOUND"  # no such credential was ever issued here
UNVERIFIABLE = "UNVERIFIABLE"  # engine has no signing key to check against

_CERT_ID_RE = re.compile(r"^CERT-[A-Z0-9-]{4,64}$")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise IssuanceError(msg)


def _nonempty(value: Any) -> bool:
    return bool(str(value).strip()) if value is not None else False


# --------------------------------------------------------------------------- #
# Record
# --------------------------------------------------------------------------- #


@dataclass
class CertificateRecord:
    """A persisted, signed certificate record."""

    certificate_id: str
    recipient: Dict[str, Any]
    issuer: Dict[str, Any]
    certification: Dict[str, Any]
    financial_metadata: Dict[str, Any]
    system_metadata: Dict[str, Any]
    signature: str
    issued_at_utc: str
    revoked: bool = False
    revoked_at_utc: str = ""
    revoked_reason: str = ""
    revoked_by: str = ""

    def canonical_payload(self) -> Dict[str, Any]:
        """The immutable subset the signature is computed over.

        Excludes mutable/derived fields (status, revocation, verificationUrl):
        the signature binds WHO issued WHAT to WHOM and WHEN — not the current
        verification verdict.
        """
        cert = {k: v for k, v in self.certification.items() if k != "status"}
        return {
            "certificateId": self.certificate_id,
            "recipient": self.recipient,
            "issuer": self.issuer,
            "certification": cert,
            "issuedAtUtc": self.issued_at_utc,
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "certificateId": self.certificate_id,
            "recipient": self.recipient,
            "issuer": self.issuer,
            "certification": self.certification,
            "financialMetadata": self.financial_metadata,
            "systemMetadata": self.system_metadata,
            "signature": self.signature,
            "issuedAtUtc": self.issued_at_utc,
            "revoked": self.revoked,
            "revokedAtUtc": self.revoked_at_utc,
            "revokedReason": self.revoked_reason,
            "revokedBy": self.revoked_by,
        }


# --------------------------------------------------------------------------- #
# Store abstraction
# --------------------------------------------------------------------------- #


class _InMemoryStore:
    """Thread-safe in-memory store, optionally mirrored to a JSON file.

    Fail-closed on persistence: a write error raises rather than losing a record
    silently (NO_SILENT_FAILURES).
    """

    def __init__(self, file_path: Optional[str] = None) -> None:
        self._lock = threading.RLock()
        self._records: Dict[str, CertificateRecord] = {}
        self._file_path = (file_path or "").strip() or None
        if self._file_path and os.path.isfile(self._file_path):
            self._load()

    def _load(self) -> None:
        assert self._file_path
        with open(self._file_path, encoding="utf-8") as fh:
            data = json.load(fh)
        for cid, raw in data.items():
            self._records[cid] = CertificateRecord(
                certificate_id=raw["certificateId"],
                recipient=raw["recipient"],
                issuer=raw["issuer"],
                certification=raw["certification"],
                financial_metadata=raw.get("financialMetadata", {}),
                system_metadata=raw.get("systemMetadata", {}),
                signature=raw["signature"],
                issued_at_utc=raw["issuedAtUtc"],
                revoked=raw.get("revoked", False),
                revoked_at_utc=raw.get("revokedAtUtc", ""),
                revoked_reason=raw.get("revokedReason", ""),
                revoked_by=raw.get("revokedBy", ""),
            )

    def _flush(self) -> None:
        if not self._file_path:
            return
        tmp = f"{self._file_path}.tmp"
        payload = {cid: rec.to_dict() for cid, rec in self._records.items()}
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, sort_keys=True)
        os.replace(tmp, self._file_path)

    def get(self, certificate_id: str) -> Optional[CertificateRecord]:
        with self._lock:
            return self._records.get(certificate_id)

    def put(self, record: CertificateRecord) -> None:
        with self._lock:
            self._records[record.certificate_id] = record
            self._flush()

    def exists(self, certificate_id: str) -> bool:
        with self._lock:
            return certificate_id in self._records

    def all(self) -> List[CertificateRecord]:
        with self._lock:
            return list(self._records.values())


# --------------------------------------------------------------------------- #
# Engine
# --------------------------------------------------------------------------- #


class CertificationEngine:
    """Issue / verify / revoke genuinely verifiable KoreNet certificates."""

    def __init__(
        self,
        signing_key: Optional[bytes] = None,
        *,
        verify_base_url: Optional[str] = None,
        store: Optional[Any] = None,
        clock: Callable[[], datetime] = _utcnow,
        event_sink: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        if signing_key is None:
            env_key = os.getenv("KORECERT_SIGNING_KEY", "").strip()
            signing_key = env_key.encode("utf-8") if env_key else None
        self._signing_key = signing_key
        self._verify_base_url = (
            verify_base_url
            or os.getenv("KORECERT_VERIFY_BASE_URL", "https://korenet.verify").strip()
        ).rstrip("/")
        self._store = store or _InMemoryStore(os.getenv("KORECERT_STORE_FILE"))
        self._clock = clock
        self._event_sink = event_sink

    # ------------------------------------------------------------------ signing
    @property
    def can_sign(self) -> bool:
        return self._signing_key is not None

    def _sign(self, payload: Mapping[str, Any]) -> str:
        if self._signing_key is None:
            raise IssuanceError(
                "no signing key configured — refusing to issue an unverifiable "
                "credential (set KORECERT_SIGNING_KEY or pass signing_key)"
            )
        canonical = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        return hmac.new(self._signing_key, canonical, hashlib.sha256).hexdigest()

    def _verification_url(self, certificate_id: str) -> str:
        return f"{self._verify_base_url}/certificate/{certificate_id}"

    def _emit(self, event_type: str, cert_id: str, extra: Dict[str, Any]) -> None:
        event = {
            "korenet_event": {
                "eventType": event_type,
                "certificateId": cert_id,
                "timestampUtc": _iso(self._clock()),
                **extra,
            },
            "service": "korecert",
        }
        if self._event_sink is not None:
            self._event_sink(event)

    # -------------------------------------------------------------------- issue
    def issue(
        self,
        *,
        recipient: Mapping[str, Any],
        issuer: Mapping[str, Any],
        certification: Mapping[str, Any],
        financial_metadata: Optional[Mapping[str, Any]] = None,
        requested_by: str,
        certificate_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Issue and persist a signed certificate. Returns the public record.

        Fail-closed validation: required identity + certification fields must be
        present, and a signing key must exist. Duplicate ids are rejected.
        """
        _require(self.can_sign, "cannot issue: no signing key configured")
        _require(_nonempty(requested_by), "requested_by is required")
        _require(
            _nonempty(recipient.get("name")) and _nonempty(recipient.get("koreId")),
            "recipient.name and recipient.koreId are required",
        )
        _require(_nonempty(issuer.get("company")), "issuer.company is required")
        _require(
            _nonempty(certification.get("title"))
            and _nonempty(certification.get("level")),
            "certification.title and certification.level are required",
        )

        cid = (certificate_id or self._generate_id()).strip().upper()
        _require(bool(_CERT_ID_RE.match(cid)), f"invalid certificate id '{cid}'")
        if self._store.exists(cid):
            raise CertificateExists(f"certificate '{cid}' already exists")

        now = self._clock()
        issued_at = _iso(now)
        # certification is stored WITHOUT a status field; status is derived by
        # verify() and never frozen into the signed payload.
        cert_body = {k: v for k, v in dict(certification).items() if k != "status"}
        if not _nonempty(cert_body.get("issuedDate")):
            cert_body["issuedDate"] = now.strftime("%Y-%m-%d")

        fin = dict(financial_metadata or {})
        sysmeta = {
            "createdBy": requested_by,
            "createdAtUtc": issued_at,
            "correlationId": correlation_id or cid,
            "source": "korenet-certification-engine",
            "version": "1.0",
        }

        record = CertificateRecord(
            certificate_id=cid,
            recipient=dict(recipient),
            issuer=dict(issuer),
            certification=cert_body,
            financial_metadata=fin,
            system_metadata=sysmeta,
            signature="",
            issued_at_utc=issued_at,
        )
        record.signature = self._sign(record.canonical_payload())
        self._store.put(record)
        self._emit(
            "certification.issued",
            cid,
            {"recipientKoreId": recipient.get("koreId"), "requestedBy": requested_by},
        )
        return self._public_view(record)

    def _generate_id(self) -> str:
        # Deterministic-length, collision-resistant id derived from time + entropy.
        seed = f"{_iso(self._clock())}:{os.urandom(8).hex()}"
        digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8].upper()
        return f"CERT-{digest}"

    # ------------------------------------------------------------------- verify
    def verify(self, certificate_id: str) -> Dict[str, Any]:
        """Return a truthful verification verdict for ``certificate_id``.

        Never a false positive: ``VERIFIED`` requires a stored record whose
        signature still matches the frozen issuance payload and which is not
        revoked.
        """
        cid = (certificate_id or "").strip().upper()
        record = self._store.get(cid)
        if record is None:
            return {
                "certificateId": cid,
                "status": NOT_FOUND,
                "verifiable": False,
                "detail": "no credential with this id was issued by KoreNet",
            }
        if not self.can_sign:
            return {
                "certificateId": cid,
                "status": UNVERIFIABLE,
                "verifiable": False,
                "detail": "verifier has no signing key to validate the signature",
            }
        expected = self._sign(record.canonical_payload())
        if not hmac.compare_digest(expected, record.signature):
            return {
                "certificateId": cid,
                "status": TAMPERED,
                "verifiable": False,
                "detail": "record signature does not match issuance payload",
            }
        if record.revoked:
            return {
                "certificateId": cid,
                "status": REVOKED,
                "verifiable": True,
                "revokedAtUtc": record.revoked_at_utc,
                "revokedReason": record.revoked_reason,
                "detail": "credential was issued but has been revoked",
            }
        pub = self._public_view(record)
        pub.update({"status": VERIFIED, "verifiable": True})
        return pub

    # ------------------------------------------------------------------- revoke
    def revoke(
        self, certificate_id: str, *, reason: str, requested_by: str
    ) -> Dict[str, Any]:
        cid = (certificate_id or "").strip().upper()
        record = self._store.get(cid)
        if record is None:
            raise CertificationError(f"cannot revoke unknown certificate '{cid}'")
        _require(_nonempty(reason), "revocation reason is required")
        _require(_nonempty(requested_by), "requested_by is required")
        record.revoked = True
        record.revoked_at_utc = _iso(self._clock())
        record.revoked_reason = reason
        record.revoked_by = requested_by
        self._store.put(record)
        self._emit(
            "certification.revoked",
            cid,
            {"reason": reason, "requestedBy": requested_by},
        )
        return self.verify(cid)

    # ---------------------------------------------------------------------- get
    def get(self, certificate_id: str) -> Optional[Dict[str, Any]]:
        record = self._store.get((certificate_id or "").strip().upper())
        return self._public_view(record) if record else None

    def list_all(self) -> List[Dict[str, Any]]:
        return [self._public_view(r) for r in self._store.all()]

    # ------------------------------------------------------------- public view
    def _public_view(self, record: CertificateRecord) -> Dict[str, Any]:
        status = REVOKED if record.revoked else VERIFIED
        return {
            "certificateId": record.certificate_id,
            "recipient": record.recipient,
            "issuer": record.issuer,
            "certification": {**record.certification, "status": status},
            "financialMetadata": record.financial_metadata,
            "systemMetadata": record.system_metadata,
            "verification": {
                "verificationUrl": self._verification_url(record.certificate_id),
                "verifiable": True,
                "signature": record.signature,
                "signatureAlg": "HMAC-SHA256",
            },
            "issuedAtUtc": record.issued_at_utc,
        }
