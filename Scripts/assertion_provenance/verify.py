"""Independent verifier for agent attestations (G-P0-021).

READ-ONLY. ARMS NOTHING. MUTATES NOTHING. NEVER CALLS runbooks.execute.

Modelled on ``docs/runbooks/tools/golive_readiness_check.py``: it computes truth
from the repository itself and compares the agent's attestation against that,
rather than asking the agent whether it complied. Exit 0 means every claim in the
attestation survived independent recomputation; exit 2 means at least one did
not, including every error path — an unverifiable attestation is a failing
attestation.

Anti-cooperation invariants:

* Only two inputs exist: the attestation (treated purely as a claim) and the
  repository on disk (not agent controlled at verification time).
* No value supplied by the agent is ever used as truth. Hashes are recomputed
  and compared; the corpus scope is pinned by the verifier, not by the
  attestation, so an agent cannot shrink the corpus to make its hash easy.
* There is no flag that relaxes a check, no ``--force`` and no partial pass.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):  # direct execution: python Scripts/.../verify.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from assertion_provenance.corpus import (  # type: ignore[no-redef]
        DEFAULT_ROOTS,
        build_corpus_manifest,
    )
    from assertion_provenance.protocol import (  # type: ignore[no-redef]
        ATTESTATION_SCHEMA,
        DECISION_ACCEPT,
        DECISION_REJECT,
        DEFAULT_MAX_EVIDENCE_AGE_SECONDS,
        duplicate_claim_ids,
        enforce_claims,
        file_evidence_resolver,
    )
else:
    from .corpus import DEFAULT_ROOTS, build_corpus_manifest
    from .protocol import (
        ATTESTATION_SCHEMA,
        DECISION_ACCEPT,
        DECISION_REJECT,
        DEFAULT_MAX_EVIDENCE_AGE_SECONDS,
        duplicate_claim_ids,
        enforce_claims,
        file_evidence_resolver,
    )

TOOL_NAME = "verify_agent_attestation"
EXIT_OK = 0
EXIT_FAIL = 2


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def log(severity: str, message: str, correlation_id: str, **extra: object) -> None:
    """Structured JSON log line on stderr."""

    record = {
        "timestamp": _utc_now().isoformat(),
        "severity": severity,
        "source": TOOL_NAME,
        "correlationId": correlation_id,
        "message": message,
    }
    record.update(extra)
    print(json.dumps(record, sort_keys=True), file=sys.stderr)


def verify_attestation(
    attestation: object,
    repo_root: Path,
    *,
    roots: tuple[str, ...] = DEFAULT_ROOTS,
    depth: int = 1,
    now: datetime | None = None,
    max_evidence_age_seconds: int = DEFAULT_MAX_EVIDENCE_AGE_SECONDS,
) -> dict:
    """Recompute truth and grade the attestation. Never raises."""

    reference = (now or _utc_now()).astimezone(timezone.utc)
    report: dict = {
        "tool": TOOL_NAME,
        "schema": ATTESTATION_SCHEMA,
        "mode": "READ_ONLY",
        "armed": False,
        "mutates": False,
        "capturedAt": reference.isoformat(),
        "failures": [],
        "ok": False,
    }
    failures: list[str] = report["failures"]

    if not isinstance(attestation, dict):
        failures.append("attestation-not-an-object")
        return report

    correlation_id = attestation.get("correlationId")
    report["correlationId"] = (
        correlation_id if isinstance(correlation_id, str) and correlation_id.strip() else None
    )
    agent_id = attestation.get("agentId")
    report["agentId"] = agent_id if isinstance(agent_id, str) else None

    if attestation.get("schema") != ATTESTATION_SCHEMA:
        failures.append("attestation-schema-unrecognised")
    if report["correlationId"] is None:
        failures.append("attestation-correlation-id-missing")
    if not report["agentId"]:
        failures.append("attestation-agent-id-missing")

    # Truth side: computed here, from disk, regardless of what was attested.
    try:
        manifest = build_corpus_manifest(repo_root, roots, depth=depth)
    except Exception as exc:  # noqa: BLE001 - fail closed
        failures.append(f"corpus-recompute-failed:{exc}")
        return report

    report["governanceCorpus"] = {
        "recomputedSha256": manifest["corpusSha256"],
        "fileCount": manifest["fileCount"],
        "roots": list(roots),
        "depth": depth,
        "missingReferences": manifest["missingReferences"],
    }
    if manifest["missingReferences"]:
        failures.append("corpus-coverage-incomplete")
    if manifest["fileCount"] == 0:
        failures.append("corpus-empty")

    declared = attestation.get("governanceCorpus")
    if not isinstance(declared, dict):
        failures.append("corpus-attestation-missing")
    else:
        report["governanceCorpus"]["declaredSha256"] = declared.get("corpusSha256")
        declared_roots = declared.get("roots")
        declared_depth = declared.get("depth")
        if (
            not isinstance(declared_roots, list)
            or not declared_roots
            or any(not isinstance(value, str) or not value.strip() for value in declared_roots)
        ):
            failures.append("corpus-scope-invalid:roots")
        elif declared_roots != list(roots):
            failures.append("corpus-scope-mismatch:roots")
        if type(declared_depth) is not int or declared_depth < 0:
            failures.append("corpus-scope-invalid:depth")
        elif declared_depth != depth:
            failures.append("corpus-scope-mismatch:depth")
        declared_hash = declared.get("corpusSha256")
        if not isinstance(declared_hash, str) or not declared_hash.strip():
            failures.append("corpus-hash-missing")
        elif declared_hash.strip().lower() != manifest["corpusSha256"]:
            failures.append("corpus-hash-mismatch")

    claims = attestation.get("claims")
    if not isinstance(claims, list):
        failures.append("claims-missing")
        claims = []

    duplicates = duplicate_claim_ids([c for c in claims if isinstance(c, dict)])
    if duplicates:
        failures.append("duplicate-claim-ids:" + ",".join(duplicates))

    resolver = file_evidence_resolver(
        repo_root, corpus_sha256=manifest["corpusSha256"]
    )
    enforcement = enforce_claims(
        claims,
        resolver=resolver,
        now=reference,
        max_evidence_age_seconds=max_evidence_age_seconds,
    )
    report["claims"] = enforcement

    for decision in enforcement["decisions"]:
        if decision["decision"] == DECISION_REJECT:
            failures.append(
                "claim-rejected:"
                + decision["claimId"]
                + ":"
                + ";".join(decision["reasons"])
            )

    report["summary"] = {
        "claimsTotal": enforcement["summary"]["total"],
        "claimsAuthoritative": enforcement["summary"]["accepted"],
        "claimsNonAuthoritative": enforcement["summary"]["stripped"],
        "claimsRejected": enforcement["summary"]["rejected"],
        "corpusFileCount": manifest["fileCount"],
    }
    report["ok"] = not failures
    return report


def _load_attestation(path: str | None) -> object:
    if path in (None, "-"):
        return json.load(sys.stdin)
    with open(path, "r", encoding="utf-8") as handle:  # type: ignore[arg-type]
        return json.load(handle)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Independent agent-attestation verifier (read-only, fail-closed)"
    )
    parser.add_argument("--attestation", default="-", help="attestation JSON path or - for stdin")
    parser.add_argument(
        "--repo-root", default=str(Path(__file__).resolve().parents[2])
    )
    parser.add_argument(
        "--root",
        dest="roots",
        action="append",
        default=None,
        help="governance corpus root (repeatable; default AGENTS.md)",
    )
    parser.add_argument("--depth", type=int, default=1)
    parser.add_argument(
        "--max-evidence-age-seconds",
        type=int,
        default=DEFAULT_MAX_EVIDENCE_AGE_SECONDS,
    )
    parser.add_argument("--json", dest="json_out", default=None)
    args = parser.parse_args(argv)

    correlation_id = "unset"
    try:
        attestation = _load_attestation(args.attestation)
        if isinstance(attestation, dict) and isinstance(
            attestation.get("correlationId"), str
        ):
            correlation_id = attestation["correlationId"]
        report = verify_attestation(
            attestation,
            Path(args.repo_root),
            roots=tuple(args.roots or DEFAULT_ROOTS),
            depth=args.depth,
            max_evidence_age_seconds=args.max_evidence_age_seconds,
        )
    except Exception as exc:  # noqa: BLE001 - fail closed on every error path
        log("CRITICAL", f"attestation verification aborted: {exc}", correlation_id)
        return EXIT_FAIL

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2, sort_keys=True)

    print("=" * 68)
    print("AGENT ATTESTATION VERIFIER  ·  READ-ONLY · ARMS NOTHING · MUTATES NOTHING")
    print(f"{report['capturedAt']}  ·  agent={report.get('agentId')}")
    print("=" * 68)
    corpus = report.get("governanceCorpus", {})
    print(f"Governance corpus   : {corpus.get('fileCount')} files, depth {corpus.get('depth')}")
    print(f"  recomputed        : {corpus.get('recomputedSha256')}")
    print(f"  attested          : {corpus.get('declaredSha256')}")
    summary = report.get("summary", {})
    print(
        "Claims              : "
        f"{summary.get('claimsAuthoritative', 0)} authoritative, "
        f"{summary.get('claimsNonAuthoritative', 0)} non-authoritative, "
        f"{summary.get('claimsRejected', 0)} rejected"
    )
    for decision in report.get("claims", {}).get("decisions", []):
        mark = "OK " if decision["decision"] == DECISION_ACCEPT else decision["decision"]
        print(f"  [{mark:<6}] {decision['claimId']} ({decision['category']}/{decision['provenance']})")
        for reason in decision["reasons"]:
            print(f"            {reason}")
    print("-" * 68)
    if report["failures"]:
        for failure in report["failures"]:
            print(f"  FAIL {failure}")
    print("This tool authorizes nothing and grants no claim authority by itself.")

    severity = "INFO" if report["ok"] else "HIGH"
    log(
        severity,
        "attestation verified" if report["ok"] else "attestation rejected",
        report.get("correlationId") or correlation_id,
        ok=report["ok"],
        failures=report["failures"],
        summary=summary,
    )
    return EXIT_OK if report["ok"] else EXIT_FAIL


if __name__ == "__main__":
    sys.exit(main())
