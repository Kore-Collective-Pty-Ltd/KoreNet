"""Credential verification, Open Badges assertions and the Kore Skills Passport.

Verification never exposes learner PII: the public view returns only the
credential identity, course, level, issue / expiry state and the LICK proof
validity.  LICK stamps are recomputed with the same formula used by the
portal (``credential_id|email|course_id|score`` under HMAC-SHA256).
"""

from __future__ import annotations

import hashlib
import hmac
import json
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


# --------------------------------------------------------------------------- #
# Kore Skills Passport v2                                                       #
# --------------------------------------------------------------------------- #
PASSPORT_VERSION = "2.0"


def _holder_did(email: str) -> str:
    return "did:kore:learner:" + hashlib.sha256(email.encode("utf-8")).hexdigest()[:24]


def _passport_id(email: str) -> str:
    return (
        "KSP-"
        + hashlib.sha256(f"passport|{email}".encode("utf-8")).hexdigest()[:16].upper()
    )


def _canonical(obj) -> bytes:
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def passport_signature(key: bytes, public_view: Dict) -> str:
    body = {
        k: v
        for k, v in public_view.items()
        if k not in ("signature", "signature_valid")
    }
    return hmac.new(key, _canonical(body), hashlib.sha256).hexdigest()


def build_skills_passport(
    email: str,
    records: Iterable[Dict],
    *,
    courses_by_code: Dict[str, Dict],
    cert_graph: Dict,
    key: bytes,
    vivas: Iterable[Dict] = (),
    proctor_sessions: Iterable[Dict] = (),
    now: Optional[datetime] = None,
) -> Dict:
    """Competency transcript + certification eligibility + signed public view.

    * Each competency carries the highest level at which it was demonstrated
      (from the course that issued the credential), its best score and the
      credential IDs that evidence it.
    * Certification progress is computed against the frozen curriculum and
      the prerequisite graph, so ``eligible`` means "all prerequisite
      certifications complete and at least one course remaining".
    * The ``public`` block contains no e-mail or display name and is what the
      verification endpoint serves; ``signature`` is HMAC-SHA256 over it.
    """
    now = now or datetime.now(timezone.utc)
    records = list(records)
    cert_nodes = {n["code"]: n for n in cert_graph.get("nodes", [])}
    prereqs: Dict[str, List[str]] = {}
    for e in cert_graph.get("edges", []):
        if e.get("kind") == "prerequisite":
            prereqs.setdefault(e["to"], []).append(e["from"])

    credentials_out: List[Dict] = []
    competencies: Dict[str, Dict] = {}
    earned_courses: Dict[str, Dict] = {}
    for rec in records:
        course = courses_by_code.get(rec["course_id"])
        level = int(course["level"]) if course else None
        status = renewal_status(rec, level, now=now)
        verified = verify_credential(rec, key, course_level=level)
        entry = {
            "credential_id": rec["credential_id"],
            "course_id": rec["course_id"],
            "title": rec.get("title"),
            "school": course["school"] if course else None,
            "level": level,
            "score": rec.get("score"),
            "issued": status.get("issued"),
            "expires": status.get("expires"),
            "status": status["status"],
            "lick_valid": verified["lick_valid"],
            "anchor": (rec.get("anchor") or {}).get("ull_ref"),
        }
        credentials_out.append(entry)
        if verified["lick_valid"] and status["status"] in ("active", "renewal-due"):
            earned_courses[rec["course_id"]] = rec
            for comp in (course or {}).get("competency_outcomes", []):
                slot = competencies.setdefault(
                    comp,
                    {"level": 0, "level_name": None, "best_score": 0, "evidence": []},
                )
                if level is not None and level > slot["level"]:
                    slot["level"] = level
                    slot["level_name"] = LEVEL_BY_NUM[level]["name"]
                slot["best_score"] = max(
                    slot["best_score"], int(rec.get("score", 0) or 0)
                )
                slot["evidence"].append(rec["credential_id"])

    viva_passed = {v["target"] for v in vivas if v.get("status") == "passed"}
    certifications: Dict[str, Dict] = {}
    for code, node in cert_nodes.items():
        courses = [
            c
            for c in courses_by_code.values()
            if code in c.get("associated_certifications", [])
            and c.get("course_type") != "awareness"
        ]
        done = [c["course_code"] for c in courses if c["course_code"] in earned_courses]
        reqs = prereqs.get(code, [])
        complete_reqs = (
            all(certifications.get(r, {}).get("complete") for r in reqs)
            if reqs
            else True
        )
        needs_viva = bool(node.get("practical")) and node.get("level", 0) >= 4
        complete = (
            bool(courses)
            and len(done) == len(courses)
            and complete_reqs
            and (not needs_viva or code in viva_passed)
        )
        certifications[code] = {
            "name": node["name"],
            "family": node["family"],
            "level": node["level"],
            "courses_total": len(courses),
            "courses_earned": len(done),
            "prerequisites": reqs,
            "prerequisites_met": complete_reqs,
            "viva_required": needs_viva,
            "viva_passed": code in viva_passed if needs_viva else None,
            "complete": complete,
            "eligible": complete_reqs and not complete,
            "percent": round(100 * len(done) / len(courses)) if courses else 0,
        }
    # Graph is topologically ordered by level in certification_graph(); one
    # more pass resolves prerequisites that appeared later in iteration order.
    for code, cert in certifications.items():
        reqs = cert["prerequisites"]
        cert["prerequisites_met"] = (
            all(certifications[r]["complete"] for r in reqs if r in certifications)
            if reqs
            else True
        )
        cert["eligible"] = cert["prerequisites_met"] and not cert["complete"]

    next_recommended = sorted(
        (
            c
            for c, v in certifications.items()
            if v["eligible"] and v["courses_earned"] > 0
        ),
        key=lambda c: (-certifications[c]["percent"], certifications[c]["level"], c),
    )[:5]
    if not next_recommended:
        next_recommended = sorted(
            (c for c, v in certifications.items() if v["eligible"]),
            key=lambda c: (certifications[c]["level"], c),
        )[:5]

    renewals_due = [
        e["credential_id"]
        for e in credentials_out
        if e["status"] in ("renewal-due", "expired")
    ]
    integrity = [
        s for s in proctor_sessions if s.get("status") in ("closed", "reviewed")
    ]
    public = {
        "passport_id": _passport_id(email),
        "version": PASSPORT_VERSION,
        "holder": _holder_did(email),
        "issuer": ISSUER,
        "generated_at": now.isoformat(),
        "competencies": dict(sorted(competencies.items())),
        "certifications_complete": sorted(
            c for c, v in certifications.items() if v["complete"]
        ),
        "certifications_in_progress": {
            c: v["percent"]
            for c, v in sorted(certifications.items())
            if 0 < v["percent"] < 100
        },
        "credentials": [
            {
                k: e[k]
                for k in (
                    "credential_id",
                    "course_id",
                    "level",
                    "status",
                    "lick_valid",
                    "anchor",
                )
            }
            for e in credentials_out
        ],
        "assessment_evidence": {
            "vivas_passed": sorted(viva_passed),
            "proctored_sessions": len(integrity),
            "proctored_clear": sum(1 for s in integrity if s.get("verdict") == "clear"),
        },
        "verification_url": f"{ISSUER['id']}/verify/passport/{_passport_id(email)}",
    }
    public["signature"] = passport_signature(key, public)
    return {
        **public,
        "credentials": credentials_out,
        "certifications": certifications,
        "next_recommended": next_recommended,
        "renewals_due": renewals_due,
        "badges": [
            f"{ISSUER['id']}/api/academy/badges/{e['credential_id']}"
            for e in credentials_out
            if e["lick_valid"]
        ],
        "public": public,
    }


def verify_passport(snapshot: Optional[Dict], key: bytes) -> Dict:
    """Public, PII-free verification of a stored passport snapshot."""
    if not snapshot or "public" not in snapshot:
        return {"valid": False, "reason": "passport not found"}
    public = dict(snapshot["public"])
    expected = passport_signature(key, public)
    ok = hmac.compare_digest(expected, public.get("signature", ""))
    public["signature_valid"] = ok
    public["valid"] = ok
    return public
