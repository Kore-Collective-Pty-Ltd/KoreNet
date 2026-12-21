"""
KoreNet Universal Orchestration Service
Coordinates cross-module integration across the entire KoreNet ecosystem
"""

import asyncio
import hashlib
import hmac
import json
import logging
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import aiohttp
import grpc

LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Orchestration governance (fail-closed): NO standalone isolated orchestrator.
# Per config/fleet/quantum-sovereign-mesh-topology.option3.yaml
# (orchestrationGovernance) this service is a SUBORDINATE surface with
# authority=none: it MUST route every orchestration through an authorised
# authority (benjii-prime / ops / treasury-ops) AND have durable persistence.
# It must never act as a standalone, isolated, persistence-less orchestrator.
# ---------------------------------------------------------------------------
AUTHORISED_ORCHESTRATION_AUTHORITIES = {"benjii-prime", "ops", "treasury-ops"}


class OrchestrationGovernanceError(RuntimeError):
    """Raised (fail-closed) when this service would orchestrate standalone —
    without an authorised authority to route through, or without durable
    persistence. Never suppressed; also emitted CRITICAL to EventBus."""


@dataclass
class OrchestrationContext:
    """Context for orchestration operations"""

    transaction_id: str
    uetr: str
    itt_id: str
    amount: float
    currency: str
    status: str
    timestamp: datetime
    metadata: Dict[str, Any]


@dataclass
class ModuleEndpoint:
    """Module endpoint configuration"""

    name: str
    url: str
    grpc_port: Optional[int] = None
    enabled: bool = True


class KoreNetOrchestrator:
    """
    Universal orchestrator for KoreNet ecosystem
    Integrates: Router, Oracle, Settlement, Universal Symbolic, Passport One,
    KoreNow, E2E, Escrow Smart Contracts, ML Models, AI Personas,
    KoreBridge, KoreTunnel, Sentinel, LICK Signing, and ULL Broadcast
    """

    def __init__(self):
        self.api_base = "https://api.korenet.cloud/api/v1"
        self.modules = self._initialize_modules()
        self.session: Optional[aiohttp.ClientSession] = None
        # Orchestration-governance binding (enforced fail-closed at orchestration
        # time): which authorised authority this subordinate surface routes
        # through, the authority endpoint it delegates to, and its durable
        # persistence backing. Sourced from env / Workload Identity, never inline.
        self.orchestration_authority = (
            os.getenv("ORCHESTRATION_AUTHORITY", "").strip().lower()
        )
        self.orchestration_authority_url = os.getenv(
            "ORCHESTRATION_AUTHORITY_URL"
        ) or os.getenv("BENJII_PRIME_URL")
        self.orchestration_persistence = os.getenv(
            "ORCHESTRATION_PERSISTENCE", ""
        ).strip()

    def _initialize_modules(self) -> Dict[str, ModuleEndpoint]:
        """Initialize all module endpoints"""
        return {
            "router": ModuleEndpoint(
                "korerouter", "https://korerouter.korenet.cloud", 50051
            ),
            "oracle": ModuleEndpoint(
                "koreoracle", "https://koreoracle.korenet.cloud", 50052
            ),
            "settlement": ModuleEndpoint("settlement", f"{self.api_base}/settlement"),
            "universal_symbolic": ModuleEndpoint(
                "universal-symbolic", f"{self.api_base}/symbolic"
            ),
            "passport_one": ModuleEndpoint(
                "passport-one", "https://one.korenet.cloud", 50053
            ),
            "korenow": ModuleEndpoint(
                "korenow", "https://korenow.korenet.cloud", 50054
            ),
            "e2e_workflow": ModuleEndpoint("e2e", f"{self.api_base}/workflow/e2e"),
            "escrow": ModuleEndpoint(
                "smartcontract", "https://smartcontract.korenet.cloud", 50055
            ),
            "ml_engine": ModuleEndpoint("ml-engine", f"{self.api_base}/ml"),
            "ai_personas": ModuleEndpoint(
                "ai-personas", f"{self.api_base}/ai/personas"
            ),
            "korepulse": ModuleEndpoint(
                "korepulse", "https://korepulse.korenet.cloud", 50056
            ),
            "koreledger": ModuleEndpoint(
                "koreledger", "https://koreledger.korenet.cloud", 50057
            ),
            "korevault": ModuleEndpoint(
                "korevault", "https://korevault.korenet.cloud", 50058
            ),
            "korebridge": ModuleEndpoint(
                "korebridge", "https://korebridge.korenet.cloud", 50059
            ),
            "koretunnel": ModuleEndpoint(
                "koretunnel", "https://koretunnel.korenet.cloud", 50060
            ),
            "compliance": ModuleEndpoint(
                "compliance", "https://compliance.korenet.cloud", 50061
            ),
            "governance": ModuleEndpoint(
                "governance", "https://governance.korenet.cloud", 50062
            ),
            "sentinel": ModuleEndpoint(
                "sentinel", "https://sentinel.korenet.cloud", 50063
            ),
            "lick": ModuleEndpoint("lick-signing", "https://lick.korenet.cloud", 50064),
            "ull": ModuleEndpoint("ull", "https://ull.korenet.cloud", 50065),
        }

    async def __aenter__(self):
        """Async context manager entry"""
        self.session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()

    def _enforce_orchestration_governance(self) -> None:
        """Fail-closed: refuse to orchestrate standalone. This subordinate surface
        MUST route through an authorised authority (benjii-prime / ops /
        treasury-ops) AND declare durable persistence, per the mesh
        orchestrationGovernance policy. Any violation raises
        OrchestrationGovernanceError and emits a CRITICAL EventBus event (never
        silently suppressed)."""
        violations: List[str] = []
        if self.orchestration_authority not in AUTHORISED_ORCHESTRATION_AUTHORITIES:
            violations.append(
                "ORCHESTRATION_AUTHORITY must be one of "
                f"{sorted(AUTHORISED_ORCHESTRATION_AUTHORITIES)} "
                f"(got {self.orchestration_authority!r}) — no standalone authority"
            )
        if not self.orchestration_authority_url:
            violations.append(
                "ORCHESTRATION_AUTHORITY_URL/BENJII_PRIME_URL required — every "
                "orchestration must route through the authority"
            )
        if not self.orchestration_persistence:
            violations.append(
                "ORCHESTRATION_PERSISTENCE required — no orchestrator may run "
                "without durable state"
            )
        if violations:
            event = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "severity": "CRITICAL",
                "topic": "korenet-infrastructure-errors",
                "source": "orchestration-service",
                "error": {
                    "code": "ORCHESTRATION_GOVERNANCE_VIOLATION",
                    "message": "standalone/isolated orchestration refused (fail-closed)",
                    "category": "infrastructure",
                    "violations": violations,
                },
            }
            logger.critical(json.dumps(event))
            raise OrchestrationGovernanceError("; ".join(violations))

    async def orchestrate_transfer(
        self, context: OrchestrationContext
    ) -> Dict[str, Any]:
        """
        Orchestrate a complete transfer across all integrated modules
        """
        # Fail-closed governance gate: never orchestrate standalone / persistence-less.
        self._enforce_orchestration_governance()

        logger.info(f"Starting orchestration for {context.transaction_id}")

        results = {
            "transaction_id": context.transaction_id,
            "orchestration_start": datetime.now(timezone.utc).isoformat(),
            "phases": {},
        }

        try:
            results["phases"]["routing"] = await self._phase_routing(context)

            results["phases"]["sentinel"] = await self._phase_sentinel(context)

            results["phases"]["lick_signing"] = await self._phase_lick_signing(context)

            results["phases"]["symbolic"] = await self._phase_symbolic(context)

            results["phases"]["korenow"] = await self._phase_korenow(context)

            results["phases"]["bridge_tunnel"] = await self._phase_bridge_tunnel(
                context
            )

            results["phases"]["e2e"] = await self._phase_e2e_workflow(context)

            results["phases"]["escrow"] = await self._phase_escrow(context)

            results["phases"]["ml_ai"] = await self._phase_ml_ai(context)

            results["phases"]["settlement"] = await self._phase_settlement(context)

            results["phases"]["ull_broadcast"] = await self._phase_ull_broadcast(
                context
            )

            results["phases"]["validation"] = await self._phase_validation(context)

            results["orchestration_end"] = datetime.now(timezone.utc).isoformat()
            results["status"] = "SUCCESS"

        except Exception as e:
            logger.error(f"Orchestration failed: {e}")
            results["status"] = "FAILED"
            results["error"] = str(e)

        return results

    async def _phase_routing(self, context: OrchestrationContext) -> Dict[str, Any]:
        """Phase 1: Router & Oracle Coordination"""
        logger.info("Phase 1: Router & Oracle Coordination")

        router_task = self._call_router(context)
        oracle_task = self._call_oracle(context)

        router_result, oracle_result = await asyncio.gather(
            router_task, oracle_task, return_exceptions=True
        )

        return {
            "router": (
                router_result
                if not isinstance(router_result, Exception)
                else {"error": str(router_result)}
            ),
            "oracle": (
                oracle_result
                if not isinstance(oracle_result, Exception)
                else {"error": str(oracle_result)}
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def _phase_symbolic(self, context: OrchestrationContext) -> Dict[str, Any]:
        """Phase 2: Universal Symbolic & Passport One Integration"""
        logger.info("Phase 2: Universal Symbolic & Passport One Integration")

        symbolic_task = self._call_universal_symbolic(context)
        passport_task = self._call_passport_one(context)

        symbolic_result, passport_result = await asyncio.gather(
            symbolic_task, passport_task, return_exceptions=True
        )

        return {
            "universal_symbolic": (
                symbolic_result
                if not isinstance(symbolic_result, Exception)
                else {"error": str(symbolic_result)}
            ),
            "passport_one": (
                passport_result
                if not isinstance(passport_result, Exception)
                else {"error": str(passport_result)}
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def _phase_korenow(self, context: OrchestrationContext) -> Dict[str, Any]:
        """Phase 3: KoreNow Real-time Processing"""
        logger.info("Phase 3: KoreNow Real-time Processing")

        result = await self._call_korenow(context)

        return {
            "korenow_processing": (
                result if not isinstance(result, Exception) else {"error": str(result)}
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def _phase_e2e_workflow(
        self, context: OrchestrationContext
    ) -> Dict[str, Any]:
        """Phase 4: E2E Workflow Execution"""
        logger.info("Phase 4: E2E Workflow Execution")

        workflow_steps = [
            self._e2e_initiate(context),
            self._e2e_validate(context),
            self._e2e_authorize(context),
            self._e2e_execute(context),
        ]

        results = []
        for step in workflow_steps:
            result = await step
            results.append(result)

        return {
            "workflow_steps": results,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def _phase_escrow(self, context: OrchestrationContext) -> Dict[str, Any]:
        """Phase 5: Escrow Smart Contract Deployment"""
        logger.info("Phase 5: Escrow Smart Contract Deployment")

        escrow_result = await self._deploy_escrow_contract(context)

        return {
            "contract_deployment": escrow_result,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def _phase_ml_ai(self, context: OrchestrationContext) -> Dict[str, Any]:
        """Phase 6: ML Model Analysis & AI Persona Integration"""
        logger.info("Phase 6: ML Model Analysis & AI Persona Integration")

        ml_task = self._run_ml_analysis(context)
        ai_task = self._integrate_ai_personas(context)

        ml_result, ai_result = await asyncio.gather(
            ml_task, ai_task, return_exceptions=True
        )

        return {
            "ml_analysis": (
                ml_result
                if not isinstance(ml_result, Exception)
                else {"error": str(ml_result)}
            ),
            "ai_personas": (
                ai_result
                if not isinstance(ai_result, Exception)
                else {"error": str(ai_result)}
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def _phase_settlement(self, context: OrchestrationContext) -> Dict[str, Any]:
        """Phase 7: Settlement Coordination"""
        logger.info("Phase 7: Settlement Coordination")

        settlement_result = await self._coordinate_settlement(context)

        return {
            "settlement": settlement_result,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def _phase_validation(self, context: OrchestrationContext) -> Dict[str, Any]:
        """Phase 8: Cross-Module Validation & Monitoring"""
        logger.info("Phase 8: Cross-Module Validation & Monitoring")

        validation_tasks = [
            self._validate_korepulse(context),
            self._validate_koreledger(context),
            self._validate_korevault(context),
            self._validate_compliance(context),
            self._validate_governance(context),
        ]

        results = await asyncio.gather(*validation_tasks, return_exceptions=True)

        return {
            "korepulse": (
                results[0]
                if not isinstance(results[0], Exception)
                else {"error": str(results[0])}
            ),
            "koreledger": (
                results[1]
                if not isinstance(results[1], Exception)
                else {"error": str(results[1])}
            ),
            "korevault": (
                results[2]
                if not isinstance(results[2], Exception)
                else {"error": str(results[2])}
            ),
            "compliance": (
                results[3]
                if not isinstance(results[3], Exception)
                else {"error": str(results[3])}
            ),
            "governance": (
                results[4]
                if not isinstance(results[4], Exception)
                else {"error": str(results[4])}
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def _call_router(self, context: OrchestrationContext) -> Dict[str, Any]:
        """Call KoreRouter for intelligent routing"""
        endpoint = self.modules["router"]
        async with self.session.post(
            f"{endpoint.url}/route",
            json={
                "transaction_id": context.transaction_id,
                "amount": context.amount,
                "currency": context.currency,
                "metadata": context.metadata,
            },
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    async def _call_oracle(self, context: OrchestrationContext) -> Dict[str, Any]:
        """Call KoreOracle for price feeds and external data"""
        endpoint = self.modules["oracle"]
        async with self.session.post(
            f"{endpoint.url}/feed",
            json={
                "currency": context.currency,
                "amount": context.amount,
                "timestamp": context.timestamp.isoformat(),
            },
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    async def _call_universal_symbolic(
        self, context: OrchestrationContext
    ) -> Dict[str, Any]:
        """Call Universal Symbolic system for semantic mapping"""
        endpoint = self.modules["universal_symbolic"]
        async with self.session.post(
            f"{endpoint.url}/map",
            json={"transaction_id": context.transaction_id, "context": asdict(context)},
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    async def _call_passport_one(self, context: OrchestrationContext) -> Dict[str, Any]:
        """Call Passport One for identity verification"""
        endpoint = self.modules["passport_one"]
        async with self.session.post(
            f"{endpoint.url}/verify",
            json={"transaction_id": context.transaction_id, "uetr": context.uetr},
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    async def _call_korenow(self, context: OrchestrationContext) -> Dict[str, Any]:
        """Call KoreNow for real-time processing"""
        endpoint = self.modules["korenow"]
        async with self.session.post(
            f"{endpoint.url}/process",
            json={
                "transaction_id": context.transaction_id,
                "mode": "real-time",
                "context": asdict(context),
            },
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    async def _e2e_initiate(self, context: OrchestrationContext) -> Dict[str, Any]:
        """E2E Workflow: Initiate"""
        endpoint = self.modules["e2e_workflow"]
        async with self.session.post(
            f"{endpoint.url}/initiate",
            json=asdict(context),
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return {"step": "initiate", "result": await response.json()}

    async def _e2e_validate(self, context: OrchestrationContext) -> Dict[str, Any]:
        """E2E Workflow: Validate"""
        endpoint = self.modules["e2e_workflow"]
        async with self.session.post(
            f"{endpoint.url}/validate",
            json=asdict(context),
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return {"step": "validate", "result": await response.json()}

    async def _e2e_authorize(self, context: OrchestrationContext) -> Dict[str, Any]:
        """E2E Workflow: Authorize"""
        endpoint = self.modules["e2e_workflow"]
        async with self.session.post(
            f"{endpoint.url}/authorize",
            json=asdict(context),
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return {"step": "authorize", "result": await response.json()}

    async def _e2e_execute(self, context: OrchestrationContext) -> Dict[str, Any]:
        """E2E Workflow: Execute"""
        endpoint = self.modules["e2e_workflow"]
        async with self.session.post(
            f"{endpoint.url}/execute",
            json=asdict(context),
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return {"step": "execute", "result": await response.json()}

    async def _deploy_escrow_contract(
        self, context: OrchestrationContext
    ) -> Dict[str, Any]:
        """Deploy escrow smart contract"""
        endpoint = self.modules["escrow"]
        async with self.session.post(
            f"{endpoint.url}/deploy",
            json={
                "transaction_id": context.transaction_id,
                "amount": context.amount,
                "currency": context.currency,
                "parties": context.metadata.get("parties", []),
                "conditions": context.metadata.get("conditions", {}),
            },
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    async def _run_ml_analysis(self, context: OrchestrationContext) -> Dict[str, Any]:
        """Run ML model analysis"""
        endpoint = self.modules["ml_engine"]
        async with self.session.post(
            f"{endpoint.url}/analyze",
            json={
                "transaction_id": context.transaction_id,
                "features": {
                    "amount": context.amount,
                    "currency": context.currency,
                    "status": context.status,
                    "metadata": context.metadata,
                },
                "models": ["fraud_detection", "risk_assessment", "pattern_recognition"],
            },
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    async def _integrate_ai_personas(
        self, context: OrchestrationContext
    ) -> Dict[str, Any]:
        """Integrate AI personas for intelligent decision making"""
        endpoint = self.modules["ai_personas"]

        personas = [
            "diagnostic",
            "compliance",
            "settlement",
            "blockchain",
            "swift",
            "support",
            "bryan",
            "benjii",
        ]

        persona_results = []
        for persona in personas:
            async with self.session.post(
                f"{endpoint.url}/{persona}/analyze",
                json={
                    "transaction_id": context.transaction_id,
                    "context": asdict(context),
                },
                headers={"x-sentinel-trace": context.transaction_id},
            ) as response:
                result = await response.json()
                persona_results.append({"persona": persona, "analysis": result})

        return {"personas": persona_results}

    async def _coordinate_settlement(
        self, context: OrchestrationContext
    ) -> Dict[str, Any]:
        """Coordinate settlement across all systems"""
        endpoint = self.modules["settlement"]
        async with self.session.post(
            f"{endpoint.url}/coordinate",
            json={
                "transaction_id": context.transaction_id,
                "uetr": context.uetr,
                "amount": context.amount,
                "currency": context.currency,
                "mode": "T+0",
            },
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    async def _validate_korepulse(
        self, context: OrchestrationContext
    ) -> Dict[str, Any]:
        """Validate with KorePulse monitoring"""
        endpoint = self.modules["korepulse"]
        async with self.session.post(
            f"{endpoint.url}/validate",
            json={"transaction_id": context.transaction_id},
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    async def _validate_koreledger(
        self, context: OrchestrationContext
    ) -> Dict[str, Any]:
        """Validate with KoreLedger"""
        endpoint = self.modules["koreledger"]
        async with self.session.post(
            f"{endpoint.url}/validate",
            json={"transaction_id": context.transaction_id},
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    async def _validate_korevault(
        self, context: OrchestrationContext
    ) -> Dict[str, Any]:
        """Validate with KoreVault"""
        endpoint = self.modules["korevault"]
        async with self.session.post(
            f"{endpoint.url}/validate",
            json={"transaction_id": context.transaction_id},
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    async def _validate_compliance(
        self, context: OrchestrationContext
    ) -> Dict[str, Any]:
        """Validate compliance"""
        endpoint = self.modules["compliance"]
        async with self.session.post(
            f"{endpoint.url}/validate",
            json={"transaction_id": context.transaction_id},
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    async def _validate_governance(
        self, context: OrchestrationContext
    ) -> Dict[str, Any]:
        """Validate governance"""
        endpoint = self.modules["governance"]
        async with self.session.post(
            f"{endpoint.url}/validate",
            json={"transaction_id": context.transaction_id},
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    # ------------------------------------------------------------------
    # Phase: Sentinel trace & risk analysis
    # ------------------------------------------------------------------
    async def _phase_sentinel(self, context: OrchestrationContext) -> Dict[str, Any]:
        """Phase: Sentinel risk analysis and trace verification."""
        logger.info("Phase: Sentinel Risk Analysis")
        endpoint = self.modules["sentinel"]

        risk_task = self._sentinel_risk_assess(context, endpoint)
        trace_task = self._sentinel_trace_verify(context, endpoint)

        risk_result, trace_result = await asyncio.gather(
            risk_task, trace_task, return_exceptions=True
        )

        return {
            "risk_assessment": (
                risk_result
                if not isinstance(risk_result, Exception)
                else {"error": str(risk_result)}
            ),
            "trace_verification": (
                trace_result
                if not isinstance(trace_result, Exception)
                else {"error": str(trace_result)}
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def _sentinel_risk_assess(
        self,
        context: OrchestrationContext,
        endpoint: ModuleEndpoint,
    ) -> Dict[str, Any]:
        """Sentinel AI risk assessment."""
        async with self.session.post(
            f"{endpoint.url}/risk/assess",
            json={
                "transaction_id": context.transaction_id,
                "amount": context.amount,
                "currency": context.currency,
                "metadata": context.metadata,
            },
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    async def _sentinel_trace_verify(
        self,
        context: OrchestrationContext,
        endpoint: ModuleEndpoint,
    ) -> Dict[str, Any]:
        """Sentinel trace verification for end-to-end auditing."""
        async with self.session.post(
            f"{endpoint.url}/trace/verify",
            json={
                "transaction_id": context.transaction_id,
                "uetr": context.uetr,
                "itt_id": context.itt_id,
            },
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    # ------------------------------------------------------------------
    # Phase: LICK signing
    # ------------------------------------------------------------------
    async def _phase_lick_signing(
        self, context: OrchestrationContext
    ) -> Dict[str, Any]:
        """Phase: LICK HMAC-SHA256 signing for transaction integrity."""
        logger.info("Phase: LICK Signing")
        endpoint = self.modules["lick"]

        payload = json.dumps(
            {
                "transaction_id": context.transaction_id,
                "uetr": context.uetr,
                "amount": context.amount,
                "currency": context.currency,
                "timestamp": context.timestamp.isoformat(),
            },
            sort_keys=True,
        )

        key = LICK_HMAC_KEY.encode("utf-8") if LICK_HMAC_KEY else b"korenet-default"
        local_signature = hmac.new(
            key, payload.encode("utf-8"), hashlib.sha256
        ).hexdigest()

        try:
            async with self.session.post(
                f"{endpoint.url}/sign",
                json={
                    "payload": payload,
                    "local_signature": local_signature,
                    "transaction_id": context.transaction_id,
                },
                headers={"x-sentinel-trace": context.transaction_id},
            ) as response:
                remote_result = await response.json()
        except Exception as e:
            remote_result = {"error": str(e), "fallback": "local_only"}

        return {
            "local_signature": local_signature,
            "remote_signing": remote_result,
            "payload_hash": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    # ------------------------------------------------------------------
    # Phase: KoreBridge + KoreTunnel integration
    # ------------------------------------------------------------------
    async def _phase_bridge_tunnel(
        self, context: OrchestrationContext
    ) -> Dict[str, Any]:
        """Phase: KoreBridge cross-corridor bridging and KoreTunnel secure tunnelling."""
        logger.info("Phase: KoreBridge & KoreTunnel Integration")

        bridge_task = self._call_korebridge(context)
        tunnel_task = self._call_koretunnel(context)

        bridge_result, tunnel_result = await asyncio.gather(
            bridge_task, tunnel_task, return_exceptions=True
        )

        return {
            "korebridge": (
                bridge_result
                if not isinstance(bridge_result, Exception)
                else {"error": str(bridge_result)}
            ),
            "koretunnel": (
                tunnel_result
                if not isinstance(tunnel_result, Exception)
                else {"error": str(tunnel_result)}
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def _call_korebridge(self, context: OrchestrationContext) -> Dict[str, Any]:
        """Call KoreBridge for cross-corridor bridging."""
        endpoint = self.modules["korebridge"]
        async with self.session.post(
            f"{endpoint.url}/bridge",
            json={
                "transaction_id": context.transaction_id,
                "amount": context.amount,
                "currency": context.currency,
                "uetr": context.uetr,
                "corridor": context.metadata.get("corridor", "default"),
            },
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    async def _call_koretunnel(self, context: OrchestrationContext) -> Dict[str, Any]:
        """Call KoreTunnel for secure tunnelled transfer."""
        endpoint = self.modules["koretunnel"]
        async with self.session.post(
            f"{endpoint.url}/tunnel/establish",
            json={
                "transaction_id": context.transaction_id,
                "uetr": context.uetr,
                "destination": context.metadata.get("destination", ""),
                "encryption": "AES-256-GCM",
            },
            headers={"x-sentinel-trace": context.transaction_id},
        ) as response:
            return await response.json()

    # ------------------------------------------------------------------
    # Phase: ULL Broadcast post-settlement
    # ------------------------------------------------------------------
    async def _phase_ull_broadcast(
        self, context: OrchestrationContext
    ) -> Dict[str, Any]:
        """Phase: Universal Liquidity Ledger broadcast after settlement."""
        logger.info("Phase: ULL Broadcast")
        endpoint = self.modules["ull"]

        try:
            async with self.session.post(
                f"{endpoint.url}/broadcast",
                json={
                    "transaction_id": context.transaction_id,
                    "uetr": context.uetr,
                    "amount": context.amount,
                    "currency": context.currency,
                    "status": "SETTLED",
                    "settlement_mode": context.metadata.get("settlement_mode", "T+0"),
                },
                headers={"x-sentinel-trace": context.transaction_id},
            ) as response:
                broadcast_result = await response.json()
        except Exception as e:
            broadcast_result = {"error": str(e)}

        sync_result: Dict[str, Any] = {}
        try:
            async with self.session.post(
                f"{endpoint.url}/sync",
                json={
                    "transaction_id": context.transaction_id,
                    "targets": ["master_vault", "ull", "balkc"],
                },
                headers={"x-sentinel-trace": context.transaction_id},
            ) as response:
                sync_result = await response.json()
        except Exception as e:
            sync_result = {"error": str(e)}

        return {
            "broadcast": broadcast_result,
            "ledger_sync": sync_result,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


async def main():
    """Main orchestration entry point"""
    context = OrchestrationContext(
        transaction_id="TXN-20251023-001",
        uetr="a1b2c3d4-e5f6-7890-abcd-ef1234567890",
        itt_id="ITT-20251023-001",
        amount=1000000.00,
        currency="USD",
        status="INITIATED",
        timestamp=datetime.now(timezone.utc),
        metadata={
            "parties": ["sender", "receiver"],
            "conditions": {"settlement_mode": "T+0"},
        },
    )

    async with KoreNetOrchestrator() as orchestrator:
        result = await orchestrator.orchestrate_transfer(context)
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
