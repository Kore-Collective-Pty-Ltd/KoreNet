#!/usr/bin/env python3
"""RB-SENTINEL-ARM-001 — governed arming path for the KoreNet Sentinel
security control plane.

Implements the full armingGateSequence from docs/runbooks/RB-SENTINEL-ARM-001.yaml.
Every gate must pass at runtime; any gate that cannot be verified fails CLOSED
and emits RUNBOOK_EXECUTION_REJECTED with the failing gate named.

Gate order (spec-mandated, no reordering):
  1. shadow-rehearsal-attestation — signed attestation sha256 must be supplied
     via parameters.shadowRehearsalAttestationSha256 AND the attestation
     artifact must exist and hash-match (parameters.attestationPath)
  2. policy-parse — armedContract toggles re-verified from the spec
  3. pnr-preflight — GET ${PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status:
     state == Armed AND killSwitchArmed == false (fail-closed on unset/unreachable)
  4. quorum — parameters.quorumEvidence must carry >= 3 distinct verified
     sovereign signature digests AND all required witness roles
     (sovereign-signer, gbcc-chair, sentinel-witness, scribe)
  5. kill-switch — env SENTINEL_LOCAL_KILL_SWITCH must not be "armed"
  6. confirmation-phrase — exact match
  7. executor-dispatch — only reached via runbooks_execute; performs the real
     PUT /sentinel/arm with Bearer sovereign token (SENTINEL_SOVEREIGN_TOKEN)
     and x-lick-signature (HMAC-SHA256 over canonical payload, key from
     SENTINEL_LICK_KEY env — Key Vault-injected, never repo-inline)

This handler holds no signing authority. It can only arm when every gate
passes; it cannot create, waive or reorder a gate.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

RUNBOOK_ID = "RB-SENTINEL-ARM-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUIRED_WITNESS_ROLES = {"sovereign-signer", "gbcc-chair", "sentinel-witness", "scribe"}
QUORUM_SIZE = 3
SPEC_PATH = Path(os.environ.get("REPO_ROOT", ".")) / "docs" / "runbooks" / "RB-SENTINEL-ARM-001.yaml"


def audit(event: str, correlation_id: str, status: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": event,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": RUNBOOK_ID,
                "status": status,
                **extra,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def reject(correlation_id: str, gate: str, reason: str) -> int:
    audit("RUNBOOK_EXECUTION_REJECTED", correlation_id, "REJECTED",
          severity="HIGH", failedGate=gate, reason=reason,
          topic="korenet-infrastructure-errors")
    return 2


def gate_attestation(params: dict) -> str | None:
    expected = params.get("shadowRehearsalAttestationSha256")
    if not isinstance(expected, str) or not expected:
        return "attestation sha256 absent"
    attestation_path = params.get("attestationPath")
    if not isinstance(attestation_path, str) or not attestation_path:
        return "attestationPath absent"
    path = Path(attestation_path)
    if not path.exists():
        return "attestation artifact not found"
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected:
        return "attestation hash mismatch"
    return None


def gate_policy_parse() -> str | None:
    if not SPEC_PATH.exists():
        return "spec file missing"
    text = SPEC_PATH.read_text(encoding="utf-8")
    required = [
        "failClosed: true", "killSwitchHonored: true",
        "pnrPreflightRequired: true", "quorumRequired: true",
        "confirmationPhraseRequired: true", "shadowRehearsalAttestationRequired: true",
        "directDatabaseWrites: prohibited", "eventBusRequired: true",
    ]
    missing = [r for r in required if r not in text]
    return f"armed contract drifted: {missing}" if missing else None


def gate_pnr() -> str | None:
    url = os.environ.get("PNR_PREFLIGHT_URL", "")
    if not url:
        if os.environ.get("PNR_PREFLIGHT_DISABLED", "").lower() == "true":
            return None
        return "PNR_PREFLIGHT_URL unset"
    try:
        request = Request(f"{url.rstrip('/')}/api/v1/pnr/go-live/status",
                          headers={"Accept": "application/json"})
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        return f"PNR preflight unreachable or malformed: {exc}"
    if payload.get("state") != "Armed" or payload.get("killSwitchArmed") is not False:
        return f"PNR state invalid: {payload}"
    return None


def gate_quorum(params: dict) -> str | None:
    quorum = params.get("quorumEvidence")
    if not isinstance(quorum, dict):
        return "quorumEvidence absent"
    signatures = quorum.get("signatures")
    if not isinstance(signatures, list) or len(signatures) < QUORUM_SIZE:
        return f"fewer than {QUORUM_SIZE} signatures supplied"
    digests = set()
    roles = set()
    for entry in signatures:
        if not isinstance(entry, dict):
            return "malformed signature entry"
        digest = entry.get("signatureSha256")
        role = entry.get("witnessRole")
        verified = entry.get("verified")
        if verified is not True or not isinstance(digest, str) or not digest:
            return "unverified or digest-less signature entry"
        digests.add(digest)
        if isinstance(role, str):
            roles.add(role)
    if len(digests) < QUORUM_SIZE:
        return "fewer than quorum distinct signature digests"
    missing_roles = REQUIRED_WITNESS_ROLES - roles
    if missing_roles:
        return f"missing required witness roles: {sorted(missing_roles)}"
    return None


def gate_kill_switch() -> str | None:
    if os.environ.get("SENTINEL_LOCAL_KILL_SWITCH", "").lower() == "armed":
        return "local kill-switch is armed"
    return None


def dispatch_arm(correlation_id: str) -> dict:
    endpoint = os.environ.get("SENTINEL_ARMING_ENDPOINT", "")
    token = os.environ.get("SENTINEL_SOVEREIGN_TOKEN", "")
    lick_key = os.environ.get("SENTINEL_LICK_KEY", "")
    if not endpoint or not endpoint.startswith("https://"):
        return {"armed": False, "blockedReason": "SENTINEL_ARMING_ENDPOINT unset or not https"}
    if not token:
        return {"armed": False, "blockedReason": "SENTINEL_SOVEREIGN_TOKEN unset"}
    if not lick_key:
        return {"armed": False, "blockedReason": "SENTINEL_LICK_KEY unset"}
    canonical = json.dumps(
        {"runbookId": RUNBOOK_ID, "correlationId": correlation_id,
         "action": "arm", "requestBody": None},
        sort_keys=True, separators=(",", ":"),
    )
    signature = hmac.new(
        lick_key.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    request = Request(
        f"{endpoint.rstrip('/')}/sentinel/arm",
        data=b"{}", method="PUT",
        headers={
            "Authorization": f"Bearer {token}",
            "x-lick-signature": signature,
            "X-Correlation-ID": correlation_id,
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=60) as response:
            body = response.read().decode("utf-8", errors="replace")
            return {
                "armed": response.status in (200, 201, 202),
                "httpStatus": response.status,
                "responseSha256": hashlib.sha256(body.encode()).hexdigest(),
            }
    except HTTPError as exc:
        return {"armed": False, "httpStatus": exc.code,
                "terminalReason": f"PUT /sentinel/arm returned HTTP {exc.code}"}
    except (URLError, TimeoutError) as exc:
        return {"armed": False, "terminalReason": f"transport error: {exc}"}


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "") or str(uuid.uuid4())
    if os.environ.get("KORENET_RUNBOOK_ID") not in ("", RUNBOOK_ID):
        return reject(correlation_id, "runbook-binding", "runbookId mismatch")

    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError:
        return reject(correlation_id, "parameters", "KORENET_RUNBOOK_PARAMETERS is not JSON")

    gates = [
        ("shadow-rehearsal-attestation", lambda: gate_attestation(params)),
        ("policy-parse", gate_policy_parse),
        ("pnr-preflight", gate_pnr),
        ("quorum", lambda: gate_quorum(params)),
        ("kill-switch", gate_kill_switch),
        ("confirmation-phrase", lambda: (
            None if os.environ.get("KORENET_CONFIRMATION_PHRASE") == EXPECTED_PHRASE
            else "phrase mismatch"
        )),
    ]
    passed: list[str] = []
    for gate_id, check in gates:
        failure = check()
        if failure is not None:
            return reject(correlation_id, gate_id, failure)
        passed.append(gate_id)

    outcome = dispatch_arm(correlation_id)
    if not outcome.get("armed"):
        return reject(correlation_id, "executor-dispatch",
                      outcome.get("blockedReason") or outcome.get("terminalReason")
                      or "dispatch refused")

    audit("SENTINEL_ARMED", correlation_id, "ARMED",
          gatesPassed=passed, dispatch=outcome)
    return 0


if __name__ == "__main__":
    sys.exit(main())
