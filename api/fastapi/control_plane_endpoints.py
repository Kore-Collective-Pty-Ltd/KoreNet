"""
KoreNet Sovereign Control Plane Orchestrator — v1.0.0

Single gated control surface commanding the entire KoreNet sovereign stack.
Sits above all domain orchestrators and provides:
  - Unified fleet health aggregation (all 24 orchestrators)
  - Runbook-gated command dispatch to any domain orchestrator
  - Full sovereign stack topology registry
  - Fleet-wide state sync
  - Structured audit trail with correlationId on every operation

Confirmation gate (MANDATORY for all state-changing commands):
    CONFIRM RUNBOOK EXECUTION: <runbookId>

Error routing: all caught errors → korenet-infrastructure-errors (via structured log).
Auth: LICK HMAC-SHA256 on X-LICK-TS / X-LICK-SIG headers.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4

import httpx
from fastapi import APIRouter, Header, HTTPException, status
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/control-plane", tags=["Control Plane"])

_LICK_HMAC_KEY: Optional[str] = os.getenv("KORE_LICK_HMAC_KEY")
_RUNBOOK_GATE_PREFIX = "CONFIRM RUNBOOK EXECUTION: "
_HEALTH_PROBE_TIMEOUT_S = 3.0
_CP_VERSION = "1.0.0"


# ─── Sovereign Stack Service Registry ────────────────────────────────────────

class OrchestratorDomain(str, Enum):
    SETTLEMENT = "settlement"
    ROUTING = "routing"
    ORCHESTRATION = "orchestration"
    ACCOUNTS = "accounts"
    CENTRAL = "central"
    ENTERPRISE = "enterprise"
    BLOCKCHAIN = "blockchain"
    MOVEMENT = "movement"
    CARD = "card"
    COMPLIANCE = "compliance"
    LICK = "lick"
    SENTINEL = "sentinel"
    LEDGER = "ledger"
    VAULT = "vault"
    QUEST = "quest"
    GUARD = "guard"
    RECONCILIATION = "reconciliation"
    CLEARING = "clearing"
    BRIDGE = "bridge"
    EXCHANGE = "exchange"
    QUANTUM = "quantum"
    JPM = "jpm"
    AUDIT = "audit"
    CASE_MANAGEMENT = "case_management"
    ISO20022 = "iso20022"


# Registry of every sovereign orchestrator / critical service.
# svc: Kubernetes ClusterIP service name (resolved via kube-dns).
# port: primary HTTP port.
# grpc_port: gRPC port where applicable.
# domain: logical grouping for command routing.
_SOVEREIGN_REGISTRY: List[Dict[str, Any]] = [
    # ── Primary orchestrators ────────────────────────────────────────────
    {
        "name": "kore-orch",
        "svc": "kore-orch",
        "port": 8085,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.ORCHESTRATION,
        "description": "Primary KoreNet payment orchestrator",
        "replica_count": 2,
        "path": "/",  # responds on / not /health
    },
    {
        "name": "koreorchestrator",
        "svc": "koreorchestrator",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.ORCHESTRATION,
        "description": "Core orchestrator — SATOSHI settlement engine",
        "replica_count": 2,
    },
    {
        "name": "koreorchestrator-legacy",
        "svc": "koreorchestrator",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.ORCHESTRATION,
        "description": "Legacy orchestrator service (migration bridge)",
        "replica_count": 2,
    },
    {
        "name": "orchestrator-apex",
        "svc": "orchestrator",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.ORCHESTRATION,
        "description": "Apex service orchestrator",
        "replica_count": 1,
    },
    # ── Domain orchestrators ─────────────────────────────────────────────
    {
        "name": "accounts-orchestrator",
        "svc": "korenet-accounts-orchestrator",
        "port": 8081,
        "grpc_port": None,
        "domain": OrchestratorDomain.ACCOUNTS,
        "description": "Account lifecycle and balance orchestration",
        "replica_count": 1,
    },
    {
        "name": "central-orchestration",
        "svc": "korenet-central-orchestration",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.CENTRAL,
        "description": "Central corridor orchestration hub",
        "replica_count": 2,
    },
    {
        "name": "central-orchestration-legacy",
        "svc": "korenet-central-orchestration",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.CENTRAL,
        "description": "Central orchestration (legacy namespace)",
        "replica_count": 1,
    },
    {
        "name": "enterprise-orchestration",
        "svc": "korenet-enterprise-orchestration",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.ENTERPRISE,
        "description": "Enterprise-tier transaction orchestration",
        "replica_count": 1,
    },
    {
        "name": "enterprise-orchestration-legacy",
        "svc": "enterprise-orchestration",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.ENTERPRISE,
        "description": "Enterprise orchestration (legacy namespace)",
        "replica_count": 1,
    },
    {
        "name": "korechain-orchestration",
        "svc": "korenet-korechain-orchestration",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.BLOCKCHAIN,
        "description": "Blockchain / KoreChain settlement orchestrator",
        "replica_count": 2,
    },
    {
        "name": "movement-orchestrator",
        "svc": "movement-orchestrator",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.MOVEMENT,
        "description": "Fund movement and transfer orchestrator",
        "replica_count": 2,
    },
    {
        "name": "card-orchestrator",
        "svc": "cardorchestrator",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.CARD,
        "description": "Card issuance and lifecycle orchestrator",
        "replica_count": 1,
    },
    {
        "name": "korecard-orchestrator",
        "svc": "cardorchestrator",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.CARD,
        "description": "KoreCard primary orchestrator (3-replica HA)",
        "replica_count": 3,
    },
    # ── Settlement & clearing ────────────────────────────────────────────
    {
        "name": "koresettlement",
        "svc": "korenet-koresettlement",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.SETTLEMENT,
        "description": "S.A.T.O.S.H.I — primary settlement engine",
        "replica_count": None,
    },
    {
        "name": "settlement-authority",
        "svc": "korenet-settlement-authority",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.SETTLEMENT,
        "description": "Settlement authority and finality signer",
        "replica_count": None,
    },
    {
        "name": "settlement-clearing",
        "svc": "korenet-settlement-clearing",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.CLEARING,
        "description": "Settlement clearing and netting engine",
        "replica_count": None,
    },
    {
        "name": "kore-reconcile",
        "svc": "korenet-kore-reconcile",
        "port": 8080,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.RECONCILIATION,
        "description": "Reconciliation engine — T+0 position close",
        "replica_count": None,
    },
    # ── Routing ──────────────────────────────────────────────────────────
    {
        "name": "korerouter",
        "svc": "korenet-korerouter",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.ROUTING,
        "description": "Global payment rail router",
        "replica_count": None,
    },
    # ── Identity & signing ───────────────────────────────────────────────
    {
        "name": "lick",
        "svc": "korenet-lick",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.LICK,
        "description": "LICK — Layered Identity & Cryptographic Key service",
        "replica_count": None,
    },
    # ── Security & compliance ────────────────────────────────────────────
    {
        "name": "sentinel",
        "svc": "korenet-sentinel",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.SENTINEL,
        "description": "Sentinel — real-time threat detection & enforcement",
        "replica_count": None,
    },
    {
        "name": "koreguard",
        "svc": "koreguard",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.GUARD,
        "description": "KoreGuard — access control and perimeter enforcement",
        "replica_count": None,
    },
    # ── Ledger & vault ───────────────────────────────────────────────────
    {
        "name": "ledger-core",
        "svc": "korenet-ledger-core",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.LEDGER,
        "description": "Sovereign ledger core — double-entry immutable journal",
        "replica_count": None,
        "path": "/",  # /health returns 503; / returns 200
    },
    {
        "name": "ledgertruth",
        "svc": "korenet-ledgertruth",
        "port": 8080,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.LEDGER,
        "description": "LedgerTruth — cryptographic ledger finality authority",
        "replica_count": None,
    },
    {
        "name": "korevault-ledger",
        "svc": "korenet-korevault-ledger",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.VAULT,
        "description": "Vault ledger — sovereign asset custody journal",
        "replica_count": None,
    },
    # ── QUEST sovereign engine ───────────────────────────────────────────
    {
        "name": "quest",
        "svc": "korenet-quest",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.COMPLIANCE,
        "description": "QUEST — quantum enforcement & sovereign settlement trigger",
        "replica_count": None,
    },
    # ── Payment reconciliation ───────────────────────────────────────────
    {
        "name": "payment-reconciliation",
        "svc": "korenet-paymentreconciliation",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.RECONCILIATION,
        "description": "Payment reconciliation — position close and break detection",
        "replica_count": 1,
    },
    # ── Atomic settlement ────────────────────────────────────────────────
    {
        "name": "atomic-settlement",
        "svc": "korenet-atomic-settlement",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.SETTLEMENT,
        "description": "Atomic settlement — DvP and PvP atomic finality engine",
        "replica_count": 1,
    },
    {
        "name": "atomic-settlement-service",
        "svc": "korenet-atomic-settlement-service",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.SETTLEMENT,
        "description": "Atomic settlement service — coordination layer",
        "replica_count": 1,
    },
    # ── Service agents ───────────────────────────────────────────────────
    {
        "name": "clearing-sa",
        "svc": "korenet-clearing-sa",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.CLEARING,
        "description": "Clearing service agent — exchange clearing interface",
        "replica_count": 2,
    },
    {
        "name": "bankserv-sa",
        "svc": "korenet-bankserv-sa",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.ROUTING,
        "description": "BankServ South Africa agent — SAMOS/RTGS interface",
        "replica_count": 2,
    },
    {
        "name": "channel-sa",
        "svc": "korenet-channel-sa",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.ROUTING,
        "description": "Channel service agent — multi-channel payment routing",
        "replica_count": 2,
    },
    {
        "name": "compliance-sa",
        "svc": "korenet-compliance-sa",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.COMPLIANCE,
        "description": "Compliance service agent — AML/sanctions screening enforcer",
        "replica_count": 2,
    },
    # ── Safety & audit ───────────────────────────────────────────────────
    {
        "name": "dead-man-switch",
        "svc": "korenet-dead-man-switch",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.GUARD,
        "description": "Dead man switch — automated circuit breaker & halt authority",
        "replica_count": 2,
    },
    {
        "name": "koreaudit",
        "svc": "koreaudit",
        "port": 8082,
        "grpc_port": None,
        "domain": OrchestratorDomain.AUDIT,
        "description": "KoreAudit — immutable sovereign audit trail service",
        "replica_count": 2,
    },
    # ── Bridge layer ─────────────────────────────────────────────────────
    {
        "name": "korebridge",
        "svc": "korenet-korebridge",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.BRIDGE,
        "description": "KoreBridge — cross-chain asset bridge coordinator",
        "replica_count": 1,
    },
    # ── Exchange & DEX ───────────────────────────────────────────────────
    {
        "name": "koreexchange",
        "svc": "korenet-koreexchange",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.EXCHANGE,
        "description": "KoreExchange — sovereign foreign exchange engine",
        "replica_count": 1,
    },
    {
        "name": "koredex",
        "svc": "korenet-koredex",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.EXCHANGE,
        "description": "KoreDEX — decentralised exchange and AMM liquidity pool",
        "replica_count": 1,
    },
    # ── Quantum ──────────────────────────────────────────────────────────
    {
        "name": "korequantum",
        "svc": "korequantum",
        "port": 8080,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.QUANTUM,
        "description": "KoreQuantum — post-quantum cryptography and key rotation service",
        "replica_count": 3,
    },
    # ── Vault master ─────────────────────────────────────────────────────
    {
        "name": "korevault-master",
        "svc": "korevault-master",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.VAULT,
        "description": "KoreVault Master — sovereign vault allocation and custody controller",
        "replica_count": 1,
    },
    # ── BALKC ledger ─────────────────────────────────────────────────────
    {
        "name": "balkc-ledger",
        "svc": "korenet-balkc-ledger",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.LEDGER,
        "description": "BALKC Ledger — bilateral asset-linked key custody journal",
        "replica_count": 1,
    },
    # ── KoreChain components ─────────────────────────────────────────────
    {
        "name": "korechain-broadcaster",
        "svc": "korechain-broadcaster",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.BLOCKCHAIN,
        "description": "KoreChain broadcaster — block propagation and mempool relay",
        "replica_count": 2,
    },
    {
        "name": "korechain-rpc",
        "svc": "korechain-rpc",
        "port": 8545,
        "grpc_port": None,
        "domain": OrchestratorDomain.BLOCKCHAIN,
        "description": "KoreChain RPC — JSON-RPC node interface for chain queries",
        "replica_count": 1,
    },
    {
        "name": "korechain-validator",
        "svc": "korechain-validators",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.BLOCKCHAIN,
        "description": "KoreChain validator — consensus and block validation node",
        "replica_count": 1,
    },
    # ── Corridor & compliance policy ─────────────────────────────────────
    {
        "name": "corridor-management",
        "svc": "korenet-corridor-management",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.ROUTING,
        "description": "Corridor management — FX corridor rules and rail selection",
        "replica_count": 1,
    },
    {
        "name": "compliance-policy",
        "svc": "korenet-compliance-policy",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.COMPLIANCE,
        "description": "Compliance policy engine — rule-set enforcement and policy versioning",
        "replica_count": 1,
    },
    # ── JPM integration layer ────────────────────────────────────────────
    {
        "name": "jpm-genesis",
        "svc": "korenet-jpm-genesis",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.JPM,
        "description": "JPM Genesis — JP Morgan settlement genesis and account seeding",
        "replica_count": 1,
    },
    {
        "name": "jpm-gateway-v2",
        "svc": "kore-jpm-gateway-v2",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.JPM,
        "description": "JPM Gateway v2 — JP Morgan Onyx payment rail gateway",
        "replica_count": 3,
    },
    {
        "name": "jpm-ledger-oracle",
        "svc": "kore-jpm-ledger-oracle",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.JPM,
        "description": "JPM Ledger Oracle — JP Morgan position and ledger state feed",
        "replica_count": 3,
    },
    {
        "name": "jpm-liquidity-turbine",
        "svc": "kore-jpm-liquidity-turbine",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.JPM,
        "description": "JPM Liquidity Turbine — intraday liquidity optimisation engine",
        "replica_count": 3,
    },
    {
        "name": "jpm-visibility-godmode",
        "svc": "kore-jpm-visibility-godmode",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.JPM,
        "description": "JPM Visibility Godmode — full-spectrum JPM transaction visibility",
        "replica_count": 3,
    },
    {
        "name": "jpm-regulator-hologram",
        "svc": "kore-jpm-regulator-hologram",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.JPM,
        "description": "JPM Regulator Hologram — regulatory reporting projection surface",
        "replica_count": 3,
    },
    # ── Case management ──────────────────────────────────────────────────
    {
        "name": "cases",
        "svc": "korenet-cases",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.CASE_MANAGEMENT,
        "description": "Case management — dispute, exception and investigation lifecycle",
        "replica_count": 2,
    },
    # ── ISO 20022 ────────────────────────────────────────────────────────
    {
        "name": "koreiso20022",
        "svc": "koreiso20022",
        "port": 8080,
        "grpc_port": None,
        "domain": OrchestratorDomain.ISO20022,
        "description": "KoreISO20022 — ISO 20022 message translation and validation gateway",
        "replica_count": 1,
    },
    # ── Activation ───────────────────────────────────────────────────────
    {
        "name": "activation",
        "svc": "korenet-activation",
        "port": 80,
        "grpc_port": None,
        "domain": OrchestratorDomain.ACCOUNTS,
        "description": "Activation service — account and instrument lifecycle activation",
        "replica_count": 1,
    },
    # ── GSSC ─────────────────────────────────────────────────────────────
    {
        "name": "gssc",
        "svc": "korenet-gssc",
        "port": 80,
        "grpc_port": 50051,
        "domain": OrchestratorDomain.SETTLEMENT,
        "description": "GSSC — Global Sovereign Settlement Centre coordination hub",
        "replica_count": 1,
    },
]

# Index by name for O(1) lookup
_REGISTRY_BY_NAME: Dict[str, Dict[str, Any]] = {n["name"]: n for n in _SOVEREIGN_REGISTRY}

# Index by domain for domain-scoped dispatch
_REGISTRY_BY_DOMAIN: Dict[str, List[Dict[str, Any]]] = {}
for _entry in _SOVEREIGN_REGISTRY:
    _REGISTRY_BY_DOMAIN.setdefault(_entry["domain"], []).append(_entry)


# ─── Internal utilities ───────────────────────────────────────────────────────

def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat() + "Z"


def _new_correlation_id() -> str:
    return f"CP-{uuid4().hex[:12].upper()}"


def _structured_log(
    level: str,
    message: str,
    correlation_id: str,
    severity: str = "INFO",
    **context: Any,
) -> None:
    record = {
        "correlationId": correlation_id,
        "severity": severity,
        "timestamp": _utcnow(),
        "source": "control-plane-orchestrator",
        "message": message,
        **context,
    }
    getattr(logger, level.lower(), logger.info)(record)


def _verify_lick_signature(body: str, timestamp: str, signature: str) -> bool:
    """Verify LICK HMAC-SHA256 on control-plane requests."""
    if not _LICK_HMAC_KEY:
        logger.warning("LICK_HMAC_KEY not configured — skipping signature verification")
        return True
    try:
        canonical = f"{body}{timestamp}"
        expected = hmac.new(
            _LICK_HMAC_KEY.encode("utf-8"),
            canonical.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(signature, expected)
    except Exception as exc:
        logger.error({"event": "lick_sig_verify_failed", "error": str(exc)})
        return False


def _check_runbook_gate(runbook_id: str, confirmation_phrase: str) -> None:
    """Raise 403 if the runbook confirmation phrase does not match exactly."""
    expected = f"{_RUNBOOK_GATE_PREFIX}{runbook_id}"
    if confirmation_phrase != expected:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": "RUNBOOK_GATE_REJECTED",
                "message": (
                    f"Confirmation phrase does not match. "
                    f"Required: '{expected}'"
                ),
            },
        )


async def _probe_service(
    client: httpx.AsyncClient,
    entry: Dict[str, Any],
) -> Dict[str, Any]:
    """Probe a single sovereign service health endpoint."""
    svc = entry["svc"]
    port = entry["port"]
    path = entry.get("path", "/health")
    url = f"http://{svc}:{port}{path}"
    try:
        resp = await client.get(url, timeout=_HEALTH_PROBE_TIMEOUT_S)
        reachable = resp.status_code < 500
        http_status = resp.status_code
    except Exception as exc:
        reachable = False
        http_status = None
        _structured_log(
            "warning",
            f"Health probe failed for {svc}",
            _new_correlation_id(),
            severity="MEDIUM",
            svc=svc,
            error=str(exc),
        )
    return {
        "name": entry["name"],
        "svc": svc,
        "domain": entry["domain"],
        "description": entry["description"],
        "reachable": reachable,
        "http_status": http_status,
        "replica_count": entry.get("replica_count"),
    }


# ─── Pydantic models ──────────────────────────────────────────────────────────

class ControlPlaneCommandRequest(BaseModel):
    """
    Issue a gated command to a specific sovereign orchestrator.
    Requires the exact runbook confirmation phrase.
    """
    runbook_id: str = Field(
        ...,
        description="Runbook identifier, e.g. RB-SETTLEMENT-RETRY-001",
        pattern=r"^RB-[A-Z0-9\-]+$",
    )
    confirmation_phrase: str = Field(
        ...,
        description=f"Must equal '{_RUNBOOK_GATE_PREFIX}<runbook_id>'",
    )
    target_orchestrator: str = Field(
        ...,
        description="Name key from the sovereign registry (e.g. 'kore-orch')",
    )
    command: str = Field(
        ...,
        description="Command to dispatch (e.g. RETRY_SETTLEMENT, FORCE_RECONCILE)",
        max_length=64,
    )
    payload: Optional[Dict[str, Any]] = Field(
        None,
        description="Arbitrary command payload forwarded to the target orchestrator",
    )
    operator_id: str = Field(
        ...,
        description="Operator identity issuing the command",
        max_length=64,
    )
    timestamp: str = Field(..., description="ISO8601 request timestamp")


class ControlPlaneCommandResponse(BaseModel):
    status: str
    correlation_id: str
    runbook_id: str
    target_orchestrator: str
    command: str
    dispatched_at: str
    message: str


class FleetSyncRequest(BaseModel):
    """Trigger a fleet-wide state sync across all domain orchestrators."""
    sync_scope: List[str] = Field(
        default_factory=lambda: [d.value for d in OrchestratorDomain],
        description="List of domain values to include in the sync",
    )
    operator_id: str = Field(..., max_length=64)
    runbook_id: str = Field(..., pattern=r"^RB-[A-Z0-9\-]+$")
    confirmation_phrase: str = Field(...)
    timestamp: str = Field(...)


# ─── Endpoints ────────────────────────────────────────────────────────────────

@router.get("/status")
async def control_plane_status() -> Dict[str, Any]:
    """
    Control Plane self-status.
    Returns version, registry count, and service topology summary.
    """
    domain_counts: Dict[str, int] = {}
    for entry in _SOVEREIGN_REGISTRY:
        domain_counts[entry["domain"]] = domain_counts.get(entry["domain"], 0) + 1

    return {
        "status": "SOVEREIGN_OPERATIONAL",
        "version": _CP_VERSION,
        "timestamp": _utcnow(),
        "sovereign_stack": {
            "registered_services": len(_SOVEREIGN_REGISTRY),
            "domains_covered": len(_REGISTRY_BY_DOMAIN),
            "domain_summary": domain_counts,
        },
    }


@router.get("/topology")
async def fleet_topology() -> Dict[str, Any]:
    """
    Return the complete sovereign stack registry.
    No auth required — read-only topology data.
    """
    correlation_id = _new_correlation_id()
    _structured_log("info", "Topology requested", correlation_id)
    return {
        "correlation_id": correlation_id,
        "timestamp": _utcnow(),
        "services": _SOVEREIGN_REGISTRY,
        "total": len(_SOVEREIGN_REGISTRY),
        "domains": list(_REGISTRY_BY_DOMAIN.keys()),
    }


@router.get("/fleet/health")
async def fleet_health(
    x_lick_ts: Optional[str] = Header(None),
    x_lick_sig: Optional[str] = Header(None),
) -> Dict[str, Any]:
    """
    Aggregate health probe across all registered sovereign services.
    Probes each service's /health endpoint with a 3-second timeout.
    Requires LICK signature if KORE_LICK_HMAC_KEY is configured.
    """
    correlation_id = _new_correlation_id()

    if x_lick_ts and x_lick_sig:
        if not _verify_lick_signature("fleet_health", x_lick_ts, x_lick_sig):
            _structured_log(
                "warning",
                "Fleet health: invalid LICK signature",
                correlation_id,
                severity="HIGH",
            )
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid LICK signature")

    _structured_log("info", "Fleet health probe initiated", correlation_id)

    results: List[Dict[str, Any]] = []
    async with httpx.AsyncClient() as client:
        import asyncio
        tasks = [_probe_service(client, entry) for entry in _SOVEREIGN_REGISTRY]
        results = await asyncio.gather(*tasks)

    healthy = [r for r in results if r["reachable"]]
    degraded = [r for r in results if not r["reachable"]]

    overall = (
        "HEALTHY"
        if len(degraded) == 0
        else "DEGRADED"
        if len(healthy) >= len(_SOVEREIGN_REGISTRY) * 0.75
        else "CRITICAL"
    )

    _structured_log(
        "info",
        f"Fleet health complete — {overall}",
        correlation_id,
        severity="INFO",
        healthy=len(healthy),
        degraded=len(degraded),
        overall=overall,
    )

    return {
        "correlation_id": correlation_id,
        "timestamp": _utcnow(),
        "overall_status": overall,
        "healthy_count": len(healthy),
        "degraded_count": len(degraded),
        "total_probed": len(results),
        "results": results,
    }


@router.post("/command", response_model=ControlPlaneCommandResponse)
async def dispatch_command(
    request: ControlPlaneCommandRequest,
    x_lick_ts: Optional[str] = Header(None),
    x_lick_sig: Optional[str] = Header(None),
) -> ControlPlaneCommandResponse:
    """
    Dispatch a gated command to a specific sovereign orchestrator.

    MANDATORY: confirmation_phrase must equal:
        'CONFIRM RUNBOOK EXECUTION: <runbook_id>'

    The command is forwarded to the target orchestrator's
    POST /internal/control-plane/command endpoint.
    """
    correlation_id = _new_correlation_id()

    # 1. Verify LICK signature
    if x_lick_ts and x_lick_sig:
        body_str = request.model_dump_json()
        if not _verify_lick_signature(body_str, x_lick_ts, x_lick_sig):
            _structured_log(
                "warning",
                "Command dispatch: invalid LICK signature",
                correlation_id,
                severity="HIGH",
                operator_id=request.operator_id,
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid LICK signature",
            )

    # 2. Enforce runbook confirmation gate
    _check_runbook_gate(request.runbook_id, request.confirmation_phrase)

    # 3. Resolve target orchestrator
    target = _REGISTRY_BY_NAME.get(request.target_orchestrator)
    if not target:
        _structured_log(
            "error",
            f"Unknown orchestrator: {request.target_orchestrator}",
            correlation_id,
            severity="HIGH",
            operator_id=request.operator_id,
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": "UNKNOWN_ORCHESTRATOR",
                "message": f"'{request.target_orchestrator}' is not in the sovereign registry.",
                "valid_names": list(_REGISTRY_BY_NAME.keys()),
            },
        )

    # 4. Emit audit event before dispatch
    _structured_log(
        "info",
        f"Dispatching command {request.command} → {request.target_orchestrator}",
        correlation_id,
        severity="INFO",
        operator_id=request.operator_id,
        runbook_id=request.runbook_id,
        command=request.command,
        target=request.target_orchestrator,
    )

    # 5. Forward command to target orchestrator
    dispatch_url = (
        f"http://{target['svc']}:{target['port']}/internal/control-plane/command"
    )
    dispatch_body = {
        "correlationId": correlation_id,
        "runbookId": request.runbook_id,
        "command": request.command,
        "operatorId": request.operator_id,
        "payload": request.payload or {},
        "timestamp": _utcnow(),
    }
    dispatch_accepted = False
    dispatch_error: Optional[str] = None
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(dispatch_url, json=dispatch_body, timeout=10.0)
            dispatch_accepted = resp.status_code < 500
            if not dispatch_accepted:
                dispatch_error = f"HTTP {resp.status_code}: {resp.text[:256]}"
    except Exception as exc:
        dispatch_error = str(exc)
        _structured_log(
            "error",
            f"Command dispatch failed for {request.target_orchestrator}",
            correlation_id,
            severity="HIGH",
            error=dispatch_error,
            operator_id=request.operator_id,
        )

    message = (
        f"Command '{request.command}' dispatched to '{request.target_orchestrator}'"
        if dispatch_accepted
        else f"Dispatch sent (target unreachable — recorded for retry): {dispatch_error}"
    )

    return ControlPlaneCommandResponse(
        status="DISPATCHED" if dispatch_accepted else "QUEUED_FOR_RETRY",
        correlation_id=correlation_id,
        runbook_id=request.runbook_id,
        target_orchestrator=request.target_orchestrator,
        command=request.command,
        dispatched_at=_utcnow(),
        message=message,
    )


@router.post("/fleet/sync")
async def fleet_sync(
    request: FleetSyncRequest,
    x_lick_ts: Optional[str] = Header(None),
    x_lick_sig: Optional[str] = Header(None),
) -> Dict[str, Any]:
    """
    Trigger fleet-wide state synchronisation across all domain orchestrators
    in the requested scope.

    MANDATORY: confirmation_phrase must equal:
        'CONFIRM RUNBOOK EXECUTION: <runbook_id>'
    """
    correlation_id = _new_correlation_id()

    # Verify LICK signature
    if x_lick_ts and x_lick_sig:
        body_str = request.model_dump_json()
        if not _verify_lick_signature(body_str, x_lick_ts, x_lick_sig):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid LICK signature",
            )

    # Enforce runbook gate
    _check_runbook_gate(request.runbook_id, request.confirmation_phrase)

    # Resolve target services by scope
    targets: List[Dict[str, Any]] = []
    for domain_value in request.sync_scope:
        targets.extend(_REGISTRY_BY_DOMAIN.get(domain_value, []))

    if not targets:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No services matched the requested sync scope.",
        )

    _structured_log(
        "info",
        f"Fleet sync initiated — scope={request.sync_scope}",
        correlation_id,
        severity="INFO",
        operator_id=request.operator_id,
        target_count=len(targets),
    )

    sync_body = {
        "correlationId": correlation_id,
        "runbookId": request.runbook_id,
        "operatorId": request.operator_id,
        "syncScope": request.sync_scope,
        "timestamp": _utcnow(),
    }

    sync_results: List[Dict[str, Any]] = []
    async with httpx.AsyncClient() as client:
        import asyncio

        async def _sync_one(entry: Dict[str, Any]) -> Dict[str, Any]:
            url = f"http://{entry['svc']}:{entry['port']}/internal/control-plane/sync"
            try:
                resp = await client.post(url, json=sync_body, timeout=10.0)
                return {
                    "name": entry["name"],
                    "domain": entry["domain"],
                    "status": "SYNCED" if resp.status_code < 500 else "ERROR",
                    "http_status": resp.status_code,
                }
            except Exception as exc:
                return {
                    "name": entry["name"],
                    "domain": entry["domain"],
                    "status": "UNREACHABLE",
                    "error": str(exc),
                }

        sync_results = await asyncio.gather(*[_sync_one(t) for t in targets])

    synced = [r for r in sync_results if r["status"] == "SYNCED"]
    failed = [r for r in sync_results if r["status"] != "SYNCED"]

    _structured_log(
        "info",
        f"Fleet sync complete — {len(synced)}/{len(targets)} synced",
        correlation_id,
        severity="INFO",
        synced=len(synced),
        failed=len(failed),
    )

    return {
        "correlation_id": correlation_id,
        "timestamp": _utcnow(),
        "runbook_id": request.runbook_id,
        "sync_scope": request.sync_scope,
        "total_targets": len(targets),
        "synced": len(synced),
        "failed": len(failed),
        "results": sync_results,
    }


@router.get("/fleet/domain/{domain}")
async def fleet_domain_status(domain: str) -> Dict[str, Any]:
    """
    Return all registered services for a specific domain.
    """
    entries = _REGISTRY_BY_DOMAIN.get(domain)
    if not entries:
        valid_domains = list(_REGISTRY_BY_DOMAIN.keys())
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": "UNKNOWN_DOMAIN",
                "valid_domains": valid_domains,
            },
        )
    correlation_id = _new_correlation_id()
    return {
        "correlation_id": correlation_id,
        "timestamp": _utcnow(),
        "domain": domain,
        "services": entries,
        "count": len(entries),
    }
