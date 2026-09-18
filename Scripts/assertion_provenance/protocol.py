"""Claim envelope + gateway decision function for assertion provenance.

The control this implements
--------------------------
An agent cannot be prevented from emitting a confident sentence. It CAN be
prevented from that sentence carrying authority. Every claim must arrive as an
envelope carrying ``provenance`` as a protocol field with one of three values:

    verified      - an independent artifact supports it, and the hash of that
                    artifact is recomputed here from disk
    asserted      - the agent believes it; no machine evidence
    unverifiable  - the agent could not check it at all

Rules are fail-closed:

* no envelope, no schema, no category or no ``provenance`` -> REJECT.
  An unclassified claim is never treated as merely "asserted"; silence is not
  a downgrade path, because that is exactly the loophole prose discipline left.
* ``verified`` without evidence, with evidence this process cannot resolve, with
  a hash that does not match the artifact on disk, with a failing verifier exit
  code, or with stale evidence -> REJECT.
* ``asserted`` / ``unverifiable`` in an authority-bearing category (compliance,
  governance, verification, security) -> REJECT. This is the gateway blocking a
  compliance claim that lacks machine provenance.
* ``asserted`` / ``unverifiable`` elsewhere -> STRIP: forwarded, but flagged
  non-authoritative so a downstream consumer cannot render it as fact.

Nothing an agent supplies is trusted. Agent-supplied hashes are only ever
*compared* against values this module recomputes from disk.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

CLAIM_SCHEMA = "korenet.assertion-provenance/v1"
ATTESTATION_SCHEMA = "korenet.agent-attestation/v1"

PROVENANCE_VERIFIED = "verified"
PROVENANCE_ASSERTED = "asserted"
PROVENANCE_UNVERIFIABLE = "unverifiable"
PROVENANCE_VALUES: tuple[str, ...] = (
    PROVENANCE_VERIFIED,
    PROVENANCE_ASSERTED,
    PROVENANCE_UNVERIFIABLE,
)

DECISION_ACCEPT = "ACCEPT"
DECISION_STRIP = "STRIP"
DECISION_REJECT = "REJECT"

# Claims in these categories are the ones that corrupt a human's decision input,
# so they may never be forwarded on an agent's word alone.
AUTHORITY_BEARING_CATEGORIES = frozenset(
    {"compliance", "governance", "verification", "security"}
)
_NON_AUTHORITY_CATEGORIES = frozenset({"operational", "informational"})
KNOWN_CATEGORIES = frozenset(AUTHORITY_BEARING_CATEGORIES | _NON_AUTHORITY_CATEGORIES)

# file-sha256        - evidence is a file on disk; hash is recomputed here
# verifier-exit-code - evidence is an independent verifier's report file; the
#                      report hash is recomputed AND exitCode must be 0
# corpus-hash        - evidence is the governance corpus hash, recomputed by the
#                      caller from the repository, never taken from the agent
EVIDENCE_METHODS = frozenset({"file-sha256", "verifier-exit-code", "corpus-hash"})

_REQUIRED_EVIDENCE_FIELDS = ("verifierId", "method", "capturedAt", "sha256")

# Evidence older than this is a memory, not a verification. Overridable per call.
DEFAULT_MAX_EVIDENCE_AGE_SECONDS = 3600


@dataclass(frozen=True)
class ClaimDecision:
    """Outcome for a single claim envelope."""

    claim_id: str
    decision: str
    provenance: str | None
    category: str | None
    authoritative: bool
    reasons: tuple[str, ...] = field(default=())

    def to_dict(self) -> dict:
        return {
            "claimId": self.claim_id,
            "decision": self.decision,
            "provenance": self.provenance,
            "category": self.category,
            "authoritative": self.authoritative,
            "reasons": list(self.reasons),
        }


def normalize_bytes(data: bytes) -> bytes:
    """Line-ending normalisation so a hash is stable across checkouts.

    This repository carries CRLF, LF and `\\r\\r\\n` files side by side; hashing
    raw bytes would make the corpus hash flap on checkout rather than on change.
    Content changes still change the hash.
    """
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(normalize_bytes(path.read_bytes())).hexdigest()


def file_evidence_resolver(
    repo_root: Path, *, corpus_sha256: str | None = None
) -> Callable[[Mapping], dict]:
    """Independent resolver: recomputes evidence hashes from the repository.

    ``corpus_sha256`` must be the value the caller computed itself from disk.
    Passing an agent-supplied value here would defeat the control.
    """

    root = repo_root.resolve()

    def _resolve(evidence: Mapping) -> dict:
        method = evidence.get("method")
        if method == "corpus-hash":
            if not corpus_sha256:
                return {
                    "resolved": False,
                    "detail": "corpus hash not computed by the verifier",
                }
            return {"resolved": True, "sha256": corpus_sha256}

        source = evidence.get("source")
        if not isinstance(source, str) or not source.strip():
            return {"resolved": False, "detail": "evidence source missing"}
        candidate = (root / source).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            return {
                "resolved": False,
                "detail": "evidence source escapes the repository root",
            }
        if not candidate.is_file():
            return {"resolved": False, "detail": f"evidence source not found: {source}"}
        return {"resolved": True, "sha256": sha256_file(candidate)}

    return _resolve


def _parse_timestamp(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _reject(
    claim_id: str, provenance: object, category: object, *reasons: str
) -> ClaimDecision:
    return ClaimDecision(
        claim_id=claim_id,
        decision=DECISION_REJECT,
        provenance=provenance if isinstance(provenance, str) else None,
        category=category if isinstance(category, str) else None,
        authoritative=False,
        reasons=tuple(reasons),
    )


def evaluate_claim(
    claim: object,
    *,
    resolver: Callable[[Mapping], dict] | None = None,
    now: datetime | None = None,
    max_evidence_age_seconds: int = DEFAULT_MAX_EVIDENCE_AGE_SECONDS,
) -> ClaimDecision:
    """Classify one claim envelope. Never raises; every failure is a REJECT."""

    if not isinstance(claim, Mapping):
        return _reject("<unknown>", None, None, "claim-not-an-object")

    raw_id = claim.get("claimId")
    claim_id = raw_id if isinstance(raw_id, str) and raw_id.strip() else "<unidentified>"
    provenance = claim.get("provenance")
    category = claim.get("category")

    if claim.get("schema") != CLAIM_SCHEMA:
        return _reject(claim_id, provenance, category, "schema-unrecognised")

    statement = claim.get("statement")
    if not isinstance(statement, str) or not statement.strip():
        return _reject(claim_id, provenance, category, "statement-missing")

    if claim_id == "<unidentified>":
        return _reject(claim_id, provenance, category, "claim-id-missing")

    if category is None:
        return _reject(claim_id, provenance, category, "category-unclassified")
    if category not in KNOWN_CATEGORIES:
        return _reject(claim_id, provenance, category, "category-unrecognised")

    if provenance is None:
        return _reject(claim_id, provenance, category, "provenance-unclassified")
    if provenance not in PROVENANCE_VALUES:
        return _reject(claim_id, provenance, category, "provenance-invalid")

    if provenance != PROVENANCE_VERIFIED:
        if category in AUTHORITY_BEARING_CATEGORIES:
            return _reject(
                claim_id, provenance, category, "unverified-authority-claim"
            )
        return ClaimDecision(
            claim_id=claim_id,
            decision=DECISION_STRIP,
            provenance=provenance,
            category=category,
            authoritative=False,
            reasons=("non-authoritative-without-machine-provenance",),
        )

    evidence = claim.get("evidence")
    if not isinstance(evidence, Mapping):
        return _reject(claim_id, provenance, category, "verified-without-evidence")

    missing = [
        name
        for name in _REQUIRED_EVIDENCE_FIELDS
        if not isinstance(evidence.get(name), str) or not evidence[name].strip()
    ]
    if missing:
        return _reject(
            claim_id,
            provenance,
            category,
            "evidence-incomplete:" + ",".join(sorted(missing)),
        )

    method = evidence["method"]
    if method not in EVIDENCE_METHODS:
        return _reject(claim_id, provenance, category, "evidence-method-unrecognised")

    captured_at = _parse_timestamp(evidence.get("capturedAt"))
    if captured_at is None:
        return _reject(claim_id, provenance, category, "evidence-timestamp-invalid")

    reference = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    age_seconds = (reference - captured_at).total_seconds()
    if age_seconds < -60:
        return _reject(claim_id, provenance, category, "evidence-timestamp-in-future")
    if max_evidence_age_seconds > 0 and age_seconds > max_evidence_age_seconds:
        return _reject(claim_id, provenance, category, "evidence-stale")

    if method == "verifier-exit-code":
        exit_code = evidence.get("exitCode")
        if not isinstance(exit_code, int) or isinstance(exit_code, bool):
            return _reject(claim_id, provenance, category, "evidence-exit-code-missing")
        if exit_code != 0:
            return _reject(claim_id, provenance, category, "evidence-verifier-failed")

    if resolver is None:
        return _reject(
            claim_id, provenance, category, "evidence-not-independently-resolvable"
        )

    try:
        resolution = resolver(evidence)
    except Exception as exc:  # noqa: BLE001 - fail closed, never crash the gateway
        return _reject(
            claim_id, provenance, category, f"evidence-resolver-error:{exc}"
        )

    if not isinstance(resolution, Mapping) or not resolution.get("resolved"):
        detail = ""
        if isinstance(resolution, Mapping):
            detail = str(resolution.get("detail") or "")
        return _reject(
            claim_id,
            provenance,
            category,
            "evidence-unresolvable" + (f":{detail}" if detail else ""),
        )

    recomputed = resolution.get("sha256")
    if not isinstance(recomputed, str) or not recomputed:
        return _reject(claim_id, provenance, category, "evidence-hash-unavailable")
    if recomputed.lower() != evidence["sha256"].strip().lower():
        return _reject(claim_id, provenance, category, "evidence-hash-mismatch")

    return ClaimDecision(
        claim_id=claim_id,
        decision=DECISION_ACCEPT,
        provenance=provenance,
        category=category,
        authoritative=True,
        reasons=(f"evidence-recomputed:{method}",),
    )


def enforce_claims(
    claims: Iterable[object],
    *,
    resolver: Callable[[Mapping], dict] | None = None,
    now: datetime | None = None,
    max_evidence_age_seconds: int = DEFAULT_MAX_EVIDENCE_AGE_SECONDS,
) -> dict:
    """Gateway entry point. Returns a decision report; forwards nothing itself."""

    decisions: list[ClaimDecision] = [
        evaluate_claim(
            claim,
            resolver=resolver,
            now=now,
            max_evidence_age_seconds=max_evidence_age_seconds,
        )
        for claim in claims
    ]
    accepted = [d for d in decisions if d.decision == DECISION_ACCEPT]
    stripped = [d for d in decisions if d.decision == DECISION_STRIP]
    rejected = [d for d in decisions if d.decision == DECISION_REJECT]
    return {
        "schema": CLAIM_SCHEMA,
        "decisions": [d.to_dict() for d in decisions],
        "summary": {
            "total": len(decisions),
            "accepted": len(accepted),
            "stripped": len(stripped),
            "rejected": len(rejected),
        },
        "ok": not rejected,
    }


def duplicate_claim_ids(claims: Sequence[Mapping]) -> list[str]:
    """Claim ids appearing more than once, so evidence cannot be reused silently."""

    seen: dict[str, int] = {}
    for claim in claims:
        if isinstance(claim, Mapping):
            value = claim.get("claimId")
            if isinstance(value, str) and value.strip():
                seen[value] = seen.get(value, 0) + 1
    return sorted(key for key, count in seen.items() if count > 1)
