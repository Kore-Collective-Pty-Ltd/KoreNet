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

# services/fnb-qa-harness pins itself to this host and refuses to leave it. The edge is
# the production rail, so pointing it here means production credentials would be sent to
# the sandbox. As of 2026-09-17 the FNB-CLIENT-* Key Vault entries are byte-identical to
# the fnb-qa-* ones, which is exactly how that happens unnoticed.
QA_ONLY_HOST = "api.p.fnb.co.za"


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
    host_confirmed_production: bool = False

    @property
    def oauth_credentials_present(self) -> bool:
        return bool(self.client_id and self.client_secret)

    @property
    def points_at_qa_host(self) -> bool:
        hosts = {urlsplit(url).hostname for url in (self.api_base, self.auth_url) if url}
        return QA_ONLY_HOST in hosts

    @property
    def transport_certificate_configured(self) -> bool:
        return bool(self.transport_cert_pfx_base64)

    @property
    def trusted_topology_configured(self) -> bool:
        return self.trusted_topology and bool(self.ap_number)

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
                "FNB-TRANSPORT-CERT-PASSWORD), or set FNB_TRUSTED_TOPOLOGY=true with "
                "the KORENET_AP_NUMBER that FNB allowlisted"
            )
        if not self.oauth_credentials_present:
            gaps.append("OAuth client credentials not provisioned (FNB_CLIENT_ID/FNB_CLIENT_SECRET)")
        if self.points_at_qa_host and not self.host_confirmed_production:
            gaps.append(
                f"production rail is pointed at {QA_ONLY_HOST}, which is the QA gateway "
                "served by services/fnb-qa-harness. Supply the production host in "
                "FNB_API_BASE/FNB_AUTH_URL, or set FNB_HOST_CONFIRMED_PRODUCTION=true "
                "once FNB has confirmed in writing that this host serves production."
            )
        return gaps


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
        host_confirmed_production=_truthy(_env("FNB_HOST_CONFIRMED_PRODUCTION")),
    )
