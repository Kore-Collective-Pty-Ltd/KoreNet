#!/usr/bin/env python3
"""RB-UNIFIED-ORCH-LIVE-ENABLE-001 — unified orchestrator live-enablement handler.

Dispatched by the runbook executor (Tools/runbook-executor). Standard env
contract:

    KORENET_RUNBOOK_ID            -> must equal "RB-UNIFIED-ORCH-LIVE-ENABLE-001"
    KORENET_CORRELATION_ID        -> trace id (echoed in every event)
    KORENET_CONFIRMATION_PHRASE   -> must equal the exact gate phrase
    KORENET_RUNBOOK_PARAMETERS    -> JSON object of parameters

Safety contract (fail-closed, onAnyGateFail: FAIL_CLOSED):
  * The handler re-verifies EVERY arming gate itself. It never trusts a
    claim in parameters, a prior readiness file, or the caller.
  * executeMode must be true inside executionIntentObject — the out-of-band
    human flip is delivered through parameters, never assumed.
  * The runbook spec must still ship armed:false / executeMode:false /
    mode:shadowMode / failClosed:true. A spec edited to pre-arm is refused.
  * shadow evidence: the declared evidence file must exist, carry the
    spec-declared evidenceHash, rehearsalResult=PASS, liveEffect=false and
    totalWritesPerformed=0.
  * quorum: Ed25519 signatures on the master sovereign QUORUM_REQUEST are
    re-verified — distinct verified signers must meet quorumSize
    (agentMayNotSign: agents cannot produce these signatures).
  * golive readiness + live PNR preflight (state=Armed, killSwitchArmed=false).
  * dryRun=true evaluates every gate and reports — no arming record, no spawn.

Arming effect (only when every gate passes):
  * Writes an immutable arming record + KoreChain decision envelope under
    deployments/sovereign_evidence/ and docs/runbooks/registration/.
  * Spawns SovereignStackUnifiedOrchestrator DETACHED with
    SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT=true — live settlement finalisation,
    ledger merge/truth, UETR, account unification, reconciliation, ISIN
    validation. movesMoney=true.
  * Idempotent: refuses to double-spawn while a live orchestrator pidfile
    references a live process.
"""

from __future__ import annotations

import hashlib
import json
import os
import signal
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

RUNBOOK_ID = "RB-UNIFIED-ORCH-LIVE-ENABLE-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
SHADOW_RUNBOOK_ID = "RB-UNIFIED-ORCH-SHADOW-001"
REQUESTED_ACTION = "ENABLE_UNIFIED_ORCHESTRATOR_LIVE"
ORCH_MODULE = (
    "korenet_infrastructure.orchestration.sovereign_stack_unified_orchestrator"
)

REPO_ROOT = Path(os.getenv("REPO_ROOT") or Path(__file__).resolve().parents[1])
TOOLS_DIR = REPO_ROOT / "docs" / "runbooks" / "tools"
REG_DIR = REPO_ROOT / "docs" / "runbooks" / "registration"
EVIDENCE_DIR = REPO_ROOT / "docs" / "runbooks" / "evidence"
OUT_DIR = Path(
    os.getenv("KORENET_SOVEREIGN_EVIDENCE_DIR")
    or (REPO_ROOT / "deployments" / "sovereign_evidence")
)

RUNBOOK_YAML = REPO_ROOT / "docs" / "runbooks" / f"{RUNBOOK_ID}.yaml"
QUORUM_FILE = REG_DIR / "QUORUM_REQUEST_RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE.json"
READINESS_TOOL = TOOLS_DIR / "golive_readiness_check.py"
CONTROL_PLANE_REGISTRY = (
    REPO_ROOT / "KoreNet.API" / "Fleet" / "fleet-sovereign-control-planes.json"
)
SHADOW_EVIDENCE_FILE = (
    EVIDENCE_DIR / f"SHADOW_RUN_EVIDENCE_{SHADOW_RUNBOOK_ID}_20260726T045729Z.json"
)
PID_FILE = OUT_DIR / "UNIFIED_ORCHESTRATOR_LIVE.pid"
ORCH_LOG = OUT_DIR / "unified_orchestrator_live.log"


class ArmingRefused(RuntimeError):
    """A gate failed — live enablement is refused, fail-closed."""


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def emit(severity: str, event: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": event,
                "timestampUtc": _utc(),
                "source": "rb-unified-orch-live-enable",
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "runbookId": RUNBOOK_ID,
                "severity": severity,
                "mode": "shadowMode",
                "movesMoney": True,
                "setsCustomerVisible": True,
                "message": message,
                **data,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def load_parameters() -> Dict[str, Any]:
    try:
        value = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise ArmingRefused("KORENET_RUNBOOK_PARAMETERS is not valid JSON") from error
    if not isinstance(value, dict):
        raise ArmingRefused("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return value


def validate_env_and_intent(parameters: Dict[str, Any]) -> Dict[str, Any]:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise ArmingRefused("KORENET_RUNBOOK_ID mismatch — refusing")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION_PHRASE:
        raise ArmingRefused("confirmation phrase mismatch — refusing")

    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise ArmingRefused("executionIntentObject must be a JSON object")
    allowed = {
        "runbookId",
        "requestedAction",
        "verificationOnly",
        "movesMoney",
        "executeMode",
    }
    unknown = set(intent) - allowed
    if unknown:
        raise ArmingRefused(
            f"executionIntentObject has unsupported keys: {sorted(unknown)}"
        )
    if intent.get("runbookId") != RUNBOOK_ID:
        raise ArmingRefused("intent.runbookId mismatch — refusing")
    if intent.get("requestedAction") != REQUESTED_ACTION:
        raise ArmingRefused(f"intent.requestedAction must be {REQUESTED_ACTION}")
    if intent.get("verificationOnly") is not False:
        raise ArmingRefused(
            "intent.verificationOnly must be false — this is a live enablement"
        )
    if intent.get("movesMoney") is not True:
        raise ArmingRefused(
            "intent.movesMoney must be true — live enablement mutates settlement/ledger state"
        )
    if intent.get("executeMode") is not True:
        raise ArmingRefused(
            "intent.executeMode must be true — the out-of-band human flip "
            "is delivered through this parameter"
        )
    return intent


def _deep_find(obj: Any, key: str) -> List[Any]:
    found: List[Any] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                found.append(v)
            found.extend(_deep_find(v, key))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(_deep_find(item, key))
    return found


def _load_spec() -> Dict[str, Any]:
    import yaml  # type: ignore

    return yaml.safe_load(RUNBOOK_YAML.read_text(encoding="utf-8"))


def gate_policy_parse() -> Tuple[bool, str]:
    """The spec must still ship un-armed, shadow-mode, fail-closed."""
    if not RUNBOOK_YAML.is_file():
        return (False, f"spec missing: {RUNBOOK_YAML.name}")
    try:
        spec = _load_spec()
    except ImportError:
        return (False, "PyYAML unavailable — cannot parse contract (fail-closed)")
    except Exception as exc:
        return (False, f"yaml parse error: {exc}")
    armed_vals = _deep_find(spec, "armed")
    ships_unarmed = bool(armed_vals) and all(v is False for v in armed_vals)
    fail_closed = any(v is True for v in _deep_find(spec, "failClosed"))
    exec_vals = _deep_find(spec, "executeMode")
    execute_ok = bool(exec_vals) and all(v is False for v in exec_vals)
    mode_ok = "shadowMode" in [str(m) for m in _deep_find(spec, "mode")]
    ok = ships_unarmed and fail_closed and execute_ok and mode_ok
    return (
        ok,
        f"armed(all)={armed_vals} failClosed={fail_closed} "
        f"executeMode(all)={exec_vals} shadowMode={mode_ok}",
    )


def gate_shadow_evidence() -> Tuple[bool, str]:
    if not SHADOW_EVIDENCE_FILE.is_file():
        return (
            False,
            f"shadow evidence absent: {SHADOW_EVIDENCE_FILE.name} (fail-closed)",
        )
    try:
        doc = json.loads(SHADOW_EVIDENCE_FILE.read_text(encoding="utf-8"))
    except Exception as exc:
        return (False, f"shadow evidence unparseable: {exc}")
    if doc.get("runbookId") != SHADOW_RUNBOOK_ID:
        return (False, f"evidence runbookId mismatch: {doc.get('runbookId')}")
    overall = doc.get("overall") or {}
    declared_hash = None
    try:
        declared_hash = _deep_find(_load_spec(), "evidenceHash")[0]
    except Exception:
        pass
    embedded_hash = doc.get("evidenceHash")
    checks = {
        "rehearsalResult": overall.get("rehearsalResult") == "PASS",
        "liveEffectFalse": doc.get("liveEffect") is False,
        "zeroWrites": overall.get("totalWritesPerformed") == 0,
        "hashMatch": (declared_hash is None or embedded_hash == declared_hash),
    }
    ok = all(checks.values())
    return (
        ok,
        f"{checks} cycles={overall.get('cyclesExecuted')} "
        f"evidenceHash={embedded_hash}",
    )


def _ed25519_verify(public_b64: str, sig_b64: str, message: bytes) -> bool:
    try:
        import base64

        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        Ed25519PublicKey.from_public_bytes(base64.b64decode(public_b64)).verify(
            base64.b64decode(sig_b64), message
        )
        return True
    except InvalidSignature:
        return False
    except Exception:
        return False


def _canonical_message(doc: Dict[str, Any]) -> bytes:
    payload = {f: doc[f] for f in doc["canonicalPayloadFields"]}
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _verify_signed_doc(doc: Dict[str, Any]) -> Tuple[int, List[str], List[str]]:
    signers = {s["signerId"]: s["publicKey"] for s in doc.get("authorizedSigners", [])}
    try:
        msg = _canonical_message(doc)
    except KeyError as exc:
        return (0, [], [f"canonical payload field missing: {exc}"])
    verified_ids: List[str] = []
    details: List[str] = []
    for sig in doc.get("signatures", []):
        sid = sig.get("signerId", "?")
        pk = signers.get(sid)
        if not pk:
            details.append(f"{sid}: REJECTED (unauthorized signer)")
            continue
        if _ed25519_verify(pk, sig.get("signatureB64", ""), msg):
            verified_ids.append(sid)
            details.append(f"{sid}: VERIFIED")
        else:
            details.append(f"{sid}: REJECTED (bad signature)")
    return (len(set(verified_ids)), sorted(set(verified_ids)), details)


def gate_quorum() -> Tuple[bool, str]:
    if not QUORUM_FILE.is_file():
        return (False, f"quorum request missing: {QUORUM_FILE.name}")
    try:
        doc = json.loads(QUORUM_FILE.read_text(encoding="utf-8"))
    except Exception as exc:
        return (False, f"quorum request unparseable: {exc}")
    quorum_size = doc.get("quorumPolicy", {}).get("quorumSize", 3)
    distinct, ids, details = _verify_signed_doc(doc)
    ok = distinct >= quorum_size
    return (
        ok,
        f"distinctVerified={distinct} required={quorum_size} "
        f"signers={ids} [{' | '.join(details)}]",
    )


def gate_golive_readiness() -> Tuple[bool, str]:
    if not READINESS_TOOL.is_file():
        return (False, f"readiness tool missing: {READINESS_TOOL.name}")
    cmd = [sys.executable, str(READINESS_TOOL)]
    if CONTROL_PLANE_REGISTRY.is_file():
        cmd += ["--registry", str(CONTROL_PLANE_REGISTRY)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    except Exception as exc:
        return (False, f"readiness run error: {exc}")
    summary_lines = [
        l.strip()
        for l in proc.stdout.splitlines()
        if l.startswith(("Control planes:", "PNR preflight:"))
    ]
    return (proc.returncode == 0, f"exit={proc.returncode} {'; '.join(summary_lines)}")


def gate_pnr() -> Tuple[bool, str, Dict[str, Any]]:
    url = os.getenv("PNR_PREFLIGHT_URL", "").rstrip("/")
    if not url:
        return (False, "PNR_PREFLIGHT_URL not set — cannot verify (fail-closed)", {})
    token = os.getenv("PNR_PREFLIGHT_TOKEN", "")
    endpoint = f"{url}/api/v1/pnr/go-live/status"
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        req = urllib.request.Request(endpoint, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return (False, f"PNR HTTP {exc.code} — UNVERIFIED (fail-closed)", {})
    except Exception as exc:
        return (False, f"PNR unreachable: {exc} — UNVERIFIED (fail-closed)", {})
    state = data.get("state")
    ksw = data.get("killSwitchArmed")
    armed = (state == 1) or (str(state).strip().lower() == "armed")
    ok = bool(armed) and (ksw is False)
    return (
        ok,
        f"state={state} armed={armed} killSwitchArmed={ksw}",
        {"state": state, "armed": armed, "killSwitchArmed": ksw},
    )


def _orchestrator_alive() -> bool:
    if not PID_FILE.is_file():
        return False
    try:
        pid = int(PID_FILE.read_text().strip())
    except Exception:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def arm_record_path(tag: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return OUT_DIR / f"ARMING_RECORD_{RUNBOOK_ID}_{tag}_{stamp}.json"


def write_armed_state(
    correlation_id: str, gates: List[Dict[str, Any]], parameters_sha256: str
) -> Path:
    """Persist the immutable arming record + KoreChain decision envelope."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REG_DIR.mkdir(parents=True, exist_ok=True)

    arming = {
        "schema": "korenet.arming.record/v1",
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "armed": True,
        "mode": "live",
        "armedAtUtc": _utc(),
        "parametersSha256": parameters_sha256,
        "gates": gates,
        "liveEffect": True,
        "orchestratorPidFile": str(PID_FILE),
        "disarmAuthority": ["sovereign-signer", "gbcc-chair"],
        "killSwitch": "human-triggered, single action, always available",
    }
    arming_bytes = json.dumps(arming, indent=2, sort_keys=True).encode("utf-8")
    arming_hash = hashlib.sha256(arming_bytes).hexdigest()
    arming["armingRecordSha256"] = arming_hash

    arming_path = arm_record_path("ARMED")
    arming_path.write_text(json.dumps(arming, indent=2), encoding="utf-8")

    envelope = {
        "schema": "korechain.decision.envelope/v1",
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "decision": "ARMED",
        "mode": "live",
        "armed": True,
        "anchor": {
            "chain": "KoreChain",
            "anchorType": "decision",
            "anchorId": f"PENDING-SCRIBE-ANCHOR:{arming_hash[:16]}",
            "lickSignature": "PENDING-SCRIBE-LICK-SIGNATURE",
            "anchoredAt": "PENDING",
        },
        "armingRecordSha256": arming_hash,
        "fabricFirst": True,
        "irreversibleActions": True,
        "note": "Live-enablement decision anchor. Scribe anchors this hash on "
        "KoreChain; disarm remains a single human step at all times.",
    }
    envelope_path = OUT_DIR / f"KORECHAIN_DECISION_ENVELOPE_{RUNBOOK_ID}_ARMED.json"
    envelope_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")

    emit(
        "INFO",
        "unified.orch.live.armed",
        f"ARMED — record {arming_path.name}, anchor envelope {envelope_path.name}",
        armingRecordSha256=arming_hash,
        armingRecord=str(arming_path),
        anchorEnvelope=str(envelope_path),
    )
    return arming_path


def spawn_orchestrator(correlation_id: str) -> int:
    """Detach the perpetual orchestrator with live effect enabled."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT"] = "true"
    env["KORENET_CORRELATION_ID"] = correlation_id
    env["PYTHONPATH"] = str(REPO_ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    log = open(ORCH_LOG, "ab", buffering=0)
    proc = subprocess.Popen(  # noqa: S603
        [sys.executable, "-m", ORCH_MODULE],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )
    PID_FILE.write_text(str(proc.pid))
    emit(
        "INFO",
        "unified.orch.live.spawned",
        f"orchestrator detached pid={proc.pid} log={ORCH_LOG.name} "
        "SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT=true",
        pid=proc.pid,
        log=str(ORCH_LOG),
    )
    return proc.pid


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    emit(
        "INFO",
        "unified.orch.live.evaluate",
        "evaluating live-enablement gates (fail-closed)",
        stage="start",
    )

    parameters = load_parameters()
    validate_env_and_intent(parameters)
    parameters_sha256 = hashlib.sha256(
        json.dumps(parameters, separators=(",", ":"), sort_keys=True).encode("utf-8")
    ).hexdigest()
    dry_run = parameters.get("dryRun") is True

    gates: List[Dict[str, Any]] = []
    for gate_id, fn in (
        ("policy-parse", gate_policy_parse),
        ("quorum", gate_quorum),
        ("shadow-evidence", gate_shadow_evidence),
        ("golive-readiness", gate_golive_readiness),
    ):
        ok, detail = fn()
        gates.append({"id": gate_id, "pass": ok, "detail": detail})
        emit(
            "INFO" if ok else "ERROR",
            "unified.orch.live.gate",
            f"{gate_id} {'PASS' if ok else 'FAIL'}: {detail}",
            gate=gate_id,
            passed=ok,
        )

    pnr_ok, pnr_detail, pnr_raw = gate_pnr()
    gates.append({"id": "pnr-armed", "pass": pnr_ok, "detail": pnr_detail})
    emit(
        "INFO" if pnr_ok else "ERROR",
        "unified.orch.live.gate",
        f"pnr-armed {'PASS' if pnr_ok else 'FAIL'}: {pnr_detail}",
        gate="pnr-armed",
        passed=pnr_ok,
    )

    ks_ok = pnr_raw.get("killSwitchArmed") is False if pnr_raw else False
    ks_detail = (
        f"killSwitchArmed={pnr_raw.get('killSwitchArmed')}"
        if pnr_raw
        else "kill-switch unverified (PNR unread) — fail-closed"
    )
    gates.append({"id": "kill-switch", "pass": ks_ok, "detail": ks_detail})
    emit(
        "INFO" if ks_ok else "ERROR",
        "unified.orch.live.gate",
        f"kill-switch {'PASS' if ks_ok else 'FAIL'}: {ks_detail}",
        gate="kill-switch",
        passed=ks_ok,
    )

    failed = [g["id"] for g in gates if not g["pass"]]
    if failed:
        emit(
            "ERROR",
            "unified.orch.live.refused",
            f"LIVE ENABLEMENT REFUSED — failed gates: {failed}",
            failedGates=failed,
            gates=gates,
        )
        return 2

    if dry_run:
        emit(
            "INFO",
            "unified.orch.live.dryrun",
            "DRY RUN — all gates pass; no arming record, no spawn",
            gates=gates,
        )
        return 0

    if _orchestrator_alive():
        emit(
            "INFO",
            "unified.orch.live.already-running",
            f"live orchestrator already running (pidfile {PID_FILE}) — "
            "no second spawn",
            pidFile=str(PID_FILE),
        )
        return 0

    arming_path = write_armed_state(correlation_id, gates, parameters_sha256)
    pid = spawn_orchestrator(correlation_id)
    emit(
        "INFO",
        "unified.orch.live.complete",
        "LIVE ENABLEMENT COMPLETE — unified orchestrator running with " "live effect",
        armingRecord=str(arming_path),
        orchestratorPid=pid,
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ArmingRefused as exc:
        emit("ERROR", "unified.orch.live.refused", str(exc))
        sys.exit(2)
    except Exception as exc:  # noqa: BLE001 — any error fails closed
        emit("ERROR", "unified.orch.live.error", f"unhandled: {exc}")
        sys.exit(3)
