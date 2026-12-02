"""Configuration for the FNB sovereign edge.

All credentials come from the environment (projected from Azure Key Vault via
the CSI driver in-cluster) — NEVER hardcoded.

The transport rules mirror ``FnbApiCredentialResolver.EnsureTransportSecurityConfigured``
in KoreNet.API exactly: FNB admits an origin either by an FNB-issued client
certificate (mutual TLS) or by an AP/ASN it has explicitly allowlisted. OAuth is
mandatory for both paths. If neither transport path is provisioned the edge
fails closed and refuses to forward — it never degrades to plain TLS and never
fabricates a response.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlsplit

# The gateway FNB issued in its KORE_COLLECTIVE.yaml, and the only host our credentials
# authenticate against. services/fnb-qa-harness also pins itself here and calls it QA-only,
# but that description is ours, not FNB's. What IS measured (2026-09-17/18): the
# FNB-CLIENT-* Key Vault entries are byte-identical to the fnb-qa-* ones, and the profile
# this host serves reads one account and is refused AG01 on every payment. Whether that is
# a sandbox or an unentitled production profile is FNB's to confirm, so this is reported
# rather than enforced.
ISSUED_GATEWAY_HOST = "api.p.fnb.co.za"


def _env(*names: str, default: str = "") -> str:
    """First non-empty value across accepted aliases, matching the .NET resolver."""
    for name in names:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return default


@dataclass(frozen=True)
class FnbEdgeConfig:
    client_id: str
    client_secret: str
    transport_cert_pfx_base64: str
    transport_cert_password: str
    trusted_topology: bool
    ap_number: str
    api_base: str
    auth_url: str
    timeout_s: float
    # Explicit execution rail. The edge may be fully configured yet intentionally
    # inert during credential/bank entitlement validation; only an affirmative
    # FNB_EDGE_EXECUTION_ENABLED=true permits any bank-bound forwarding.
    execution_enabled: bool = False

    @property
    def oauth_credentials_present(self) -> bool:
        return bool(self.client_id and self.client_secret)

    @property
    def points_at_issued_gateway(self) -> bool:
        hosts = {urlsplit(url).hostname for url in (self.api_base, self.auth_url) if url}
        return ISSUED_GATEWAY_HOST in hosts

    @property
    def transport_certificate_configured(self) -> bool:
        return bool(self.transport_cert_pfx_base64)

    @property
    def trusted_topology_configured(self) -> bool:
        """FNB's allowlist binds the egress origin (egress IP), confirmed by the
        bank 2026-10-08 — the flag alone is the gate. ap_number stays optional:
        when present it is sent as the X-KoreNet-AP-Number header only."""
        return self.trusted_topology

    @property
    def transport_configured(self) -> bool:
        """Either transport path satisfies FNB; neither means fail closed."""
        return self.transport_certificate_configured or self.trusted_topology_configured

    @property
    def ready(self) -> bool:
        return not self.unmet_requirements()

    def unmet_requirements(self) -> list[str]:
        """Human-readable gaps, for /readyz and refusal responses. No secret values."""
        gaps: list[str] = []
        if not self.transport_configured:
            gaps.append(
                "transport authentication not provisioned: supply the FNB-issued "
                "client certificate as base64 PKCS#12 (FNB-TRANSPORT-CERT-PFX with "
                "FNB-TRANSPORT-CERT-PASSWORD), or set FNB_TRUSTED_TOPOLOGY=true "
                "(egress origin must be FNB-allowlisted)"
            )
        if not self.oauth_credentials_present:
            gaps.append("OAuth client credentials not provisioned (FNB_CLIENT_ID/FNB_CLIENT_SECRET)")
        return gaps

    def advisories(self) -> list[str]:
        """Reported on /readyz but never blocking. These are open questions, not faults."""
        notes: list[str] = []
        if self.points_at_issued_gateway:
            notes.append(
                f"routing via {ISSUED_GATEWAY_HOST}, the gateway FNB issued. No payment has "
                "ever succeeded through it: every instruction submitted was refused AG01 "
                "TRANSACTION FORBIDDEN, and the FNB-CLIENT-* credentials are byte-identical "
                "to the fnb-qa-* ones. Confirm with FNB that this profile is entitled to "
                "execute payments before relying on this rail to move money."
            )
        return notes


def _truthy(value: str) -> bool:
    return value.lower() in {"1", "true", "yes", "on"}


def load_config() -> FnbEdgeConfig:
    """Load from the environment. Missing secrets yield empty values so the
    service still starts and serves /health, but /readyz is 503 and every proxy
    call is refused until credentials are projected."""
    return FnbEdgeConfig(
        client_id=_env("FNB_CLIENT_ID", "FnbApi__ClientId"),
        client_secret=_env("FNB_CLIENT_SECRET", "FnbApi__ClientSecret"),
        transport_cert_pfx_base64=_env(
            "FNB_TRANSPORT_CERT_PFX_BASE64",
            "FnbApi__TransportCertificatePfxBase64",
        ),
        transport_cert_password=_env(
            "FNB_TRANSPORT_CERT_PASSWORD",
            "FnbApi__TransportCertificatePassword",
        ),
        trusted_topology=_truthy(_env("FNB_TRUSTED_TOPOLOGY", "FnbApi__TrustedTopology")),
        ap_number=_env("KORENET_AP_NUMBER", "KORENET_ASN"),
        api_base=_env(
            "FNB_API_BASE", default="https://api.p.fnb.co.za/apigateway"
        ).rstrip("/"),
        auth_url=_env(
            "FNB_AUTH_URL",
            default="https://api.p.fnb.co.za/apigateway/oauth2/token/v2",
        ),
        timeout_s=float(_env("FNB_TIMEOUT_S", default="30")),
        execution_enabled=_truthy(_env("FNB_EDGE_EXECUTION_ENABLED")),
    )
