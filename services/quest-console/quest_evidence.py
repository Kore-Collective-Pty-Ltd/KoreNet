"""Q.U.E.S.T. evidence register: intake, two-person review and claim resolution.

A claim in the spec can only be VERIFIED by an APPROVED record in
``config/quest/evidence-register.yaml``. Records hold a document hash and
metadata, never the document. Pure file/validation logic: no network, no
financial state.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional

import yaml

DEFAULT_REGISTER_PATH = (
    Path(__file__).resolve().parents[2] / "config" / "quest" / "evidence-register.yaml"
)

REQUIRED_APPROVALS = 2
DECISIONS = {"APPROVED", "REJECTED"}
DOC_TYPES_BY_CLAIM_PREFIX = {
    "liquidity.": {
        "AUDITOR_ATTESTATION",
        "CUSTODIAN_STATEMENT",
        "BANK_STATEMENT",
        "ONCHAIN_PROOF_OF_RESERVES",
    },
    "insurance.": {"POLICY_SCHEDULE", "BROKER_SLIP", "CERTIFICATE_OF_INSURANCE"},
    "deployment.": {
        "SIGNED_AGREEMENT",
        "ONBOARDING_CONFIRMATION",
        "ISSUED_CREDENTIALS_LETTER",
    },
}
SELF_ISSUER_PATTERN = re.compile(r"^\s*(kore|livinci|general\s+benjii|benjii)", re.I)
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
ID_RE = re.compile(r"^EV-[0-9A-F]{12}$")
RECORD_FIELDS = (
    "claim_key",
    "doc_type",
    "issuer",
    "document_sha256",
    "document_ref",
    "issued_on",
    "submitted_by",
)


class EvidenceError(Exception):
    """Raised when the register cannot be loaded or a command is invalid."""


def allowed_doc_types(claim_key: str) -> set:
    for prefix, types in DOC_TYPES_BY_CLAIM_PREFIX.items():
        if claim_key.startswith(prefix):
            return types
    return set()


def record_id(claim_key: str, sha256: str) -> str:
    digest = hashlib.sha256(f"{claim_key}|{sha256}".encode()).hexdigest()
    return f"EV-{digest[:12].upper()}"


def _as_date(value: Any) -> Optional[date]:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


@dataclass
class RegisterReport:
    errors: List[str] = field(default_factory=list)
    records: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def approved_ids_by_claim(self) -> Dict[str, set]:
        out: Dict[str, set] = {}
        for r in self.records:
            if r["state"] == "APPROVED":
                out.setdefault(r["claimKey"], set()).add(r["id"])
        return out

    def to_dict(self) -> Dict[str, Any]:
        return {"ok": self.ok, "errors": list(self.errors), "records": self.records}


def load_register(path: Optional[os.PathLike] = None) -> Dict[str, Any]:
    p = Path(path or os.getenv("QUEST_EVIDENCE_PATH") or DEFAULT_REGISTER_PATH)
    try:
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise EvidenceError(f"cannot load evidence register {p}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("evidence"), list):
        raise EvidenceError(
            f"evidence register {p} must be a mapping with an 'evidence' list"
        )
    return data


def record_problems(rec: Mapping[str, Any]) -> List[str]:
    """Static problems with one record (independent of reviews and today's date)."""
    problems = []
    for f in RECORD_FIELDS:
        if not str(rec.get(f) or "").strip():
            problems.append(f"missing {f}")
    claim = str(rec.get("claim_key") or "")
    types = allowed_doc_types(claim)
    if claim and not types:
        problems.append(f"unknown claim_key {claim}")
    elif rec.get("doc_type") and rec["doc_type"] not in types:
        problems.append(
            f"doc_type {rec['doc_type']} not accepted for {claim}; use one of {sorted(types)}"
        )
    if rec.get("issuer") and SELF_ISSUER_PATTERN.match(str(rec["issuer"])):
        problems.append(
            "issuer must be an independent third party, not a Kore/Livinci/Benjii entity"
        )
    sha = str(rec.get("document_sha256") or "")
    if sha and not SHA256_RE.match(sha):
        problems.append("document_sha256 must be 64 lowercase hex characters")
    try:
        issued = _as_date(rec.get("issued_on"))
        expires = _as_date(rec.get("expires_on"))
        if issued and expires and expires <= issued:
            problems.append("expires_on must be after issued_on")
    except ValueError:
        problems.append("issued_on/expires_on must be ISO dates (YYYY-MM-DD)")
    return problems


def record_state(rec: Mapping[str, Any], today: date) -> str:
    reviews = rec.get("reviews") or []
    if any(isinstance(r, Mapping) and r.get("decision") == "REJECTED" for r in reviews):
        return "REJECTED"
    try:
        expires = _as_date(rec.get("expires_on"))
    except ValueError:
        expires = None
    if expires and expires < today:
        return "EXPIRED"
    approvers = {
        str(r.get("reviewer")).strip().lower()
        for r in reviews
        if isinstance(r, Mapping)
        and r.get("decision") == "APPROVED"
        and r.get("reviewer")
    }
    approvers.discard(str(rec.get("submitted_by") or "").strip().lower())
    return "APPROVED" if len(approvers) >= REQUIRED_APPROVALS else "PENDING_REVIEW"


def validate_register(
    register: Mapping[str, Any], *, today: Optional[date] = None
) -> RegisterReport:
    today = today or datetime.now(timezone.utc).date()
    report = RegisterReport()
    seen = set()
    for i, rec in enumerate(register.get("evidence") or []):
        if not isinstance(rec, Mapping):
            report.errors.append(f"evidence[{i}]: must be a mapping")
            continue
        rid = str(rec.get("id") or "")
        label = rid or f"evidence[{i}]"
        problems = record_problems(rec)
        if not ID_RE.match(rid):
            problems.append("id must look like EV-XXXXXXXXXXXX")
        elif (
            rec.get("claim_key")
            and rec.get("document_sha256")
            and rid != record_id(str(rec["claim_key"]), str(rec["document_sha256"]))
        ):
            problems.append("id does not match claim_key + document_sha256")
        if rid in seen:
            problems.append("duplicate id")
        seen.add(rid)
        reviewers = []
        submitter = str(rec.get("submitted_by") or "").strip().lower()
        for j, rv in enumerate(rec.get("reviews") or []):
            if (
                not isinstance(rv, Mapping)
                or rv.get("decision") not in DECISIONS
                or not rv.get("reviewer")
            ):
                problems.append(
                    f"reviews[{j}] needs reviewer and decision in {sorted(DECISIONS)}"
                )
                continue
            who = str(rv["reviewer"]).strip().lower()
            if who == submitter:
                problems.append(f"reviews[{j}]: submitter cannot review own evidence")
            if who in reviewers:
                problems.append(f"reviews[{j}]: {rv['reviewer']} already reviewed")
            reviewers.append(who)
        state = "INVALID" if problems else record_state(rec, today)
        report.errors.extend(f"{label}: {p}" for p in problems)
        report.records.append(
            {
                "id": rid,
                "claimKey": rec.get("claim_key"),
                "docType": rec.get("doc_type"),
                "issuer": rec.get("issuer"),
                "documentSha256": rec.get("document_sha256"),
                "issuedOn": str(rec.get("issued_on") or "") or None,
                "expiresOn": str(rec.get("expires_on") or "") or None,
                "submittedBy": rec.get("submitted_by"),
                "approvals": sum(
                    1
                    for rv in rec.get("reviews") or []
                    if isinstance(rv, Mapping) and rv.get("decision") == "APPROVED"
                ),
                "requiredApprovals": REQUIRED_APPROVALS,
                "state": state,
                "problems": problems,
            }
        )
    return report


def build_record(
    *,
    claim_key: str,
    doc_type: str,
    issuer: str,
    document_sha256: str,
    document_ref: str,
    issued_on: str,
    submitted_by: str,
    expires_on: Optional[str] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    sha = document_sha256.strip().lower()
    rec: Dict[str, Any] = {
        "id": record_id(claim_key, sha),
        "claim_key": claim_key,
        "doc_type": doc_type,
        "issuer": issuer.strip(),
        "document_sha256": sha,
        "document_ref": document_ref.strip(),
        "issued_on": issued_on,
        "expires_on": expires_on or None,
        "submitted_by": submitted_by.strip(),
        "submitted_at": (now or datetime.now(timezone.utc)).isoformat(),
        "reviews": [],
    }
    problems = record_problems(rec)
    if problems:
        raise EvidenceError("; ".join(problems))
    return rec


def submit(register: Dict[str, Any], rec: Dict[str, Any]) -> Dict[str, Any]:
    """Add rec to the register. Idempotent on (claim_key, document_sha256)."""
    for existing in register["evidence"]:
        if isinstance(existing, Mapping) and existing.get("id") == rec["id"]:
            return existing
    register["evidence"].append(rec)
    return rec


def review(
    register: Dict[str, Any],
    evidence_id: str,
    *,
    reviewer: str,
    decision: str,
    note: str = "",
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    if decision not in DECISIONS:
        raise EvidenceError(f"decision must be one of {sorted(DECISIONS)}")
    if not note.strip():
        raise EvidenceError(
            "a review note is required (what was checked against the document)"
        )
    rec = next(
        (
            r
            for r in register["evidence"]
            if isinstance(r, Mapping) and r.get("id") == evidence_id
        ),
        None,
    )
    if rec is None:
        raise EvidenceError(f"no evidence record {evidence_id}")
    who = reviewer.strip()
    if who.lower() == str(rec.get("submitted_by") or "").strip().lower():
        raise EvidenceError("submitter cannot review own evidence")
    reviews = rec.setdefault("reviews", [])
    for rv in reviews:
        if str(rv.get("reviewer", "")).strip().lower() == who.lower():
            if rv.get("decision") == decision:
                return rec
            raise EvidenceError(
                f"{who} already reviewed {evidence_id} as {rv.get('decision')}"
            )
    reviews.append(
        {
            "reviewer": who,
            "decision": decision,
            "note": note.strip(),
            "at": (now or datetime.now(timezone.utc)).isoformat(),
        }
    )
    return rec


def sha256_file(path: os.PathLike) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def save_register(register: Mapping[str, Any], path: os.PathLike) -> None:
    p = Path(path)
    header = []
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.startswith("#"):
                break
            header.append(line)
    body = yaml.safe_dump(dict(register), sort_keys=False, allow_unicode=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(
        ("\n".join(header) + "\n" if header else "") + body, encoding="utf-8"
    )
    tmp.replace(p)


def _emit(event_type: str, payload: Dict[str, Any], *, error: bool = False) -> None:
    shared = os.path.join(os.path.dirname(__file__), "..", "shared")
    if shared not in sys.path:
        sys.path.insert(0, shared)
    from benjii_eventbus import TOPICS, build_event_bus
    from benjii_runtime_domain import EventEnvelope

    topic = TOPICS["infrastructure_errors" if error else "infrastructure_status"]
    env = EventEnvelope.create(
        topic,
        event_type,
        payload,
        correlation_id=os.getenv("CORRELATION_ID"),
        source="quest-evidence-cli",
        severity="WARNING" if error else "INFO",
    )
    build_event_bus().publish(env)
    print(
        json.dumps({"eventType": event_type, "correlationId": env.correlation_id}),
        file=sys.stderr,
    )


def main(argv: Optional[Iterable[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--register",
        default=os.getenv("QUEST_EVIDENCE_PATH") or str(DEFAULT_REGISTER_PATH),
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("submit", help="hash a document and add a PENDING_REVIEW record")
    s.add_argument("--claim", required=True)
    s.add_argument("--doc-type", required=True)
    s.add_argument("--issuer", required=True)
    s.add_argument(
        "--file", required=True, help="local document; only its SHA-256 is stored"
    )
    s.add_argument(
        "--document-ref", required=True, help="where reviewers can find the original"
    )
    s.add_argument("--issued-on", required=True)
    s.add_argument("--expires-on")
    s.add_argument("--submitted-by", required=True)
    r = sub.add_parser("review", help="record an APPROVED/REJECTED review")
    r.add_argument("--id", required=True)
    r.add_argument("--reviewer", required=True)
    r.add_argument("--decision", required=True, choices=sorted(DECISIONS))
    r.add_argument("--note", required=True)
    r.add_argument(
        "--file", help="re-hash the document to confirm it matches the record"
    )
    sub.add_parser("status", help="print register validation report")
    args = ap.parse_args(list(argv) if argv is not None else None)

    try:
        register = load_register(args.register)
        if args.cmd == "submit":
            rec = build_record(
                claim_key=args.claim,
                doc_type=args.doc_type,
                issuer=args.issuer,
                document_sha256=sha256_file(args.file),
                document_ref=args.document_ref,
                issued_on=args.issued_on,
                expires_on=args.expires_on,
                submitted_by=args.submitted_by,
            )
            rec = submit(register, rec)
            save_register(register, args.register)
            _emit(
                "quest.evidence.submitted",
                {"id": rec["id"], "claimKey": rec["claim_key"]},
            )
            print(rec["id"])
        elif args.cmd == "review":
            if args.file:
                rec = next(
                    (x for x in register["evidence"] if x.get("id") == args.id), {}
                )
                if rec and sha256_file(args.file) != rec.get("document_sha256"):
                    raise EvidenceError(
                        "document hash does not match the record; review refused"
                    )
            rec = review(
                register,
                args.id,
                reviewer=args.reviewer,
                decision=args.decision,
                note=args.note,
            )
            save_register(register, args.register)
            state = record_state(rec, datetime.now(timezone.utc).date())
            _emit(
                "quest.evidence.reviewed",
                {"id": args.id, "decision": args.decision, "state": state},
            )
            print(state)
        else:
            report = validate_register(register)
            print(json.dumps(report.to_dict(), indent=2, default=str))
            return 0 if report.ok else 1
    except (EvidenceError, OSError) as exc:
        _emit(
            "quest.evidence.rejected", {"cmd": args.cmd, "error": str(exc)}, error=True
        )
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
