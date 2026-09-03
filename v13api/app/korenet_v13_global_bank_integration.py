#!/usr/bin/env python3
"""
KoreNet Quantum Financial Operating System v13.0
Global Bank Integration & Quantum Routing Implementation
Patents: LCX-QUANTBANK-2025, GBJ-ROUTINGAI-2025, KORE-ULTRAVAULT-2025
"""

import asyncio
import hashlib
import json
import logging
import os
import secrets
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

try:  # optional at import time so the service still boots unconfigured
    import httpx
except ImportError:  # pragma: no cover - exercised only where httpx is absent
    httpx = None

logger = logging.getLogger("korenet.v13")

DEFAULT_REGISTRY_PATH = "/app/config/accounts/correspondent-index.json"


@dataclass(frozen=True)
class V13Settings:
    bank_registry_path: str
    routing_endpoint: str
    compliance_endpoint: str
    connector_catalog_endpoint: str
    workflow_endpoint: str
    workflow_definition_id: str
    workflow_definition_name: str
    upstream_bearer_token: str
    upstream_timeout_s: float

    @classmethod
    def from_env(cls) -> "V13Settings":
        return cls(
            bank_registry_path=os.environ.get(
                "KORENET_V13_BANK_REGISTRY_PATH", DEFAULT_REGISTRY_PATH
            ).strip(),
            routing_endpoint=os.environ.get("KORENET_V13_ROUTING_ENDPOINT", "").strip(),
            compliance_endpoint=os.environ.get(
                "KORENET_V13_COMPLIANCE_ENDPOINT", ""
            ).strip(),
            connector_catalog_endpoint=os.environ.get(
                "KORENET_V13_CONNECTOR_CATALOG_ENDPOINT", ""
            ).strip(),
            workflow_endpoint=os.environ.get(
                "KORENET_V13_WORKFLOW_ENDPOINT", ""
            ).strip(),
            workflow_definition_id=os.environ.get(
                "KORENET_V13_WORKFLOW_DEFINITION_ID", ""
            ).strip(),
            workflow_definition_name=os.environ.get(
                "KORENET_V13_WORKFLOW_DEFINITION_NAME",
                "SOVEREIGN_INSTITUTION_FLOW",
            ).strip(),
            upstream_bearer_token=os.environ.get(
                "KORENET_V13_UPSTREAM_BEARER_TOKEN", ""
            ).strip(),
            upstream_timeout_s=float(
                os.environ.get("KORENET_V13_UPSTREAM_TIMEOUT_S", "20")
            ),
        )


def _unavailable(capability: str, detail: str) -> Dict[str, Any]:
    """Fail-closed result for a capability that cannot be truthfully performed."""
    return {
        "status": "UNAVAILABLE",
        "capability": capability,
        "performed": False,
        "reason": detail,
        "score": None,
    }


async def _post_upstream(
    endpoint: str,
    payload: Dict[str, Any],
    timeout_s: float,
    headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """POST to a configured upstream; raises on any non-2xx or transport error."""
    if httpx is None:
        raise RuntimeError("httpx is not installed; cannot reach upstream service")
    async with httpx.AsyncClient(timeout=timeout_s) as client:
        response = await client.post(endpoint, json=payload, headers=headers)
        response.raise_for_status()
        result = response.json()
        if not isinstance(result, dict):
            raise ValueError("upstream response must be a JSON object")
        return result


async def _get_upstream(
    endpoint: str,
    timeout_s: float,
    headers: Optional[Dict[str, str]] = None,
) -> Any:
    """GET a configured upstream; raises on transport, HTTP, or malformed JSON."""
    if httpx is None:
        raise RuntimeError("httpx is not installed; cannot reach upstream service")
    async with httpx.AsyncClient(timeout=timeout_s) as client:
        response = await client.get(endpoint, headers=headers)
        response.raise_for_status()
        return response.json()


@dataclass
class GlobalBank:
    name: str
    swift_code: str
    country: str
    region: str
    currency: Optional[str] = None
    registry_source: str = "correspondent-index"
    kore_vault_id: Optional[str] = None
    quantum_enabled: bool = False
    integration_date: Optional[str] = None
    routing_number: Optional[str] = None
    iban_prefix: Optional[str] = None
    special_codes: Optional[Dict[str, str]] = None


class KoreNetV13GlobalBankRegistry:
    """Bank discovery backed by the approved correspondent index."""

    def __init__(self, settings: Optional[V13Settings] = None):
        self.settings = settings or V13Settings.from_env()
        self.banks = self._initialize_global_banks()
        self.quantum_router = QuantumRoutingEngine(self.settings)
        self.compliance_engine = GlobalComplianceEngine(self.settings)
        self.connectors = ConnectorCatalogClient(self.settings)
        self.workflow = SettlementWorkflowClient(self.settings)

    def _initialize_global_banks(self) -> Dict[str, GlobalBank]:
        path = Path(self.settings.bank_registry_path)
        if not path.is_file():
            logger.error("bank registry is unavailable: %s", path)
            return {}

        try:
            document = json.loads(path.read_text(encoding="utf-8"))
            records = document["correspondents"]
            if not isinstance(records, dict):
                raise ValueError("correspondents must be an object")
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            logger.error("bank registry could not be loaded from %s: %s", path, exc)
            return {}

        banks: Dict[str, GlobalBank] = {}
        for swift_code, record in records.items():
            if not isinstance(record, dict):
                continue
            name = record.get("n")
            country = record.get("c")
            region = record.get("r")
            if not all(
                isinstance(value, str) and value for value in (name, country, region)
            ):
                continue
            normalized_swift = str(record.get("k") or swift_code).upper()
            banks[normalized_swift] = GlobalBank(
                name=name,
                swift_code=normalized_swift,
                country=country,
                region=region,
                currency=record.get("cc"),
            )

        return banks

    async def route_global_transaction(
        self, transaction_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validate, route, screen, and hand a transaction to the BPM engine."""

        started = time.perf_counter()
        correlation_id = str(
            transaction_data.get("correlation_id")
            or f"KORE-GLOBAL-{int(time.time())}-{secrets.token_hex(8)}"
        )
        sender_swift = str(transaction_data.get("sender_swift", "")).upper()
        receiver_swift = str(transaction_data.get("receiver_swift", "")).upper()

        sender_bank = self.banks.get(sender_swift) if sender_swift else None
        receiver_bank = self.banks.get(receiver_swift) if receiver_swift else None

        if not sender_bank or not receiver_bank:
            return {
                "correlationId": correlation_id,
                "status": "REJECTED",
                "movementExecuted": False,
                "error": "one or both banks are absent from the approved correspondent registry",
                "unknown_swifts": [
                    swift
                    for swift, bank in (
                        (sender_swift, sender_bank),
                        (receiver_swift, receiver_bank),
                    )
                    if swift and bank is None
                ],
            }

        routing_result = await self.quantum_router.calculate_optimal_path(
            sender_bank, receiver_bank, transaction_data, correlation_id
        )

        compliance_result = await self.compliance_engine.validate_global_compliance(
            transaction_data, sender_bank, receiver_bank, correlation_id
        )

        connector_result = await self.connectors.validate_selected_connector(
            routing_result, correlation_id
        )

        workflow_result = await self.workflow.start(
            transaction_data,
            sender_bank,
            receiver_bank,
            routing_result,
            connector_result,
            compliance_result,
            correlation_id,
        )

        elapsed_ms = round((time.perf_counter() - started) * 1000, 3)

        return {
            "correlationId": correlation_id,
            "status": workflow_result["status"],
            "routing": routing_result,
            "connector": connector_result,
            "compliance": compliance_result,
            "workflow_processing": workflow_result,
            "movementExecuted": False,
            "elapsed_ms": elapsed_ms,
            "banks_in_registry": len(self.banks),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


class QuantumRoutingEngine:
    """Adapter for the configured corridor-routing provider."""

    def __init__(self, settings: V13Settings):
        self.settings = settings

    async def calculate_optimal_path(
        self,
        sender: GlobalBank,
        receiver: GlobalBank,
        transaction_data: Dict[str, Any],
        correlation_id: str,
    ) -> Dict[str, Any]:
        if not self.settings.routing_endpoint:
            return _unavailable(
                "corridor_routing",
                "KORENET_V13_ROUTING_ENDPOINT is not configured",
            )
        try:
            result = await _post_upstream(
                self.settings.routing_endpoint,
                {
                    "SourceCountry": sender.country,
                    "DestinationCountry": receiver.country,
                    "Currency": transaction_data.get("currency"),
                    "Amount": transaction_data.get("amount"),
                    "PreferredRail": transaction_data.get("preferred_rail"),
                },
                self.settings.upstream_timeout_s,
                self._headers(correlation_id),
            )
        except Exception as exc:
            logger.warning(
                "routing provider failed correlationId=%s: %s", correlation_id, exc
            )
            return _unavailable("corridor_routing", f"routing provider error: {exc}")

        success = result.get("success") is True
        route_id = result.get("corridorId") or result.get("corridor_id")
        rail = result.get("rail")
        if not success or not route_id or not rail:
            return _unavailable(
                "corridor_routing",
                "corridor provider did not return success, corridorId, and rail",
            )
        return {
            "status": "ROUTED",
            "capability": "corridor_routing",
            "performed": True,
            "routeId": str(route_id),
            "connectorId": receiver.swift_code,
            "rail": str(rail),
            "path": [sender.swift_code, receiver.swift_code],
            "corridor": f"{sender.country}->{receiver.country}",
            "provider_reference": str(route_id),
            "estimated_fee": result.get("estimatedFee"),
            "estimated_settlement_time": result.get("estimatedTime"),
            "advisory_only": True,
        }

    def _headers(self, correlation_id: str) -> Dict[str, str]:
        headers = {"X-Correlation-Id": correlation_id}
        if self.settings.upstream_bearer_token:
            headers["Authorization"] = f"Bearer {self.settings.upstream_bearer_token}"
        return headers


class ConnectorCatalogClient:
    """Read-only adapter over the configured core-banking connector registry."""

    def __init__(self, settings: V13Settings):
        self.settings = settings

    async def list_connectors(self, correlation_id: str) -> Dict[str, Any]:
        if not self.settings.connector_catalog_endpoint:
            return _unavailable(
                "connector_catalog",
                "KORENET_V13_CONNECTOR_CATALOG_ENDPOINT is not configured",
            )
        try:
            result = await _get_upstream(
                self.settings.connector_catalog_endpoint,
                self.settings.upstream_timeout_s,
                self._headers(correlation_id),
            )
        except Exception as exc:
            logger.warning(
                "connector catalog failed correlationId=%s: %s", correlation_id, exc
            )
            return _unavailable("connector_catalog", f"connector catalog error: {exc}")

        if not isinstance(result, dict) or not isinstance(
            result.get("connectors"), dict
        ):
            return _unavailable(
                "connector_catalog",
                "rails catalog response must contain a connectors object keyed by BIC",
            )
        connectors = []
        for bic, health in result["connectors"].items():
            if isinstance(health, dict):
                connectors.append({"connectorId": str(bic).upper(), "health": health})
        return {
            "status": "AVAILABLE",
            "capability": "connector_catalog",
            "performed": True,
            "connectors": connectors,
            "count": len(connectors),
        }

    async def validate_selected_connector(
        self, routing_result: Dict[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        connector_id = routing_result.get("connectorId")
        if not routing_result.get("performed") or not connector_id:
            return _unavailable(
                "connector_health", "routing did not select a connector"
            )

        catalog = await self.list_connectors(correlation_id)
        if not catalog.get("performed"):
            return catalog
        selected = next(
            (
                item
                for item in catalog["connectors"]
                if str(item.get("connectorId")) == str(connector_id)
            ),
            None,
        )
        if selected is None:
            return _unavailable(
                "connector_health",
                f"routing selected connector {connector_id}, which is absent from the live catalog",
            )

        health = selected["health"]
        is_healthy = bool(
            health.get("connected") is True
            or health.get("isHealthy") is True
            or health.get("is_healthy") is True
        )
        return {
            "status": "HEALTHY" if is_healthy else "UNHEALTHY",
            "capability": "connector_health",
            "performed": True,
            "connectorId": str(connector_id),
            "systemName": health.get("connector") or health.get("bank"),
            "version": health.get("version"),
            "isHealthy": is_healthy,
            "health": health,
        }

    def _headers(self, correlation_id: str) -> Dict[str, str]:
        headers = {"X-Correlation-Id": correlation_id}
        if self.settings.upstream_bearer_token:
            headers["Authorization"] = f"Bearer {self.settings.upstream_bearer_token}"
        return headers


class GlobalComplianceEngine:
    """Compliance screening. Delegates to configured providers; never assumes a result."""

    def __init__(self, settings: V13Settings):
        self.settings = settings

    async def validate_global_compliance(
        self,
        transaction_data: Dict[str, Any],
        sender: GlobalBank,
        receiver: GlobalBank,
        correlation_id: str,
    ) -> Dict[str, Any]:
        """Screen a transaction. Fails closed when a provider is not configured."""

        compliance_checks = {
            "sanctions_screening": await self._screen_sanctions(
                transaction_data, sender, receiver, correlation_id
            ),
            "cross_border_regulations": await self._validate_cross_border(
                transaction_data, sender, receiver, correlation_id
            ),
        }

        performed = [c for c in compliance_checks.values() if c.get("performed")]
        scored = [
            c["score"] for c in performed if isinstance(c.get("score"), (int, float))
        ]
        all_performed = len(performed) == len(compliance_checks)
        overall_score = (sum(scored) / len(scored)) if scored else None

        # Compliance passes only when every check actually ran AND cleared.
        cleared = all_performed and all(
            c.get("status") == "CLEAR" for c in compliance_checks.values()
        )

        return {
            "overall_compliance": cleared,
            "compliance_score": overall_score,
            "all_checks_performed": all_performed,
            "checks": compliance_checks,
            "unavailable_checks": [
                name for name, c in compliance_checks.items() if not c.get("performed")
            ],
        }

    async def _screen_sanctions(
        self,
        transaction_data: Dict[str, Any],
        sender: GlobalBank,
        receiver: GlobalBank,
        correlation_id: str,
    ) -> Dict[str, Any]:
        """Sanctions screening via the configured provider. No provider => no result."""
        if not self.settings.sanctions_endpoint:
            return _unavailable(
                "sanctions_screening",
                "KORENET_V13_SANCTIONS_ENDPOINT is not configured; screening was not performed",
            )
        try:
            result = await _post_upstream(
                self.settings.sanctions_endpoint,
                {
                    "amount": transaction_data.get("amount"),
                    "currency": transaction_data.get("currency"),
                    "sender_swift": sender.swift_code,
                    "receiver_swift": receiver.swift_code,
                    "sender_country": sender.country,
                    "receiver_country": receiver.country,
                    "correlationId": correlation_id,
                },
                self.settings.upstream_timeout_s,
                self._headers(correlation_id),
            )
        except Exception as exc:
            logger.warning("sanctions screening failed: %s", exc)
            return _unavailable(
                "sanctions_screening", f"screening provider error: {exc}"
            )

        matched = result.get("sanctions_match")
        reference = result.get("reference")
        if not isinstance(matched, bool) or not reference:
            return _unavailable(
                "sanctions_screening",
                "screening provider response lacks a boolean sanctions_match or reference",
            )
        return {
            "status": "MATCH" if matched else "CLEAR",
            "capability": "sanctions_screening",
            "performed": True,
            "sanctions_match": matched,
            "provider_reference": str(reference),
            "score": 0.0 if matched else 1.0,
        }

    async def _validate_cross_border(
        self,
        transaction_data: Dict[str, Any],
        sender: GlobalBank,
        receiver: GlobalBank,
        correlation_id: str,
    ) -> Dict[str, Any]:
        if not self.settings.regulatory_endpoint:
            return _unavailable(
                "cross_border_regulations",
                "KORENET_V13_REGULATORY_ENDPOINT is not configured",
            )
        try:
            result = await _post_upstream(
                self.settings.regulatory_endpoint,
                {
                    "sender_swift": sender.swift_code,
                    "receiver_swift": receiver.swift_code,
                    "sender_country": sender.country,
                    "receiver_country": receiver.country,
                    "amount": transaction_data.get("amount"),
                    "currency": transaction_data.get("currency"),
                    "correlationId": correlation_id,
                },
                self.settings.upstream_timeout_s,
                self._headers(correlation_id),
            )
        except Exception as exc:
            logger.warning(
                "regulatory provider failed correlationId=%s: %s", correlation_id, exc
            )
            return _unavailable(
                "cross_border_regulations", f"regulatory provider error: {exc}"
            )

        status = str(result.get("status", "")).upper()
        reference = result.get("reference")
        if status not in {"CLEAR", "BLOCKED", "REJECTED"} or not reference:
            return _unavailable(
                "cross_border_regulations",
                "regulatory provider returned no recognized disposition or reference",
            )
        return {
            "status": status,
            "capability": "cross_border_regulations",
            "performed": True,
            "cross_border": sender.country != receiver.country,
            "corridor": f"{sender.region} -> {receiver.region}",
            "provider_reference": str(reference),
            "score": result.get("score", 1.0 if status == "CLEAR" else 0.0),
        }

    def _headers(self, correlation_id: str) -> Dict[str, str]:
        headers = {"X-Correlation-Id": correlation_id}
        if self.settings.upstream_bearer_token:
            headers["Authorization"] = f"Bearer {self.settings.upstream_bearer_token}"
        return headers


class SettlementWorkflowClient:
    """Starts a BPM instance; it has no direct settlement or runbook surface."""

    def __init__(self, settings: V13Settings):
        self.settings = settings

    async def start(
        self,
        transaction_data: Dict[str, Any],
        sender: GlobalBank,
        receiver: GlobalBank,
        routing_result: Dict[str, Any],
        connector_result: Dict[str, Any],
        compliance_result: Dict[str, Any],
        correlation_id: str,
    ) -> Dict[str, Any]:
        if not transaction_data.get("idempotency_key"):
            return {
                "status": "BLOCKED",
                "movementExecuted": False,
                "reason": "idempotency_key is required before BPM handoff",
            }
        if not routing_result.get("performed"):
            return {
                "status": "BLOCKED",
                "movementExecuted": False,
                "reason": "routing was not completed",
            }
        if not connector_result.get("performed") or not connector_result.get(
            "isHealthy"
        ):
            return {
                "status": "BLOCKED",
                "movementExecuted": False,
                "reason": "the selected connector is unavailable or unhealthy",
            }
        if not compliance_result.get(
            "all_checks_performed"
        ) or not compliance_result.get("overall_compliance"):
            return {
                "status": "BLOCKED",
                "movementExecuted": False,
                "reason": "compliance checks were unavailable or did not clear",
            }
        if (
            not self.settings.workflow_endpoint
            or not self.settings.workflow_definition_id
        ):
            return {
                "status": "BLOCKED",
                "movementExecuted": False,
                "reason": "BPM endpoint or workflow definition is not configured",
            }
        try:
            result = await _post_upstream(
                f"{self.settings.workflow_endpoint.rstrip('/')}/api/v1/bpm/instances",
                {
                    "definition_id": self.settings.workflow_definition_id,
                    "subject": f"v13 bank route {sender.swift_code}->{receiver.swift_code}",
                    "context": {
                        "correlationId": correlation_id,
                        "idempotencyKey": transaction_data.get("idempotency_key"),
                        "sender_swift": sender.swift_code,
                        "receiver_swift": receiver.swift_code,
                        "amount": transaction_data.get("amount"),
                        "currency": transaction_data.get("currency"),
                        "routeId": routing_result.get("routeId"),
                        "connectorId": connector_result.get("connectorId"),
                        "routingReference": routing_result.get("provider_reference"),
                        "sanctionsReference": compliance_result["checks"][
                            "sanctions_screening"
                        ].get("provider_reference"),
                        "regulatoryReference": compliance_result["checks"][
                            "cross_border_regulations"
                        ].get("provider_reference"),
                        "movementExecuted": False,
                    },
                },
                self.settings.upstream_timeout_s,
                self._headers(correlation_id, transaction_data),
            )
        except Exception as exc:
            logger.warning(
                "BPM handoff failed correlationId=%s: %s", correlation_id, exc
            )
            return {
                "status": "BLOCKED",
                "movementExecuted": False,
                "reason": f"BPM handoff error: {exc}",
            }
        instance_id = result.get("instance_id")
        if not instance_id:
            return {
                "status": "BLOCKED",
                "movementExecuted": False,
                "reason": "BPM returned no instance_id",
            }
        return {
            "status": "WORKFLOW_STARTED",
            "movementExecuted": False,
            "bpmInstanceId": str(instance_id),
            "currentState": result.get("current_state"),
        }

    def _headers(
        self, correlation_id: str, transaction_data: Dict[str, Any]
    ) -> Dict[str, str]:
        headers = {
            "X-Correlation-Id": correlation_id,
            "X-Idempotency-Key": str(transaction_data.get("idempotency_key") or ""),
        }
        if self.settings.upstream_bearer_token:
            headers["Authorization"] = f"Bearer {self.settings.upstream_bearer_token}"
        return headers


async def main():
    """Local smoke run for the routing/compliance path. Performs no settlement."""

    print("KoreNet v13 global bank routing - local smoke run")
    print("This service performs NO settlement; it routes and screens only.")
    print()

    bank_registry = KoreNetV13GlobalBankRegistry()

    sample_transaction = {
        "sender_swift": "BOFAUS3N",
        "receiver_swift": "MBTCPHMM",
        "amount": 10000000.00,  # $10M
        "currency": "USD",
        "transaction_type": "cross_border_settlement",
        "compliance_required": True,
    }

    print("Processing sample routing request:")
    print(f"   From: Bank of America (BOFAUS3N)")
    print(f"   To: Metrobank Philippines (MBTCPHMM)")
    print(f"   Amount: ${sample_transaction['amount']:,.2f}")
    print()

    result = await bank_registry.route_global_transaction(sample_transaction)

    workflow = result.get("workflow_processing", {})
    compliance = result.get("compliance", {})
    print("Routing request complete:")
    print(f"   Correlation ID   : {result.get('correlationId')}")
    print(f"   Elapsed (ms)     : {result.get('elapsed_ms')}")
    print(f"   Movement executed: {result.get('movementExecuted')}")
    print(f"   Workflow status  : {workflow.get('status')}")
    print(f"   Workflow reason  : {workflow.get('reason')}")
    print(f"   Checks performed : {compliance.get('all_checks_performed')}")
    print(f"   Unavailable      : {compliance.get('unavailable_checks')}")
    print(f"   Banks in registry: {result.get('banks_in_registry')}")
    print()

    return result


if __name__ == "__main__":
    asyncio.run(main())
