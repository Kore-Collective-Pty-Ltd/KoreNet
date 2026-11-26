"""KoreNet finalisation orchestrator — the whole-ecosystem convergence loop.

Each cycle:
  1. verify  — invoke the OmegaFinal control register (verification-only)
     through the governed runbook-executor with the evidence digests this
     service has discovered or been pinned.
  2. evaluate — read per-flag verdicts; emit FinFlagVerdict events.
  3. converge — for NOT_CLAIMED flags, execute allowlisted convergence actions
     (runbooks via signed envelopes, read-only cronjob triggers) or emit
     proposals for gaps that need a human or external party.
  4. report — FinCycleCompleted / FinTerminalComplete.

Fail-closed posture: the orchestrator never asserts a terminal state itself,
never fabricates evidence, and every executor submission carries a fresh,
parameter-bound RS256 approval envelope. The executor's own gates (trust
registry, nonce replay, PNR, kill-switch, confirmation phrase) remain
authoritative — auto-execute means the orchestrator signs its own approvals
as the dedicated automated authority `finalisation-orchestrator` /
role `convergence-executor`, not that any gate is skipped."""

import json
import logging
import threading
import time
import uuid
from typing import Any

from canonical import sha256_hex
from convergence import Action, ConvergencePlanner, load_convergence_map
from envelope import build_unsigned_envelope, sign_envelope
from events import EventPublisher
from executor_client import ExecutorError, call_runbooks_execute
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from k8s_actions import trigger_cronjob

from config import CONFIG, OMEGAFINAL_REGISTER_RUNBOOK_ID, OMEGAFINAL_SOURCE_DOCUMENT
from evidence import (
    OMEGAFINAL_TERMINAL_FLAGS,
    EvidenceCache,
    parse_pinned_evidence,
    parse_register_verdict,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
for _noisy in ("azure", "httpx", "httpcore", "urllib3", "kubernetes"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)
log = logging.getLogger("finalisation-orchestrator")

app = FastAPI(title="finalisation-orchestrator")

_state: dict[str, Any] = {
    "startedAt": None,
    "lastCycleAt": None,
    "lastCycleCorrelationId": None,
    "lastVerdict": None,
    "cyclesRun": 0,
    "cyclesFailed": 0,
    "terminalCompleteEmitted": False,
}
_lock = threading.Lock()

publisher = EventPublisher(
    CONFIG.service_bus_namespace, CONFIG.event_topic, CONFIG.events_enabled
)


def _crypto_client():
    from azure.identity import DefaultAzureCredential
    from azure.keyvault.keys import KeyClient
    from azure.keyvault.keys.crypto import CryptographyClient

    credential = DefaultAzureCredential()
    key_client = KeyClient(vault_url=CONFIG.kv_vault_url, credential=credential)
    key = key_client.get_key(CONFIG.kv_signing_key)
    return CryptographyClient(key, credential=credential)


def _register_parameters(terminal_evidence: dict[str, str]) -> dict:
    params: dict[str, Any] = {
        "executionIntentObject": {
            "runbookId": OMEGAFINAL_REGISTER_RUNBOOK_ID,
            "requestedAction": "EXECUTE_OMEGAFINAL_PRODUCTION_CONTROL_REGISTER",
            "verificationOnly": True,
        },
        "documentEvidence": dict(OMEGAFINAL_SOURCE_DOCUMENT),
    }
    if terminal_evidence:
        params["terminalEvidence"] = terminal_evidence
    return params


def _mint_and_submit(
    crypto,
    *,
    runbook_id: str,
    parameters: dict,
    correlation_id: str,
    severity: str,
) -> dict:
    unsigned = build_unsigned_envelope(
        authority_id=CONFIG.authority_id,
        authority_role=CONFIG.authority_role,
        source_channel=CONFIG.source_channel,
        runbook_id=runbook_id,
        correlation_id=correlation_id,
        parameters=parameters,
    )
    envelope = sign_envelope(crypto, unsigned)
    return call_runbooks_execute(
        CONFIG.executor_endpoint,
        runbook_id=runbook_id,
        parameters=parameters,
        correlation_id=correlation_id,
        severity=severity,
        approval_envelope=envelope,
        timeout_s=CONFIG.request_timeout_s,
    )


# Evidence cache is process-level: digests discovered from evidence-producing
# runbook results in one cycle feed the next cycle's register invocation,
# merged over owner-pinned digests.
_evidence_cache: EvidenceCache | None = None


def _get_evidence() -> EvidenceCache:
    global _evidence_cache
    if _evidence_cache is None:
        _evidence_cache = EvidenceCache(
            pinned=parse_pinned_evidence(CONFIG.pinned_terminal_evidence_json)
        )
    return _evidence_cache


# Planner is process-level so per-action cooldowns survive across cycles.
_planner: ConvergencePlanner | None = None
_planner_map_mtime: float = -1.0


def _get_planner() -> ConvergencePlanner:
    """Reload the convergence map if it changed on disk; otherwise reuse the
    planner so cooldowns persist between cycles."""
    global _planner, _planner_map_mtime
    try:
        mtime = __import__("os").path.getmtime(CONFIG.convergence_map_file)
    except OSError:
        mtime = -1.0
    if _planner is None or mtime != _planner_map_mtime:
        actions_by_flag = load_convergence_map(CONFIG.convergence_map_file)
        _planner = ConvergencePlanner(
            actions_by_flag,
            runbook_allowlist=CONFIG.runbook_allowlist,
            cooldown_s=CONFIG.action_cooldown_s,
            max_actions=CONFIG.max_actions_per_cycle,
        )
        _planner_map_mtime = mtime
    return _planner


def run_cycle() -> dict:
    correlation_id = str(uuid.uuid4())
    _state["lastCycleCorrelationId"] = correlation_id
    publisher.publish(
        "FinCycleStarted",
        correlation_id=correlation_id,
        severity="INFO",
        payload={"mode": CONFIG.convergence_mode},
    )

    if CONFIG.kill_switch or CONFIG.convergence_mode == "off":
        publisher.publish(
            "FinCycleBlocked",
            correlation_id=correlation_id,
            severity="HIGH",
            payload={"reason": "FIN_KILL_SWITCH" if CONFIG.kill_switch else "MODE_OFF"},
        )
        return {"status": "blocked", "correlationId": correlation_id}

    # ---- verify ------------------------------------------------------------
    crypto = _crypto_client()
    evidence = _get_evidence()
    register_result = _mint_and_submit(
        crypto,
        runbook_id=OMEGAFINAL_REGISTER_RUNBOOK_ID,
        parameters=_register_parameters(evidence.terminal_evidence),
        correlation_id=correlation_id,
        severity="HIGH",
    )
    verdict = parse_register_verdict(register_result)
    _state["lastVerdict"] = verdict

    for flag in OMEGAFINAL_TERMINAL_FLAGS:
        entry = verdict["flags"][flag]
        publisher.publish(
            "FinFlagVerdict",
            correlation_id=correlation_id,
            severity="INFO" if entry["status"] == "VERIFIED" else "MEDIUM",
            payload={
                "flag": flag,
                "status": entry["status"],
                "evidenceStatus": entry.get("evidenceStatus"),
                "detail": entry.get("detail"),
            },
        )

    if verdict["claimed"]:
        if not _state["terminalCompleteEmitted"]:
            publisher.publish(
                "FinTerminalComplete",
                correlation_id=correlation_id,
                severity="CRITICAL",
                payload={"verifiedFlagCount": verdict["verifiedFlagCount"]},
            )
            _state["terminalCompleteEmitted"] = True
        return {
            "status": "complete",
            "correlationId": correlation_id,
            "verdict": verdict,
        }

    # ---- converge ----------------------------------------------------------
    unmet = [
        f
        for f in OMEGAFINAL_TERMINAL_FLAGS
        if verdict["flags"][f]["status"] != "VERIFIED"
    ]
    planner = _get_planner()
    executable, skipped = planner.plan(unmet)
    publisher.publish(
        "FinConvergencePlan",
        correlation_id=correlation_id,
        severity="INFO",
        payload={
            "unmetFlags": unmet,
            "plannedActions": [a.identity for a in executable],
            "skipped": skipped,
            "mode": CONFIG.convergence_mode,
        },
    )

    for action in executable:
        if action.type == "proposal":
            publisher.publish(
                "FinConvergenceProposal",
                correlation_id=correlation_id,
                severity="MEDIUM",
                payload={
                    "flag": action.flag,
                    "name": action.name,
                    "detail": action.detail,
                },
            )
            planner.mark_fired(action)
            continue

        if CONFIG.convergence_mode != "auto":
            publisher.publish(
                "FinActionSuppressed",
                correlation_id=correlation_id,
                severity="MEDIUM",
                payload={"action": action.identity, "reason": "MODE_VERIFY"},
            )
            continue

        try:
            if action.type == "runbook":
                result = _mint_and_submit(
                    crypto,
                    runbook_id=action.runbook_id,
                    parameters=action.parameters or {},
                    correlation_id=correlation_id,
                    severity=action.severity,
                )
                captured = evidence.absorb_result(result)
                publisher.publish(
                    "FinExecutionResult",
                    correlation_id=correlation_id,
                    severity="INFO",
                    payload={
                        "action": action.identity,
                        "runbookId": action.runbook_id,
                        "result": _summarize(result),
                        "evidenceCaptured": captured,
                    },
                )
            elif action.type == "cronjob":
                job = trigger_cronjob(
                    action.cronjob_namespace, action.cronjob_name, correlation_id
                )
                publisher.publish(
                    "FinExecutionResult",
                    correlation_id=correlation_id,
                    severity="INFO",
                    payload={"action": action.identity, "job": job},
                )
            planner.mark_fired(action)
        except ExecutorError as exc:
            publisher.publish(
                "FinExecutionRefused",
                correlation_id=correlation_id,
                severity="HIGH",
                payload={
                    "action": action.identity,
                    "runbookId": action.runbook_id,
                    "error": str(exc),
                    "body": exc.body,
                },
            )
        except Exception as exc:
            publisher.publish(
                "FinExecutionFailed",
                correlation_id=correlation_id,
                severity="HIGH",
                payload={
                    "action": action.identity,
                    "error": f"{type(exc).__name__}: {exc}",
                },
            )

    publisher.publish(
        "FinCycleCompleted",
        correlation_id=correlation_id,
        severity="INFO",
        payload={
            "verifiedFlagCount": verdict["verifiedFlagCount"],
            "unmetFlags": unmet,
        },
    )
    return {"status": "converged", "correlationId": correlation_id, "verdict": verdict}


def _summarize(result: Any) -> Any:
    text = json.dumps(result, default=str)
    return (
        result
        if len(text) <= 8000
        else {"truncated": True, "sha256": sha256_hex(text.encode())}
    )


def _loop():
    _state["startedAt"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    while True:
        try:
            with _lock:
                run_cycle()
            _state["cyclesRun"] += 1
            _state["lastCycleAt"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        except Exception:
            _state["cyclesFailed"] += 1
            log.exception("cycle failed")
            try:
                publisher.publish(
                    "FinCycleFailed",
                    correlation_id=_state.get("lastCycleCorrelationId")
                    or str(uuid.uuid4()),
                    severity="HIGH",
                    payload={},
                )
            except Exception:
                log.exception("failed to emit FinCycleFailed")
        time.sleep(CONFIG.cycle_interval_s)


_loop_thread: threading.Thread | None = None


@app.on_event("startup")
def _startup():
    global _loop_thread
    _loop_thread = threading.Thread(target=_loop, daemon=True)
    _loop_thread.start()


@app.on_event("shutdown")
def _shutdown():
    publisher.close()


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/readyz")
def readyz():
    looping = _loop_thread is not None and _loop_thread.is_alive()
    body = {
        "status": "ready" if looping else "not-ready",
        "mode": CONFIG.convergence_mode,
        "killSwitch": CONFIG.kill_switch,
        "cyclesRun": _state["cyclesRun"],
    }
    if not looping:
        body["reason"] = "convergence loop not running"
        return JSONResponse(body, status_code=503)
    return body


@app.get("/status")
def status():
    return dict(_state)


@app.post("/cycle")
def trigger_cycle():
    """Manual single-cycle trigger (operator/diagnostic)."""
    if not _lock.acquire(blocking=False):
        return {"status": "busy", "correlationId": _state["lastCycleCorrelationId"]}
    try:
        return run_cycle()
    finally:
        _lock.release()
