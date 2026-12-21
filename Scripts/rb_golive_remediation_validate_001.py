#!/usr/bin/env python3
# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

"""RB-GOLIVE-REMEDIATION-VALIDATE-001 — Go-Live 6-step readiness validator.

Runs the pre-GO-LIVE remediation readiness sweep and publishes exactly ONE
readiness verdict event: ``pnr.ready`` (all steps pass) or ``pnr.not.ready``
(anything unverified or failing). This is the explicit "Step 6 — Final
Readiness Check" orchestrator: it evaluates the six remediation steps and emits
the machine-readable verdict downstream consumers gate on.

Doctrine:
- READ + PUBLISH only. This runbook NEVER moves money, NEVER arms/disarms the
  GO-LIVE gate, and NEVER sets customer-visible settlement state. It only reads
  observability/status endpoints and publishes a readiness verdict event.
- Fail-CLOSED: a step that cannot be verified (endpoint unreachable, malformed,
  or missing signal) is treated as NOT ready — you cannot be "ready" on
  something you could not confirm. The verdict is ``pnr.ready`` only when every
  required step is verified PASS.
- Phrase gate: requires ``KORENET_CONFIRMATION_PHRASE`` ==
  ``"CONFIRM RUNBOOK EXECUTION: RB-GOLIVE-REMEDIATION-VALIDATE-001"`` (supplied
  by the runbook-executor after its own confirmation + gate checks).
- No credentials hardcoded. Service Bus uses an explicit connection string
  (``KORENET_SERVICEBUS_CONNECTION``) or Workload Identity
  (``DefaultAzureCredential``). An optional bearer token for the read endpoints
  comes from ``KORENET_API_TOKEN`` / ``parameters.authToken`` only.
- Immutable evidence written under
  ``deployments/sovereign_evidence/golive_remediation/<runbookId>/``.

The six steps evaluated (all READ):
    1. Force CRM Anchor        — every vault anchored to a CRM ticket.
    2. Replay Events           — no unresolved event gaps / reconciliation breaks.
    3. Enable Oracle           — proof-of-reserves attached to liquidity.
    4. Lock Execution          — PNR execution gate present + fail-closed.
    5. Shadow Validation       — human-vs-agent shadow attestation passed.
    6. Final Readiness         — aggregate verdict (this emission).

Parameters (KORENET_RUNBOOK_PARAMETERS JSON object):
    apiBase            : optional base URL for settlement read endpoints
                         (default http://korenet-api.default.svc.cluster.local).
    pnrBase            : optional base URL for /api/v1/pnr/go-live/status
                         (default: PNR_PREFLIGHT_URL env, else apiBase).
    authToken          : optional bearer token for the settlement endpoints.
    pnrToken           : optional bearer token for PNR ops status
                         (default: PNR_PREFLIGHT_TOKEN / SENTINEL_BEARER env).
    crmStatusUrl       : optional URL returning {"ok": true, ...} for Step 1.
    oracleStatusUrl    : optional URL returning {"ok": true, ...} for Step 3.
    shadowStatusUrl    : optional URL returning {"ok": true, ...} for Step 5.
    dryRun             : optional bool (default false) — evaluate + write evidence,
                         do NOT publish the verdict event.
    approvedExecution  : required true for a non-dry-run publish.
    namespace          : optional Service Bus namespace (default korenet-servicebus-premium).
    topic              : optional topic name (default pnr.readiness).
    window             : optional settlement window identifier required by the
                         reconciliation/exceptions endpoints (default 24h;
                         env KORENET_SETTLEMENT_WINDOW).
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-GOLIVE-REMEDIATION-VALIDATE-001"
DEFAULT_NAMESPACE = "korenet-servicebus-premium"
# The readiness verdict is published to the canonical PNR event topic
# (korenet-pnr-events) with subject=eventType (pnr.ready / pnr.not.ready) so the
# existing PNR consumers can filter it. A standalone "pnr.readiness" topic has no
# subscribers, so the verdict would land with no consumer (verified 2026-07-23:
# korenet-pnr-events has 8 subscriptions, pnr.readiness has 0). The pnr.ready /
# pnr.not.ready events are declared alongside the other pnr.* events in
# config/pnr/pnr-control-plane.yaml, which share this event bus.
DEFAULT_TOPIC = "korenet-pnr-events"
# The /api/v1/korenet/settlement/* observability routes (reconciliation, exceptions,
# totals) are served by the korenet FastAPI app, reachable in-cluster at
# korenet-infrastructure-fastapi.default:8000. The .NET korenet-api gateway
# (korenet-api.default:8080) returns HTTP 404 for ALL of these paths, so it must
# NOT be used as the default base (verified 2026-07-23).
DEFAULT_API_BASE = (
    "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000"
)
# The settlement reconciliation/exceptions endpoints REQUIRE a ?window= identifier.
DEFAULT_WINDOW = "24h"
READY_EVENT = "pnr.ready"
NOT_READY_EVENT = "pnr.not.ready"
HTTP_TIMEOUT_SECONDS = 10


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y", "on"}:
        return True
    if text in {"0", "false", "no", "n", "off"}:
        return False
    return default


@dataclass
class RunbookContext:
    runbook_id: str
    correlation_id: str
    confirmation_phrase: str
    repo_root: Path
    parameters: dict[str, Any] = field(default_factory=dict)

    def _param(self, *names: str) -> Any:
        for name in names:
            if name in self.parameters and self.parameters[name] not in (None, ""):
                return self.parameters[name]
        return None

    @property
    def dry_run(self) -> bool:
        return parse_bool(self._param("dryRun", "dry_run"), False)

    @property
    def approved_execution(self) -> bool:
        return parse_bool(self._param("approvedExecution", "approved_execution"), False)

    @property
    def namespace(self) -> str:
        return str(
            self._param("namespace")
            or os.environ.get("KORENET_SERVICEBUS_NAMESPACE")
            or DEFAULT_NAMESPACE
        ).strip()

    @property
    def topic(self) -> str:
        return str(self._param("topic") or DEFAULT_TOPIC).strip()

    @property
    def window(self) -> str:
        # Settlement window identifier required by the reconciliation/exceptions
        # endpoints. Free-form string matched by the backend (e.g. "24h").
        return str(
            self._param("window")
            or os.environ.get("KORENET_SETTLEMENT_WINDOW")
            or DEFAULT_WINDOW
        ).strip()

    @property
    def api_base(self) -> str:
        return str(
            self._param("apiBase", "api_base")
            or os.environ.get("KORENET_API_BASE")
            or DEFAULT_API_BASE
        ).rstrip("/")

    @property
    def pnr_base(self) -> str:
        # PNR go-live status is served by the PNR ops service (koreops-pnr), NOT
        # the settlement API. Prefer an explicit param, then the executor's own
        # PNR_PREFLIGHT_URL (the same endpoint its preflight authenticates to),
        # then fall back to api_base.
        return str(
            self._param("pnrBase", "pnr_base")
            or os.environ.get("PNR_PREFLIGHT_URL")
            or self.api_base
        ).rstrip("/")

    @property
    def auth_token(self) -> str:
        # Settlement / general read token.
        return str(
            self._param("authToken", "auth_token")
            or os.environ.get("KORENET_API_TOKEN")
            or ""
        ).strip()

    @property
    def pnr_token(self) -> str:
        # PNR ops read token (SENTINEL_BEARER / sentinel.admin JWT). Reuses the
        # executor's own PNR preflight token so the readiness check reads PNR
        # status the same authenticated way the executor's preflight does.
        return str(
            self._param("pnrToken", "pnr_token")
            or os.environ.get("PNR_PREFLIGHT_TOKEN")
            or os.environ.get("SENTINEL_BEARER")
            or self.auth_token
        ).strip()


def load_context() -> RunbookContext:
    runbook_id = os.environ.get("KORENET_RUNBOOK_ID", "").strip()
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "").strip()
    confirmation_phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "").strip()
    repo_root = Path(
        os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1])
    ).resolve()

    raw_parameters = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        parameters = json.loads(raw_parameters)
        if not isinstance(parameters, dict):
            raise ValueError("KORENET_RUNBOOK_PARAMETERS must decode to a JSON object")
    except Exception as exc:
        raise RuntimeError(
            f"Invalid KORENET_RUNBOOK_PARAMETERS payload: {exc}"
        ) from exc

    if not runbook_id:
        raise RuntimeError("Missing KORENET_RUNBOOK_ID")
    if not correlation_id:
        raise RuntimeError("Missing KORENET_CORRELATION_ID")
    if not confirmation_phrase:
        raise RuntimeError("Missing KORENET_CONFIRMATION_PHRASE")

    expected_phrase = f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
    if confirmation_phrase != expected_phrase:
        raise RuntimeError(
            "Confirmation phrase mismatch. "
            f"Expected '{expected_phrase}', got '{confirmation_phrase}'."
        )

    return RunbookContext(
        runbook_id=runbook_id,
        correlation_id=correlation_id,
        confirmation_phrase=confirmation_phrase,
        repo_root=repo_root,
        parameters=parameters,
    )


def http_get_json(
    url: str, token: str = ""
) -> tuple[dict[str, Any] | None, str | None]:
    """Best-effort GET returning (json_or_none, error_or_none). Never raises."""
    req = urllib.request.Request(url, method="GET")
    req.add_header("Accept", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_SECONDS) as resp:
            body = resp.read().decode("utf-8", errors="replace")
        data = json.loads(body)
        if not isinstance(data, dict):
            return None, "response was not a JSON object"
        return data, None
    except urllib.error.HTTPError as exc:  # non-2xx
        return None, f"HTTP {exc.code}"
    except (urllib.error.URLError, TimeoutError) as exc:  # unreachable / timeout
        return None, f"unreachable: {exc}"
    except (ValueError, json.JSONDecodeError) as exc:  # bad JSON
        return None, f"malformed JSON: {exc}"
    except Exception as exc:  # never raise out of a read
        return None, f"read error: {exc}"


def _step(name: str, status: str, detail: str, source: str) -> dict[str, Any]:
    # status is one of PASS / FAIL / UNVERIFIED. Only PASS counts as ready.
    return {"step": name, "status": status, "detail": detail, "source": source}


def _optional_ok_check(
    ctx: RunbookContext, url: Any, name: str
) -> dict[str, Any] | None:
    """Evaluate an optional {"ok": true} status URL. None if no URL supplied."""
    if not url:
        return None
    data, err = http_get_json(str(url), ctx.auth_token)
    if err is not None:
        return _step(name, "UNVERIFIED", f"status URL not readable ({err})", str(url))
    ok = parse_bool(data.get("ok"), False)
    return _step(
        name,
        "PASS" if ok else "FAIL",
        (
            "status endpoint reported ok"
            if ok
            else f"status endpoint reported not-ok: {data}"
        ),
        str(url),
    )


def evaluate_steps(ctx: RunbookContext) -> list[dict[str, Any]]:
    """Read live signals and grade the six remediation steps. Fail-closed."""
    pnr, pnr_err = http_get_json(
        f"{ctx.pnr_base}/api/v1/pnr/go-live/status", ctx.pnr_token
    )
    window_qs = urllib.parse.urlencode({"window": ctx.window})
    recon, recon_err = http_get_json(
        f"{ctx.api_base}/api/v1/korenet/settlement/reconciliation?{window_qs}",
        ctx.auth_token,
    )
    exceptions, exc_err = http_get_json(
        f"{ctx.api_base}/api/v1/korenet/settlement/exceptions?{window_qs}",
        ctx.auth_token,
    )

    steps: list[dict[str, Any]] = []

    # STEP 1 — Force CRM Anchor.
    crm_override = ctx._param("crmStatusUrl", "crm_status_url")
    crm_step = _optional_ok_check(ctx, crm_override, "1-force-crm-anchor")
    if crm_step is None:
        if pnr_err is not None:
            crm_step = _step(
                "1-force-crm-anchor",
                "UNVERIFIED",
                f"PNR status unreadable ({pnr_err}); no crmStatusUrl supplied",
                "pnr.go-live.status",
            )
        elif parse_bool((pnr or {}).get("crmAnchored"), False):
            crm_step = _step(
                "1-force-crm-anchor",
                "PASS",
                "PNR status reports crmAnchored=true",
                "pnr.go-live.status",
            )
        else:
            crm_step = _step(
                "1-force-crm-anchor",
                "UNVERIFIED",
                "PNR status does not expose crmAnchored=true and no crmStatusUrl supplied",
                "pnr.go-live.status",
            )
    steps.append(crm_step)

    # STEP 2 — Replay Events (no unresolved gaps / reconciliation breaks).
    if recon_err is not None or exc_err is not None:
        steps.append(
            _step(
                "2-replay-events",
                "UNVERIFIED",
                f"reconciliation ({recon_err}) / exceptions ({exc_err}) not readable",
                "settlement.reconciliation+exceptions",
            )
        )
    else:

        def valid_count(value):
            if type(value) is int and value >= 0:
                return value
            if isinstance(value, str) and value.isascii() and value.isdecimal():
                return int(value)
            return None

        # The settlement API wraps payloads in a {"data": {...}} envelope.
        recon_data = (recon or {}).get("data") if isinstance(recon, dict) else None
        exc_data = (
            (exceptions or {}).get("data") if isinstance(exceptions, dict) else None
        )
        recon_src = recon_data if isinstance(recon_data, dict) else (recon or {})
        exc_src = exc_data if isinstance(exc_data, dict) else (exceptions or {})
        breaks = recon_src.get(
            "breaks",
            recon_src.get("mismatches", recon_src.get("unreconciled")),
        )
        open_exceptions = exc_src.get(
            "open",
            exc_src.get("count", exc_src.get("totalExceptions")),
        )
        if open_exceptions is None and isinstance(exc_src.get("exceptions"), list):
            counts = [
                valid_count(row.get("count")) if isinstance(row, dict) else None
                for row in exc_src["exceptions"]
            ]
            if all(count is not None for count in counts):
                open_exceptions = sum(counts)
        breaks_n = valid_count(breaks)
        exc_n = valid_count(open_exceptions)
        if breaks is None and isinstance(recon_src.get("recon"), list):
            rows = recon_src["recon"]
            counts = [
                valid_count(row.get("count")) if isinstance(row, dict) else None
                for row in rows
            ]
            if all(count is not None for count in counts) and all(
                row.get("recon_status") in {"reconciled", "unreconciled"}
                for row in rows
            ):
                breaks_n = sum(
                    count
                    for row, count in zip(rows, counts)
                    if row["recon_status"] == "unreconciled"
                )
        if open_exceptions is None and isinstance(exc_src.get("openExceptions"), list):
            counts = [
                valid_count(row.get("count")) if isinstance(row, dict) else None
                for row in exc_src["openExceptions"]
            ]
            if all(count is not None for count in counts):
                exc_n = sum(counts)
        if breaks_n is None or exc_n is None:
            steps.append(
                _step(
                    "2-replay-events",
                    "UNVERIFIED",
                    "Reconciliation or exception counters missing or invalid",
                    "settlement.reconciliation+exceptions",
                )
            )
        elif breaks_n == 0 and exc_n == 0:
            steps.append(
                _step(
                    "2-replay-events",
                    "PASS",
                    "0 reconciliation breaks, 0 open exceptions",
                    "settlement.reconciliation+exceptions",
                )
            )
        else:
            steps.append(
                _step(
                    "2-replay-events",
                    "FAIL",
                    f"{breaks_n} reconciliation break(s), {exc_n} open exception(s) — replay/recover before GO-LIVE",
                    "settlement.reconciliation+exceptions",
                )
            )

    # STEP 3 — Enable Oracle (proof-of-reserves attached to liquidity).
    oracle_override = ctx._param("oracleStatusUrl", "oracle_status_url")
    oracle_step = _optional_ok_check(ctx, oracle_override, "3-enable-oracle")
    if oracle_step is None:
        if pnr_err is not None:
            oracle_step = _step(
                "3-enable-oracle",
                "UNVERIFIED",
                f"PNR status unreadable ({pnr_err}); no oracleStatusUrl supplied",
                "pnr.go-live.status",
            )
        elif parse_bool((pnr or {}).get("oracleProofAttached"), False):
            oracle_step = _step(
                "3-enable-oracle",
                "PASS",
                "PNR status reports oracleProofAttached=true",
                "pnr.go-live.status",
            )
        else:
            oracle_step = _step(
                "3-enable-oracle",
                "UNVERIFIED",
                "no proof-of-reserves signal and no oracleStatusUrl supplied",
                "pnr.go-live.status",
            )
    steps.append(oracle_step)

    # STEP 4 — Lock Execution (PNR gate present + fail-closed).
    if pnr_err is not None:
        steps.append(
            _step(
                "4-lock-execution",
                "UNVERIFIED",
                f"PNR go-live status not readable ({pnr_err})",
                "pnr.go-live.status",
            )
        )
    else:
        pnr_obj = pnr or {}
        has_state = "state" in pnr_obj
        has_kill = "killSwitchArmed" in pnr_obj
        if not (has_state and has_kill):
            steps.append(
                _step(
                    "4-lock-execution",
                    "FAIL",
                    "PNR status missing state/killSwitchArmed — execution lock not fail-closed",
                    "pnr.go-live.status",
                )
            )
        elif parse_bool(pnr_obj.get("killSwitchArmed"), False):
            steps.append(
                _step(
                    "4-lock-execution",
                    "FAIL",
                    "kill-switch is ARMED — execution is globally blocked (not ready)",
                    "pnr.go-live.status",
                )
            )
        else:
            steps.append(
                _step(
                    "4-lock-execution",
                    "PASS",
                    f"execution gate present, state={pnr_obj.get('state')!r}, kill-switch disarmed",
                    "pnr.go-live.status",
                )
            )

    # STEP 5 — Shadow Validation (human-vs-agent attestation passed).
    shadow_override = ctx._param("shadowStatusUrl", "shadow_status_url")
    shadow_step = _optional_ok_check(ctx, shadow_override, "5-shadow-validation")
    if shadow_step is None:
        if pnr_err is not None:
            shadow_step = _step(
                "5-shadow-validation",
                "UNVERIFIED",
                f"PNR status unreadable ({pnr_err}); no shadowStatusUrl supplied",
                "pnr.go-live.status",
            )
        elif parse_bool((pnr or {}).get("shadowAttestationValid"), False):
            shadow_step = _step(
                "5-shadow-validation",
                "PASS",
                "PNR status reports shadowAttestationValid=true",
                "pnr.go-live.status",
            )
        else:
            shadow_step = _step(
                "5-shadow-validation",
                "UNVERIFIED",
                "no shadow attestation signal and no shadowStatusUrl supplied",
                "pnr.go-live.status",
            )
    steps.append(shadow_step)

    return steps


def build_verdict(ctx: RunbookContext, steps: list[dict[str, Any]]) -> dict[str, Any]:
    failing = [s["step"] for s in steps if s["status"] == "FAIL"]
    unverified = [s["step"] for s in steps if s["status"] == "UNVERIFIED"]
    ready = not failing and not unverified
    event_type = READY_EVENT if ready else NOT_READY_EVENT
    return {
        "eventType": event_type,
        "ready": ready,
        "verdict": "READY" if ready else "NOT_READY",
        "failing": failing,
        "unverified": unverified,
        "steps": steps,
        "evaluatedAt": utc_now_iso(),
        "runbookId": ctx.runbook_id,
        "correlationId": ctx.correlation_id,
        "source": ctx.runbook_id,
    }


def publish_verdict(ctx: RunbookContext, verdict: dict[str, Any]) -> dict[str, Any]:
    """Publish the single readiness verdict event. Fail-closed on any error."""
    from azure.servicebus import ServiceBusClient, ServiceBusMessage

    conn = os.environ.get("KORENET_SERVICEBUS_CONNECTION", "").strip()
    if conn:
        client = ServiceBusClient.from_connection_string(conn)
    else:
        from azure.identity import DefaultAzureCredential

        fqns = f"{ctx.namespace}.servicebus.windows.net"
        client = ServiceBusClient(
            fully_qualified_namespace=fqns, credential=DefaultAzureCredential()
        )

    with client:
        sender = client.get_topic_sender(topic_name=ctx.topic)
        with sender:
            msg = ServiceBusMessage(
                json.dumps(verdict, ensure_ascii=False),
                content_type="application/json",
                subject=verdict["eventType"],
                correlation_id=ctx.correlation_id,
                application_properties={
                    "eventType": verdict["eventType"],
                    "verdict": verdict["verdict"],
                    "runbookId": ctx.runbook_id,
                },
            )
            sender.send_messages(msg)

    return {
        "namespace": ctx.namespace,
        "topic": ctx.topic,
        "published": 1,
        "eventType": verdict["eventType"],
    }


def resolve_evidence_dir(context: RunbookContext) -> Path:
    """Return the first writable evidence directory, preferring the sovereign
    evidence tree. Falls back to KORENET_EVIDENCE_DIR then a temp dir so a
    read-only /app (non-root container) never fails the readiness check; the
    actual path used is recorded in the execution summary.
    """
    leaf = Path("golive_remediation") / context.runbook_id
    candidates: list[Path] = []
    env_dir = os.environ.get("KORENET_EVIDENCE_DIR", "").strip()
    if env_dir:
        candidates.append(Path(env_dir) / leaf)
    candidates.append(context.repo_root / "deployments" / "sovereign_evidence" / leaf)
    candidates.append(Path(tempfile.gettempdir()) / "korenet_evidence" / leaf)

    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / ".write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            return candidate
        except OSError:
            continue
    raise RuntimeError("no writable evidence directory available")


def main() -> int:
    context = load_context()
    steps = evaluate_steps(context)
    verdict = build_verdict(context, steps)

    if context.dry_run:
        mode = "DRY_RUN"
        publish_result: dict[str, Any] = {"published": 0, "skipped": "dryRun"}
    else:
        if not context.approved_execution:
            raise RuntimeError(
                "Non-dry-run publish requires parameters.approvedExecution=true "
                "(set dryRun=true to evaluate without publishing the verdict)."
            )
        mode = "PUBLISHED"
        publish_result = publish_verdict(context, verdict)

    evidence_root = resolve_evidence_dir(context)

    payload = {
        "runbookId": context.runbook_id,
        "correlationId": context.correlation_id,
        "timestamp": utc_now_iso(),
        "status": "COMPLETED_LOCAL",
        "mode": mode,
        "movesMoney": False,
        "setsCustomerVisible": False,
        "verdict": verdict["verdict"],
        "ready": verdict["ready"],
        "emitted": verdict["eventType"],
        "failing": verdict["failing"],
        "unverified": verdict["unverified"],
        "publish": publish_result,
        "evidencePath": str(evidence_root),
        "steps": steps,
    }

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (evidence_root / f"readiness_verdict_{stamp}.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )

    print(json.dumps(payload, ensure_ascii=False))
    # The readiness CHECK completing is success (exit 0) even when the verdict is
    # NOT_READY — a not-ready verdict is a valid, published outcome, not a runbook
    # failure. The executor records COMPLETED; downstream consumers gate on the
    # emitted pnr.ready / pnr.not.ready event.
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        err_payload = {
            "runbookId": RUNBOOK_ID,
            "timestamp": utc_now_iso(),
            "status": "FAILED",
            "error": str(exc),
        }
        print(json.dumps(err_payload, ensure_ascii=False), file=sys.stderr)
        raise
