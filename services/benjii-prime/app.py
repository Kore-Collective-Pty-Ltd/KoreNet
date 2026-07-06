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
import re
import sys
import threading
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

import benjii_prime as bp
import benjii_prime_runtime as bpr
import fabric_bind as fb
import koreid
import korechain as kc
import liquidity_engine as liq
import payment_validator as pv
import quest_diagnostics as qd
import quest_security as qs
import vectormesh as vm
import vectorzulu as vz
from benjii_prime import AlignmentState, BenjiiPrime, BenjiiPrimeError, Decision
from korechain import KoreChain, KoreChainError
from koreid import KoreIdError
from liquidity_engine import LiquidityError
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


def _event_sink(event: Dict[str, Any]) -> None:
    """Authoritative event emission: structured JSON to stdout (never raises).

    Logging is the always-available durable record satisfying NO_EVENT_NO_ACTION
    so the action may proceed; when configured, the event is additionally
    published to the Azure Service Bus EVENT_SYSTEM (best-effort).
    """
    _log.info(
        json.dumps({"korenet_event": event, "service": SERVICE, "version": VERSION})
    )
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


# ---------------------------------------------------------------- single authority
_CANON = AlignmentState(
    alignment_version=os.getenv("BENJII_ALIGNMENT_VERSION", "v1"),
    model_version=os.getenv("BENJII_MODEL_VERSION", "gpt-4o"),
    memory_digest=os.getenv("BENJII_MEMORY_DIGEST", "genesis"),
)
PRIME = BenjiiPrime(canonical=_CANON, event_sink=_event_sink)

app = FastAPI(
    title="Benjii Prime",
    version=VERSION,
    description="KoreNet single-authority control plane",
)

# ---- Q.U.E.S.T. request validation middleware (identity + signature + KoreID) --
# Report-only until QUEST_ENFORCE=true, at which point every non-open request must
# carry a valid JWT (Key Vault key), a fresh per-agent LICK signature, and a valid
# KoreID, or is rejected fail-closed. Keys are sourced from Key Vault via env.
_QUEST = QuestValidator(QuestConfig.from_env())
_QUEST_ENFORCE = os.getenv("QUEST_ENFORCE", "false").strip().lower() == "true"
_QUEST_OPEN_PATHS = {"/health", "/healthz", "/openapi.json", "/docs", "/redoc", "/"}


@app.middleware("http")
async def quest_middleware(request: Request, call_next):
    path = request.url.path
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
    res = FABRIC.execute(
        entity, "upsert", payload, correlation_id=correlation_id, required=False
    )
    _event_sink(
        {
            "eventType": "fabric.mirrored" if res.get("ok") else "fabric.mirror.failed",
            "entity": entity,
            "correlationId": correlation_id,
            **({} if res.get("ok") else {"reason": res.get("error")}),
        }
    )
    return res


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


class LineageReq(BaseModel):
    kore_id: str
    # Minting inputs are OPTIONAL. Supplied together, they trigger the integrity /
    # GENESIS-07 anchoring check; omitted, only structural validation is performed.
    type: Optional[str] = None
    domain: Optional[str] = None
    payload: Any = None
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
def koreid_verify_lineage(req: LineageReq) -> Dict[str, Any]:
    """Phase-4 KoreID validation for external adapters (e.g. Vector Zulu).

    Single read-only call that answers "is this KoreID valid and does it anchor to
    GENESIS-07?" without ever exposing the registry, code tables, or any other
    identity. Behaviour:

      * Structural validation (always): is it a well-formed ``KID-TYPE-DOMAIN-DATE-HASH``
        with a real UTC date.
      * Integrity + lineage (only when ``type``/``domain``/``payload`` are all supplied):
        re-derives the hash from the caller-supplied minting inputs on the id's own DATE
        and confirms it matches (``koreid.verify``). ``genesis_anchored`` is True ONLY when
        the supplied ``parent`` is the GENESIS-07 root AND the integrity check passes -
        it is never asserted otherwise.

    Returns only the submitted id's own routing tokens (type/domain/date) - it leaks no
    other KoreID and no lookup table. Fail-closed: malformed or tampered ids return
    ``structurally_valid`` / ``integrity_verified`` = False and never raise to the caller.
    """
    genesis = koreid.GENESIS_ROOT
    if not koreid.is_valid(req.kore_id):
        return {
            "kore_id": req.kore_id,
            "structurally_valid": False,
            "integrity_checked": False,
            "integrity_verified": False,
            "genesis_anchored": None,
            "genesis_root": genesis,
            "reason": "malformed or structurally invalid KoreID",
        }

    parsed = koreid.parse(req.kore_id)
    result: Dict[str, Any] = {
        "kore_id": req.kore_id,
        "structurally_valid": True,
        "routing": {
            "type": parsed.type,
            "domain": parsed.domain,
            "date": parsed.date,
        },
        "genesis_root": genesis,
        "integrity_checked": False,
        "integrity_verified": False,
        "genesis_anchored": None,
        "reason": (
            "structure valid; supply type/domain/payload to check integrity and "
            "GENESIS-07 anchoring"
        ),
    }

    # Integrity / lineage only when the caller supplies the minting inputs.
    if req.type is not None and req.domain is not None and req.payload is not None:
        verified = koreid.verify(
            req.kore_id, req.type, req.domain, req.payload, parent=req.parent
        )
        result["integrity_checked"] = True
        result["integrity_verified"] = bool(verified)
        if verified:
            anchored = req.parent == genesis
            result["genesis_anchored"] = anchored
            result["reason"] = (
                "integrity verified; anchors directly to GENESIS-07"
                if anchored
                else (
                    "integrity verified against the supplied parent; anchors to "
                    "GENESIS-07 only if that parent chain does"
                )
            )
        else:
            result["reason"] = (
                "integrity check FAILED - hash does not re-derive from the supplied "
                "inputs (tampered payload/type/domain/parent, or wrong inputs)"
            )
    return result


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


# ------------------------------------------------ autonomous orchestration (SHADOW)
# Benjii Prime's maximal autonomous-orchestration authority, expressed within
# MACHINE LAW. This endpoint plans/decomposes an objective across ANY KoreNet
# domain and returns an executable plan. It is SHADOW-only: read/shadow steps are
# marked auto-executable; every irreversible/financial (commit) or arming step is
# emitted as a GATED PROPOSAL (runbookId + exact confirmation phrase + PNR
# preflight) and is NEVER executed here. No self-issued confirmation; arm != launch.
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
    "execute",
    "pay",
    "payout",
    "settle",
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
_ARM_WORDS = {"arm", "golive", "launch", "livefire"}
_ARM_PHRASES = ("go-live", "go live", "live-fire", "live fire")


def _classify_step(action: str, declared_kind: Optional[str]) -> str:
    """Classify a step: read|shadow (autonomous) vs commit|arm (gated).

    Whole-word tokenization so domain nouns never trip a verb keyword
    (e.g. "settlement" must NOT match the commit verb "settle"). Precedence is
    arm > commit > read > shadow so the highest-stakes classification wins.
    """
    if declared_kind:
        k = declared_kind.strip().lower()
        if k in {"read", "shadow", "commit", "arm"}:
            return k
    a = action.lower()
    toks = set(re.findall(r"[a-z]+", a))
    if (toks & _ARM_WORDS) or any(p in a for p in _ARM_PHRASES):
        return "arm"
    if toks & _COMMIT_WORDS:
        return "commit"
    if toks & _READ_VERBS:
        return "read"
    return "shadow"


class OrchestrateStepIn(BaseModel):
    action: str
    domain: Optional[str] = None
    agent: Optional[str] = None
    kind: Optional[str] = None  # read|shadow|commit|arm (auto-inferred if omitted)
    params: Dict[str, Any] = Field(default_factory=dict)


class OrchestrateReq(BaseModel):
    objective: str
    correlation_id: Optional[str] = None
    steps: List[OrchestrateStepIn] = Field(default_factory=list)


@app.post("/api/v1/prime/orchestrate")
def orchestrate(req: OrchestrateReq) -> Dict[str, Any]:
    """Autonomously plan/orchestrate an objective across KoreNet - SHADOW only.

    Read/shadow steps are auto-executable by Benjii Prime; every commit or arm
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
        else:
            step["status"] = "AUTO_EXECUTABLE_SHADOW"
            step["autoExecutable"] = True
        plan.append(step)

    plan_id = f"BENJII-PLAN-{stamp}"
    result = {
        "objective": req.objective,
        "correlationId": correlation_id,
        "mode": "SHADOW",
        "planId": plan_id,
        "stepCount": len(plan),
        "gatedStepCount": gated,
        "requiresHumanConfirmation": gated > 0,
        "plan": plan,
        "authority_kore_id": PRIME.authority_kore_id,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }
    _event_sink(
        {
            "eventType": "benjii.orchestration.planned",
            "correlationId": correlation_id,
            "objective": req.objective,
            "stepCount": len(plan),
            "gatedStepCount": gated,
            "mode": "SHADOW",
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


@app.get("/api/v1/mesh/records")
def mesh_records(verified_only: bool = True) -> List[Dict[str, Any]]:
    return [
        {"kore_id": r.kore_id, "verified": r.verified, "reason": r.reason}
        for r in MESH.retrieve(verified_only=verified_only)
    ]


@app.get("/api/v1/mesh/stats")
def mesh_stats() -> Dict[str, Any]:
    return MESH.stats()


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
        _event_sink(
            {
                "eventType": event_type,
                "source": "quest.diagnostics.part3",
                **payload,
            }
        )

    result = qd.run_diagnostics(
        emit_event=_emit,
        chain=CHAIN,
        mesh=MESH,
        corridors=req.corridors,
        account=req.account,
        fail_fast=req.fail_fast,
    )
    return result.to_dict()


@app.get("/api/v1/quest/diagnose/quick")
def quest_diagnose_quick() -> Dict[str, Any]:
    """
    Quick QUEST Part 3 diagnostic using all defaults.
    Suitable for liveness probes and readiness gates.
    """

    def _emit(event_type: str, payload: Dict[str, Any]) -> None:
        _event_sink(
            {"eventType": event_type, "source": "quest.diagnostics.quick", **payload}
        )

    result = qd.run_diagnostics(emit_event=_emit, chain=CHAIN, mesh=MESH)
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
    return RUNTIME.handle_command(payload)


@app.get("/api/v1/runtime/health")
def runtime_health() -> Dict[str, Any]:
    """Runtime readiness: environment, safe-mode, break-glass, audit integrity."""
    return RUNTIME.health()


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
    return {
        "environment": RUNTIME.policy.environment.value,
        "safeMode": RUNTIME.policy.safe_mode,
        "knownActions": RUNTIME.policy.known_actions(),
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


@app.post("/api/v1/runtime/simulation/{phase}")
def runtime_simulation_phase(phase: str) -> Dict[str, Any]:
    """Run a single simulation phase directly (EXTREME_LIMITS/REAL_WORLD_BEHAVIOR/FINANCIAL_CLOSE)."""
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
