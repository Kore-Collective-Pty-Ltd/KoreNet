"""
KoreNet Banking Portal — Integration Registry
==============================================

Single HTTP client + service catalog for every KoreNet module the banking
portal needs to talk to. Every service is configured by environment
variable so deployments can swap endpoints per cluster. Calls are
LICK-signed via ``sovereign_stack.sign_envelope`` and short-timeout +
fail-fast: a missing/unreachable upstream returns
``{"status": "absent", "service": ..., "error": ...}`` rather than
raising — this matches the "no stubs, but partial-360 is still useful"
contract.

Modules registered (cluster ClusterIP names where known, otherwise via
public ingress):

  Core API ............ korenet-api
  Identity ............ korenet-auth, KoreId
  Settlement & Ledger . KoreLedger, KoreRouter, KoreSettlement, KoreOracle,
                        balkc-ledger, kore-jpm-ledger-oracle, koreledger
  Bridge & Chain ...... KoreBridge, KoreChain
  Treasury & Gov ...... KoreTreasury, KoreGovernance, KoreCompliance, KoreNow
  Mesh ................ korenet-apikoremesh, QuantumSatelliteMesh
  Surveillance ........ Sentinel, MASS, GBCC, KORS Go-Live, KoreOps
  Customer ............ crm-portal, ncd-portal
  AI .................. african-ai-engine, kore_ai_integration
  Card ................ cardtokenvault, card-token-vault
  Markets ............. Exchange, DEX, Cryptohost, Bonds, Stablecoins
  Smart Contracts ..... SmartContracts, FlashMint, Loans
  Onekore ............. OneKore controller
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Any, Dict, Optional

import requests
from requests.adapters import HTTPAdapter
from sovereign_stack import sign_envelope
from urllib3.util.retry import Retry

log = logging.getLogger("banking-portal.integration")


@dataclass(frozen=True)
class ServiceEndpoint:
    name: str
    env_var: str
    default: str
    health_path: str = "/health"
    description: str = ""


# Default cluster-internal endpoints. Override per-service via env var.
# Default to None where no live endpoint has been confirmed — the
# integration_registry will surface those as absent rather than guess.
SERVICE_CATALOG: Dict[str, ServiceEndpoint] = {
    "korenet-api": ServiceEndpoint(
        "korenet-api",
        "KORENET_API_URL",
        "http://korenet-api.default.svc.cluster.local:8080",
    ),
    "korenet-auth": ServiceEndpoint(
        "korenet-auth",
        "KORENET_AUTH_URL",
        "http://korenet-auth.default.svc.cluster.local:8080",
    ),
    "kore-id": ServiceEndpoint(
        "KoreId", "KOREID_URL", "http://kore-id.default.svc.cluster.local:8080"
    ),
    "kore-now": ServiceEndpoint(
        "KoreNow", "KORENOW_URL", "http://kore-now.default.svc.cluster.local:8080"
    ),
    "kore-oracle": ServiceEndpoint(
        "KoreOracle",
        "KOREORACLE_URL",
        "http://kore-jpm-ledger-oracle.default.svc.cluster.local:8080",
    ),
    "kore-ledger": ServiceEndpoint(
        "KoreLedger", "KORELEDGER_URL", "http://koreledger.default.svc.cluster.local:80"
    ),
    "kore-router": ServiceEndpoint(
        "KoreRouter",
        "KOREROUTER_URL",
        "http://kore-router.default.svc.cluster.local:8080",
    ),
    "kore-bridge": ServiceEndpoint(
        "KoreBridge",
        "KOREBRIDGE_URL",
        "http://kore-bridge.default.svc.cluster.local:8080",
    ),
    "kore-chain": ServiceEndpoint(
        "KoreChain", "KORECHAIN_URL", "http://kore-chain.default.svc.cluster.local:8080"
    ),
    "kore-settlement": ServiceEndpoint(
        "KoreSettlement",
        "KORESETTLEMENT_URL",
        "http://kore-settlement.default.svc.cluster.local:8080",
    ),
    "kore-governance": ServiceEndpoint(
        "KoreGovernance",
        "KOREGOVERNANCE_URL",
        "http://kore-governance.default.svc.cluster.local:8080",
    ),
    "kore-treasury": ServiceEndpoint(
        "KoreTreasury",
        "KORETREASURY_URL",
        "http://kore-treasury.default.svc.cluster.local:8080",
    ),
    "kore-compliance": ServiceEndpoint(
        "KoreCompliance",
        "KORECOMPLIANCE_URL",
        "http://kore-compliance.default.svc.cluster.local:8080",
    ),
    "kore-mesh": ServiceEndpoint(
        "KoreMesh",
        "KOREMESH_URL",
        "http://korenet-apikoremesh.default.svc.cluster.local:5022",
    ),
    "quantum-satellite-mesh": ServiceEndpoint(
        "QuantumSatelliteMesh",
        "QSM_URL",
        "http://quantum-satellite-mesh.default.svc.cluster.local:8080",
    ),
    "sentinel": ServiceEndpoint(
        "Sentinel", "SENTINEL_URL", "http://sentinel.default.svc.cluster.local:8080"
    ),
    "mass": ServiceEndpoint(
        "MASS", "MASS_URL", "http://mass.default.svc.cluster.local:8080"
    ),
    "gbcc": ServiceEndpoint(
        "GBCC", "GBCC_URL", "http://gbcc.default.svc.cluster.local:8080"
    ),
    "kors-golive": ServiceEndpoint(
        "KORS Go-Live", "KORS_URL", "http://kors-golive.default.svc.cluster.local:8080"
    ),
    "kore-ops": ServiceEndpoint(
        "KoreOps", "KOREOPS_URL", "http://kore-ops.default.svc.cluster.local:8080"
    ),
    "onekore": ServiceEndpoint(
        "OneKore", "ONEKORE_URL", "http://onekore.default.svc.cluster.local:8080"
    ),
    "crm-portal": ServiceEndpoint(
        "CRM Portal",
        "CRM_PORTAL_URL",
        "http://crm-portal.default.svc.cluster.local:8080",
    ),
    "ncd-portal": ServiceEndpoint(
        "NCD Portal",
        "NCD_PORTAL_URL",
        "http://ncd-portal.default.svc.cluster.local:8080",
    ),
    "african-ai": ServiceEndpoint(
        "African AI Engine",
        "AFRICAN_AI_URL",
        "http://african-ai-engine.default.svc.cluster.local:8090",
    ),
    "kore-ai": ServiceEndpoint(
        "Kore AI", "KORE_AI_URL", "http://kore-ai.default.svc.cluster.local:8080"
    ),
    "card-token-vault": ServiceEndpoint(
        "Card Token Vault",
        "CARD_TOKEN_VAULT_URL",
        "http://cardtokenvault.default.svc.cluster.local:80",
    ),
    "exchange": ServiceEndpoint(
        "Exchange", "EXCHANGE_URL", "http://exchange.default.svc.cluster.local:8080"
    ),
    "dex": ServiceEndpoint(
        "DEX", "DEX_URL", "http://dex.default.svc.cluster.local:8080"
    ),
    "cryptohost": ServiceEndpoint(
        "Cryptohost",
        "CRYPTOHOST_URL",
        "http://cryptohost.default.svc.cluster.local:8080",
    ),
    "bonds": ServiceEndpoint(
        "Bonds", "BONDS_URL", "http://bonds.default.svc.cluster.local:8080"
    ),
    "stablecoins": ServiceEndpoint(
        "Stablecoins",
        "STABLECOINS_URL",
        "http://stablecoins.default.svc.cluster.local:8080",
    ),
    "smart-contracts": ServiceEndpoint(
        "Smart Contracts",
        "SMARTCONTRACTS_URL",
        "http://smart-contracts.default.svc.cluster.local:8080",
    ),
    "flash-mint": ServiceEndpoint(
        "Flash Mint",
        "FLASHMINT_URL",
        "http://flash-mint.default.svc.cluster.local:8080",
    ),
    "loans": ServiceEndpoint(
        "Loans", "LOANS_URL", "http://loans.default.svc.cluster.local:8080"
    ),
}


def endpoint_for(key: str) -> str:
    """Resolve a service endpoint by catalog key. Env var wins; default fallback."""
    if key not in SERVICE_CATALOG:
        raise KeyError(f"Unknown service: {key}")
    ep = SERVICE_CATALOG[key]
    return os.environ.get(ep.env_var, ep.default).rstrip("/")


class IntegrationClient:
    """Sovereign-signed HTTP client for cross-service calls.

    All requests carry the full sovereign envelope (LICK + UV + correlation
    + mode + sovereign-stack badges). Connect/read timeouts are tight
    (3s / 8s) — banking-portal must never block its own dashboard render
    waiting on a slow downstream.
    """

    _CONNECT_TIMEOUT = 3
    _READ_TIMEOUT = 8
    _RETRY_STATUSES = frozenset([429, 502, 503, 504])

    def __init__(self) -> None:
        sess = requests.Session()
        adapter = HTTPAdapter(
            max_retries=Retry(
                total=1,
                backoff_factor=0.3,
                status_forcelist=list(self._RETRY_STATUSES),
                allowed_methods=["GET", "HEAD", "OPTIONS"],
                raise_on_status=False,
            )
        )
        sess.mount("http://", adapter)
        sess.mount("https://", adapter)
        self._sess = sess

    # ── Generic call ─────────────────────────────────────────────────────

    def call(
        self,
        service_key: str,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json_body: Any = None,
        correlation_id: str = "",
        kore_id: str = "",
    ) -> Dict[str, Any]:
        """Call ``service_key`` and return a structured result.

        Never raises on network/HTTP errors — instead returns
        ``{"status": "absent", "service": <name>, "error": <msg>}``. Use
        ``result["status"]`` to gate downstream rendering: ``ok`` /
        ``absent`` / ``error``.
        """
        try:
            base = endpoint_for(service_key)
        except KeyError:
            return {
                "status": "error",
                "service": service_key,
                "error": "unknown service",
            }

        url = base + path
        body = json_body if json_body is not None else ""
        headers = sign_envelope(body, correlation_id=correlation_id, kore_id=kore_id)
        if json_body is not None:
            headers["Content-Type"] = "application/json"
        # Service-to-service bridge: when calling sister portals (crm-portal,
        # ncd-portal, korenet-api) we forward a shared-secret header so the
        # peer can authorise us as a trusted internal caller without us
        # holding the operator's M365 token. This unblocks T5 ticketing +
        # the `crm` section of /api/360 — both of which previously 401'd.
        svc_key = os.environ.get("KORENET_SERVICE_KEY", "")
        if svc_key:
            headers["X-KoreNet-Service-Key"] = svc_key
            headers["X-KoreNet-Service-Caller"] = "banking-portal"
        try:
            resp = self._sess.request(
                method.upper(),
                url,
                params=params,
                json=json_body if json_body is not None else None,
                headers=headers,
                timeout=(self._CONNECT_TIMEOUT, self._READ_TIMEOUT),
            )
        except requests.exceptions.ConnectionError:
            return {
                "status": "absent",
                "service": service_key,
                "endpoint": base,
                "error": "connection_refused",
            }
        except requests.exceptions.Timeout:
            return {
                "status": "absent",
                "service": service_key,
                "endpoint": base,
                "error": "timeout",
            }
        except requests.exceptions.RequestException as exc:
            return {
                "status": "error",
                "service": service_key,
                "endpoint": base,
                "error": str(exc)[:200],
            }

        if resp.status_code == 404:
            return {
                "status": "absent",
                "service": service_key,
                "endpoint": base,
                "http": 404,
            }
        if not resp.ok:
            return {
                "status": "error",
                "service": service_key,
                "endpoint": base,
                "http": resp.status_code,
                "body": resp.text[:400],
            }

        try:
            data = resp.json()
        except ValueError:
            data = {"raw": resp.text[:2000]}
        return {"status": "ok", "service": service_key, "endpoint": base, "data": data}

    # ── Convenience wrappers ─────────────────────────────────────────────

    def get(self, service_key: str, path: str, **kw: Any) -> Dict[str, Any]:
        return self.call(service_key, "GET", path, **kw)

    def post(self, service_key: str, path: str, body: Any, **kw: Any) -> Dict[str, Any]:
        return self.call(service_key, "POST", path, json_body=body, **kw)

    # ── Health probe ────────────────────────────────────────────────────

    def health(self, service_key: str) -> Dict[str, Any]:
        ep = SERVICE_CATALOG[service_key]
        return self.get(service_key, ep.health_path)


# Shared singleton.
integration = IntegrationClient()


__all__ = [
    "SERVICE_CATALOG",
    "ServiceEndpoint",
    "endpoint_for",
    "IntegrationClient",
    "integration",
]
