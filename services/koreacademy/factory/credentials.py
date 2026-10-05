"""Credential verification, Open Badges assertions and the Kore Skills Passport.

Verification never exposes learner PII: the public view returns only the
credential identity, course, level, issue / expiry state and the LICK proof
validity.  LICK stamps are recomputed with the same formula used by the
portal (``credential_id|email|course_id|score`` under HMAC-SHA256).
"""

from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from typing import Dict, Iterable, List, Optional

from .schools import CERT_BY_CODE, LEVEL_BY_NUM

ISSUER = {
    "id": "https://academy.korenet.cloud",
    "name": "Kore Academy",
    "type": "Profile",
}
BADGE_CONTEXT = [
    "https://www.w3.org/ns/credentials/v2",
    "https://purl.imsglobal.org/spec/ob/v3p0/context-3.0.3.json",
]


def compute_lick(
    key: bytes, credential_id: str, email: str, course_id: str, score: int
) -> str:
    return hmac.new(
        key,
        f"{credential_id}|{email}|{course_id}|{score}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _parse_issued(value: str) -> Optional[datetime]:
    for fmt in ("%Y-%m-%d %H:%M UTC", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S.%f%z"):
        try:
            dt = datetime.strptime(value, fmt)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            continue
    try:
        dt = datetime.fromisoformat(value)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _validity_months(record: Dict, course_level: Optional[int]) -> Optional[int]:
    if course_level is not None and course_level in LEVEL_BY_NUM:
        return LEVEL_BY_NUM[course_level]["validity_months"]
    return 36


def renewal_status(
    record: Dict, course_level: Optional[int] = None, now: Optional[datetime] = None
) -> Dict:
    now = now or datetime.now(timezone.utc)
    issued = _parse_issued(record.get("issued", ""))
    months = _validity_months(record, course_level)
    if issued is None:
        return {"status": "unknown", "issued": record.get("issued"), "expires": None}
    if months is None:
        return {
            "status": "active",
            "issued": issued.isoformat(),
            "expires": None,
            "renewal_required": False,
        }
    expires = issued + timedelta(days=30 * months)
    if now > expires:
        status = "expired"
    elif now > expires - timedelta(days=90):
        status = "renewal-due"
    else:
        status = "active"
    return {
        "status": status,
        "issued": issued.isoformat(),
        "expires": expires.isoformat(),
        "renewal_required": status != "active",
        "cpd_window_days": 90,
    }


def verify_credential(
    record: Optional[Dict], key: bytes, *, course_level: Optional[int] = None
) -> Dict:
    """Public verification view (no PII)."""
    if not record:
        return {"valid": False, "reason": "credential not found"}
    expected = compute_lick(
        key,
        record["credential_id"],
        record.get("email", ""),
        record["course_id"],
        int(record.get("score", 0)),
    )
    lick_ok = hmac.compare_digest(expected, record.get("lick", ""))
    renewal = renewal_status(record, course_level)
    return {
        "valid": bool(lick_ok) and renewal["status"] in ("active", "renewal-due"),
        "lick_valid": bool(lick_ok),
        "credential_id": record["credential_id"],
        "credential": record.get("credential"),
        "course_id": record["course_id"],
        "title": record.get("title"),
        "track": record.get("track_name"),
        "issued": renewal.get("issued"),
        "expires": renewal.get("expires"),
        "status": renewal["status"],
        "anchor": record.get("anchor"),
        "issuer": ISSUER["name"],
        "verification_url": f"{ISSUER['id']}/verify/{record['credential_id']}",
    }


def open_badge_assertion(
    record: Dict,
    *,
    competencies: Iterable[str] = (),
    course_level: Optional[int] = None,
    holder_did: Optional[str] = None,
) -> Dict:
    """Open Badges 3.0-shaped assertion. The holder is referenced by an opaque
    identifier, never by e-mail."""
    holder = holder_did or (
        "did:kore:learner:"
        + hashlib.sha256(record.get("email", "").encode("utf-8")).hexdigest()[:24]
    )
    renewal = renewal_status(record, course_level)
    return {
        "@context": BADGE_CONTEXT,
        "id": f"{ISSUER['id']}/api/academy/badges/{record['credential_id']}",
        "type": ["VerifiableCredential", "OpenBadgeCredential"],
        "issuer": ISSUER,
        "validFrom": renewal.get("issued"),
        "validUntil": renewal.get("expires"),
        "credentialSubject": {
            "id": holder,
            "type": ["AchievementSubject"],
            "achievement": {
                "id": f"{ISSUER['id']}/course/{record['course_id']}",
                "type": ["Achievement"],
                "name": record.get("credential"),
                "description": record.get("title"),
                "criteria": {
                    "narrative": f"Passed the graded examination for {record.get('title')} with score {record.get('score')}."
                },
                "alignment": [
                    {
                        "type": ["Alignment"],
                        "targetName": c,
                        "targetFramework": "Kore Academy Competency Matrix",
                    }
                    for c in competencies
                ],
            },
            "result": [{"type": ["Result"], "value": str(record.get("score"))}],
        },
        "proof": {
            "type": "KoreLICK-HMAC-SHA256",
            "proofValue": record.get("lick"),
            "anchor": record.get("anchor"),
        },
        "stackable_toward": _stackable(record),
    }


def _stackable(record: Dict) -> List[str]:
    """Certifications a credential can stack toward, by school membership of
    its course when that mapping is available on the record."""
    certs = record.get("certifications") or []
    return [c for c in certs if c in CERT_BY_CODE]


def skills_passport(
    email: str,
    records: Iterable[Dict],
    *,
    competency_lookup: Optional[Dict[str, List[str]]] = None,
    key: Optional[bytes] = None,
) -> Dict:
    """Aggregate a learner's credentials into a competency transcript."""
    competency_lookup = competency_lookup or {}
    entries = []
    competencies: Dict[str, int] = {}
    certs: Dict[str, int] = {}
    for rec in records:
        comps = competency_lookup.get(rec["course_id"], [])
        for c in comps:
            competencies[c] = max(competencies.get(c, 0), int(rec.get("score", 0)))
        for cert in rec.get("certifications") or []:
            certs[cert] = certs.get(cert, 0) + 1
        verified = verify_credential(rec, key) if key else {"valid": None}
        entries.append(
            {
                "credential_id": rec["credential_id"],
                "course_id": rec["course_id"],
                "title": rec.get("title"),
                "score": rec.get("score"),
                "issued": rec.get("issued"),
                "status": renewal_status(rec)["status"],
                "verified": verified.get("valid"),
                "competencies": comps,
            }
        )
    holder = (
        "did:kore:learner:" + hashlib.sha256(email.encode("utf-8")).hexdigest()[:24]
    )
    return {
        "passport_id": "KSP-"
        + hashlib.sha256(f"passport|{email}".encode("utf-8")).hexdigest()[:16].upper(),
        "holder": holder,
        "issuer": ISSUER["name"],
        "credentials": sorted(entries, key=lambda e: e["issued"] or ""),
        "competencies": dict(sorted(competencies.items())),
        "certification_progress": dict(sorted(certs.items())),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
