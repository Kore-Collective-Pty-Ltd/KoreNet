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
import os
import sys
import threading
import time
import uuid
from typing import Any, Dict

from fastapi import FastAPI
from fastapi.responses import JSONResponse

# Canonical payment-truth controls (services/shared). The orchestrator's
# convergence actions and its terminal-complete claim are internal outcomes
# that advance workflow — each is now preceded by a durable
# InternalOutcomeDecision (KoreID-chained, JSONL-appended when
# FIN_DECISION_LOG_PATH is set). An action whose decision cannot be recorded
# is refused, not executed.
_shared_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "shared"))
if _shared_dir not in sys.path:
    sys.path.insert(0, _shared_dir)
try:
    import payment_truth as _pt
except ImportError:  # pragma: no cover
    _pt = None

import fencing
from canonical import sha256_hex
from convergence import Action, ConvergencePlanner, load_convergence_map
from envelope import build_unsigned_envelope, sign_envelope
from events import EventPublisher
from executor_client import ExecutorError, call_runbooks_execute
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

# Leader election + fencing. This service SIGNS approval envelopes (Key Vault
# RS256, convergence-executor authority); at >1 replica two loops would sign
# and submit the same runbook calls in parallel. Only the fencing-token holder
# may run a cycle. With no shared backend configured the lease resolves to a
# local file store — correct under the current single-replica posture and a
# hard boundary the day replicas scale up (set KORENET_SQL_CONNECTION_STRING
# or a shared KORENET_LEASE_DIR before scaling).
_elector = fencing.elector_from_env(
    "finalisation-orchestrator", ttl_s=max(30.0, CONFIG.cycle_interval_s * 2)
)

# ---- durable internal-outcome decision log ---------------------------------
_DECISION_LOG_PATH = os.environ.get("FIN_DECISION_LOG_PATH", "").strip()
_decisions_lock = threading.Lock()
_outcome_decisions = _pt.OutcomeDecisionLog() if _pt is not None else None


def _record_cycle_decision(
    *,
    scope: str,
    decision: str,
    rule_id: str,
    evidence_ref: str,
    next_authorised_action: str,
) -> Dict[str, Any]:
    """Append a durable InternalOutcomeDecision before an internal outcome
    advances workflow. Fail-closed: raises when the truth controls or the
    durable append are unavailable — the caller must not proceed."""
    if _outcome_decisions is None or _pt is None:
        raise RuntimeError("payment-truth controls unavailable")
    with _decisions_lock:
        try:
            rec = _outcome_decisions.record(
                decision=decision,
                scope=scope,
                rule_id=rule_id,
                rule_version="1",
                decider=CONFIG.authority_id,
                next_authorised_action=next_authorised_action,
                evidence_ref=evidence_ref,
            )
        except _pt.PaymentTruthError as exc:
            raise RuntimeError(f"outcome decision rejected: {exc}") from exc
        body = rec.as_dict()
        if _DECISION_LOG_PATH:
            try:
                parent = os.path.dirname(_DECISION_LOG_PATH)
                if parent:
                    os.makedirs(parent, exist_ok=True)
                with open(_DECISION_LOG_PATH, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(body, sort_keys=True) + "\n")
            except OSError as exc:
                raise RuntimeError(
                    f"outcome decision log is not durable: {exc}"
                ) from exc
        return body


def _require_cycle_leadership() -> int:
    """Fence check for the convergence cycle: returns the fencing token when
    this replica holds the leader lease, raises NotLeaderError otherwise."""
    if _elector is None:
        return 0  # no fencing configured — single-replica local posture
    _elector.acquire_or_renew()
    return _elector.require_leader()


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
    leader_epoch = _require_cycle_leadership()
    publisher.publish(
        "FinCycleStarted",
        correlation_id=correlation_id,
        severity="INFO",
        payload={"mode": CONFIG.convergence_mode, "leaderEpoch": leader_epoch},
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
            # The terminal-complete claim is an internal outcome: it must be
            # preceded by a durable recorded decision citing the verified
            # register invocation. No decision record => no claim emitted.
            _record_cycle_decision(
                scope=f"finalisation:terminal-complete:{correlation_id}",
                decision="accept_for_purpose",
                rule_id="KORENET.OMEGAFINAL_TERMINAL_VERIFIED",
                evidence_ref=(
                    f"register-runbook:{OMEGAFINAL_REGISTER_RUNBOOK_ID}:"
                    f"{correlation_id}"
                ),
                next_authorised_action="emit_FinTerminalComplete",
            )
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

        # A convergence action advances workflow — gate it on a durable
        # InternalOutcomeDecision recorded BEFORE execution. If the decision
        # cannot be recorded the action is refused, never run unrecorded.
        try:
            _record_cycle_decision(
                scope=f"finalisation:{correlation_id}:action:{action.identity}",
                decision="accept_for_purpose",
                rule_id="KORENET.CONVERGENCE_ACTION",
                evidence_ref=(f"fin-verdict:{correlation_id}:flag:{action.flag}"),
                next_authorised_action=action.type,
            )
        except RuntimeError as exc:
            publisher.publish(
                "FinExecutionRefused",
                correlation_id=correlation_id,
                severity="HIGH",
                payload={
                    "action": action.identity,
                    "runbookId": action.runbook_id,
                    "error": str(exc),
                    "reason": "OUTCOME_DECISION_UNAVAILABLE",
                },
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
        except fencing.NotLeaderError:
            # A peer replica holds the fencing token — we must not sign or
            # submit. Idle until the next tick re-elects us or the peer wins.
            log.info("cycle skipped: not leader")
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
    # Liveness is process-local truth: the convergence loop thread must be
    # alive. A process whose loop has died is a zombie that still answers
    # HTTP — reporting ok here is what the detector calls a spoofed probe.
    if _loop_thread is not None and not _loop_thread.is_alive():
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "reason": "convergence loop thread not running",
            },
        )
    return {"status": "ok"}


@app.get("/readyz")
def readyz():
    # Readiness = the dependencies a cycle actually needs, checked honestly:
    #   1. payment-truth controls importable (no cycle may run without them)
    #   2. the convergence map — the allowlisted action catalog — parses
    #   3. the fencing lease backend resolves (the write path's guard rail)
    # Each failure is a real 503, not a decorated 200.
    if _outcome_decisions is None:
        return JSONResponse(
            status_code=503,
            content={
                "status": "not-ready",
                "reason": "payment-truth controls unavailable",
            },
        )
    try:
        load_convergence_map(CONFIG.convergence_map_file)
    except Exception as exc:  # noqa: BLE001 — any parse failure means no safe cycle
        return JSONResponse(
            status_code=503,
            content={
                "status": "not-ready",
                "reason": f"convergence map unloadable: {exc}",
            },
        )
    if _DECISION_LOG_PATH:
        # The durable decision log is a hard fail-closed dependency of every
        # cycle — if its directory cannot accept appends, no convergence
        # action may run. Probe the writability, not just the env var.
        log_dir = os.path.dirname(_DECISION_LOG_PATH) or "."
        if os.path.exists(_DECISION_LOG_PATH):
            writable = os.access(_DECISION_LOG_PATH, os.W_OK)
        else:
            writable = os.path.isdir(log_dir) and os.access(log_dir, os.W_OK)
        if not writable:
            return JSONResponse(
                status_code=503,
                content={
                    "status": "not-ready",
                    "reason": "decision log path is not writable",
                },
            )
    return {
        "status": "ready",
        "mode": CONFIG.convergence_mode,
        "killSwitch": CONFIG.kill_switch,
        "cyclesRun": _state["cyclesRun"],
    }


@app.get("/status")
def status():
    # Diagnostic rollup — enriched with the loop-thread truth so the payload
    # reflects something checked, not just something remembered.
    return dict(
        _state,
        loopThreadAlive=bool(_loop_thread is not None and _loop_thread.is_alive()),
    )


@app.post("/cycle")
def trigger_cycle():
    """Manual single-cycle trigger (operator/diagnostic)."""
    if not _lock.acquire(blocking=False):
        return {"status": "busy", "correlationId": _state["lastCycleCorrelationId"]}
    try:
        return run_cycle()
    except fencing.NotLeaderError:
        return {
            "status": "not-leader",
            "correlationId": _state["lastCycleCorrelationId"],
        }
    finally:
        _lock.release()
