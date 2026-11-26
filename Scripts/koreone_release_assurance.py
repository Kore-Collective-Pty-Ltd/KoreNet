"""Evidence-completeness assessment, not a self-issued release certificate."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROFILES = {
    "OMEGAFINAL": (
        "artifactIdentity",
        "sqlSchema",
        "rollbackAttestation",
        "sourceHistory",
        "rolloutHealth",
        "ledgerApplication",
        "meshApplication",
        "independentVerification",
    ),
    "OMEGAPRIME": (
        "artifactIdentity",
        "sqlSchema",
        "rollbackAttestation",
        "sourceHistory",
        "rolloutHealth",
        "ledgerApplication",
        "meshApplication",
        "independentVerification",
        "durableMission",
        "durableCheckpoint",
    ),
}
PROFILES["OMEGA_FULL"] = PROFILES["OMEGAPRIME"] + (
    "sqlCutover",
    "approvalReplayContinuity",
    "platformReadiness",
    "communicationsDelivery",
)
STATES = {"PASS", "FAIL", "MISSING", "UNKNOWN"}


def assess(
    bundle: dict[str, Any], profile: str, *, now: datetime | None = None
) -> dict:
    if profile not in PROFILES:
        raise ValueError("Unsupported release assurance profile")
    scope = bundle.get("scope")
    if (
        not isinstance(scope, dict)
        or scope.get("namespace") != "default"
        or scope.get("service") != "koreone-chip"
    ):
        raise ValueError("Release assessment is limited to the fixed chip deployment")
    image = scope.get("image")
    if not isinstance(image, str) or not image.startswith(
        "korenetsacr.azurecr.io/koreone-chip@sha256:"
    ):
        raise ValueError("Release assessment requires an immutable chip image")
    digest = image.rsplit(":", 1)[1]
    if len(digest) != 64 or any(
        character not in "0123456789abcdef" for character in digest
    ):
        raise ValueError("Malformed immutable image digest")
    correlation_id = bundle.get("correlationId")
    if not isinstance(correlation_id, str) or not correlation_id.strip():
        raise ValueError("Release assessment requires correlation lineage")
    timestamp = now or datetime.now(timezone.utc)
    if timestamp.utcoffset() is None:
        raise ValueError("Release assessment clock must include a timezone")
    evidence = bundle.get("evidence", {})
    if not isinstance(evidence, dict):
        raise ValueError("Release evidence must be a named evidence object")
    checks = {}
    for name in PROFILES[profile]:
        item = evidence.get(name)
        state, reason = "MISSING", "Source-linked evidence has not been supplied"
        if isinstance(item, dict):
            state = item.get("status", "UNKNOWN")
            if not isinstance(state, str) or state not in STATES:
                state, reason = "FAIL", "Unsupported source evidence state"
            elif item.get("scope") != scope:
                state, reason = (
                    "FAIL",
                    "Evidence belongs to a different deployment or image",
                )
            elif state == "PASS":
                if not all(
                    isinstance(item.get(key), str) and item[key].strip()
                    for key in ("receiptId", "sourceRef", "observedAtUtc")
                ):
                    state, reason = (
                        "MISSING",
                        "A PASS claim without a source receipt is not proof",
                    )
                else:
                    try:
                        observed = datetime.fromisoformat(item["observedAtUtc"])
                        if observed.utcoffset() is None or observed > timestamp:
                            raise ValueError("Invalid evidence timestamp")
                    except (TypeError, ValueError):
                        state, reason = (
                            "FAIL",
                            "Evidence timestamp is invalid or in the future",
                        )
                    else:
                        state, reason = (
                            "PASS",
                            "Source receipt is structurally complete for the requested scope",
                        )
                if state == "PASS" and name in {"durableMission", "durableCheckpoint"}:
                    if item.get("backend") != "MSSQL":
                        state, reason = (
                            "FAIL",
                            "Volatile state cannot establish OmegaPrime continuity",
                        )
            else:
                reason = "The source did not establish a passing result"
        checks[name] = {"status": state, "reason": reason}
        if isinstance(item, dict):
            for key in ("receiptId", "sourceRef", "observedAtUtc"):
                if isinstance(item.get(key), str):
                    checks[name][key] = item[key]
    statuses = {check["status"] for check in checks.values()}
    result = next(
        (state for state in ("FAIL", "MISSING", "UNKNOWN") if state in statuses), "PASS"
    )
    canonical = json.dumps(
        {"profile": profile, "bundle": bundle},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return {
        "profile": profile,
        "status": result,
        "correlationId": correlation_id,
        "causationId": bundle.get("causationId") or correlation_id,
        "timestampUtc": timestamp.isoformat(),
        "scope": scope,
        "assessmentId": "chip-assessment-"
        + hashlib.sha256(canonical.encode()).hexdigest(),
        "validationScope": "EVIDENCE_COMPLETENESS_ONLY",
        "certificateIssued": False,
        "requiresIndependentAuthorityVerification": True,
        "eventType": "korenet.chip.release.assessment",
        "checks": checks,
        "recommendedActions": [
            f"Obtain or reconcile {name} evidence"
            for name, check in checks.items()
            if check["status"] != "PASS"
        ],
        "financialExecutionPerformed": False,
    }


def prime_handoff(bundle: dict[str, Any]) -> dict:
    assessment = assess(bundle, "OMEGAPRIME")
    return {
        "workType": "chip-release-assessment",
        "handoffStatus": "NOT_DISPATCHED",
        "requiresHandlerRegistration": True,
        "requiredHandler": "chip-release-assessment",
        "idempotencyKey": assessment["assessmentId"],
        "correlationId": assessment["correlationId"],
        "classification": "ENGINEERING_READ_ONLY",
        "requiresBackend": "MSSQL",
        "resumePolicy": "RECONCILE_EVIDENCE_BEFORE_RETRY",
        "authorizesDeployment": False,
        "payload": {"profile": "OMEGAPRIME", "bundle": bundle},
        "assessment": assessment,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--profile", choices=tuple(PROFILES), default="OMEGAFINAL")
    parser.add_argument("--prime-handoff", action="store_true")
    args = parser.parse_args()
    correlation_id = str(uuid.uuid4())
    try:
        document = json.loads(args.input.read_text(encoding="utf-8"))
        if not isinstance(document, dict):
            raise ValueError("Release input must be an evidence object")
        if (
            isinstance(document.get("correlationId"), str)
            and document["correlationId"].strip()
        ):
            correlation_id = document["correlationId"]
        result = (
            prime_handoff(document)
            if args.prime_handoff
            else assess(document, args.profile)
        )
        print(json.dumps(result, sort_keys=True))
        assessment = result.get("assessment", result)
        return 0 if assessment["status"] == "PASS" else 2
    except (OSError, ValueError, TypeError) as error:
        print(
            json.dumps(
                {
                    "source": "koreone.release.assurance",
                    "eventType": "release.assessment.rejected",
                    "status": "FAIL",
                    "severity": "HIGH",
                    "errorType": type(error).__name__,
                    "correlationId": correlation_id,
                    "causationId": correlation_id,
                    "timestampUtc": datetime.now(timezone.utc).isoformat(),
                }
            ),
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
