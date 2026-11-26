"""Strongly-typed FNB Agent.Node configuration.

Every sensitive value arrives from the environment, projected at runtime from
Azure Key Vault via the Secrets Store CSI driver or a Kubernetes Secret. Nothing
sensitive is defaulted, embedded, or logged — the model deliberately exposes only
*references* (Key Vault object names) for reporting, never values.

Alias handling mirrors ``FnbApiCredentialResolver`` in KoreNet.API and
``services/fnb-edge/config.py`` so a single Key Vault projection satisfies the
whole FNB estate rather than each component inventing its own variable names.
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

SCHEMA_VERSION = "1.0.0"
PROTOCOL_VERSION = "korenet.bank-rail/1"

# Bank identity is the bank's, not ours to mint. FIRNZAJJ is FirstRand Bank
# Limited's registered BIC; it is a public identifier, not a credential.
# The worker is bank-parameterized: KORENET_BANK_ID/BANK_ID, KORENET_BANK_NAME
# and KORENET_BANK_BIC select the rail this instance serves. Defaults keep the
# module's original FNB identity so existing deployments are unaffected.
BANK_ID = (
    (os.environ.get("KORENET_BANK_ID") or os.environ.get("BANK_ID") or "FNB")
    .strip()
    .upper()
)
BANK_NAME = (
    os.environ.get("KORENET_BANK_NAME")
    or os.environ.get("BANK_NAME")
    or ("First National Bank (FirstRand Bank Limited)" if BANK_ID == "FNB" else BANK_ID)
)
BANK_SWIFT = (
    os.environ.get("KORENET_BANK_BIC")
    or os.environ.get("BANK_SWIFT")
    or os.environ.get("BANK_BIC")
    or ("FIRNZAJJ" if BANK_ID == "FNB" else "")
)

# Single-tenant: the KoreNet Entra tenant. Declared in
# config/fleet/quantum-sovereign-mesh-topology.option3.yaml (fleet.posture.identity).
KORENET_TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"

_VALID_ENVIRONMENTS = ("production", "qa", "development")


def _bank_prefix() -> str:
    """Bank-scoped env prefix derived from the configured bank identity."""
    return re.sub(r"[^A-Z0-9]", "_", BANK_ID.upper())


def _env(*names: str, default: str = "") -> str:
    """First non-empty value across accepted aliases.

    Every requested ``FNB_*`` name is also tried as ``{BANK}_*`` (bank-specific,
    e.g. ``ABSA_SERVICE_BUS_SUBSCRIPTION``) and ``BANK_*`` (generic), in that
    order. The literal name remains the final fallback so existing FNB
    deployments keep working unchanged.
    """
    prefix = _bank_prefix()
    expanded: List[str] = []
    for name in names:
        if name.startswith("FNB_"):
            rest = name[len("FNB_") :]
            expanded.append(f"{prefix}_{rest}")
            expanded.append(f"BANK_{rest}")
        expanded.append(name)
    for name in expanded:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return default


def _flag(*names: str, default: bool = False) -> bool:
    raw = _env(*names)
    if not raw:
        return default
    return raw.lower() in {"1", "true", "yes", "on"}


def _int(*names: str, default: int) -> int:
    raw = _env(*names)
    try:
        return int(raw) if raw else default
    except ValueError:
        return default


def _float(*names: str, default: float) -> float:
    raw = _env(*names)
    try:
        return float(raw) if raw else default
    except ValueError:
        return default


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int
    initial_backoff_s: float
    max_backoff_s: float
    multiplier: float

    def backoff_for(self, attempt: int) -> float:
        """Deterministic exponential backoff, capped. Attempt is 1-based."""
        if attempt < 1:
            raise ValueError("attempt is 1-based")
        delay = self.initial_backoff_s * (self.multiplier ** (attempt - 1))
        return min(delay, self.max_backoff_s)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "maxAttempts": self.max_attempts,
            "initialBackoffSeconds": self.initial_backoff_s,
            "maxBackoffSeconds": self.max_backoff_s,
            "multiplier": self.multiplier,
        }


@dataclass(frozen=True)
class CircuitBreakerPolicy:
    failure_threshold: int
    reset_timeout_s: float
    half_open_max_calls: int

    def as_dict(self) -> Dict[str, Any]:
        return {
            "failureThreshold": self.failure_threshold,
            "resetTimeoutSeconds": self.reset_timeout_s,
            "halfOpenMaxCalls": self.half_open_max_calls,
        }


@dataclass(frozen=True)
class FnbNodeConfig:
    """The FNB configuration model. Frozen: reconfiguration is a redeploy."""

    # -- identity -----------------------------------------------------------
    bank_id: str
    bank_name: str
    bank_swift: str
    environment: str
    region: str
    tenant_id: str
    agent_node_id: str
    bank_agent_node_id: str

    # -- channel ------------------------------------------------------------
    endpoint: str
    health_endpoint: str
    readiness_endpoint: str
    protocol: str
    api_version: str
    tls_mode: str
    mtls_mode: str

    # -- secret REFERENCES (names, never values) ----------------------------
    certificate_reference: str
    credential_reference: str
    key_vault_reference: str

    # -- transport material (projected at runtime) --------------------------
    client_id: str
    client_secret: str
    transport_cert_pfx_base64: str
    transport_cert_password: str
    trusted_topology: bool
    ap_number: str

    # -- fabric bindings ----------------------------------------------------
    service_bus_namespace: str
    service_bus_topic: str
    service_bus_subscription: str
    ledger_reference: str
    shadow_ledger_reference: str
    vault_reference: str
    tenant_reference: str

    # -- behaviour ----------------------------------------------------------
    timeout_s: float
    retry_policy: RetryPolicy
    circuit_breaker: CircuitBreakerPolicy
    sync_interval_s: int
    reconciliation_interval_s: int
    heartbeat_interval_s: int
    max_clock_skew_s: int

    # -- gates --------------------------------------------------------------
    enabled: bool
    production_enabled: bool
    vault_permissions: List[str] = field(default_factory=list)

    # -- inbound confirmation forwarding ------------------------------------
    # Accepted ledger events are additionally forwarded to the
    # inward-confirmation-ingestor (BANK_API statement path) so the
    # confirmation/payment-matching layer sees them. Optional: when the URL or
    # the HMAC secret is absent the forward is skipped and reported, never
    # silently attempted unsigned.
    inward_confirmation_url: Optional[str] = None
    ici_webhook_secret: Optional[str] = None

    # -- RTN (rail termination node) evidence forwarding --------------------
    # This node IS the RTN for the FNB rail. Accepted ledger observations are
    # classified and emitted to universal-settlement's settlement-callback
    # surface as typed evidence envelopes (RTN_CREDIT_EVIDENCE etc.) so the
    # settlement leg can converge on bank-side truth. Optional by config, on by
    # default posture: when disabled or unclassified, the observation is still
    # stored and forwarded — evidence is never fabricated.
    universal_settlement_url: Optional[str] = None
    rtn_evidence_path: str = "/api/settlement/callback/rtn"
    rtn_callback_enabled: bool = True
    rtn_callback_token: Optional[str] = None
    # Emits RTN_EARLY_ACK envelopes on accepted-for-settlement statuses so the
    # escrow oracle can release before posting evidence arrives. Distinct from
    # CREDIT_EVIDENCE — early ACK is not settlement finality.
    rtn_early_ack_enabled: bool = True

    # ---------------------------------------------------------------- checks
    @property
    def oauth_credentials_present(self) -> bool:
        return bool(self.client_id and self.client_secret)

    @property
    def oauth_credentials_distinct(self) -> bool:
        """A real client id and client secret are never the same value.

        koreconfigsa held FNB-CLIENT-ID == FNB-CLIENT-SECRET (both 10 chars) for
        months while every surface reported the rail as "configured". Presence is
        not validity, so presence alone must never satisfy a readiness gate.
        """
        if not self.oauth_credentials_present:
            return False
        return self.client_id != self.client_secret

    @property
    def transport_certificate_configured(self) -> bool:
        return bool(self.transport_cert_pfx_base64)

    @property
    def trusted_topology_configured(self) -> bool:
        return self.trusted_topology and bool(self.ap_number)

    @property
    def transport_configured(self) -> bool:
        """FNB admits an origin by client certificate OR an allowlisted AP/ASN."""
        return self.transport_certificate_configured or self.trusted_topology_configured

    @property
    def endpoint_configured(self) -> bool:
        return bool(self.endpoint)

    def credential_fingerprints(self) -> Dict[str, Optional[str]]:
        """Non-reversible fingerprints for evidence. Never the values.

        Truncated SHA-256 so two secrets can be compared for equality (the
        placeholder tell) and change can be proven, without disclosure.
        """

        def fp(value: str) -> Optional[str]:
            if not value:
                return None
            return hashlib.sha256(value.encode()).hexdigest()[:12]

        return {
            "clientId": fp(self.client_id),
            "clientSecret": fp(self.client_secret),
            "transportCertificate": fp(self.transport_cert_pfx_base64),
        }

    def public_descriptor(self) -> Dict[str, Any]:
        """Everything safe to publish on the bus, to /metrics, or to Teams."""
        return {
            "bankId": self.bank_id,
            "bankName": self.bank_name,
            "bankSwift": self.bank_swift,
            "environment": self.environment,
            "region": self.region,
            "tenantId": self.tenant_id,
            "agentNodeId": self.agent_node_id,
            "bankAgentNodeId": self.bank_agent_node_id,
            "endpoint": self.endpoint,
            "healthEndpoint": self.health_endpoint,
            "readinessEndpoint": self.readiness_endpoint,
            "protocol": self.protocol,
            "apiVersion": self.api_version,
            "tlsMode": self.tls_mode,
            "mtlsMode": self.mtls_mode,
            "certificateReference": self.certificate_reference,
            "credentialReference": self.credential_reference,
            "keyVaultReference": self.key_vault_reference,
            "serviceBusNamespace": self.service_bus_namespace,
            "serviceBusTopic": self.service_bus_topic,
            "serviceBusSubscription": self.service_bus_subscription,
            "ledgerReference": self.ledger_reference,
            "shadowLedgerReference": self.shadow_ledger_reference,
            "vaultReference": self.vault_reference,
            "tenantReference": self.tenant_reference,
            "timeoutSeconds": self.timeout_s,
            "retryPolicy": self.retry_policy.as_dict(),
            "circuitBreaker": self.circuit_breaker.as_dict(),
            "syncIntervalSeconds": self.sync_interval_s,
            "reconciliationIntervalSeconds": self.reconciliation_interval_s,
            "enabled": self.enabled,
            "productionEnabled": self.production_enabled,
            "vaultPermissions": sorted(self.vault_permissions),
            "rtn": {
                "callbackEnabled": self.rtn_callback_enabled,
                "evidencePath": self.rtn_evidence_path,
                "universalSettlementUrl": self.universal_settlement_url,
            },
        }


class ConfigurationError(RuntimeError):
    """Raised when configuration is structurally unusable. Never downgraded."""


def load_config() -> FnbNodeConfig:
    """Build the config from the environment.

    Missing SECRETS are tolerated — the node must start and report
    CREDENTIAL_PENDING honestly rather than crash-loop. Missing or contradictory
    STRUCTURE (unknown environment, production endpoint in a qa node) raises,
    because a node that cannot describe itself cannot be trusted to report on a
    bank rail.
    """
    environment = _env(
        "FNB_ENVIRONMENT", "KORENET_ENVIRONMENT", default="production"
    ).lower()
    if environment not in _VALID_ENVIRONMENTS:
        raise ConfigurationError(
            f"FNB_ENVIRONMENT must be one of {_VALID_ENVIRONMENTS}, got {environment!r}"
        )

    region = _env("KORENET_REGION", "FNB_REGION", default="southafricanorth")
    endpoint = _env("FNB_API_BASE", "FnbApi__BaseUrl").rstrip("/")

    # FNB's issued KORE_COLLECTIVE.yaml declares exactly one gateway
    # (api.p.fnb.co.za/apigateway) and names no separate production server, so the
    # hostname is NOT a proven environment discriminator. Inferring it from the host
    # is what previously let a QA base URL green a production node. Make the operator
    # state which environment the endpoint serves, and refuse on disagreement.
    endpoint_environment = _env("FNB_ENDPOINT_ENVIRONMENT").strip().lower()
    if endpoint and not endpoint_environment:
        raise ConfigurationError(
            "FNB_API_BASE is set but FNB_ENDPOINT_ENVIRONMENT is not; the FNB gateway "
            "hostname does not identify the environment, so it must be declared "
            "explicitly (expected 'production' or 'qa')"
        )
    if endpoint and endpoint_environment != environment:
        raise ConfigurationError(
            f"FNB endpoint declared as '{endpoint_environment}' but this node runs as "
            f"'{environment}'; refusing to report {environment} readiness off an "
            f"{endpoint_environment} endpoint"
        )

    agent_node_id = _env(
        "FNB_AGENT_NODE_ID",
        default=f"korenet.bank-rail.{BANK_ID.lower()}.{environment}.{region}",
    )
    bank_agent_node_id = _env(
        "FNB_BANK_AGENT_NODE_ID",
        default=f"bankface.{BANK_ID.lower()}.{environment}.{region}",
    )

    return FnbNodeConfig(
        bank_id=BANK_ID,
        bank_name=BANK_NAME,
        bank_swift=BANK_SWIFT,
        environment=environment,
        region=region,
        tenant_id=KORENET_TENANT_ID,
        agent_node_id=agent_node_id,
        bank_agent_node_id=bank_agent_node_id,
        endpoint=endpoint,
        health_endpoint=_env("FNB_HEALTH_ENDPOINT"),
        readiness_endpoint=_env("FNB_READINESS_ENDPOINT"),
        protocol=_env("FNB_PROTOCOL", default="https"),
        api_version=_env("FNB_API_VERSION", default="v1"),
        tls_mode=_env("FNB_TLS_MODE", default="tls1.2+"),
        mtls_mode=_env("FNB_MTLS_MODE", default="optional"),
        certificate_reference=_env("FNB_CERTIFICATE_REFERENCE"),
        credential_reference=_env("FNB_CREDENTIAL_REFERENCE"),
        key_vault_reference=_env("FNB_KEY_VAULT_REFERENCE", default="koreconfigsa"),
        client_id=_env("FNB_CLIENT_ID", "FnbApi__ClientId"),
        client_secret=_env("FNB_CLIENT_SECRET", "FnbApi__ClientSecret"),
        transport_cert_pfx_base64=_env(
            "FNB_TRANSPORT_CERT_PFX_BASE64", "FnbApi__TransportCertificatePfxBase64"
        ),
        transport_cert_password=_env(
            "FNB_TRANSPORT_CERT_PASSWORD", "FnbApi__TransportCertificatePassword"
        ),
        trusted_topology=_flag("FNB_TRUSTED_TOPOLOGY", "FnbApi__TrustedTopology"),
        ap_number=_env("KORENET_AP_NUMBER", "KORENET_ASN"),
        service_bus_namespace=_env("SERVICE_BUS_NAMESPACE_FQDN"),
        service_bus_topic=_env("FNB_SERVICE_BUS_TOPIC", default="rail-events"),
        service_bus_subscription=_env(
            "FNB_SERVICE_BUS_SUBSCRIPTION",
            default=f"{BANK_ID.lower()}-ledger-sync",
        ),
        ledger_reference=_env(
            "FNB_LEDGER_REFERENCE", default="KoreNetProd:ledger.LedgerEntries"
        ),
        shadow_ledger_reference=_env(
            "FNB_SHADOW_LEDGER_REFERENCE",
            default="KoreNetProd:railsync.bank_shadow_ledger",
        ),
        vault_reference=_env("FNB_VAULT_REFERENCE"),
        tenant_reference=_env("FNB_TENANT_REFERENCE", default="kore-collective"),
        timeout_s=_float("FNB_TIMEOUT_S", default=30.0),
        retry_policy=RetryPolicy(
            max_attempts=_int("FNB_RETRY_MAX_ATTEMPTS", default=5),
            initial_backoff_s=_float("FNB_RETRY_INITIAL_BACKOFF_S", default=1.0),
            max_backoff_s=_float("FNB_RETRY_MAX_BACKOFF_S", default=60.0),
            multiplier=_float("FNB_RETRY_MULTIPLIER", default=2.0),
        ),
        circuit_breaker=CircuitBreakerPolicy(
            failure_threshold=_int("FNB_CB_FAILURE_THRESHOLD", default=5),
            reset_timeout_s=_float("FNB_CB_RESET_TIMEOUT_S", default=120.0),
            half_open_max_calls=_int("FNB_CB_HALF_OPEN_MAX_CALLS", default=1),
        ),
        sync_interval_s=_int("FNB_SYNC_INTERVAL_S", default=300),
        reconciliation_interval_s=_int("FNB_RECONCILIATION_INTERVAL_S", default=900),
        heartbeat_interval_s=_int("FNB_HEARTBEAT_INTERVAL_S", default=60),
        max_clock_skew_s=_int("FNB_MAX_CLOCK_SKEW_S", default=120),
        inward_confirmation_url=_env(
            "FNB_INWARD_CONFIRMATION_URL",
            default=(
                "http://inward-confirmation-ingestor.default.svc.cluster.local"
                "/api/v1/inward/bank-api/statement"
            ),
        ),
        ici_webhook_secret=_env("ICI_WEBHOOK_SECRET"),
        universal_settlement_url=_env(
            "UNIVERSAL_SETTLEMENT_URL",
            default="http://universal-settlement.korenet.svc.cluster.local",
        ).rstrip("/"),
        rtn_evidence_path=_env(
            "RTN_EVIDENCE_PATH", default="/api/settlement/callback/rtn"
        ),
        rtn_callback_enabled=_flag("RTN_CALLBACK_ENABLED", default=True),
        rtn_callback_token=_env("RTN_CALLBACK_TOKEN"),
        rtn_early_ack_enabled=_flag("RTN_EARLY_ACK_ENABLED", default=True),
        enabled=_flag("FNB_NODE_ENABLED", default=True),
        production_enabled=_flag("FNB_PRODUCTION_ENABLED", default=False),
        vault_permissions=[
            p.strip().upper()
            for p in _env(
                "FNB_VAULT_PERMISSIONS",
                default="READ_LEDGER,READ_BALANCE,RECONCILE,PUBLISH_LEDGER_EVENT",
            ).split(",")
            if p.strip()
        ],
    )
