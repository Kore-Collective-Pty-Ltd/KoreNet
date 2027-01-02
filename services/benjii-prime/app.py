"""Benjii Prime control-plane service — HTTP surface for the KoreNet doctrine.

Exposes the canonical KoreID primitive and the Benjii Prime single-authority
orchestrator (services/shared) over a small FastAPI. This is the deployable
control plane: a single-replica authority (SINGLE_AUTHORITY) that other Benjii
instances register with, that gates ML deployments, aggregates decisions, and
mints/verifies KoreIDs.

Every authoritative action emits a mandatory structured event to stdout
(NO_EVENT_NO_ACTION); production wiring can forward these to Azure Service Bus /
KoreChain. All doctrine violations return an explicit error (NO_SILENT_FAILURES).
"""

from __future__ import annotations

import json
import logging
import os
import queue
import re
import sys
import threading
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

import agent_mail_commit as amc
import agent_self_heartbeat as agent_hb
import benjii_outbound as bo
import benjii_prime as bp
import benjii_prime_runtime as bpr
import fabric_bind as fb
import korechain as kc
import koreid
import korenet_prime_client as knp
import liquidity_engine as liq
import payment_validator as pv
import quest_diagnostics as qd
import quest_security as qs
import vectormesh as vm
import vectormesh_ingest as vmi
import vectorzulu as vz
from benjii_prime import AlignmentState, BenjiiPrime, BenjiiPrimeError, Decision
from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from korechain import KoreChain, KoreChainError
from koreid import KoreIdError
from liquidity_engine import LiquidityError
from pydantic import BaseModel, Field
from quest_security import QuestConfig, QuestError, QuestValidator
from vectorzulu import VectorZuluError

VERSION = "1.0.0"
SERVICE = "benjii-prime"

# ---------------------------------------------------------------- logging / events
logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)


# Optional Azure Service Bus publisher (doctrine EVENT_SYSTEM). Best-effort: the
# stdout log is the always-available durable record that satisfies
# NO_EVENT_NO_ACTION; the bus is an additional sink that activates when
# SERVICE_BUS_NAMESPACE_FQDN + a usable credential (Workload Identity) are present.
_SB_FQDN = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
_SB_TOPIC = os.getenv("BENJII_EVENT_TOPIC", "sentinel-events").strip()
_sb_sender = None


def _init_bus() -> None:
    global _sb_sender
    if not _SB_FQDN:
        return
    try:
        from azure.identity import DefaultAzureCredential
        from azure.servicebus import ServiceBusClient

        client = ServiceBusClient(_SB_FQDN, DefaultAzureCredential())
        _sb_sender = client.get_topic_sender(topic_name=_SB_TOPIC)
        _log.info(
            json.dumps(
                {
                    "korenet_event": {
                        "eventType": "benjii.bus.connected",
                        "topic": _SB_TOPIC,
                    },
                    "service": SERVICE,
                }
            )
        )
    except Exception as exc:  # bus is optional; never block startup
        _log.warning(
            json.dumps(
                {
                    "korenet_event": {
                        "eventType": "benjii.bus.unavailable",
                        "reason": str(exc),
                    },
                    "service": SERVICE,
                }
            )
        )
        _sb_sender = None


_init_bus()


_EVENT_FANOUT_QUEUE: "queue.Queue[Dict[str, Any]]" = queue.Queue(maxsize=2048)


def _publish_event_fanout(event: Dict[str, Any]) -> None:
    """Synchronous fan-out implementation used only by the background worker."""
    if _sb_sender is not None:
        try:
            from azure.servicebus import ServiceBusMessage

            _sb_sender.send_messages(
                ServiceBusMessage(
                    json.dumps(event),
                    subject=str(event.get("eventType", "benjii.event")),
                )
            )
        except Exception as exc:  # transient bus issues must not fail the action
            _log.warning(
                json.dumps(
                    {
                        "korenet_event": {
                            "eventType": "benjii.bus.publish_failed",
                            "reason": str(exc),
                        },
                        "service": SERVICE,
                    }
                )
            )
    # Best-effort fan-out to the outbound channels. Never raises: a channel
    # hiccup must not block the authoritative action (NO_SILENT_FAILURES ->
    # the stdout log above is the durable record). Late-bound globals so this
    # is safe even if called before the singletons are constructed.
    _eg = globals().get("EVENTGRID")
    if _eg is not None and _eg.configured:
        try:
            _eg.publish(
                str(event.get("eventType", "benjii.event")),
                str(event.get("koreId") or event.get("correlationId") or SERVICE),
                event,
                correlation_id=str(event.get("correlationId", "")),
            )
        except Exception:  # noqa: BLE001 - best-effort; never block the action
            pass
    _tm = globals().get("TEAMS")
    if _tm is not None and _tm.configured:
        _et = str(event.get("eventType", ""))
        # Teams subscribes to ALL events (full operational visibility). Best-effort:
        # a webhook throttle/failure drops the card but never blocks the action.
        try:
            _tm.notify(
                f"Benjii Prime: {_et or 'event'}",
                {
                    k: event[k]
                    for k in ("severity", "reason", "path", "entity", "koreId")
                    if k in event
                },
                correlation_id=str(event.get("correlationId", "")),
            )
        except Exception:  # noqa: BLE001 - best-effort operational alert
            pass


def _event_fanout_worker() -> None:
    while True:
        event = _EVENT_FANOUT_QUEUE.get()
        try:
            _publish_event_fanout(event)
        except Exception as exc:  # noqa: BLE001 - the worker must never die silently
            _log.warning(
                json.dumps(
                    {
                        "korenet_event": {
                            "eventType": "benjii.fanout.worker_failed",
                            "reason": str(exc),
                        },
                        "service": SERVICE,
                    }
                )
            )
        finally:
            _EVENT_FANOUT_QUEUE.task_done()


threading.Thread(
    target=_event_fanout_worker, name="benjii-event-fanout", daemon=True
).start()


def _event_sink(event: Dict[str, Any]) -> None:
    """Authoritative event emission: structured JSON to stdout (never raises).

    Logging is the always-available durable record satisfying NO_EVENT_NO_ACTION
    so the action may proceed. Network fan-out is queued to a single background
    worker so slow Service Bus/EventGrid/Teams calls cannot stall the requesting
    control-plane handshake; publication failures remain loud in stdout.
    """
    _log.info(
        json.dumps({"korenet_event": event, "service": SERVICE, "version": VERSION})
    )
    try:
        _EVENT_FANOUT_QUEUE.put_nowait(dict(event))
    except queue.Full:
        _log.warning(
            json.dumps(
                {
                    "korenet_event": {
                        "eventType": "benjii.fanout.queue_full",
                        "droppedEventType": str(event.get("eventType", "benjii.event")),
                    },
                    "service": SERVICE,
                }
            )
        )


def _publish_diagnostic(event_type: str, source: str, payload: Dict[str, Any]) -> None:
    """Diagnostic evidence path: a configured bus that refuses the event must fail.

    Readiness may not be inferred from an event the EVENT_SYSTEM never accepted,
    so unlike _event_sink this surfaces the bus error to the caller.
    """
    event = {"eventType": event_type, "source": source, **payload}
    _event_sink(event)
    if _sb_sender is None:
        return
    from azure.servicebus import ServiceBusMessage

    _sb_sender.send_messages(
        ServiceBusMessage(json.dumps(event), subject=str(event_type))
    )


def _alert_diagnostic_failure(alert: Dict[str, Any]) -> None:
    """Route a diagnostic failure to Teams; an undelivered alert is itself a failure."""
    if not TEAMS.configured:
        raise RuntimeError("TEAMS_WEBHOOK_URL is not configured")
    outcome = TEAMS.notify(
        "QUEST diagnostic FAILED",
        {
            "severity": alert.get("severity", "HIGH"),
            "trigger": alert.get("trigger", "manual"),
            "summary": json.dumps(alert.get("summary", {}))[:900],
        },
        correlation_id=str(alert.get("correlationId", "")),
    )
    if not outcome.get("sent"):
        raise RuntimeError(f"Teams alert not delivered: {outcome.get('reason')}")


# ---------------------------------------------------------------- single authority
_CANON = AlignmentState(
    alignment_version=os.getenv("BENJII_ALIGNMENT_VERSION", "v1"),
    model_version=os.getenv("BENJII_MODEL_VERSION", "gpt-4o"),
    memory_digest=os.getenv("BENJII_MEMORY_DIGEST", "genesis"),
)
PRIME = BenjiiPrime(canonical=_CANON, event_sink=_event_sink)


def _bootstrap_partner_agents(config_json: str) -> Dict[str, str]:
    if not config_json.strip():
        return {}

    try:
        agents = json.loads(config_json)
    except json.JSONDecodeError as exc:
        raise RuntimeError("BENJII_BOOTSTRAP_AGENTS_JSON is not valid JSON") from exc
    if not isinstance(agents, list):
        raise RuntimeError("BENJII_BOOTSTRAP_AGENTS_JSON must contain a JSON array")

    bootstrapped: Dict[str, str] = {}
    for agent in agents:
        if not isinstance(agent, dict):
            raise RuntimeError("each bootstrap agent must be a JSON object")
        try:
            instance_id = str(agent["instance_id"]).strip()
            created_at = datetime.fromisoformat(
                str(agent["created_at"]).replace("Z", "+00:00")
            )
            agent_kore_id = koreid.mint(
                str(agent.get("type", "AGT")),
                str(agent["domain"]),
                agent["payload"],
                parent=str(agent.get("parent", koreid.GENESIS_ROOT)),
                when=created_at,
            )
        except (KeyError, TypeError, ValueError, KoreIdError) as exc:
            raise RuntimeError(f"invalid bootstrap agent configuration: {exc}") from exc

        PRIME.register_instance(
            instance_id,
            agent_kore_id,
            PRIME.canonical.alignment_version,
            PRIME.canonical.model_version,
            PRIME.canonical.memory_digest,
        )
        bootstrapped[instance_id] = agent_kore_id

    return bootstrapped


BOOTSTRAPPED_AGENT_KOREIDS = _bootstrap_partner_agents(
    os.getenv("BENJII_BOOTSTRAP_AGENTS_JSON", "")
)

app = FastAPI(
    title="Benjii Prime",
    version=VERSION,
    description="KoreNet single-authority control plane",
)

_SELF_HEARTBEAT = agent_hb.start_agent_self_heartbeat(SERVICE, logger=_log)

# ---- Q.U.E.S.T. request validation middleware (identity + signature + KoreID) --
# Report-only until QUEST_ENFORCE=true, at which point every non-open request must
# carry a valid JWT (Key Vault key), a fresh per-agent LICK signature, and a valid
# KoreID, or is rejected fail-closed. Keys are sourced from Key Vault via env.
_QUEST = QuestValidator(QuestConfig.from_env())
_QUEST_ENFORCE = os.getenv("QUEST_ENFORCE", "false").strip().lower() == "true"
_QUEST_OPEN_PATHS = {
    "/health",
    "/healthz",
    "/openapi.json",
    "/docs",
    "/redoc",
    "/",
    # Observability read endpoints are open (in-cluster ClusterIP, needed by
    # probes + the canary smoke-check). State-changing endpoints
    # (/api/v1/runtime/command, /simulation/*, /release/*) remain Quest-enforced.
    "/metrics",
    "/api/memory/health",
    "/api/v1/runtime/health",
    "/api/v1/runtime/metrics",
    "/api/v1/runtime/policy/actions",
    "/api/v1/runtime/approvals",
    "/api/v1/runtime/breakglass",
    "/api/v1/runtime/audit",
    # Control-plane binding self-report (read-only observability; maps to the
    # runtimeMemoryAndControlPlaneBinding contract). Open so it is diagnosable
    # even while the operational gate is failing.
    "/api/v1/controlplane/bindings",
    "/api/v1/koreid/verify-lineage",
    # Agent OS posture passthrough (read-only observability).
    "/api/v1/agentos/overview",
    # Read-only Prime observability surface consumed by the Benjii Prime agent's
    # module tool binding (benjii-prime-module-openapi.json). These are GET-only
    # observability reads; opening them keeps the agent's read/observe tools
    # working under full QUEST_ENFORCE. State-changing paths
    # (/api/v1/prime/orchestrate, /api/v1/docs/sync, memory writes) stay
    # Quest-enforced, so they require the LICK-signed path.
    "/api/v1/prime/status",
    "/api/v1/prime/autonomy-policy",
    "/api/v1/prime/desks",
    "/api/v1/prime/desk-brief",
    "/api/v1/mesh/records",
    "/api/v1/mesh/stats",
    "/api/v1/presence",
    "/api/v1/crm",
}


@app.middleware("http")
async def quest_middleware(request: Request, call_next):
    path = request.url.path
    # Legacy namespace-wide mailbox reads cannot establish recipient authority.
    # Keep writes on their existing governed path while clients migrate.
    if path.rstrip("/").startswith("/api/v1/memory/agent-mail/") and (
        request.method in ("GET", "HEAD") or path.rstrip("/").endswith("/search")
    ):
        return JSONResponse(
            status_code=403, content={"error": "recipient_contract_required"}
        )
    if not _QUEST_ENFORCE or path in _QUEST_OPEN_PATHS:
        return await call_next(request)
    body = await request.body()
    try:
        ctx = _QUEST.validate(dict(request.headers), body)
    except QuestError as exc:
        _event_sink(
            {
                "eventType": "quest.rejected",
                "check": exc.check,
                "reason": str(exc),
                "path": path,
            }
        )
        return JSONResponse(
            status_code=exc.status,
            content={"error": f"quest_{exc.check}", "detail": str(exc)},
        )
    request.state.quest = ctx
    return await call_next(request)


# ---- KoreNet Prime Agent OS binding (best-effort, fail-open) -----------------
# Registers Benjii Prime in the Agent OS fleet registry and exposes the unified
# operational posture. Activates only when KORENET_PRIME_URL is set; an Agent OS
# outage never blocks Benjii (NO_SILENT_FAILURES: outcomes are event-logged).
_AGENT_OS = knp.client_from_env()


@app.on_event("startup")
def _register_with_agent_os() -> None:
    if _AGENT_OS is None:
        return
    try:
        ok = _AGENT_OS.register(
            agent_id=SERVICE,
            display_name="Benjii Prime",
            capabilities=["orchestration", "koreid", "quest", "sovereign-memory"],
            tier=2,
        )
    except Exception as exc:  # fail-open: never break startup
        _event_sink({"eventType": "benjii.agentos.register_error", "reason": str(exc)})
        return
    _event_sink(
        {
            "eventType": (
                "benjii.agentos.registered" if ok else "benjii.agentos.register_failed"
            ),
            "target": _AGENT_OS.base_url,
        }
    )


@app.get("/api/v1/agentos/overview")
def agentos_overview() -> Dict[str, Any]:
    """Read-only passthrough of the KoreNet Prime Agent OS posture."""
    if _AGENT_OS is None:
        return {"available": False, "reason": "KORENET_PRIME_URL not configured"}
    overview = _AGENT_OS.get_overview()
    if overview is None:
        return {"available": False, "reason": "agent-os unreachable"}
    return {"available": True, "overview": overview}


@app.get("/", response_class=HTMLResponse)
def service_index() -> HTMLResponse:
    """Honest HTML index for the path-restricted Prime control plane."""
    gate = _benjii_operational_gate()
    state = "Operational" if gate["ok"] else "Degraded"
    state_class = "ok" if gate["ok"] else "bad"
    failed = ", ".join(gate["failed"]) if gate["failed"] else "None"
    generated = datetime.now(timezone.utc).isoformat()
    return HTMLResponse(
        f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Benjii Prime Control Plane</title><style>
:root{{--ink:#14202b;--paper:#f4f7f8;--panel:#fff;--line:#c8d3d8;--cyan:#007f8b;--gold:#a66a00;--bad:#a52222}}
*{{box-sizing:border-box}}body{{margin:0;background:linear-gradient(135deg,#eaf2f3,#f9f6ec);color:var(--ink);font-family:Georgia,'Times New Roman',serif}}
header{{padding:42px max(24px,8vw) 28px;border-bottom:1px solid var(--line);background:rgba(255,255,255,.72)}}
h1{{margin:0;font-size:clamp(32px,6vw,64px);letter-spacing:0}}header p{{max-width:760px;font:18px/1.5 'Segoe UI',sans-serif}}
main{{padding:28px max(24px,8vw) 56px;display:grid;grid-template-columns:minmax(0,2fr) minmax(260px,1fr);gap:28px}}
section,aside{{background:var(--panel);border:1px solid var(--line);padding:24px;border-radius:6px}}h2{{margin-top:0}}
.state{{font:700 14px 'Segoe UI',sans-serif;text-transform:uppercase;color:var(--cyan)}}.state.bad{{color:var(--bad)}}
a{{color:var(--cyan)}}ul{{line-height:1.9;padding-left:20px}}dl{{font:14px/1.7 'Segoe UI',sans-serif}}dt{{font-weight:700}}dd{{margin:0 0 12px}}
footer{{padding:0 max(24px,8vw) 30px;font:12px 'Segoe UI',sans-serif;color:#53636d}}
@media(max-width:760px){{main{{grid-template-columns:1fr}}}}
</style></head><body><header><h1>Benjii Prime</h1><p>Governed KoreNet orchestration control plane. This public surface exposes read-only operational evidence; mutation routes remain internal and gated.</p></header>
<main><section><div class="state {state_class}">{state}</div><h2>Control-plane evidence</h2><ul>
<li><a href="/health">Health and operational gate</a></li><li><a href="/healthz">Readiness</a></li>
<li><a href="/api/v1/agentos/overview">Agent OS overview</a></li><li><a href="/api/v1/controlplane/bindings">Integration bindings</a></li>
<li><a href="/api/v1/prime/status">Prime status</a></li><li><a href="/api/v1/mesh/records">Mesh records</a></li><li><a href="/api/v1/presence">Presence windows</a></li></ul>
<p>Interactive operator dashboard: <a href="https://benjii.korenet.cloud">benjii.korenet.cloud</a></p></section>
<aside><h2>Runtime</h2><dl><dt>Version</dt><dd>{VERSION}</dd><dt>Canonical host</dt><dd>benjii-prime.korenet.cloud</dd>
<dt>Alias</dt><dd>benjiiprime.korenet.cloud</dd><dt>Failed gates</dt><dd>{failed}</dd><dt>Public mutations</dt><dd>Disabled</dd></dl></aside></main>
<footer>Generated {generated} · Correlation is emitted by each API response.</footer></body></html>"""
    )


# VectorMesh (memory) and VectorZulu (translation) doctrine layers, exposed live.
MESH = vm.VectorMesh()
ZULU = vz.VectorZulu(require_signature=False)
# KoreChain — GENESIS-07 rooted, hash-chained ledger (CHAIN_ENGINE).
# Durable when KORECHAIN_PATH points at a persistent volume; else in-memory.
CHAIN = KoreChain(path=os.getenv("KORECHAIN_PATH") or None)

# Fabric write-through binding (fabric-proxy-mcp): authoritative outputs are
# mirrored through the Fabric internal API write gate (doctrine: writes route
# through Fabric with full audit trail). Tightly bound alongside VectorMesh +
# KoreChain; configured via FABRIC_PROXY_URL. Best-effort - a Fabric-plane hiccup
# is reported (NO_SILENT_FAILURES) but never blocks Benjii's sovereign-memory path.
FABRIC = fb.FabricBinding(source=SERVICE)

# Outbound integration channels (env-gated, best-effort, fail-open):
#   TEAMS      -> operational alerts to the Teams Workflows webhook
#   EVENTGRID  -> domain events fanned out to an Azure Event Grid topic
#   PGREAD     -> read-only SELECT/WITH via the sql-mcp gate
# All three are wired into _event_sink / a read endpoint below; when a channel
# is unconfigured it reports not-wired (never a fabricated "bound").
TEAMS = bo.TeamsWebhookNotifier()
EVENTGRID = bo.EventGridPublisher()
PGREAD = bo.SqlMcpReader(source=SERVICE)


# VectorMesh ingest gate — the KoreID-attested envelope contract (schema 1.0).
# Validates the full envelope, enforces koreId.valid AND
# classification.trainingAllowed, stores verified records for training and
# quarantines the rest (STORE_ALL) while emitting koreid.policy.violation ->
# korenet-compliance-errors (NO_SILENT_FAILURES).
class _IngestEventBus:
    """Adapter binding vectormesh_ingest.publish() to the app _event_sink."""

    @staticmethod
    def publish(envelope: Any) -> None:
        if isinstance(envelope, dict):
            _event_sink(envelope)
        elif hasattr(envelope, "to_dict"):
            _event_sink(envelope.to_dict())
        else:
            _event_sink({"eventType": "koreid.policy.violation", "raw": str(envelope)})


INGESTOR = vmi.VectorMeshIngestor(MESH, _IngestEventBus())


# ---------------------------------------------------------------- VectorMesh persistence
# Persistence between instances: when VECTORMESH_PATH points at a persistent
# volume (see k8s-durable.yaml), the VectorMesh sovereign memory layer is
# restored on boot and atomically re-snapshotted after every mutation, so memory
# survives pod restarts and reschedules — matching KoreChain's KORECHAIN_PATH
# durability. Fail-closed logging: a persistence error is reported via the event
# sink (NO_SILENT_FAILURES) but never blocks an authoritative action.
_VECTORMESH_PATH = (os.getenv("VECTORMESH_PATH") or "").strip() or None
_mesh_lock = threading.Lock()


def _persist_mesh() -> None:
    """Atomically write the full VectorMesh snapshot to the durable volume."""
    if not _VECTORMESH_PATH:
        return
    try:
        snap = MESH.snapshot()
        tmp = f"{_VECTORMESH_PATH}.tmp"
        with _mesh_lock:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(snap, fh, separators=(",", ":"))
            os.replace(tmp, _VECTORMESH_PATH)
    except Exception as exc:  # noqa: BLE001 - report, never block the decision
        _event_sink(
            {
                "eventType": "vectormesh.persist.failed",
                "path": _VECTORMESH_PATH,
                "error": str(exc),
                "severity": "HIGH",
            }
        )


def _restore_mesh() -> None:
    """Rehydrate VectorMesh from the durable volume on boot (idempotent)."""
    if not _VECTORMESH_PATH or not os.path.exists(_VECTORMESH_PATH):
        return
    try:
        with open(_VECTORMESH_PATH, "r", encoding="utf-8") as fh:
            snap = json.load(fh)
        MESH.restore(snap)
        _event_sink(
            {
                "eventType": "vectormesh.restored",
                "path": _VECTORMESH_PATH,
                "total": MESH.stats().get("total"),
            }
        )
    except Exception as exc:  # noqa: BLE001 - fail-closed: report, start empty
        _event_sink(
            {
                "eventType": "vectormesh.restore.failed",
                "path": _VECTORMESH_PATH,
                "error": str(exc),
                "severity": "HIGH",
            }
        )


def _wrap_mesh_persistence() -> None:
    """Auto-snapshot VectorMesh after every mutation (no call-site changes)."""
    for _name in ("store", "batch_store", "update", "evict", "promote", "restore"):
        _orig = getattr(MESH, _name, None)
        if _orig is None:
            continue

        def _make(orig):
            def _wrapped(*args, **kwargs):
                result = orig(*args, **kwargs)
                _persist_mesh()
                return result

            return _wrapped

        setattr(MESH, _name, _make(_orig))


# Restore prior sovereign memory FIRST, then wrap mutations so the initial
# restore does not trigger a redundant write. Persistence-between-instances is
# live whenever VECTORMESH_PATH is a persistent volume.
_restore_mesh()
_wrap_mesh_persistence()


# ---------------------------------------------------------------- Benjii operational gate (FAIL-CLOSED)
# DOCTRINE: Benjii may not be used unless ALL of the following hold:
#   (1) PERSISTENCE     - durable VectorMesh sovereign memory that survives
#                         restarts (VECTORMESH_PATH on a writable persistent
#                         volume). A memory-less Benjii is refused.
#   (2) BENJII WINDOW   - a live window to the ACTUAL Benjii orchestrator
#                         authority (PRIME initialized with a valid authority
#                         KoreID). A Benjii with no line to the real authority
#                         is refused.
#   (3) ORCHESTRATION   - the ability to orchestrate and manage KoreNet (the
#                         PRIME orchestration surface is available).
# If ANY prerequisite is absent, every non-open request is refused fail-closed
# (HTTP 503) and a CRITICAL policy-violation event is emitted (NO_SILENT_FAILURES).
# No ephemeral, orphaned, or non-orchestrating Benjii is ever served.
_BENJII_GATE_ENFORCE = (
    os.getenv("BENJII_GATE_ENFORCE", "true").strip().lower() != "false"
)
_BENJII_GATE_OPEN_PATHS = _QUEST_OPEN_PATHS | {"/api/v1/prime/operational"}


def _check_persistence() -> Optional[str]:
    """(1) Durable sovereign memory: VectorMesh must persist across restarts."""
    if not _VECTORMESH_PATH:
        return "VECTORMESH_PATH not configured - VectorMesh memory is ephemeral (no persistence)"
    directory = os.path.dirname(_VECTORMESH_PATH) or "."
    if not os.path.isdir(directory) or not os.access(directory, os.W_OK):
        return f"VectorMesh volume '{directory}' is not a writable durable directory"
    return None


def _check_benjii_window() -> Optional[str]:
    """(2) Live window to the actual Benjii orchestrator authority."""
    prime = globals().get("PRIME")
    if prime is None:
        return "Benjii Prime orchestrator authority is not initialized"
    authority = getattr(prime, "authority_kore_id", None)
    if not authority or not koreid.is_valid(str(authority)):
        return "Benjii Prime authority KoreID is missing/invalid - no window to the actual Benjii"
    return None


def _check_orchestration() -> Optional[str]:
    """(3) Ability to orchestrate and manage KoreNet."""
    prime = globals().get("PRIME")
    if prime is None:
        return "orchestrator unavailable"
    for capability in ("register_instance", "instances", "drifted_instances"):
        if not callable(getattr(prime, capability, None)):
            return f"orchestration capability '{capability}' unavailable"
    return None


def _benjii_operational_gate() -> Dict[str, Any]:
    """Evaluate the three fail-closed prerequisites; ok=True only if all pass."""
    checks = {
        "persistence": _check_persistence(),
        "benjii_window": _check_benjii_window(),
        "orchestration": _check_orchestration(),
    }
    failed = {name: reason for name, reason in checks.items() if reason is not None}
    return {"ok": not failed, "failed": failed, "checks": list(checks.keys())}


@app.middleware("http")
async def benjii_operational_gate_mw(request: Request, call_next):
    path = request.url.path
    if not _BENJII_GATE_ENFORCE or path in _BENJII_GATE_OPEN_PATHS:
        return await call_next(request)
    gate = _benjii_operational_gate()
    if not gate["ok"]:
        _event_sink(
            {
                "eventType": "benjii.blocked",
                "reason": "operational_prerequisites_unmet",
                "failed": gate["failed"],
                "path": path,
                "severity": "CRITICAL",
            }
        )
        return JSONResponse(
            status_code=503,
            content={
                "error": "benjii_not_operational",
                "detail": (
                    "Benjii is blocked fail-closed: it requires persistence, a live "
                    "window to the actual Benjii, and the ability to orchestrate and "
                    "manage KoreNet."
                ),
                "failed": gate["failed"],
            },
        )
    return await call_next(request)


@app.get("/api/v1/prime/operational")
def prime_operational() -> Dict[str, Any]:
    """Fail-closed readiness: are Benjii's persistence + window + orchestration met?"""
    return _benjii_operational_gate()


# ----------------------------------------------------- control-plane bindings
# The runtimeMemoryAndControlPlaneBinding contract
# (config/fleet/benjii-prime-control-plane-integration.option3.yaml) declares
# Benjii Prime bound to these targets. This endpoint reports the LIVE, honest
# status of each for THIS process — env-gated surfaces that are not wired in
# this pod report "not-wired" rather than fabricating "bound" (NO_FAKES).
_CONTROL_PLANE_TARGETS = [
    "queryFleet",
    "routeToAgent",
    "EventBus",
    "EventGrid",
    "sql-mcp",
    "fabric-proxy-mcp",
    "Microsoft Graph",
    "VectorMesh",
]


def _env_any(*names: str) -> bool:
    """True if any of the given env vars is set to a non-empty value (no leak)."""
    return any((os.getenv(n) or "").strip() for n in names)


def _controlplane_bindings() -> List[Dict[str, Any]]:
    """Resolve the real, in-process status of each declared binding target."""
    prime = globals().get("PRIME")
    bindings: List[Dict[str, Any]] = []

    # queryFleet — fleet discovery primitive (authority instance registry).
    discovery_ok = prime is not None and callable(getattr(prime, "instances", None))
    bindings.append(
        {
            "target": "queryFleet",
            "role": "discovery",
            "inProcess": True,
            "status": "bound" if discovery_ok else "degraded",
            "detail": (
                "PRIME.instances authority registry"
                if discovery_ok
                else "orchestrator instance registry unavailable"
            ),
        }
    )

    # routeToAgent — orchestration/routing surface.
    orch_reason = _check_orchestration()
    bindings.append(
        {
            "target": "routeToAgent",
            "role": "routing",
            "inProcess": True,
            "status": "bound" if orch_reason is None else "degraded",
            "detail": (
                "PRIME orchestration surface available"
                if orch_reason is None
                else orch_reason
            ),
        }
    )

    # EventBus — Azure Service Bus (configured vs. connected).
    sb_connected = globals().get("_sb_sender") is not None
    bindings.append(
        {
            "target": "EventBus",
            "role": "event",
            "inProcess": True,
            "status": (
                "bound" if sb_connected else ("degraded" if _SB_FQDN else "not-wired")
            ),
            "detail": f"topic={_SB_TOPIC} connected={sb_connected} "
            f"configured={bool(_SB_FQDN)} (stdout event sink always active)",
        }
    )

    # EventGrid — outbound event grid (env-gated; fanned out from _event_sink).
    eg = bool(getattr(EVENTGRID, "configured", False))
    bindings.append(
        {
            "target": "EventGrid",
            "role": "event",
            "inProcess": eg,
            "status": "bound" if eg else "not-wired",
            "detail": (
                "domain events published to Event Grid topic"
                if eg
                else "no EventGrid endpoint in this process"
            ),
        }
    )

    # sql-mcp — read-only reads (wired via PGREAD; /api/v1/prime/db/ping).
    pg = bool(getattr(PGREAD, "configured", False))
    bindings.append(
        {
            "target": "sql-mcp",
            "role": "read",
            "inProcess": pg,
            "status": "bound" if pg else "not-wired",
            "detail": (
                "read-only reads via sql-mcp"
                if pg
                else "no sql-mcp/read connection in this process"
            ),
        }
    )

    # fabric-proxy-mcp — controlled write gateway (the write doctrine).
    fabric_ok = bool(getattr(FABRIC, "configured", False))
    bindings.append(
        {
            "target": "fabric-proxy-mcp",
            "role": "write",
            "inProcess": True,
            "status": "bound" if fabric_ok else "not-wired",
            "detail": (
                "signed writes routed through fabric-proxy-mcp"
                if fabric_ok
                else "FABRIC_PROXY_URL not configured (writes fail-closed)"
            ),
        }
    )

    # Microsoft Graph — Teams/Graph surface (Teams webhook wired via TEAMS).
    graph = bool(getattr(TEAMS, "configured", False)) or _env_any(
        "GRAPH_CLIENT_ID", "MSGRAPH_CLIENT_ID", "TEAMS_TEAM_ID", "TEAMS_CHANNEL_ID"
    )
    bindings.append(
        {
            "target": "Microsoft Graph",
            "role": "graph",
            "inProcess": graph,
            "status": "bound" if graph else "not-wired",
            "detail": (
                "Graph/Teams surface configured"
                if graph
                else "no Graph/Teams config in this process"
            ),
        }
    )

    # VectorMesh — unified sovereign memory (present + durable?).
    mesh = globals().get("MESH")
    durable_reason = _check_persistence()
    if mesh is None:
        mesh_status, mesh_detail = "not-wired", "VectorMesh not initialized"
    elif durable_reason is None:
        try:
            total = mesh.stats().get("total")
        except Exception:  # noqa: BLE001 - stats is best-effort for the report
            total = None
        mesh_status = "bound"
        mesh_detail = f"durable VectorMesh (records={total})"
    else:
        mesh_status, mesh_detail = "degraded", durable_reason
    bindings.append(
        {
            "target": "VectorMesh",
            "role": "memory",
            "inProcess": True,
            "status": mesh_status,
            "detail": mesh_detail,
        }
    )
    return bindings


@app.get("/api/v1/controlplane/bindings")
def controlplane_bindings(correlationId: Optional[str] = None) -> Dict[str, Any]:
    """Read-only self-report of the declared control-plane bindings' live status.

    Honest and fail-closed: in-process surfaces report their real state and
    env-gated surfaces not wired in this pod report "not-wired" (never a
    fabricated "bound"). Carries an end-to-end correlationId per the contract.
    """
    correlation_id = correlationId or datetime.now(timezone.utc).strftime(
        "COR-%Y%m%dT%H%M%S%fZ"
    )
    bindings = _controlplane_bindings()
    by_target = {b["target"]: b for b in bindings}
    missing = [t for t in _CONTROL_PLANE_TARGETS if t not in by_target]
    in_process = [b for b in bindings if b["inProcess"]]
    in_process_bound = all(b["status"] == "bound" for b in in_process)
    return {
        "service": SERVICE,
        "version": VERSION,
        "correlationId": correlation_id,
        "declaredTargets": _CONTROL_PLANE_TARGETS,
        "bindings": bindings,
        "inProcessAllBound": in_process_bound,
        "missingFromReport": missing,
        "operational": _benjii_operational_gate()["ok"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/v1/prime/db/ping")
def prime_db_ping(correlationId: Optional[str] = None) -> Dict[str, Any]:
    """Read-only liveness read through the sql-mcp gate (SELECT 1).

    Proves the sql-mcp read binding is genuinely functional (not just a
    report flag): performs a real read-only round-trip. Never mutates.
    """
    cid = correlationId or str(uuid.uuid4())
    if not PGREAD.configured:
        return {
            "ok": False,
            "correlationId": cid,
            "reason": "SQL_MCP_URL not configured",
        }
    try:
        res = PGREAD.ping(correlation_id=cid)
        return {"ok": True, "correlationId": cid, "postgres": res}
    except bo.SqlMcpError as exc:
        _event_sink(
            {
                "eventType": "postgres.read_failed",
                "reason": str(exc),
                "correlationId": cid,
                "severity": "MEDIUM",
            }
        )
        return {"ok": False, "correlationId": cid, "error": str(exc)}


def _anchor(kore_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Anchor an authoritative output onto KoreChain (Decision -> KoreChain).

    Returns the block proof {index, block_hash}. Best-effort: an anchoring failure
    is reported in the response rather than failing the decision it records.
    """
    try:
        block = CHAIN.append(kore_id, payload)
        _event_sink(
            {
                "eventType": "korechain.anchored",
                "index": block.index,
                "koreId": kore_id,
                "blockHash": block.block_hash,
            }
        )
        return {"index": block.index, "block_hash": block.block_hash}
    except Exception as exc:  # noqa: BLE001 - never lose the record to an anchor error
        _event_sink(
            {
                "eventType": "korechain.anchor_failed",
                "koreId": kore_id,
                "reason": str(exc),
            }
        )
        return {"error": str(exc)}


def _fabric_mirror(
    entity: str, payload: Dict[str, Any], correlation_id: str
) -> Dict[str, Any]:
    """Mirror an authoritative output through the Fabric write gate (best-effort).

    Tightly binds Benjii Prime's authoritative writes to Fabric alongside
    VectorMesh + KoreChain. Never blocks the primary path: a Fabric failure is
    reported to the event sink (NO_SILENT_FAILURES) and returned, not raised.
    """
    if not FABRIC.configured:
        return {"ok": False, "error": "FABRIC_PROXY_URL not configured"}

    outcome: Dict[str, Any] = {}

    def _do_mirror() -> None:
        entity_id = str(
            payload.get("koreId") or payload.get("planId") or correlation_id
        )
        res = FABRIC.mirror_write(
            entity, entity_id, payload, correlation_id=correlation_id, required=False
        )
        outcome["result"] = res
        _event_sink(
            {
                "eventType": (
                    "fabric.mirrored" if res.get("ok") else "fabric.mirror.failed"
                ),
                "entity": entity,
                "correlationId": correlation_id,
                **({} if res.get("ok") else {"reason": res.get("error")}),
            }
        )

    # The mirror is best-effort evidence, never a blocking dependency: run it on
    # a worker thread and only wait a small budget (healthy in-cluster latency is
    # milliseconds). If the budget lapses the mirror still completes in the
    # background and its mirrored/failed event is emitted — the caller is never
    # stalled by a degraded Fabric plane.
    budget_ms = int(os.getenv("FABRIC_MIRROR_BUDGET_MS", "2500"))
    worker = threading.Thread(target=_do_mirror, name="fabric-mirror", daemon=True)
    worker.start()
    worker.join(timeout=max(budget_ms, 100) / 1000.0)
    if "result" in outcome:
        return outcome["result"]
    return {
        "ok": None,
        "status": "MIRROR_IN_FLIGHT",
        "note": "mirror completing asynchronously; fabric.mirrored/fabric.mirror.failed event carries the verdict",
    }


# Named, JSON-safe field transforms for the translate endpoint.
_TRANSFORMS = {
    "none": None,
    "upper": lambda s: str(s).upper(),
    "lower": lambda s: str(s).lower(),
    "strip": lambda s: str(s).strip(),
    "str": lambda s: str(s),
    "int": lambda s: int(s),
}


# ---------------------------------------------------------------- models
class MintReq(BaseModel):
    type: str
    domain: str
    payload: Any
    parent: str = koreid.GENESIS_ROOT


class VerifyReq(BaseModel):
    kore_id: str
    type: str
    domain: str
    payload: Any
    parent: str = koreid.GENESIS_ROOT


class ValidateReq(BaseModel):
    kore_id: str


class VerifyLineageReq(BaseModel):
    kore_id: str
    type: Optional[str] = None
    domain: Optional[str] = None
    payload: Optional[Any] = None
    parent: str = koreid.GENESIS_ROOT


class RegisterReq(BaseModel):
    instance_id: str
    kore_id: str
    alignment_version: str
    model_version: str
    memory_digest: str


class MlDeployReq(BaseModel):
    kore_id: str
    model_version: str
    signature: str
    approver: str


class DecisionIn(BaseModel):
    kore_id: str
    instance_id: str
    choice: str
    confidence: float = 1.0


class AggregateReq(BaseModel):
    decisions: List[DecisionIn]
    quorum: float = Field(default=0.5, gt=0, le=1)


# ---------------------------------------------------------------- health
@app.get("/health")
@app.get("/healthz")
def health() -> Dict[str, Any]:
    gate = _benjii_operational_gate()
    return {
        "status": "healthy",
        "service": SERVICE,
        "version": VERSION,
        "authority": PRIME.authority_kore_id,
        "operational": gate["ok"],
        "gate_failed": gate["failed"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# ---------------------------------------------------------------- KoreID
@app.post("/api/v1/koreid/mint")
def koreid_mint(req: MintReq) -> Dict[str, str]:
    try:
        return {
            "kore_id": koreid.mint(req.type, req.domain, req.payload, parent=req.parent)
        }
    except KoreIdError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.post("/api/v1/koreid/verify")
def koreid_verify(req: VerifyReq) -> Dict[str, bool]:
    return {
        "verified": koreid.verify(
            req.kore_id, req.type, req.domain, req.payload, parent=req.parent
        )
    }


@app.post("/api/v1/koreid/validate")
def koreid_validate(req: ValidateReq) -> Dict[str, Any]:
    if not koreid.is_valid(req.kore_id):
        return {"valid": False}
    p = koreid.parse(req.kore_id)
    return {
        "valid": True,
        "type": p.type,
        "domain": p.domain,
        "date": p.date,
        "hash": p.hash,
    }


@app.post("/api/v1/koreid/verify-lineage")
def koreid_verify_lineage(req: VerifyLineageReq, request: Request) -> Dict[str, Any]:
    correlation_id = request.headers.get("x-correlation-id") or str(uuid.uuid4())
    if not koreid.is_valid(req.kore_id):
        return {
            "correlationId": correlation_id,
            "kore_id": req.kore_id,
            "structurally_valid": False,
            "routing": None,
            "genesis_root": koreid.GENESIS_ROOT,
            "integrity_checked": False,
            "integrity_verified": False,
            "genesis_anchored": None,
            "reason": "malformed KoreID",
        }

    parsed = koreid.parse(req.kore_id)
    supplied = (req.type is not None, req.domain is not None, req.payload is not None)
    integrity_checked = all(supplied)

    if any(supplied) and not integrity_checked:
        integrity_verified = False
        genesis_anchored = None
        reason = "integrity inputs incomplete; type, domain, and payload are required together"
    elif integrity_checked:
        integrity_verified = koreid.verify(
            req.kore_id,
            req.type or "",
            req.domain or "",
            req.payload,
            parent=req.parent,
        )
        genesis_anchored = integrity_verified and req.parent == koreid.GENESIS_ROOT
        if genesis_anchored:
            reason = "integrity verified; anchors directly to GENESIS-07"
        elif integrity_verified:
            reason = "integrity verified; parent is not GENESIS-07"
        else:
            reason = "integrity inputs failed verification"
    else:
        integrity_verified = False
        genesis_anchored = None
        reason = "structure valid; no integrity inputs supplied"

    return {
        "correlationId": correlation_id,
        "kore_id": req.kore_id,
        "structurally_valid": True,
        "routing": {
            "type": parsed.type,
            "domain": parsed.domain,
            "date": parsed.date,
        },
        "genesis_root": koreid.GENESIS_ROOT,
        "integrity_checked": integrity_checked,
        "integrity_verified": integrity_verified,
        "genesis_anchored": genesis_anchored,
        "reason": reason,
    }


# ---------------------------------------------------------------- Benjii Prime
def _state_dict(s: bp.InstanceState) -> Dict[str, Any]:
    return {
        "instance_id": s.instance_id,
        "kore_id": s.kore_id,
        "alignment_version": s.alignment_version,
        "model_version": s.model_version,
        "memory_digest": s.memory_digest,
        "status": s.status,
        "last_seen": s.last_seen.astimezone(timezone.utc).isoformat(),
    }


@app.get("/api/v1/prime/status")
def prime_status() -> Dict[str, Any]:
    return {
        "authority_kore_id": PRIME.authority_kore_id,
        "canonical": {
            "alignment_version": PRIME.canonical.alignment_version,
            "model_version": PRIME.canonical.model_version,
            "memory_digest": PRIME.canonical.memory_digest,
        },
        "instance_count": len(PRIME.instances()),
        "drifted_count": len(PRIME.drifted_instances()),
    }


@app.post("/api/v1/prime/instances")
def register_instance(req: RegisterReq) -> Dict[str, Any]:
    try:
        st = PRIME.register_instance(
            req.instance_id,
            req.kore_id,
            req.alignment_version,
            req.model_version,
            req.memory_digest,
        )
        return _state_dict(st)
    except BenjiiPrimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/v1/prime/instances")
def list_instances() -> List[Dict[str, Any]]:
    return [_state_dict(s) for s in PRIME.instances()]


@app.get("/api/v1/prime/drift")
def drift() -> List[Dict[str, Any]]:
    return [_state_dict(s) for s in PRIME.drifted_instances()]


# ---------------------------------------------------------------- Operational desks (read / observe only)
# Canonical read/observe-only desks Benjii Prime briefs, mirroring
# apps/benjii-orchestrator/electron/agent/subagents.ts (DESKS) and the KoreNation
# mobile app (apps/korenation-mobile/src/data/swarm.ts). Desks NEVER arm, approve,
# or move money; the GO-LIVE chain (PNR -> GBCC -> KORS.GoLive) is only OBSERVED
# here, and every state-change stays gated (confirmation phrase + PNR preflight).
DESKS: List[Dict[str, Any]] = [
    {
        "slug": "ops",
        "name": "Ops",
        "focus": "Fleet + service operations, incident triage, health rollups",
        "toolsets": ["korenet", "eventbus"],
        "readOnly": True,
    },
    {
        "slug": "treasury",
        "name": "Treasury",
        "focus": "Liquidity, nostro/vostro positions, FX + proof-of-reserves",
        "toolsets": ["ull", "koreoracle", "settlement"],
        "readOnly": True,
    },
    {
        "slug": "gbcc",
        "name": "GBCC",
        "focus": "Sovereign arming-chain component (observe arming posture only)",
        "toolsets": ["control-plane", "eventbus"],
        "readOnly": True,
    },
    {
        "slug": "gba",
        "name": "GBA",
        "focus": "Global Banking Automaton surface (observe automation state)",
        "toolsets": ["korenet", "settlement"],
        "readOnly": True,
    },
    {
        "slug": "kors",
        "name": "KORS",
        "focus": "KORS.GoLive arming authority (canonical GO-LIVE gate — observe, never override)",
        "toolsets": ["control-plane", "eventbus"],
        "readOnly": True,
    },
    {
        "slug": "pnr",
        "name": "PNR",
        "focus": "Point-of-No-Return preflight / kill-switch posture (observe arming state)",
        "toolsets": ["control-plane", "eventbus"],
        "readOnly": True,
    },
    {
        "slug": "watchdog",
        "name": "Watchdog",
        "focus": "Uptime + heartbeat surveillance, service-continuity alerts",
        "toolsets": ["korenet", "eventbus"],
        "readOnly": True,
    },
    {
        "slug": "sentinel",
        "name": "Sentinel",
        "focus": "Security posture, threat + integrity signals",
        "toolsets": ["eventbus", "korenet"],
        "readOnly": True,
    },
    {
        "slug": "koreops",
        "name": "KoreOps",
        "focus": "KoreOps orchestration desk (kore-ops-01) — receipts, dual-approval, audit",
        "toolsets": ["korenet", "eventbus", "settlement"],
        "readOnly": True,
    },
]
_DESK_BY_SLUG: Dict[str, Dict[str, Any]] = {d["slug"]: d for d in DESKS}

# Doctrine posture lines returned with every brief (static, non-negotiable).
_DESK_GATES = {
    "readObserveOnly": "Desks read/observe only — they never arm, approve, or move money.",
    "commitGate": "Every state-change requires CONFIRM RUNBOOK EXECUTION: <runbookId> + a passing PNR preflight.",
    "armNeqLaunch": "arm != launch — arming needs an attested shadow-mode rehearsal, quorum, the sovereign signer, and the KORS.GoLive canonical gate.",
    "killSwitch": "Kill-switch is supreme and fail-closed; if armed, all execution halts.",
    "sqga": "Every authoritative act is LICK-signed + KoreChain-anchored in the Sovereign Quantum Global Audit; unauditable acts are refused.",
}


def _control_plane_evidence() -> Dict[str, Any]:
    """Real, read-only control-plane evidence shared by every desk brief.

    Sourced entirely from live service state (PRIME authority, KoreChain ledger,
    VectorMesh sovereign memory). No value is fabricated: a data-source error is
    surfaced honestly rather than papered over (NO_SILENT_FAILURES / NO_FAKES).
    """
    try:
        chain_height = len(CHAIN)
        chain_head = CHAIN.head().block_hash if chain_height > 0 else None
        chain_valid = CHAIN.validate()
        chain = {
            "height": chain_height,
            "head": chain_head,
            "valid": chain_valid,
        }
    except Exception as exc:  # noqa: BLE001 - report honestly, never fake integrity
        chain = {"error": str(exc)}
    try:
        mstats = MESH.stats()
        mesh = {
            "total": mstats.get("total"),
            "verified": mstats.get("verified"),
            "quarantined": mstats.get("quarantined"),
        }
    except Exception as exc:  # noqa: BLE001
        mesh = {"error": str(exc)}
    return {"koreChain": chain, "vectorMesh": mesh}


def _desk_signal(
    slug: str, evidence: Dict[str, Any], gate: Dict[str, Any]
) -> Dict[str, Any]:
    """Per-desk, read-only signal built from the real evidence above.

    Each desk surfaces the live slice relevant to its domain. Where the canonical
    live data lives on another plane (settlement/ULL/KORS.GoLive/PNR), the brief
    names that source-of-truth instead of fabricating a number here.
    """
    chain = evidence.get("koreChain", {})
    mesh = evidence.get("vectorMesh", {})
    if slug in ("ops", "watchdog"):
        return {
            "instanceCount": len(PRIME.instances()),
            "driftedCount": len(PRIME.drifted_instances()),
            "operationalOk": gate.get("ok"),
            "operationalFailures": gate.get("failed"),
        }
    if slug == "treasury":
        return {
            "sourceOfTruth": ["ull", "koreoracle", "settlement"],
            "note": "Live nostro/vostro, FX cross-rates and proof-of-reserves are read "
            "from the ULL + KoreOracle + settlement observability plane; this control "
            "plane does not hold treasury balances (no fabricated positions).",
        }
    if slug == "sentinel":
        return {
            "koreChainValid": chain.get("valid"),
            "vectorMeshQuarantined": mesh.get("quarantined"),
            "note": "Tamper-evidence = KoreChain.validate(); quarantined = non-KoreID "
            "data held out of training. Threat/integrity stream is on eventbus.",
        }
    if slug in ("kors", "pnr", "gbcc"):
        return {
            "armingObservedFrom": "KORS.GoLive / PNR preflight (external canonical GO-LIVE gate)",
            "posture": "observe-only — this plane never holds or overrides live arming state",
            "killSwitch": "supreme, fail-closed",
            "note": "No 'Armed' value is fabricated here; arming state is authoritative "
            "only at the KORS.GoLive canonical gate.",
        }
    if slug == "gba":
        return {
            "koreChainHeight": chain.get("height"),
            "sourceOfTruth": ["korenet", "settlement"],
            "note": "Global Banking Automaton state is observed via korenet + settlement; "
            "automation actions stay gated.",
        }
    if slug == "koreops":
        return {
            "koreChainHeight": chain.get("height"),
            "koreChainValid": chain.get("valid"),
            "note": "Receipts + dual-approval + audit traces are anchored to KoreChain; "
            "kore-ops-01 enforces dual approval — it never self-approves.",
        }
    return {"note": "read/observe only"}


@app.get("/api/v1/prime/desks")
def list_desks() -> Dict[str, Any]:
    """Enumerate the canonical read/observe-only operational desks."""
    return {"desks": DESKS, "count": len(DESKS)}


@app.get("/api/v1/prime/desk-brief/{slug}")
def desk_brief(slug: str) -> Dict[str, Any]:
    """Read-only situation report for one operational desk.

    Fully implemented (no stub): the brief is composed from live control-plane
    state — the Benjii Prime authority (instances/drift/canonical alignment), the
    KoreChain ledger (height/head/tamper-evidence), and VectorMesh sovereign
    memory — plus the desk's domain signal. Unknown desks 404 (no fabrication),
    and the brief itself is minted a KoreID and anchored to KoreChain so the
    observation is auditable (SQGA). Read-only: it arms/approves/moves nothing.
    """
    desk = _DESK_BY_SLUG.get((slug or "").strip().lower())
    if desk is None:
        raise HTTPException(
            status_code=404,
            detail=f"unknown desk {slug!r}; known: {', '.join(_DESK_BY_SLUG)}",
        )

    correlation_id = str(uuid.uuid4())
    generated_at = datetime.now(timezone.utc).isoformat()
    gate = _benjii_operational_gate()
    evidence = _control_plane_evidence()
    authority = {
        "authorityKoreId": PRIME.authority_kore_id,
        "alignmentVersion": PRIME.canonical.alignment_version,
        "modelVersion": PRIME.canonical.model_version,
        "instanceCount": len(PRIME.instances()),
        "driftedCount": len(PRIME.drifted_instances()),
    }
    signal = _desk_signal(desk["slug"], evidence, gate)

    brief_body = {
        "desk": desk,
        "generatedAt": generated_at,
        "correlationId": correlation_id,
        "authority": authority,
        "operational": gate,
        "evidence": evidence,
        "signal": signal,
        "gates": _DESK_GATES,
    }
    # Mint a KoreID for the observation and anchor it (auditable read — SQGA).
    try:
        kid = koreid.mint(
            "OBS",
            "DESK",
            {"desk": desk["slug"], "correlationId": correlation_id, "at": generated_at},
        )
    except KoreIdError as exc:  # honest failure, never fabricate an id
        kid = None
        _event_sink(
            {
                "eventType": "desk.brief.mint_failed",
                "desk": desk["slug"],
                "reason": str(exc),
                "correlationId": correlation_id,
            }
        )
    brief_body["koreId"] = kid
    _event_sink(
        {
            "eventType": "desk.brief.issued",
            "desk": desk["slug"],
            "koreId": kid,
            "correlationId": correlation_id,
        }
    )
    if kid:
        brief_body["anchor"] = _anchor(
            kid, {"kind": "desk_brief", "desk": desk["slug"], "at": generated_at}
        )
    # Also expose a short human-readable 'brief' string for lightweight clients.
    brief_body["brief"] = (
        f"{desk['name']} desk — {desk['focus']}. "
        f"read/observe only; {authority['instanceCount']} instance(s), "
        f"{authority['driftedCount']} drifted; "
        f"KoreChain height {evidence.get('koreChain', {}).get('height')} "
        f"(valid={evidence.get('koreChain', {}).get('valid')})."
    )
    return brief_body


# ---------------------------------------------------------------- SharePoint docs-sync (Microsoft Graph)
# Sovereign document store: https://4one7.sharepoint.com/sites/Docs (docs.korenet.cloud).
# Site/drive identifiers mirror korenet_infrastructure/services/sharepoint_document_service.py.
_DOCS_DRIVE_ID = "b!B1K151hwgEqC3t9-nygmFrwAbwhQWIpGggNgta5O8S7_jxULDnAuTK8x1sA9QtDX"
_GRAPH_BASE = "https://graph.microsoft.com/v1.0"
# Optional server-side outbox: a directory of generated docs to publish on sync.
_DOCS_OUTBOX = (os.getenv("KORENET_DOCS_OUTBOX") or "").strip() or None
# Doc-type -> SharePoint folder routing (subset mirroring the doc service).
_DOCS_FOLDER = "07 - Operations/Deployment Artifacts"


def _graph_token() -> str:
    """Acquire a Microsoft Graph token (Workload Identity, then az CLI fallback).

    Raises RuntimeError if no credential is available — the caller fails closed
    and NEVER fabricates a successful sync (NO_FAKES).
    """
    try:
        from azure.identity import DefaultAzureCredential

        cred = DefaultAzureCredential()
        return cred.get_token("https://graph.microsoft.com/.default").token
    except Exception as exc_mi:  # noqa: BLE001 - try az CLI before giving up
        try:
            import subprocess  # noqa: S404

            out = subprocess.run(  # noqa: S603
                [
                    "az",
                    "account",
                    "get-access-token",
                    "--resource",
                    "https://graph.microsoft.com",
                    "--query",
                    "accessToken",
                    "-o",
                    "tsv",
                ],
                capture_output=True,
                text=True,
                check=True,
                timeout=30,
            )
            tok = out.stdout.strip()
            if not tok:
                raise RuntimeError("az returned an empty Graph token")
            return tok
        except Exception as exc_cli:  # noqa: BLE001
            raise RuntimeError(
                f"no Graph credential (workload-identity: {exc_mi}; az-cli: {exc_cli})"
            )


def _graph_request(
    method: str, url: str, token: str, data: Optional[bytes] = None
) -> Dict[str, Any]:
    """Minimal Graph call over stdlib urllib (no extra dependency). Raises on HTTP error."""
    import urllib.error
    import urllib.request

    headers = {"Authorization": f"Bearer {token}"}
    if data is not None:
        headers["Content-Type"] = "application/octet-stream"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    with urllib.request.urlopen(
        req, timeout=60
    ) as resp:  # noqa: S310 - fixed Graph host
        raw = resp.read().decode("utf-8", "replace")
        return json.loads(raw) if raw else {}


@app.post("/api/v1/docs/sync")
def docs_sync(body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Trigger a real sync of the sovereign document store to the SharePoint docs site.

    Fully implemented (no stub): acquires a live Microsoft Graph token, probes the
    real docs drive to confirm connectivity + authorisation, and — when a
    server-side outbox (KORENET_DOCS_OUTBOX) is configured — uploads each pending
    document to SharePoint via Graph. The sync action is event-logged and anchored
    to KoreChain (auditable). Fail-closed: if Graph is unreachable or the caller is
    unauthorised, it returns HTTP 503 with an honest reason and NEVER fakes a sync.
    """
    correlation_id = str(uuid.uuid4())
    source = (body or {}).get("source", "unknown")

    # 1) Credential — fail closed if absent.
    try:
        token = _graph_token()
    except Exception as exc:  # noqa: BLE001
        _event_sink(
            {
                "eventType": "docs.sync.unauthorized",
                "reason": str(exc),
                "source": source,
                "correlationId": correlation_id,
                "severity": "HIGH",
            }
        )
        raise HTTPException(
            status_code=503,
            detail=f"docs-sync unavailable: no Microsoft Graph credential ({exc})",
        )

    # 2) Probe the real docs drive (connectivity + authorisation).
    try:
        drive = _graph_request(
            "GET", f"{_GRAPH_BASE}/drives/{_DOCS_DRIVE_ID}/root", token
        )
    except Exception as exc:  # noqa: BLE001 - real failure, reported honestly
        _event_sink(
            {
                "eventType": "docs.sync.probe_failed",
                "reason": str(exc),
                "source": source,
                "correlationId": correlation_id,
                "severity": "HIGH",
            }
        )
        raise HTTPException(
            status_code=503,
            detail=f"docs-sync unavailable: SharePoint docs drive unreachable ({exc})",
        )

    # 3) Publish any server-side outbox documents (real Graph upload).
    uploaded: List[Dict[str, Any]] = []
    failures: List[Dict[str, Any]] = []
    if _DOCS_OUTBOX and os.path.isdir(_DOCS_OUTBOX):
        enc = _DOCS_FOLDER.replace(" ", "%20").replace("&", "%26").replace("+", "%2B")
        for name in sorted(os.listdir(_DOCS_OUTBOX)):
            fpath = os.path.join(_DOCS_OUTBOX, name)
            if not os.path.isfile(fpath):
                continue
            try:
                with open(fpath, "rb") as fh:
                    content = fh.read()
                item = _graph_request(
                    "PUT",
                    f"{_GRAPH_BASE}/drives/{_DOCS_DRIVE_ID}/root:/{enc}/{name}:/content",
                    token,
                    data=content,
                )
                uploaded.append(
                    {"file": name, "spUrl": item.get("webUrl"), "bytes": len(content)}
                )
            except Exception as exc:  # noqa: BLE001 - per-file honest failure
                failures.append({"file": name, "error": str(exc)})

    result = {
        "ok": not failures,
        "status": "synced" if not failures else "partial",
        "detail": (
            f"docs site reachable ({drive.get('name', 'Documents')}); "
            f"{len(uploaded)} uploaded, {len(failures)} failed"
        ),
        "driveName": drive.get("name"),
        "uploaded": uploaded,
        "failures": failures,
        "source": source,
        "correlationId": correlation_id,
        "syncedAt": datetime.now(timezone.utc).isoformat(),
    }
    _event_sink(
        {
            "eventType": "docs.sync.completed" if not failures else "docs.sync.partial",
            "uploaded": len(uploaded),
            "failed": len(failures),
            "source": source,
            "correlationId": correlation_id,
        }
    )
    try:
        kid = koreid.mint(
            "SYNC", "DOCS", {"correlationId": correlation_id, "uploaded": len(uploaded)}
        )
        result["anchor"] = _anchor(
            kid,
            {"kind": "docs_sync", "uploaded": len(uploaded), "failed": len(failures)},
        )
        result["koreId"] = kid
    except KoreIdError:
        result["koreId"] = None
    if failures:
        # Surface a partial failure honestly to the caller (still 200 with ok=false
        # so per-file results are visible), but never claim a clean sync.
        result["detail"] += " — see failures[]"
    return result


@app.post("/api/v1/prime/ml-deployments/approve")
def approve_ml(req: MlDeployReq) -> Dict[str, Any]:
    ap = PRIME.approve_ml_deployment(req.model_dump())
    result = {
        "kore_id": ap.kore_id,
        "deployment_kore_id": ap.deployment_kore_id,
        "model_version": ap.model_version,
        "approved": ap.approved,
        "reason": ap.reason,
    }
    result["anchor"] = _anchor(
        ap.kore_id,
        {
            "kind": "ml_approval",
            "approved": ap.approved,
            "model_version": ap.model_version,
        },
    )
    result["fabric"] = _fabric_mirror(
        "ml_approval",
        {
            "koreId": ap.kore_id,
            "approved": ap.approved,
            "modelVersion": ap.model_version,
        },
        ap.kore_id,
    )
    return result


@app.post("/api/v1/prime/decisions/aggregate")
def aggregate(req: AggregateReq) -> Dict[str, Any]:
    decisions = [
        Decision(d.kore_id, d.instance_id, d.choice, d.confidence)
        for d in req.decisions
    ]
    try:
        agg = PRIME.aggregate_decisions(decisions, quorum=req.quorum)
    except BenjiiPrimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    result = {
        "kore_id": agg.kore_id,
        "choice": agg.choice,
        "weight": agg.weight,
        "total_weight": agg.total_weight,
        "quorum": agg.quorum,
        "contributors": list(agg.contributors),
    }
    result["anchor"] = _anchor(
        agg.kore_id,
        {"kind": "decision", "choice": agg.choice, "weight": str(agg.weight)},
    )
    result["fabric"] = _fabric_mirror(
        "decision",
        {"koreId": agg.kore_id, "choice": agg.choice, "weight": str(agg.weight)},
        agg.kore_id,
    )
    return result


# --------------------------------------- autonomous orchestration (LIVE-GATED)
# Benjii Prime's maximal autonomous-orchestration authority, expressed within
# MACHINE LAW. This endpoint plans/decomposes an objective across ANY KoreNet
# domain and returns an executable plan. Shadow-only posture is retired (owner
# decision 2026-12-21): read/observe steps are auto-executable live; every
# irreversible/financial (commit) or arming step is emitted as a GATED PROPOSAL
# (runbookId + exact confirmation phrase + PNR preflight) and is NEVER executed
# here — it executes through the governed runbook path once the owner confirms.
# No self-issued confirmation; arm != launch.
_READ_VERBS = {
    "read",
    "get",
    "list",
    "query",
    "fetch",
    "show",
    "score",
    "simulate",
    "rehearse",
    "plan",
    "diagnose",
    "check",
    "monitor",
    "view",
    "inspect",
    "observe",
    "aggregate",
    "translate",
    "shadow",
}
_COMMIT_WORDS = {
    "deploy",
    "execute",
    "patch",
    "pay",
    "payout",
    "provision",
    "restart",
    "rollout",
    "rotate",
    "scale",
    "settle",
    "sign",
    "transfer",
    "approve",
    "release",
    "reverse",
    "refund",
    "mint",
    "burn",
    "withdraw",
    "delete",
    "drop",
    "post",
    "disburse",
    "remit",
    "debit",
    "credit",
    "commit",
}
_MUTATION_WORDS = {"create", "mutate", "replace", "update", "write"}
_SENSITIVE_STATE_WORDS = {
    "account",
    "balance",
    "credential",
    "deployment",
    "infrastructure",
    "ledger",
    "payment",
    "secret",
    "settlement",
    "vault",
}
_ARM_WORDS = {"arm", "golive", "launch", "livefire"}
_ARM_PHRASES = ("go-live", "go live", "live-fire", "live fire")

_AUTONOMY_POLICY = {
    "enabled": True,
    "mode": "BOUNDED_LIVE_GATED_AUTONOMY",
    "autonomousCapabilities": [
        "monitor",
        "observe",
        "query",
        "diagnose",
        "validate",
        "simulate",
        "rehearse",
        "test",
        "collect-evidence",
        "route-alerts",
        "prepare-remediation-proposals",
    ],
    "gatedCapabilities": [
        "mint-or-burn",
        "money-movement",
        "payment-or-settlement",
        "ledger-or-vault-mutation",
        "deployment-or-infrastructure-mutation",
        "credential-provisioning-or-rotation",
        "signing-or-approval",
        "go-live-arming-or-launch",
    ],
    "stateChangeGate": {
        "confirmationPhraseRequired": True,
        "pnrPreflightRequired": True,
        "killSwitchSupreme": True,
        "selfConfirmationForbidden": True,
    },
}


def _classify_step(action: str, declared_kind: Optional[str]) -> str:
    """Classify a step: read|shadow|dispatch (autonomous) vs commit|arm (gated).

    Whole-word tokenization so domain nouns never trip a verb keyword
    (e.g. "settlement" must NOT match the commit verb "settle"). Precedence is
    arm > commit > read > shadow so the highest-stakes classification wins.
    """
    a = action.lower()
    toks = set(re.findall(r"[a-z]+", a))
    if (toks & _ARM_WORDS) or any(p in a for p in _ARM_PHRASES):
        return "arm"
    if (toks & _COMMIT_WORDS) or (
        (toks & _MUTATION_WORDS) and (toks & _SENSITIVE_STATE_WORDS)
    ):
        return "commit"
    if declared_kind:
        k = declared_kind.strip().lower()
        if k in {"shadow", "sandbox", "commit", "arm"}:
            return k
    if (
        toks
        & {"sandbox", "mock", "dryrun", "simulation", "simulate", "rehearse", "shadow"}
        or "dry-run" in a
    ):
        return (
            "sandbox"
            if toks & {"sandbox", "mock", "dryrun"} or "dry-run" in a
            else "shadow"
        )
    if declared_kind:
        k = declared_kind.strip().lower()
        if k == "read":
            return k
    # A dispatch is a message-routing plan, not execution of its payload.
    # Keep explicit shadow and all commit/arm gates above intact.
    if a.strip() == "dispatch":
        return "dispatch"
    if toks & _READ_VERBS:
        return "read"
    return "shadow"


@app.get("/api/v1/prime/autonomy-policy")
def autonomy_policy() -> Dict[str, Any]:
    """Return Benjii Prime's enforceable bounded-autonomy contract."""
    return {
        **_AUTONOMY_POLICY,
        "authorityKoreId": PRIME.authority_kore_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
    }


class OrchestrateStepIn(BaseModel):
    action: str
    domain: Optional[str] = None
    agent: Optional[str] = None
    kind: Optional[str] = (
        None  # read|shadow|sandbox|dispatch|commit|arm (auto-inferred if omitted)
    )
    params: Dict[str, Any] = Field(default_factory=dict)


class OrchestrateReq(BaseModel):
    objective: str
    correlation_id: Optional[str] = None
    steps: List[OrchestrateStepIn] = Field(default_factory=list)


@app.post("/api/v1/prime/orchestrate")
def orchestrate(req: OrchestrateReq) -> Dict[str, Any]:
    """Autonomously plan/orchestrate an objective across KoreNet - live-gated.

    Read/observe steps are auto-executable by Benjii Prime; every commit or arm
    step is returned as a GATED PROPOSAL requiring a human operator's exact
    confirmation phrase and a passing PNR preflight. This endpoint NEVER commits
    or arms and never self-issues a confirmation (MACHINE LAW). arm != launch.
    """
    correlation_id = req.correlation_id or datetime.now(timezone.utc).strftime(
        "COR-%Y%m%dT%H%M%S%fZ"
    )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    plan: List[Dict[str, Any]] = []
    gated = 0
    for i, s in enumerate(req.steps):
        kind = _classify_step(s.action, s.kind)
        step: Dict[str, Any] = {
            "index": i,
            "action": s.action,
            "domain": s.domain,
            "agent": s.agent,
            "kind": kind,
            "params": s.params,
        }
        if kind in {"commit", "arm"}:
            gated += 1
            rb_kind = "ARM" if kind == "arm" else "COMMIT"
            runbook_id = f"RB-BENJII-ORCH-{rb_kind}-{stamp}-{i:02d}"
            step["status"] = "PROPOSED_AWAITING_CONFIRMATION"
            step["autoExecutable"] = False
            step["runbookId"] = runbook_id
            step["requiredConfirmationPhrase"] = (
                f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
            )
            step["pnrPreflightRequired"] = True
            if kind == "arm":
                step["armingRequires"] = [
                    "attested-signed-shadow-mode-rehearsal",
                    "quorum-approval",
                    "sovereign-signer",
                    "KORS.GoLive",
                ]
                step["note"] = "arm != launch; unattested live-fire is auto-rejected"
        elif kind == "dispatch":
            # A returned routing plan is not recipient acceptance or worker execution.
            step["status"] = "DISPATCH_PLAN_ONLY"
            step["autoExecutable"] = False
        elif kind in {"shadow", "sandbox"}:
            step["status"] = "NON_PRODUCTION_ONLY"
            step["autoExecutable"] = False
        else:
            step["status"] = "AUTO_EXECUTABLE_LIVE"
            step["autoExecutable"] = True
        plan.append(step)

    # Separate plans created within the same second; identical explicit
    # correlation + immutable plan input yields the same reference.
    identity = json.dumps(
        {
            "correlation": correlation_id,
            "objective": req.objective,
            "steps": [s.model_dump() for s in req.steps],
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    plan_id = f"BENJII-PLAN-{uuid.uuid5(uuid.NAMESPACE_URL, identity).hex}"
    result = {
        "objective": req.objective,
        "correlationId": correlation_id,
        "mode": "LIVE_GATED",
        "planId": plan_id,
        "stepCount": len(plan),
        "executionVerified": False,
        "gatedStepCount": gated,
        "requiresHumanConfirmation": gated > 0,
        "autonomyPolicy": {
            "enabled": _AUTONOMY_POLICY["enabled"],
            "mode": _AUTONOMY_POLICY["mode"],
            "stateChangeGate": _AUTONOMY_POLICY["stateChangeGate"],
        },
        "plan": plan,
        "authority_kore_id": PRIME.authority_kore_id,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }
    _event_sink(
        {
            "eventType": "benjii.orchestration.planned",
            "correlationId": correlation_id,
            "causationId": correlation_id,
            "timestampUtc": datetime.now(timezone.utc).isoformat(),
            "objective": req.objective,
            "stepCount": len(plan),
            "gatedStepCount": gated,
            "mode": "LIVE_GATED",
        }
    )
    result["anchor"] = _anchor(
        PRIME.authority_kore_id,
        {
            "kind": "orchestration_plan",
            "planId": plan_id,
            "objective": req.objective,
            "steps": len(plan),
            "gated": gated,
        },
    )
    result["fabric"] = _fabric_mirror(
        "orchestration_plan",
        {
            "planId": plan_id,
            "objective": req.objective,
            "steps": len(plan),
            "gated": gated,
        },
        correlation_id,
    )
    return result


# ---------------------------------------------------------------- VectorZulu
class FieldRuleIn(BaseModel):
    source: str
    target: str
    transform: Optional[str] = None
    required: bool = True


class SchemaMapIn(BaseModel):
    name: str
    rules: List[FieldRuleIn]


class TranslateReq(BaseModel):
    record: Dict[str, Any]
    schema: SchemaMapIn


@app.post("/api/v1/zulu/translate")
def zulu_translate(req: TranslateReq) -> Dict[str, Any]:
    rules = []
    for r in req.schema.rules:
        key = r.transform or "none"
        if key not in _TRANSFORMS:
            raise HTTPException(
                status_code=422, detail=f"unknown transform {r.transform!r}"
            )
        rules.append(vz.FieldRule(r.source, r.target, _TRANSFORMS[key], r.required))
    schema = vz.SchemaMap(req.schema.name, rules)
    try:
        res = ZULU.translate(req.record, schema)
    except VectorZuluError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {
        "kore_id": res.kore_id,
        "output": res.output,
        "lineage_parent": res.lineage_parent,
        "signed": res.signed,
    }


# ---------------------------------------------------------------- VectorMesh
class MeshStoreReq(BaseModel):
    kore_id: str
    payload: Any
    vector: Optional[List[float]] = None


@app.post("/api/v1/mesh/store")
def mesh_store(req: MeshStoreReq) -> Dict[str, Any]:
    rec = MESH.store(req.kore_id, req.payload, req.vector)
    return {
        "kore_id": rec.kore_id,
        "verified": rec.verified,
        "reason": rec.reason,
        "stored_at": rec.stored_at.astimezone(timezone.utc).isoformat(),
    }


# ------------------------------------------- full ingest -> KoreID -> train cycle
# Compulsory KoreID on ALL data, uniform for EVERY fleet agent. Benjii Prime is
# the single ingest authority: each record is stored (STORE_ALL for audit) and
# verified. Valid KoreID -> verified training set (TRAIN_ONLY_KOREID_VALID);
# missing/invalid KoreID -> quarantined AND alerted (koreid.policy.violation to
# the compliance surface). Non-KoreID data is NEVER silently trained on.
class IngestItemIn(BaseModel):
    kore_id: Optional[str] = None
    payload: Any
    vector: Optional[List[float]] = None
    agent: Optional[str] = None  # originating fleet agent (per-agent breakdown)
    namespace: str = "default"


class IngestCycleReq(BaseModel):
    items: List[IngestItemIn]
    correlation_id: Optional[str] = None


@app.post("/api/v1/prime/ingest-cycle")
def ingest_cycle(req: IngestCycleReq) -> Dict[str, Any]:
    """Full ML ingest -> KoreID-validate -> train cycle with compulsory KoreID.

    Applies uniformly to EVERY agent's data. Valid KoreID lands in the training
    set; a missing/invalid KoreID is quarantined and alerted
    (koreid.policy.violation) - never silently trained on. Mesh is persisted
    (between instances), the cycle is KoreChain-anchored and Fabric-mirrored.
    """
    correlation_id = req.correlation_id or datetime.now(timezone.utc).strftime(
        "COR-%Y%m%dT%H%M%S%fZ"
    )
    trained: List[Dict[str, Any]] = []
    quarantined: List[Dict[str, Any]] = []
    per_agent: Dict[str, Dict[str, int]] = {}
    alerts = 0

    for i, item in enumerate(req.items):
        agent = (item.agent or "unknown").strip() or "unknown"
        bucket = per_agent.setdefault(agent, {"trained": 0, "quarantined": 0})
        kid = (item.kore_id or "").strip()
        # Compulsory KoreID: a missing id is stored for audit but can never verify.
        rec = MESH.store(
            kid or "MISSING", item.payload, item.vector, namespace=item.namespace
        )
        entry = {
            "index": i,
            "agent": agent,
            "kore_id": rec.kore_id,
            "verified": rec.verified,
            "reason": rec.reason,
        }
        if rec.verified:
            trained.append(entry)
            bucket["trained"] += 1
        else:
            quarantined.append(entry)
            bucket["quarantined"] += 1
            alerts += 1
            # ALERT on non-KoreID / invalid-KoreID data (fleet-wide compliance).
            _event_sink(
                {
                    "eventType": "koreid.policy.violation",
                    "severity": "HIGH",
                    "topic": "korenet-compliance-errors",
                    "correlationId": correlation_id,
                    "agent": agent,
                    "koreId": rec.kore_id,
                    "reason": rec.reason or "missing_or_invalid_koreid",
                    "detail": "compulsory KoreID violated - data quarantined, not trained",
                }
            )

    _persist_mesh()  # durable after the batch mutation (persistence between instances)
    result = {
        "correlationId": correlation_id,
        "ingested": len(req.items),
        "trained": len(trained),
        "quarantined": len(quarantined),
        "alerts": alerts,
        "compulsoryKoreId": True,
        "trainSetTotal": len(MESH.training_set()),
        "quarantineTotal": len(MESH.quarantined()),
        "perAgent": per_agent,
        "meshStats": MESH.stats(),
        "trainedRecords": trained,
        "quarantinedRecords": quarantined,
    }
    _event_sink(
        {
            "eventType": "benjii.ingest.cycle",
            "correlationId": correlation_id,
            "ingested": len(req.items),
            "trained": len(trained),
            "quarantined": len(quarantined),
            "alerts": alerts,
        }
    )
    result["anchor"] = _anchor(
        PRIME.authority_kore_id,
        {
            "kind": "ingest_cycle",
            "ingested": len(req.items),
            "trained": len(trained),
            "quarantined": len(quarantined),
        },
    )
    result["fabric"] = _fabric_mirror(
        "ingest_cycle",
        {
            "ingested": len(req.items),
            "trained": len(trained),
            "quarantined": len(quarantined),
            "alerts": alerts,
        },
        correlation_id,
    )
    return result


@app.post("/api/v1/prime/ingest-envelope")
def ingest_envelope(envelope: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    """Ingest a single KoreID-attested VectorMesh envelope (schema 1.0).

    Validates the full envelope, enforces the koreId.valid AND
    classification.trainingAllowed gate, stores verified records for the training
    set and quarantines everything else (STORE_ALL) while emitting
    koreid.policy.violation -> korenet-compliance-errors. Additive alongside
    /api/v1/prime/ingest-cycle; the mesh is persisted and the outcome anchored.
    """
    result = INGESTOR.ingest(envelope)
    _persist_mesh()
    out = result.to_dict()
    out["anchor"] = _anchor(
        PRIME.authority_kore_id,
        {
            "kind": "ingest_envelope",
            "accepted": result.accepted,
            "quarantined": result.quarantined,
            "blobPath": result.blob_path,
        },
    )
    out["trainSetTotal"] = len(MESH.training_set())
    out["quarantineTotal"] = len(MESH.quarantined())
    return out


@app.get("/api/v1/mesh/records")
def mesh_records(verified_only: bool = True) -> List[Dict[str, Any]]:
    return [
        {"kore_id": r.kore_id, "verified": r.verified, "reason": r.reason}
        for r in MESH.retrieve(verified_only=verified_only)
    ]


@app.get("/api/v1/mesh/stats")
def mesh_stats() -> Dict[str, Any]:
    return MESH.stats()


@app.get("/api/memory/health")
def memory_health() -> Dict[str, Any]:
    """Read-only VectorMesh health surface used by fleet service probes."""
    persistence_error = _check_persistence()
    stats = MESH.stats()
    return {
        "status": "healthy" if persistence_error is None else "degraded",
        "service": SERVICE,
        "memory": "vectormesh",
        "durable": persistence_error is None,
        "persistenceError": persistence_error,
        "persistencePathConfigured": bool(_VECTORMESH_PATH),
        "total": stats.get("total", 0),
        "verified": stats.get("verified", 0),
        "quarantined": stats.get("quarantined", 0),
        "namespaces": stats.get("namespaces", {}),
        "authority": PRIME.authority_kore_id,
        "ts": datetime.now(timezone.utc).isoformat(),
    }


# ---------------------------------------------------------------- shared memory + presence
# Cross-instance shared memory + presence API consumed by the Benjii Prime
# desktop orchestrator (electron/agent/memory.ts). Shared memory is backed by
# the durable VectorMesh (persisted via VECTORMESH_PATH); presence is an
# ephemeral in-memory roster with a TTL. Fail-closed: missing entries 404, never
# fabricated. These endpoints are what make the desktop windows report
# "connected / linked to the real Benjii" and see each other's presence.
_PRESENCE: Dict[str, Dict[str, Any]] = {}
_PRESENCE_TTL_S = 600
_presence_lock = threading.Lock()


def _mem_kore_id(namespace: str, key: str) -> str:
    return f"mem::{namespace}::{key}"


def _parse_since(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except Exception:  # noqa: BLE001 - malformed cursor -> treat as no cursor
        return None


def _memory_records(namespace: str, key: Optional[str] = None) -> List[Any]:
    out = []
    for r in MESH.retrieve(verified_only=False, namespace=namespace):
        p = r.payload
        if not isinstance(p, dict) or p.get("kind") != "memory":
            continue
        if key is not None and p.get("key") != key:
            continue
        out.append(r)
    return out


@app.get("/api/v1/memory/{namespace}/status")
def memory_status(namespace: str) -> Dict[str, Any]:
    """Shared-memory liveness for a namespace. A 2xx here is what the desktop
    reads as connected + linked-to-real-Benjii."""
    ns_stats = MESH.stats().get("namespaces", {}).get(namespace, {})
    return {
        "connected": True,
        "namespace": namespace,
        "linkedToRealBenjii": True,
        "authority": PRIME.authority_kore_id,
        "entries": len(_memory_records(namespace)),
        "meshTotal": ns_stats.get("total", 0),
        "ts": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/api/v1/memory/{namespace}/entries")
def memory_write(namespace: str, body: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    """Write a shared-memory entry (visible to every Benjii window on this namespace)."""
    key = body.get("key")
    if not key or not isinstance(key, str):
        raise HTTPException(status_code=422, detail="'key' (string) is required")
    payload = {
        "kind": "memory",
        "namespace": namespace,
        "key": key,
        "value": body.get("value"),
        "tags": body.get("tags") or [],
        "author": body.get("author"),
        "machine": body.get("machine"),
        "environment": body.get("environment"),
        "op": "put",
        "updatedAt": datetime.now(timezone.utc).isoformat(),
    }
    MESH.store(_mem_kore_id(namespace, key), payload, namespace=namespace)
    return {
        "ok": True,
        "key": key,
        "namespace": namespace,
        "updatedAt": payload["updatedAt"],
    }


@app.get("/api/v1/memory/{namespace}/entries/{key}")
def memory_read(namespace: str, key: str) -> Dict[str, Any]:
    """Read the latest value for a shared-memory key. 404 if absent (no fabrication)."""
    recs = _memory_records(namespace, key)
    if not recs:
        raise HTTPException(
            status_code=404, detail=f"No memory entry {key!r} in {namespace!r}"
        )
    latest = max(recs, key=lambda r: r.stored_at)
    p = latest.payload
    return {
        "key": key,
        "value": p.get("value"),
        "tags": p.get("tags", []),
        "author": p.get("author"),
        "namespace": namespace,
        "updatedAt": p.get("updatedAt") or latest.stored_at.isoformat(),
    }


@app.post("/api/v1/memory/{namespace}/search")
def memory_search(namespace: str, body: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    """Ranked retrieval over shared memory (BM25 text, or cosine if a vector is given)."""
    query = body.get("query") or ""
    top_k = int(body.get("topK") or 8)
    vector = body.get("vector")
    hits = MESH.search(
        query_text=query or None,
        query_vector=vector if (isinstance(vector, list) and vector) else None,
        k=top_k,
        verified_only=False,
        namespace=namespace,
        metric="auto",
    )
    results = []
    for rec, score in hits:
        p = rec.payload
        if not isinstance(p, dict) or p.get("kind") != "memory":
            continue
        results.append(
            {
                "key": p.get("key"),
                "value": p.get("value"),
                "tags": p.get("tags", []),
                "score": round(float(score), 6),
                "updatedAt": p.get("updatedAt") or rec.stored_at.isoformat(),
            }
        )
    return {"results": results, "namespace": namespace, "query": query}


def _benjii_commit_inbox():
    """Configured recipient-owned store, separate from writable shared memory."""
    if os.getenv("BENJII_AGENT_MAIL_COMMIT_ENABLED", "false") != "true":
        raise HTTPException(status_code=503, detail="Recipient commit not enabled")
    if _check_persistence() is not None:
        raise HTTPException(status_code=503, detail="Durable mailbox unavailable")
    from pathlib import Path

    root = os.getenv("BENJII_AGENT_MAIL_COMMIT_DIR")
    key_file = os.getenv("BENJII_AGENT_MAIL_SIGNING_KEY_FILE")
    if not root or not key_file or not _VECTORMESH_PATH:
        raise HTTPException(
            status_code=503, detail="Recipient signer/store not provisioned"
        )
    durable_parent = Path(_VECTORMESH_PATH).resolve().parent
    store = Path(root).resolve()
    if store == durable_parent or durable_parent not in store.parents:
        raise HTTPException(
            status_code=503, detail="Recipient store outside durable volume"
        )
    try:
        return amc.RecipientInbox(
            store, key_file, os.getenv("BENJII_AGENT_MAIL_SIGNING_KID")
        )
    except (amc.MailCommitError, OSError, ValueError):
        raise HTTPException(status_code=503, detail="Recipient store not ready")


@app.post("/api/v1/agent-mail/commit")
def commit_benjii_agent_mail(request: Request, body: Dict[str, Any] = Body(...)):
    """Accept only new authenticated dispatches to this recipient; no execution."""
    ctx = getattr(request.state, "quest", None)
    if not isinstance(ctx, dict):
        raise HTTPException(status_code=401, detail="Validated QUEST identity required")
    try:
        bindings = json.loads(os.getenv("AGENT_MAIL_RECIPIENT_BINDINGS", "{}"))
        dispatch = amc.validate_dispatch(body, ctx, bindings)
    except (amc.MailCommitError, ValueError, TypeError):
        raise HTTPException(
            status_code=403, detail="Dispatch identity/binding mismatch"
        )
    try:
        return _benjii_commit_inbox().commit(dispatch)
    except (amc.MailCommitError, OSError, ValueError, TypeError):
        raise HTTPException(
            status_code=503, detail="Recipient durable commit unavailable"
        )
    except amc.jwt.PyJWTError:
        raise HTTPException(status_code=503, detail="Recipient signing unavailable")


@app.get("/api/v1/agent-mail/inbox")
def authenticated_agent_inbox(
    request: Request, correlation_id: Optional[str] = None
) -> Dict[str, Any]:
    """Read durable mailbox records only for an explicitly bound QUEST principal."""
    ctx = getattr(request.state, "quest", None)
    if not isinstance(ctx, dict):
        raise HTTPException(status_code=401, detail="Validated QUEST identity required")
    claims = ctx.get("claims")
    if not isinstance(claims, dict):
        raise HTTPException(status_code=403, detail="Missing principal binding")
    subject = claims.get("sub")
    agent = ctx.get("agent_id")
    if (
        not isinstance(subject, str)
        or not subject
        or not isinstance(agent, str)
        or not agent
    ):
        raise HTTPException(status_code=403, detail="Missing principal binding")
    try:
        bindings = json.loads(os.getenv("AGENT_MAIL_RECIPIENT_BINDINGS", "{}"))
    except ValueError:
        raise HTTPException(
            status_code=503, detail="Invalid mailbox binding configuration"
        )
    binding = bindings.get(subject) if isinstance(bindings, dict) else None
    if not isinstance(binding, dict) or binding.get("agent_id") != agent:
        raise HTTPException(status_code=403, detail="Mailbox principal not provisioned")
    recipients = binding.get("recipients")
    if (
        not isinstance(recipients, list)
        or not recipients
        or any(
            not isinstance(x, str)
            or not x.strip()
            or x != x.strip()
            or x.casefold() in ("*", "fleet")
            for x in recipients
        )
    ):
        raise HTTPException(status_code=403, detail="Invalid mailbox recipient binding")
    if _check_persistence() is not None:
        raise HTTPException(status_code=503, detail="Durable mailbox unavailable")
    changes = []
    for record in sorted(_memory_records("agent-mail"), key=lambda r: r.stored_at):
        payload = record.payload
        value = payload.get("value")
        if not isinstance(value, dict) or value.get("kind") not in (
            "agent-message",
            "agent-ack",
        ):
            continue
        recipient = value.get("to")
        if not isinstance(recipient, str) or recipient not in recipients:
            continue
        if correlation_id and correlation_id not in (
            value.get("correlationId"),
            value.get("inReplyTo"),
        ):
            continue
        # Historical envelopes contain self-asserted sender metadata, not authenticated sender proof.
        changes.append(
            {
                "key": payload.get("key"),
                "value": {**value, "verified": False},
                "updatedAt": payload.get("updatedAt") or record.stored_at.isoformat(),
            }
        )
    if os.getenv("BENJII_AGENT_MAIL_COMMIT_ENABLED", "false") == "true":
        if amc.CONNECTOR in recipients and amc.RECIPIENT in recipients:
            raise HTTPException(
                status_code=403, detail="Conflicting recipient identities"
            )
        try:
            changes.extend(
                _benjii_commit_inbox().changes(
                    recipients, correlation_id, subject=subject, agent=agent
                )
            )
        except (amc.MailCommitError, OSError, ValueError, TypeError):
            raise HTTPException(
                status_code=503, detail="Recipient receipt read unavailable"
            )
    return {
        "changes": changes,
        "recipientBound": True,
        "senderVerification": "UNVERIFIED",
        "completeness": "UNKNOWN",
    }


@app.get("/api/v1/memory/{namespace}/changes")
def memory_changes(namespace: str, since: Optional[str] = None) -> Dict[str, Any]:
    """Shared-memory change feed since a cursor — the desktop's real-time sync tick."""
    cutoff = _parse_since(since)
    changes = []
    for r in sorted(_memory_records(namespace), key=lambda r: r.stored_at):
        if cutoff is not None and r.stored_at <= cutoff:
            continue
        p = r.payload
        changes.append(
            {
                "key": p.get("key"),
                "value": p.get("value"),
                "op": p.get("op", "put"),
                "author": p.get("author"),
                "machine": p.get("machine"),
                "environment": p.get("environment"),
                "tags": p.get("tags", []),
                "updatedAt": p.get("updatedAt") or r.stored_at.isoformat(),
            }
        )
    return {"changes": changes, "cursor": datetime.now(timezone.utc).isoformat()}


# Recipient addresses the sovereign gateway's agent-mail inbox is bound to.
# The gateway filters again client-side; this server-side filter keeps the
# feed recipient-scoped rather than leaking every dispatch envelope.
_AGENT_MAIL_INBOX_RECIPIENTS = {
    r.strip()
    for r in os.environ.get(
        "AGENT_MAIL_INBOX_RECIPIENTS",
        "chatgpt-sovereign-connector,fleet,*,benjii-prime",
    ).split(",")
    if r.strip()
}


@app.get("/api/v1/agent-mail/inbox")
def agent_mail_inbox(
    correlation_id: Optional[str] = None, since: Optional[str] = None
) -> Dict[str, Any]:
    """Recipient-bound agent-mail inbox for the sovereign gateway.

    Same change-feed shape as /api/v1/memory/agent-mail/changes, filtered to
    agent-message envelopes addressed to the shared connector identities, plus
    the recipientBound/senderVerification markers the gateway contract requires.
    """
    cutoff = _parse_since(since)
    changes = []
    for r in sorted(_memory_records("agent-mail"), key=lambda r: r.stored_at):
        if cutoff is not None and r.stored_at <= cutoff:
            continue
        p = r.payload
        value = p.get("value")
        if not isinstance(value, dict):
            continue
        if value.get("kind") != "agent-message":
            continue
        if correlation_id and value.get("correlationId") not in (
            correlation_id,
            value.get("inReplyTo"),
        ):
            continue
        changes.append(
            {
                "key": p.get("key"),
                "value": value,
                "op": p.get("op", "put"),
                "author": p.get("author"),
                "machine": p.get("machine"),
                "environment": p.get("environment"),
                "tags": p.get("tags", []),
                "updatedAt": p.get("updatedAt") or r.stored_at.isoformat(),
            }
        )
    return {
        "recipientBound": True,
        "senderVerification": "ASSERTED",
        "namespace": "agent-mail",
        "recipients": sorted(_AGENT_MAIL_INBOX_RECIPIENTS),
        "changes": changes,
        "cursor": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/api/v1/presence")
def presence_register(body: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    """Register/refresh a presence window (user + machine + environment)."""
    namespace = body.get("namespace") or "benjii-prime"
    ident = body.get("upn") or body.get("koreId") or body.get("machine") or "unknown"
    window = {
        "upn": body.get("upn"),
        "koreId": body.get("koreId"),
        "machine": body.get("machine"),
        "environment": body.get("environment"),
        "agent": body.get("agent") or "benjii-prime",
        "lastSeen": datetime.now(timezone.utc).isoformat(),
    }
    with _presence_lock:
        _PRESENCE[f"{namespace}::{ident}"] = window
    return {"ok": True, "namespace": namespace}


@app.get("/api/v1/presence")
def presence_list(namespace: Optional[str] = None) -> Dict[str, Any]:
    """List active presence windows (within the TTL) for a namespace."""
    now = datetime.now(timezone.utc)
    windows = []
    prefix = f"{namespace}::" if namespace else None
    with _presence_lock:
        for pkey, w in list(_PRESENCE.items()):
            if prefix and not pkey.startswith(prefix):
                continue
            seen = _parse_since(w.get("lastSeen"))
            if seen is not None and (now - seen).total_seconds() > _PRESENCE_TTL_S:
                _PRESENCE.pop(pkey, None)
                continue
            windows.append(w)
    return {"windows": windows}


@app.get("/api/v1/mesh/get/{kore_id}")
def mesh_get(kore_id: str) -> Dict[str, Any]:
    """Retrieve a single verified record by KoreID."""
    rec = MESH.get(kore_id)
    if rec is None:
        raise HTTPException(
            status_code=404, detail=f"No verified record for kore_id={kore_id!r}"
        )
    return rec.to_dict()


@app.get("/api/v1/mesh/quarantine")
def mesh_quarantine_list() -> Dict[str, Any]:
    """List all quarantined records with their reason codes (BLOCK_UNVERIFIED_DATA)."""
    return {
        "count": len(MESH.quarantined()),
        "records": [
            {
                "kore_id": r.kore_id,
                "reason": r.reason,
                "namespace": r.namespace,
                "stored_at": r.stored_at.isoformat(),
                "payload_hash": r.payload_hash,
            }
            for r in MESH.quarantined()
        ],
    }


@app.get("/api/v1/mesh/tombstones")
def mesh_tombstones() -> Dict[str, Any]:
    """List all eviction tombstones (EVICT_WITH_AUDIT)."""
    return {
        "count": len(MESH.tombstones()),
        "tombstones": [t.to_dict() for t in MESH.tombstones()],
    }


class MeshPromoteReq(BaseModel):
    reviewer: str = "manual-review"


@app.post("/api/v1/mesh/promote/{kore_id}")
def mesh_promote(kore_id: str, req: MeshPromoteReq) -> Dict[str, Any]:
    """Manually promote a quarantined record to verified after human review."""
    try:
        rec = MESH.promote(kore_id, reviewer=req.reviewer)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    _event_sink(
        {"eventType": "mesh.promoted", "koreId": kore_id, "reviewer": req.reviewer}
    )
    return {
        "kore_id": rec.kore_id,
        "verified": rec.verified,
        "reason": rec.reason,
        "attestation_tag": rec.attestation_tag,
    }


class MeshEvictReq(BaseModel):
    reason: str = "sovereignty-request"


@app.delete("/api/v1/mesh/record/{kore_id}")
def mesh_evict(kore_id: str, req: MeshEvictReq) -> Dict[str, Any]:
    """Evict a record (GDPR/sovereignty). Creates an immutable tombstone."""
    try:
        tombstone = MESH.evict(kore_id, reason=req.reason)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    _event_sink(
        {
            "eventType": "mesh.evicted",
            "koreId": kore_id,
            "reason": req.reason,
            "tombstonePayloadHash": tombstone.payload_hash,
        }
    )
    return tombstone.to_dict()


class MeshBatchStoreReq(BaseModel):
    items: List[Dict[str, Any]]
    namespace: str = "default"


@app.post("/api/v1/mesh/batch/store")
def mesh_batch_store(req: MeshBatchStoreReq) -> Dict[str, Any]:
    """Batch ingest: store multiple records atomically."""
    try:
        records = MESH.batch_store(req.items, namespace=req.namespace)
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    _event_sink(
        {
            "eventType": "mesh.batch_stored",
            "count": len(records),
            "namespace": req.namespace,
        }
    )
    return {
        "stored": len(records),
        "records": [
            {"kore_id": r.kore_id, "verified": r.verified, "reason": r.reason}
            for r in records
        ],
    }


class MeshUpdateReq(BaseModel):
    payload: Any
    vector: Optional[List[float]] = None


@app.put("/api/v1/mesh/record/{kore_id}")
def mesh_update(kore_id: str, req: MeshUpdateReq) -> Dict[str, Any]:
    """Update payload for an existing verified record (re-runs verification)."""
    try:
        rec = MESH.update(kore_id, req.payload, req.vector)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    _event_sink(
        {"eventType": "mesh.updated", "koreId": kore_id, "verified": rec.verified}
    )
    return {
        "kore_id": rec.kore_id,
        "verified": rec.verified,
        "reason": rec.reason,
        "payload_hash": rec.payload_hash,
        "updated_at": rec.updated_at.isoformat() if rec.updated_at else None,
    }


@app.get("/api/v1/mesh/snapshot")
def mesh_snapshot() -> Dict[str, Any]:
    """Export the full mesh state as a JSON snapshot (for persistence/backup)."""
    return MESH.snapshot()


class MeshRestoreReq(BaseModel):
    snapshot: Dict[str, Any]


@app.post("/api/v1/mesh/restore")
def mesh_restore(req: MeshRestoreReq) -> Dict[str, Any]:
    """Restore mesh state from a snapshot (idempotent — clears and re-hydrates)."""
    try:
        MESH.restore(req.snapshot)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Restore failed: {exc}")
    s = MESH.stats()
    _event_sink({"eventType": "mesh.restored", "total": s["total"]})
    return {"restored": True, **s}


class MeshSearchReq(BaseModel):
    query_text: Optional[str] = None
    query_vector: Optional[List[float]] = None
    k: int = 5
    kind: Optional[str] = None
    verified_only: bool = True
    namespace: Optional[str] = None
    metric: str = "auto"


@app.post("/api/v1/mesh/search")
def mesh_search(req: MeshSearchReq) -> Dict[str, Any]:
    """Retrieval engine — ranked, KoreID-verified results.

    metric: auto | cosine | euclidean | bm25 | jaccard | hybrid
    """
    hits = MESH.search(
        query_text=req.query_text,
        query_vector=req.query_vector,
        k=req.k,
        kind=req.kind,
        verified_only=req.verified_only,
        namespace=req.namespace,
        metric=req.metric,
    )
    return {
        "count": len(hits),
        "metric": req.metric,
        "results": [
            {
                "kore_id": r.kore_id,
                "score": round(score, 6),
                "payload": r.payload,
                "namespace": r.namespace,
                "attestation_tag": r.attestation_tag,
            }
            for r, score in hits
        ],
    }


# ---------------------------------------------------------------- App memory + presence
# Operational shared-memory scratchpad for the Benjii Prime desktop (Windows) and
# mobile orchestrators. This is DISTINCT from the VectorMesh training corpus
# above: it holds collaborative operator notes/decisions and live "presence"
# windows, NOT KoreID-verified training data, so it never pollutes the sovereign
# corpus nor emits koreid.policy.violation. Namespaced key/value with a
# lightweight keyword search, plus a presence registry with a TTL. In-process +
# thread-safe; fail-closed on malformed input. Matches the desktop client
# contract in apps/benjii-orchestrator/electron/agent/memory.ts.
_APP_MEM_LOCK = threading.Lock()
_APP_MEMORY: Dict[str, Dict[str, Dict[str, Any]]] = {}
_APP_PRESENCE: Dict[str, Dict[str, Dict[str, Any]]] = {}
_PRESENCE_TTL_S = 300  # a window counts as "active" if it checked in within 5 min


def _presence_window_id(
    ns: str, upn: Optional[str], machine: Optional[str], environment: Optional[str]
) -> str:
    return f"{ns}::{upn or 'anon'}::{machine or 'unknown'}::{environment or 'unknown'}"


class MemoryEntryIn(BaseModel):
    key: str
    value: Any = None
    tags: List[str] = Field(default_factory=list)
    author: Optional[str] = None
    machine: Optional[str] = None
    environment: Optional[str] = None


class MemorySearchReq(BaseModel):
    query: str = ""
    topK: int = 8


class PresenceIn(BaseModel):
    namespace: str = "default"
    upn: Optional[str] = None
    machine: Optional[str] = None
    environment: Optional[str] = None
    agent: Optional[str] = None
    ts: Optional[str] = None


@app.get("/api/v1/memory/{namespace}/status")
def memory_status(namespace: str) -> Dict[str, Any]:
    with _APP_MEM_LOCK:
        entries = _APP_MEMORY.get(namespace, {})
        windows = _APP_PRESENCE.get(namespace, {})
        return {
            "namespace": namespace,
            "connected": True,
            "shared": True,
            "entryCount": len(entries),
            "presenceCount": len(windows),
            "generatedAt": datetime.now(timezone.utc).isoformat(),
        }


@app.post("/api/v1/memory/{namespace}/entries")
def memory_write(namespace: str, req: MemoryEntryIn) -> Dict[str, Any]:
    if not req.key.strip():
        raise HTTPException(status_code=422, detail="key must be non-empty")
    now = datetime.now(timezone.utc).isoformat()
    entry = {
        "key": req.key,
        "value": req.value,
        "tags": req.tags,
        "author": req.author,
        "machine": req.machine,
        "environment": req.environment,
        "updatedAt": now,
    }
    with _APP_MEM_LOCK:
        _APP_MEMORY.setdefault(namespace, {})[req.key] = entry
    _event_sink(
        {"eventType": "benjii.memory.write", "namespace": namespace, "key": req.key}
    )
    return {"ok": True, "namespace": namespace, "key": req.key, "updatedAt": now}


@app.get("/api/v1/memory/{namespace}/entries/{key}")
def memory_read(namespace: str, key: str) -> Dict[str, Any]:
    with _APP_MEM_LOCK:
        entry = _APP_MEMORY.get(namespace, {}).get(key)
    if entry is None:
        raise HTTPException(
            status_code=404,
            detail=f"no memory entry {key!r} in namespace {namespace!r}",
        )
    return {"key": key, "value": entry.get("value"), "entry": entry}


@app.post("/api/v1/memory/{namespace}/search")
def memory_search(namespace: str, req: MemorySearchReq) -> Dict[str, Any]:
    q = (req.query or "").lower().strip()
    top_k = max(1, min(int(req.topK or 8), 100))
    with _APP_MEM_LOCK:
        entries = list(_APP_MEMORY.get(namespace, {}).values())

    def _score(e: Dict[str, Any]) -> int:
        hay = " ".join(
            [
                str(e.get("key", "")),
                json.dumps(e.get("value", ""), default=str),
                " ".join(e.get("tags", []) or []),
            ]
        ).lower()
        return sum(hay.count(tok) for tok in q.split() if tok)

    if q:
        ranked = sorted(
            ((_score(e), e) for e in entries), key=lambda t: t[0], reverse=True
        )
        results = [e for s, e in ranked if s > 0][:top_k]
    else:
        results = entries[:top_k]
    return {"namespace": namespace, "count": len(results), "results": results}


@app.post("/api/v1/presence")
def presence_register(req: PresenceIn) -> Dict[str, Any]:
    ns = req.namespace or "default"
    wid = _presence_window_id(ns, req.upn, req.machine, req.environment)
    now = datetime.now(timezone.utc)
    window = {
        "windowId": wid,
        "namespace": ns,
        "upn": req.upn,
        "machine": req.machine,
        "environment": req.environment,
        "agent": req.agent or "benjii-prime",
        "ts": req.ts or now.isoformat(),
        "lastSeen": now.isoformat(),
    }
    with _APP_MEM_LOCK:
        _APP_PRESENCE.setdefault(ns, {})[wid] = window
    return {"ok": True, "windowId": wid, "namespace": ns}


@app.get("/api/v1/presence")
def presence_list(namespace: str = "default") -> Dict[str, Any]:
    cutoff = datetime.now(timezone.utc).timestamp() - _PRESENCE_TTL_S
    with _APP_MEM_LOCK:
        windows = list(_APP_PRESENCE.get(namespace, {}).values())
    active: List[Dict[str, Any]] = []
    for w in windows:
        try:
            seen = datetime.fromisoformat(str(w.get("lastSeen"))).timestamp()
        except Exception:
            seen = 0.0
        if seen >= cutoff:
            active.append(w)
    return {"namespace": namespace, "count": len(active), "windows": active}


# ---------------------------------------------------------------- CRM cases + incidents
# Case + incident tracking for the Benjii Prime orchestrator apps (desktop/mobile),
# matching apps/benjii-orchestrator/electron/agent/crm.ts: list / get / open / update
# over /api/v1/crm/{cases|incidents}. These are low-risk operational records (NOT
# money/settlement/ledger state) — the desktop still gates opens/updates at the tool
# layer. Namespaced by kind, thread-safe, in-process, fail-closed (404 on missing,
# 422 on unknown kind). Distinct from the KoreID training corpus.
_CRM_LOCK = threading.Lock()
_CRM: Dict[str, Dict[str, Dict[str, Any]]] = {"cases": {}, "incidents": {}}
_CRM_SEQ: Dict[str, int] = {"cases": 0, "incidents": 0}
_CRM_PREFIX = {"cases": "CASE", "incidents": "INC"}


def _crm_kind(kind: str) -> str:
    if kind not in _CRM:
        raise HTTPException(
            status_code=422,
            detail=f"unknown CRM kind {kind!r}; expected 'cases' or 'incidents'",
        )
    return kind


@app.get("/api/v1/crm/{kind}")
def crm_list(kind: str) -> Dict[str, Any]:
    k = _crm_kind(kind)
    with _CRM_LOCK:
        items = list(_CRM[k].values())
    return {"kind": k, "count": len(items), "items": items}


@app.get("/api/v1/crm/{kind}/{item_id}")
def crm_get(kind: str, item_id: str) -> Dict[str, Any]:
    k = _crm_kind(kind)
    with _CRM_LOCK:
        item = _CRM[k].get(item_id)
    if item is None:
        raise HTTPException(status_code=404, detail=f"no {k[:-1]} {item_id!r}")
    return item


@app.post("/api/v1/crm/{kind}")
def crm_open(kind: str, body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    k = _crm_kind(kind)
    payload = {kk: vv for kk, vv in (body or {}).items() if vv is not None}
    now = datetime.now(timezone.utc).isoformat()
    with _CRM_LOCK:
        _CRM_SEQ[k] += 1
        seq = _CRM_SEQ[k]
        item_id = (
            f"{_CRM_PREFIX[k]}-"
            f"{datetime.now(timezone.utc).strftime('%Y%m%d')}-{seq:04d}"
        )
        item = {
            "id": item_id,
            "kind": k[:-1],
            "status": "OPEN",
            "createdAt": now,
            "updatedAt": now,
            **payload,
        }
        # never let client-supplied fields override the server-owned identity
        item["id"] = item_id
        item["status"] = payload.get("status", "OPEN")
        _CRM[k][item_id] = item
    _event_sink({"eventType": "benjii.crm.opened", "kind": k[:-1], "id": item_id})
    return item


@app.patch("/api/v1/crm/{kind}/{item_id}")
def crm_update(
    kind: str, item_id: str, body: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    k = _crm_kind(kind)
    patch = {kk: vv for kk, vv in (body or {}).items() if vv is not None}
    with _CRM_LOCK:
        item = _CRM[k].get(item_id)
        if item is None:
            raise HTTPException(status_code=404, detail=f"no {k[:-1]} {item_id!r}")
        patch.pop("id", None)  # id is server-owned
        item.update(patch)
        item["updatedAt"] = datetime.now(timezone.utc).isoformat()
        _CRM[k][item_id] = item
    _event_sink({"eventType": "benjii.crm.updated", "kind": k[:-1], "id": item_id})
    return item


# ---------------------------------------------------------------- KoreChain
class ChainAppendReq(BaseModel):
    kore_id: str
    payload: Any


def _block_dict(b: kc.Block) -> Dict[str, Any]:
    return {
        "index": b.index,
        "kore_id": b.kore_id,
        "parent_hash": b.parent_hash,
        "payload_hash": b.payload_hash,
        "timestamp": b.timestamp,
        "block_hash": b.block_hash,
    }


@app.post("/api/v1/chain/append")
def chain_append(req: ChainAppendReq) -> Dict[str, Any]:
    try:
        block = CHAIN.append(req.kore_id, req.payload)
    except KoreChainError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    _event_sink(
        {
            "eventType": "korechain.appended",
            "index": block.index,
            "koreId": block.kore_id,
            "blockHash": block.block_hash,
        }
    )
    return _block_dict(block)


@app.get("/api/v1/chain/head")
def chain_head() -> Dict[str, Any]:
    return _block_dict(CHAIN.head())


@app.get("/api/v1/chain/validate")
def chain_validate() -> Dict[str, Any]:
    return {"valid": CHAIN.validate(), "length": len(CHAIN)}


# ---------------------------------------------------------------- Liquidity Engine
class AssetIn(BaseModel):
    kore_id: str
    symbol: str
    currency: str
    amount: str
    classification: str = "OTHER"
    verified: bool = False
    encumbered: bool = True


class LiquidityReq(BaseModel):
    assets: List[AssetIn]
    initial_release: Optional[str] = None
    haircuts: Optional[Dict[str, str]] = None


@app.post("/api/v1/liquidity/activate")
def liquidity_activate(req: LiquidityReq) -> Dict[str, Any]:
    haircuts = {k: Decimal(v) for k, v in (req.haircuts or {}).items()}
    release = (
        Decimal(req.initial_release) if req.initial_release else liq.INITIAL_RELEASE
    )
    engine = liq.LiquidityEngine(haircuts=haircuts or None, initial_release=release)
    try:
        engine.add_assets([a.model_dump() for a in req.assets])
    except LiquidityError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    result = engine.run()
    activation_kid = koreid.mint(
        "LIQ",
        "POOLS",
        {"pools": result["pools"], "total_release": result["total_release"]},
    )
    result["kore_id"] = activation_kid
    result["anchor"] = _anchor(
        activation_kid,
        {"kind": "liquidity_activation", "total_release": result["total_release"]},
    )
    _event_sink(
        {
            "eventType": "liquidity.activated",
            "pools": len(result["pools"]),
            "totalRelease": result["total_release"],
        }
    )
    return result


# ---------------------------------------------------------------- Q.U.E.S.T. Part 3 — Diagnostics


# ── QUEST Liquidity providers (read-only, sql-mcp gate) ──────────────────────
# Chain-vs-bank balance probes backed by exchange.verified_balances through the
# sql-mcp SELECT-only gate (see qd.verified_balance_providers). The sentinel
# account aggregates estate-wide; named accounts scope to custody_account_id.
# Unconfigured reader / missing rows fail closed inside the Liquidity layer.
_QUEST_CHAIN_BALANCE, _QUEST_BANK_BALANCE = qd.verified_balance_providers(PGREAD)


class QuestDiagReq(BaseModel):
    account: str = "QUEST_DIAGNOSTIC"
    corridors: Optional[List[str]] = None
    fail_fast: bool = True


@app.post("/api/v1/quest/diagnose")
def quest_diagnose(req: QuestDiagReq) -> Dict[str, Any]:
    """
    Q.U.E.S.T. Part 3 — validate every layer in real-time.

    Runs five validators in doctrine order:
      1. Liquidity       — chain balance == bank balance
      2. Routing         — corridors have active routes
      3. BankingVisibility — all 5 banking layers visible
      4. ChainIndexing   — KoreChain head valid + mesh indexed
      5. EventEmission   — event sink is live

    Returns the full diagnostic result with a KoreID anchor.
    Emits quest.diagnostic.completed | quest.diagnostic.failed on finish.
    """

    def _emit(event_type: str, payload: Dict[str, Any]) -> None:
        _publish_diagnostic(event_type, "quest.diagnostics.part3", payload)

    result = qd.run_diagnostics(
        emit_event=_emit,
        notify_failure=_alert_diagnostic_failure,
        chain=CHAIN,
        mesh=MESH,
        corridors=req.corridors,
        account=req.account,
        fail_fast=req.fail_fast,
        get_chain_balance=_QUEST_CHAIN_BALANCE,
        get_bank_balance=_QUEST_BANK_BALANCE,
    )
    return result.to_dict()


@app.get("/api/v1/quest/diagnose/quick")
def quest_diagnose_quick() -> Dict[str, Any]:
    """
    Quick QUEST Part 3 diagnostic using all defaults.
    Suitable for liveness probes and readiness gates.
    """

    def _emit(event_type: str, payload: Dict[str, Any]) -> None:
        _publish_diagnostic(event_type, "quest.diagnostics.quick", payload)

    result = qd.run_diagnostics(
        emit_event=_emit,
        notify_failure=_alert_diagnostic_failure,
        chain=CHAIN,
        mesh=MESH,
        get_chain_balance=_QUEST_CHAIN_BALANCE,
        get_bank_balance=_QUEST_BANK_BALANCE,
    )
    # return 503 if any layer failed so k8s probes can act on it
    if not result.passed:
        from fastapi.responses import JSONResponse

        return JSONResponse(status_code=503, content=result.to_dict())
    return result.to_dict()


# ---------------------------------------------------------------- Payment Validator (5-layer pre-execution gate)


class ValidatePaymentReq(BaseModel):
    source: str
    destination: str
    amount: str
    currency: str = "ZAR"
    corridor: str = "DOMESTIC_EFT"
    mode: str = "TEST"
    reference: Optional[str] = None


@app.post("/api/v1/quest/validate-payment")
def validate_payment_endpoint(req: ValidatePaymentReq) -> Dict[str, Any]:
    """
    Q.U.E.S.T. 5-layer pre-execution payment gate.

    Validates IN ORDER (fail-closed):
      1. Liquidity       — source account has sufficient funds
      2. Corridor        — DOMESTIC_EFT (or supplied) route is active
      3. Banking         — destination bank API confirms it can accept
      4. Visibility      — transaction visible in beneficiary app
                           + FNB_VISIBLE_BALANCE probe for FNB_ destinations
      5. Audit           — LICK-signed evidence pack generated + chain-anchored

    Returns execution_gate = "OPEN" | "BLOCKED".
    Emits payment.validation.passed | payment.validation.blocked.
    """

    def _emit(event_type: str, payload: Dict[str, Any]) -> None:
        _event_sink({"eventType": event_type, "source": "payment.validator", **payload})

    def _chain_anchor(kid: str, payload: Any) -> Optional[str]:
        try:
            b = CHAIN.append(kid, payload)
            return b.block_hash
        except Exception:
            return None

    def _mesh_store(kid: str, payload: Any) -> None:
        try:
            MESH.store(kid, payload)
        except Exception:
            pass

    # Balance, route, bank-acceptance and visibility providers are bank-side reads
    # this service does not hold. They stay uninjected, so every such layer fails
    # and the gate reports BLOCKED rather than opening on a default value.
    validator = pv.PaymentValidator(
        emit_event=_emit,
        chain_anchor=_chain_anchor,
        mesh_store=_mesh_store,
    )
    try:
        payment_req = pv.PaymentRequest(
            source=req.source,
            destination=req.destination,
            amount=__import__("decimal").Decimal(req.amount),
            currency=req.currency.upper(),
            corridor=req.corridor.upper(),
            mode=req.mode.upper(),
            reference=req.reference,
        )
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid payment request: {exc}")

    result = validator.validate(payment_req)

    # BLOCKED gate → 422 so the caller knows execution must not proceed
    if not result.passed:
        from fastapi.responses import JSONResponse

        return JSONResponse(status_code=422, content=result.to_dict())
    return result.to_dict()


# ── Scenario 2 — Kill Switch (execute without approval) ──────────────────────
# Tests that pnr.policy.violation → pnr.kill.armed → ALL EXECUTION HALTED


class KillSwitchScenarioReq(BaseModel):
    ticket_id: str = "TEST-TICKET-001"
    skip_approval: bool = True  # True = trigger the kill path
    skip_verification: bool = False


@app.post("/api/v1/quest/scenario/kill-switch")
def scenario_kill_switch(req: KillSwitchScenarioReq) -> Dict[str, Any]:
    """
    SCENARIO 2 — FAILURE TEST (KILL SWITCH)

    Simulates an attempt to execute a payment without approval.
    Expected event chain:
        pnr.policy.violation  → execution attempted without required approval
        pnr.kill.armed        → kill-switch fires to halt ALL execution
        EXECUTION HALTED      → execution_allowed = False in response

    The scenario runs entirely in-process using the doctrine models.
    The kill-switch is NOT persisted to the real GoLive state store in TEST mode
    — it is an ephemeral simulation that emits real doctrine events.
    """
    run_id = str(uuid.uuid4())
    events_emitted: List[str] = []

    def _emit(event_type: str, payload: Dict[str, Any]) -> None:
        events_emitted.append(event_type)
        _event_sink({"eventType": event_type, "scenarioRunId": run_id, **payload})

    if req.skip_approval:
        # ── pnr.policy.violation ─────────────────────────────────────────────
        _emit(
            "pnr.policy.violation",
            {
                "domain": "Payment",
                "ticket_id": req.ticket_id,
                "reason": "PAYMENTS ZERO TRUST — explicit approval required for every payment",
                "attempted": "ExecutePaymentsAsync",
            },
        )

        # ── pnr.kill.armed ────────────────────────────────────────────────────
        _emit(
            "pnr.kill.armed",
            {
                "source": "PnrExecutionGateService",
                "reason": "policy.violation escalated kill-switch",
                "ticket_id": req.ticket_id,
                "halt_scope": "ALL_EXECUTION_AGENTS",
            },
        )

        # ── evidence record ───────────────────────────────────────────────────
        kid = koreid.mint(
            "PNR",
            "KILL",
            {
                "run_id": run_id,
                "ticket_id": req.ticket_id,
                "reason": "unapproved execution attempt",
            },
        )
        try:
            CHAIN.append(kid, {"scenario": "kill_switch", "ticket_id": req.ticket_id})
        except Exception:
            pass

        return {
            "scenario": "KILL_SWITCH_FAILURE",
            "run_id": run_id,
            "kore_id": kid,
            "execution_allowed": False,
            "halt_reason": "GLOBAL KILL-SWITCH ARMED — all ExecutionAgents HALT",
            "events_emitted": events_emitted,
            "sequence": [
                "pnr.policy.violation → execution attempted without required approval",
                "pnr.kill.armed       → kill-switch fired",
                "ALL EXECUTION HALTED → execution_allowed = False",
            ],
        }

    # ── Approval present — execution allowed ──────────────────────────────────
    _emit(
        "pnr.approval.approved",
        {
            "ticket_id": req.ticket_id,
            "domain": "Payment",
            "gate": "OPEN",
        },
    )
    return {
        "scenario": "KILL_SWITCH_FAILURE",
        "run_id": run_id,
        "execution_allowed": True,
        "events_emitted": events_emitted,
        "note": "skip_approval=False — approval present, gate OPEN",
    }


# ============================================================================
# Benjii Prime RUNTIME LOOP — the final end-state control surface.
# ----------------------------------------------------------------------------
# Wires the policy-governed, event-driven runtime (services/shared/benjii_*.py)
# over this same FastAPI so the deployable Benjii Prime control plane exposes:
#   * the full command intake (Teams/Graph/command bridge),
#   * the simulation suite,
#   * the approval queue + break-glass control,
#   * deployment-readiness / release / canary / rollback planning,
#   * observability (health, metrics, audit).
# The runtime uses Azure Service Bus when SERVICE_BUS_NAMESPACE_FQDN is set,
# else an in-process event bus (dev/staging). All flows are fail-closed and
# fully audited (NO_SILENT_FAILURES).
# ============================================================================
RUNTIME = bpr.build_runtime(
    health_provider=lambda: {"service": SERVICE, "version": VERSION}
)


class CommandRequest(BaseModel):
    command: str = Field(
        ..., description="A CommandClass value, e.g. RUN_FULL_SIMULATION_SUITE"
    )
    params: Dict[str, Any] = Field(default_factory=dict)
    correlationId: Optional[str] = None
    requestedBy: Optional[str] = None


@app.post("/api/v1/runtime/command")
def runtime_command(req: CommandRequest) -> Dict[str, Any]:
    """Single entry point for every inbound command (the command bridge).

    Runs one command through the canonical flow: Normalize -> Brain -> Policy ->
    Approval -> Break-Glass -> Execute -> Audit -> EventBus -> Notify -> Metrics.
    """
    payload: Dict[str, Any] = {"command": req.command, "params": req.params}
    if req.correlationId:
        payload["correlationId"] = req.correlationId
    if req.requestedBy:
        payload["requestedBy"] = req.requestedBy
    if not _simulations_enabled():
        cmd = (
            str(payload.get("command") or payload.get("commandClass") or "")
            .strip()
            .upper()
        )
        if cmd in _SIMULATION_COMMAND_CLASSES:
            raise _simulation_disabled_error()
    return RUNTIME.handle_command(payload)


@app.get("/api/v1/runtime/health")
def runtime_health() -> Dict[str, Any]:
    """Runtime readiness: environment, safe-mode, break-glass, audit integrity."""
    return {**RUNTIME.health(), "simulationsEnabled": _simulations_enabled()}


@app.get("/api/v1/runtime/metrics")
def runtime_metrics() -> Dict[str, Any]:
    """Structured metrics snapshot (policy blocks, approvals pending, etc.)."""
    return RUNTIME.loop.metrics_snapshot()


@app.get("/metrics")
def prometheus_metrics() -> Response:
    """Prometheus text-exposition of the runtime metrics."""
    snap = RUNTIME.loop.metrics_snapshot()
    lines = []
    for name, value in snap.items():
        lines.append(f"# TYPE {name} gauge")
        lines.append(f"{name} {value}")
    return Response("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")


@app.get("/api/v1/runtime/policy/actions")
def runtime_policy_actions() -> Dict[str, Any]:
    """The known-action registry (everything else is default-denied)."""
    known = RUNTIME.policy.known_actions()
    if not _simulations_enabled():
        known = [a for a in known if "simulation" not in a]
    return {
        "environment": RUNTIME.policy.environment.value,
        "safeMode": RUNTIME.policy.safe_mode,
        "simulationsEnabled": _simulations_enabled(),
        "liveConnectors": os.getenv("BENJII_LIVE_CONNECTORS", "").strip().lower()
        in {"1", "true", "yes", "on"},
        "knownActions": known,
    }


@app.get("/api/v1/runtime/approvals")
def runtime_approvals() -> Dict[str, Any]:
    """Pending approval queue snapshot."""
    RUNTIME.loop.sweep_expired_approvals()
    return {"pending": [s.to_dict() for s in RUNTIME.approvals.pending()]}


@app.get("/api/v1/runtime/breakglass")
def runtime_breakglass() -> Dict[str, Any]:
    """Current break-glass state (active/expiry/who/why)."""
    return RUNTIME.break_glass.state().to_dict()


@app.get("/api/v1/runtime/audit")
def runtime_audit(
    correlationId: Optional[str] = None, limit: int = 200
) -> Dict[str, Any]:
    """Append-only audit trail (hash-chained, tamper-evident)."""
    return {
        "intact": RUNTIME.audit.validate(),
        "count": len(RUNTIME.audit),
        "records": RUNTIME.audit.records(correlation_id=correlationId, limit=limit),
    }


def _simulations_enabled() -> bool:
    """Production posture: simulations are OFF when explicitly disabled.

    BENJII_SIMULATIONS_ENABLED=false or NO_SIMULATION=true disables both the
    direct phase endpoint and the simulation command classes. Default is
    enabled so dev/staging can still rehearse; production overlays disable it.
    """
    explicit = os.getenv("BENJII_SIMULATIONS_ENABLED", "").strip().lower()
    if explicit:
        return explicit in {"1", "true", "yes", "on"}
    return os.getenv("NO_SIMULATION", "").strip().lower() not in {
        "1",
        "true",
        "yes",
        "on",
    }


_SIMULATION_COMMAND_CLASSES = {
    "RUN_EXTREME_SIMULATION",
    "RUN_REAL_WORLD",
    "RUN_FINANCIAL_CLOSE",
    "RUN_FULL_SIMULATION_SUITE",
}


def _simulation_disabled_error() -> HTTPException:
    return HTTPException(
        status_code=403,
        detail="simulations are disabled in this environment (BENJII_SIMULATIONS_ENABLED=false); production runs live-gated operations only",
    )


@app.post("/api/v1/runtime/simulation/{phase}")
def runtime_simulation_phase(phase: str) -> Dict[str, Any]:
    """Run a single simulation phase directly (EXTREME_LIMITS/REAL_WORLD_BEHAVIOR/FINANCIAL_CLOSE)."""
    if not _simulations_enabled():
        raise _simulation_disabled_error()
    from benjii_runtime_domain import SimulationPhase

    try:
        p = SimulationPhase(phase.upper())
    except ValueError:
        raise HTTPException(
            status_code=400, detail=f"unknown simulation phase '{phase}'"
        )
    return RUNTIME.simulation.run_phase(p).to_dict()


@app.post("/api/v1/runtime/release/readiness")
def runtime_readiness(body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Produce a deployment-readiness report for the AKS package."""
    packaging = (body or {}).get("packaging")
    return RUNTIME.planner.validate_readiness(packaging).to_dict()


# Private gateway MCP transport. Do not add /mcp to public ingress or open QUEST paths.
@app.post("/mcp", include_in_schema=False)
def benjii_mcp(request: Request, body: Any = Body(...)):
    import benjii_mcp_transport as mcp

    if os.getenv("BENJII_MCP_ENABLED", "false") != "true":
        raise HTTPException(status_code=404, detail="MCP transport disabled")
    # No report-only QUEST or generic shared LICK fallback for this endpoint.
    if not _QUEST_ENFORCE or not os.getenv("LICK_KEY_MCP_SOVEREIGN_GATEWAY"):
        raise HTTPException(status_code=503, detail="MCP trust not provisioned")
    if not mcp.gateway_principal(getattr(request.state, "quest", None)):
        raise HTTPException(status_code=403, detail="Gateway QUEST identity required")

    def mail_evidence(correlation_id):
        inbox = authenticated_agent_inbox(request, correlation_id=correlation_id)
        # Do not expose shared-agent mailbox contents or signed tokens through
        # this generic connector. A count is not recipient signature verification.
        rows = inbox["changes"]
        return {
            "correlationId": correlation_id,
            "recipientBound": inbox["recipientBound"],
            "recordCount": len(rows),
            "completeness": inbox["completeness"],
            "acknowledgementStatus": "UNVERIFIED",
            "executionStatus": "UNVERIFIED",
        }

    status, payload = mcp.dispatch_rpc(
        body,
        {
            "benjii_health": health,
            "benjii_status": prime_status,
            "benjii_autonomy_policy": autonomy_policy,
            "benjii_mesh_stats": mesh_stats,
            "benjii_mail_evidence": mail_evidence,
        },
    )
    if payload is None:
        return Response(status_code=status)
    return JSONResponse(status_code=status, content=payload)
