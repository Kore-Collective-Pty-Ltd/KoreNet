"""Sovereign Agent Certification Authority (OmegaPrime W014).

Issues, suspends, revokes and verifies machine-readable certifications for
fleet agents. Certification is an evidence-bound governance act, not a
training completion marker:

- Separation of duties: the certifier can never be the certified agent, and
  an active certification requires an explicit authority reference.
- Evidence-bound: issuance requires a competency score (from the W013
  evaluation engine) plus at least one evidence reference; the score must meet
  the level floor or issuance fails closed.
- Signed: every record carries an HMAC-SHA256 LICK signature over its
  canonical payload so third parties can verify without trusting the store.
- Audited: every state change appends to the record's history.

This authority never executes agent actions and never self-certifies —
consistent with the OMEGAFINAL Certification Authority agent contract.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

_LOG = logging.getLogger("koreacademy.agent_certification")

STORE_FILE = "agent_certifications.json"
SCHEMA = "korenet.agent-certification/v1"

# Level floors on the W013 competency score (0-100).
LEVEL_FLOORS = {
    "FOUNDATION": 50.0,
    "PRACTITIONER": 70.0,
    "MAISTER": 85.0,
}
VALIDITY_DAYS = 365

TERMINAL_STATES = {"REVOKED"}
ALLOWED_TRANSITIONS = {
    "ACTIVE": {"SUSPENDED", "REVOKED", "EXPIRED"},
    "SUSPENDED": {"ACTIVE", "REVOKED", "EXPIRED"},
    "EXPIRED": {"REVOKED"},
    "REVOKED": set(),
}


class CertificationError(Exception):
    """Fail-closed certification policy violation."""

    def __init__(self, code: str, message: str, http_status: int = 422) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in text.lower()).strip("-")


def _canonical(record: Dict[str, Any]) -> bytes:
    payload = {k: v for k, v in record.items() if k != "signature"}
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sign_record(key: bytes, record: Dict[str, Any]) -> str:
    return hmac.new(key, _canonical(record), hashlib.sha256).hexdigest()


def verify_signature(key: bytes, record: Dict[str, Any]) -> bool:
    sig = record.get("signature")
    if not sig:
        return False
    return hmac.compare_digest(sig, sign_record(key, record))


class CertificationStore:
    """JSON-file persistence for certification records (mutable state)."""

    def __init__(self, data_dir: str) -> None:
        self.path = os.path.join(data_dir, STORE_FILE)
        self._lock = threading.Lock()

    def _read(self) -> List[Dict[str, Any]]:
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, list) else []
        except FileNotFoundError:
            return []
        except Exception as exc:
            _LOG.error(
                json.dumps(
                    {
                        "severity": "HIGH",
                        "source": "koreacademy.agent_certification",
                        "message": "certification store unreadable",
                        "path": self.path,
                        "error": str(exc),
                    }
                )
            )
            return []

    def _write(self, records: List[Dict[str, Any]]) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(records, fh, indent=2, sort_keys=True)
        os.replace(tmp, self.path)

    def all(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._read())

    def get(self, cert_id: str) -> Optional[Dict[str, Any]]:
        return next((r for r in self.all() if r.get("certificationId") == cert_id), None)

    def put(self, record: Dict[str, Any]) -> None:
        with self._lock:
            records = self._read()
            for i, existing in enumerate(records):
                if existing.get("certificationId") == record["certificationId"]:
                    records[i] = record
                    self._write(records)
                    return
            records.append(record)
            self._write(records)


class MssqlCertificationStore:
    """Adapter over MssqlLearnerStore cert_* methods (duck-typed)."""

    def __init__(self, learner_store: Any) -> None:
        self._store = learner_store

    def all(self) -> List[Dict[str, Any]]:
        return self._store.cert_all()

    def get(self, cert_id: str) -> Optional[Dict[str, Any]]:
        return self._store.cert_get(cert_id)

    def put(self, record: Dict[str, Any]) -> None:
        self._store.cert_put(record)


class CertificationAuthority:
    """Evidence-bound, signed certification lifecycle for fleet agents."""

    def __init__(self, store: CertificationStore, lick_key: bytes) -> None:
        self._store = store
        self._key = lick_key

    # -- queries ---------------------------------------------------------

    def list(self, agent: Optional[str] = None) -> List[Dict[str, Any]]:
        records = [self._refresh(r) for r in self._store.all()]
        if agent:
            records = [r for r in records if r.get("agent") == agent]
        return sorted(records, key=lambda r: r.get("issuedAt", ""), reverse=True)

    def get(self, cert_id: str) -> Optional[Dict[str, Any]]:
        record = self._store.get(cert_id)
        return self._refresh(record) if record else None

    def for_agent(self, agent: str) -> List[Dict[str, Any]]:
        return self.list(agent=agent)

    # -- lifecycle --------------------------------------------------------

    def issue(
        self,
        *,
        agent: str,
        level: str,
        certifier: str,
        competency_score: Optional[float],
        evidence_refs: List[str],
        authority_reference: str,
        curriculum_version: Optional[str] = None,
    ) -> Dict[str, Any]:
        agent = (agent or "").strip()
        certifier = (certifier or "").strip()
        level = (level or "").strip().upper()
        authority_reference = (authority_reference or "").strip()

        if not agent:
            raise CertificationError("AGENT_REQUIRED", "agent is required")
        if not certifier:
            raise CertificationError(
                "CERTIFIER_REQUIRED", "certifier identity is required"
            )
        if _slug(certifier) == _slug(agent):
            raise CertificationError(
                "SELF_CERTIFICATION",
                "an agent can never certify itself (separation of duties)",
            )
        if level not in LEVEL_FLOORS:
            raise CertificationError(
                "UNKNOWN_LEVEL",
                f"level must be one of {sorted(LEVEL_FLOORS)}",
            )
        if not authority_reference:
            raise CertificationError(
                "AUTHORITY_REF_REQUIRED",
                "an authority reference (e.g. evidence pack URI) is required",
            )
        if not evidence_refs:
            raise CertificationError(
                "EVIDENCE_REQUIRED", "at least one evidence reference is required"
            )
        if competency_score is None:
            raise CertificationError(
                "SCORE_REQUIRED",
                "a W013 competency score is required for issuance",
            )
        try:
            score = float(competency_score)
        except (TypeError, ValueError):
            raise CertificationError(
                "SCORE_INVALID", "competencyScore must be numeric"
            )
        floor = LEVEL_FLOORS[level]
        if score < floor:
            raise CertificationError(
                "BELOW_FLOOR",
                f"competency score {score} below {level} floor {floor}",
            )

        active = [
            r
            for r in self.for_agent(agent)
            if r.get("status") == "ACTIVE" and r.get("level") == level
        ]
        if active:
            raise CertificationError(
                "DUPLICATE_ACTIVE",
                f"agent already holds ACTIVE {level} certification "
                f"{active[0]['certificationId']}",
                http_status=409,
            )

        now = _utcnow()
        cert_id = f"SAC-{_slug(agent).upper()}-{level}-{uuid.uuid4().hex[:8].upper()}"
        record: Dict[str, Any] = {
            "schema": SCHEMA,
            "certificationId": cert_id,
            "agent": agent,
            "level": level,
            "status": "ACTIVE",
            "certifier": certifier,
            "competencyScore": score,
            "levelFloor": floor,
            "evidenceRefs": list(evidence_refs),
            "authorityReference": authority_reference,
            "curriculumVersion": curriculum_version,
            "issuedAt": _iso(now),
            "validUntil": _iso(now + timedelta(days=VALIDITY_DAYS)),
            "history": [
                {
                    "at": _iso(now),
                    "actor": certifier,
                    "action": "ISSUED",
                    "detail": f"{level} certification issued on competency evidence",
                }
            ],
        }
        record["signature"] = sign_record(self._key, record)
        self._store.put(record)
        _LOG.info(
            json.dumps(
                {
                    "severity": "LOW",
                    "source": "koreacademy.agent_certification",
                    "message": "agent certification issued",
                    "certificationId": cert_id,
                    "agent": agent,
                    "level": level,
                    "certifier": certifier,
                }
            )
        )
        return record

    def transition(
        self,
        cert_id: str,
        *,
        to_status: str,
        actor: str,
        reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        to_status = (to_status or "").strip().upper()
        actor = (actor or "").strip()
        if not actor:
            raise CertificationError("ACTOR_REQUIRED", "actor is required")

        record = self._store.get(cert_id)
        if record is None:
            raise CertificationError(
                "NOT_FOUND", f"certification {cert_id} not found", http_status=404
            )
        record = self._refresh(dict(record))

        current = record["status"]
        if to_status == current:
            raise CertificationError(
                "NOOP_TRANSITION", f"certification already {current}", http_status=409
            )
        if to_status not in ALLOWED_TRANSITIONS.get(current, set()):
            raise CertificationError(
                "ILLEGAL_TRANSITION",
                f"{current} -> {to_status} is not allowed",
                http_status=409,
            )
        if current in TERMINAL_STATES:
            raise CertificationError(
                "TERMINAL_STATE",
                f"certification is {current} (terminal)",
                http_status=409,
            )

        now = _utcnow()
        record["status"] = to_status
        record["history"].append(
            {
                "at": _iso(now),
                "actor": actor,
                "action": to_status,
                "detail": reason or "",
            }
        )
        record.pop("signature", None)
        record["signature"] = sign_record(self._key, record)
        self._store.put(record)
        return record

    # -- internals ---------------------------------------------------------

    def _refresh(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """Lazily expire records past validUntil; persist the transition."""
        if record.get("status") in ("ACTIVE", "SUSPENDED"):
            valid_until = record.get("validUntil")
            if valid_until:
                try:
                    expiry = datetime.fromisoformat(valid_until)
                except ValueError:
                    expiry = None
                if expiry and expiry.tzinfo is None:
                    expiry = expiry.replace(tzinfo=timezone.utc)
                if expiry and expiry < _utcnow():
                    record["status"] = "EXPIRED"
                    record.setdefault("history", []).append(
                        {
                            "at": _iso(_utcnow()),
                            "actor": "system",
                            "action": "EXPIRED",
                            "detail": "validity window elapsed",
                        }
                    )
                    record.pop("signature", None)
                    record["signature"] = sign_record(self._key, record)
                    self._store.put(record)
        record["signatureValid"] = verify_signature(self._key, record)
        return record
