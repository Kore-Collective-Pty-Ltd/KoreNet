"""Peer descriptor and inbound-channel configuration for the FNB bank-facing node.

Holds the bank's endpoint coordinates and credential REFERENCES in one governed
place. Values arrive from the environment, projected at runtime from Azure Key
Vault. Nothing in this module has a credential default, and nothing returns a
credential value — ``public_descriptor`` is safe to publish.

A coordinate that FNB has not supplied is reported as PENDING. It is never
defaulted to a plausible-looking URL: the estate has previously carried
``https://api.fnb.co.za/oauth2/token`` as a code default that nobody had verified
with the bank, and it became treated as fact.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse, urlsplit

BANK_ID = "FNB"
BANK_NAME = "First National Bank (FirstRand Bank Limited)"
BANK_SWIFT = "FIRNZAJJ"
KORENET_TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"

PROTOCOL = "korenet.bank-rail"
PROTOCOL_VERSION = "1.0"
SUPPORTED_SCHEMA_VERSIONS = ("1.0.0",)


class PeerDescriptorIncomplete(RuntimeError):
    """Coordinates the bank has not supplied. Never substituted with a guess."""


class UnsafePeerUrlError(RuntimeError):
    """A configured URL uses a scheme this node will not open."""


def validate_http_url(url: str, *, field: str) -> str:
    """Accept only http/https with a host.

    ``urllib.request.urlopen`` honours ``file://``, so an operator (or anything
    that can write the environment) could otherwise point this node at a local
    path and have it read and forward the contents. The node opens only URLs
    that survive this check.
    """
    if not url:
        return ""
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https"):
        raise UnsafePeerUrlError(
            f"{field} must use http or https, got {parsed.scheme or '(none)'!r}"
        )
    if not parsed.hostname:
        raise UnsafePeerUrlError(f"{field} has no host: {url!r}")
    return url.rstrip("/")


class InboundAuthError(RuntimeError):
    """An inbound callback could not be authenticated. Always a refusal."""


def _env(*names: str, default: str = "") -> str:
    for name in names:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return default


def _flag(*names: str, default: bool = False) -> bool:
    raw = _env(*names)
    return raw.lower() in {"1", "true", "yes", "on"} if raw else default


@dataclass(frozen=True)
class BankPeerConfig:
    node_id: str
    bank_id: str
    bank_name: str
    bank_swift: str
    environment: str
    region: str
    tenant_id: str

    # Outbound coordinates (what WE call at the bank)
    endpoint: str
    health_endpoint: str
    protocol: str
    api_version: str
    port: int
    tls_mode: str
    mtls_mode: str

    # Inbound coordinates (what the BANK calls at us)
    inbound_host: str
    callback_path: str
    callback_secret: str

    # References only
    credential_reference: str
    certificate_reference: str
    key_vault_reference: str

    # Peer within KoreNet
    agent_node_url: str

    timeout_s: float
    retry_max_attempts: int
    circuit_breaker_threshold: int
    enabled: bool
    production_enabled: bool

    # --------------------------------------------------------------- state
    @property
    def endpoint_configured(self) -> bool:
        return bool(self.endpoint)

    @property
    def inbound_ready(self) -> bool:
        """Inbound is only live when a shared secret exists to authenticate FNB."""
        return bool(self.callback_secret) and bool(self.inbound_host) and self.enabled

    @property
    def credentials_present(self) -> bool:
        return bool(self.credential_reference) and bool(self.callback_secret)

    @property
    def locally_operable(self) -> bool:
        """Can the node do its own job — serve descriptor, readiness, relay?"""
        return self.enabled and bool(self.agent_node_url)

    def unmet_requirements(self) -> List[str]:
        gaps: List[str] = []
        if not self.endpoint_configured:
            gaps.append(
                "FNB endpoint coordinates not supplied; the bank must provide the "
                "production base URL for this environment"
            )
        if not self.inbound_host:
            gaps.append(
                "inbound callback host not configured; FNB has no address to call back into"
            )
        if not self.callback_secret:
            gaps.append(
                "no inbound callback secret issued; caller authenticity cannot be "
                "established, so callbacks are refused"
            )
        if not self.certificate_reference:
            gaps.append(
                "no client certificate reference; mutual TLS to FNB is not provisioned"
            )
        if not self.agent_node_url:
            gaps.append("KoreNet FNB Agent.Node URL not configured")
        return gaps

    def state(self) -> str:
        """Deterministic state, matching the Agent.Node vocabulary."""
        if not self.enabled:
            return "NOT_CONFIGURED"
        if not self.agent_node_url:
            return "NOT_CONFIGURED"
        if not self.endpoint_configured:
            return "ENDPOINT_PENDING"
        if not self.credentials_present:
            return "CREDENTIAL_PENDING"
        if not self.production_enabled:
            return "CONFIGURED"
        return "BANK_AGENT_REACHABLE"

    def public_descriptor(self) -> Dict[str, Any]:
        parsed = urlparse(self.endpoint) if self.endpoint else None
        return {
            "nodeId": self.node_id,
            "bankId": self.bank_id,
            "bankName": self.bank_name,
            "bankSwift": self.bank_swift,
            "environment": self.environment,
            "region": self.region,
            "tenantId": self.tenant_id,
            "protocol": self.protocol,
            "protocolVersion": PROTOCOL_VERSION,
            "apiVersion": self.api_version,
            "schemaVersions": list(SUPPORTED_SCHEMA_VERSIONS),
            "outbound": {
                "endpoint": self.endpoint or None,
                "host": (parsed.hostname if parsed else None),
                "port": self.port,
                "healthEndpoint": self.health_endpoint or None,
                "tlsMode": self.tls_mode,
                "mtlsMode": self.mtls_mode,
            },
            "inbound": {
                "host": self.inbound_host or None,
                "callbackPath": self.callback_path,
                "authentication": "hmac-sha256" if self.callback_secret else None,
                "secretFingerprint": _fingerprint(self.callback_secret),
            },
            "references": {
                "credential": self.credential_reference or None,
                "certificate": self.certificate_reference or None,
                "keyVault": self.key_vault_reference,
            },
            "timeoutSeconds": self.timeout_s,
            "retryMaxAttempts": self.retry_max_attempts,
            "circuitBreakerThreshold": self.circuit_breaker_threshold,
            "enabled": self.enabled,
            "productionEnabled": self.production_enabled,
        }

    def require_complete(self) -> None:
        gaps = self.unmet_requirements()
        if gaps:
            raise PeerDescriptorIncomplete("; ".join(gaps))


def _fingerprint(value: str) -> Optional[str]:
    if not value:
        return None
    return hashlib.sha256(value.encode()).hexdigest()[:12]


def load_peer_config() -> BankPeerConfig:
    environment = _env("FNB_ENVIRONMENT", default="production").lower()
    region = _env("KORENET_REGION", default="southafricanorth")
    endpoint = _env("FNB_API_BASE", "FnbApi__BaseUrl").rstrip("/")
    parsed = urlparse(endpoint) if endpoint else None

    return BankPeerConfig(
        node_id=_env(
            "FNB_BANK_AGENT_NODE_ID",
            default=f"bankface.{BANK_ID.lower()}.{environment}.{region}",
        ),
        bank_id=BANK_ID,
        bank_name=BANK_NAME,
        bank_swift=BANK_SWIFT,
        environment=environment,
        region=region,
        tenant_id=KORENET_TENANT_ID,
        endpoint=endpoint,
        health_endpoint=_env("FNB_HEALTH_ENDPOINT"),
        protocol=_env("FNB_PROTOCOL", default=PROTOCOL),
        api_version=_env("FNB_API_VERSION", default="v1"),
        port=(parsed.port if parsed and parsed.port else 443),
        tls_mode=_env("FNB_TLS_MODE", default="tls1.2+"),
        mtls_mode=_env("FNB_MTLS_MODE", default="optional"),
        inbound_host=_env("FNB_INBOUND_HOST"),
        callback_path=_env(
            "FNB_CALLBACK_PATH", default="/api/v1/fnb/bank-node/callback"
        ),
        callback_secret=_env("FNB_CALLBACK_SECRET"),
        credential_reference=_env("FNB_CREDENTIAL_REFERENCE"),
        certificate_reference=_env("FNB_CERTIFICATE_REFERENCE"),
        key_vault_reference=_env("FNB_KEY_VAULT_REFERENCE", default="koreconfigsa"),
        agent_node_url=validate_http_url(
            _env(
                "FNB_AGENT_NODE_URL",
                default="http://fnb-agent-node.korenet.svc.cluster.local:8080",
            ),
            field="FNB_AGENT_NODE_URL",
        ),
        timeout_s=float(_env("FNB_TIMEOUT_S", default="30")),
        retry_max_attempts=int(_env("FNB_RETRY_MAX_ATTEMPTS", default="5")),
        circuit_breaker_threshold=int(_env("FNB_CB_FAILURE_THRESHOLD", default="5")),
        enabled=_flag("FNB_BANK_NODE_ENABLED", default=True),
        production_enabled=_flag("FNB_PRODUCTION_ENABLED", default=False),
    )
