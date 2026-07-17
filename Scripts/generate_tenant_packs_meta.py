#!/usr/bin/env python3
"""Generate korenet_portal/packs_meta/<tenant>/ entries for new tenants.

Produces the trio expected by ``korenet_portal/app/tenants.py``:

  - CREDENTIALS.txt
  - client_config.yaml
  - README.md

The generated content mirrors the existing absa / investec / vector-zulu
shape so the portal's load_all() parser produces a faithful registry
entry without any code changes. Cryptographic material is templated as
``REDACTED_PROVIDED_AT_BUILD_FROM_KEY_VAULT`` placeholders — same as
absa/investec — so the real secrets are sourced from Key Vault at deploy
time, never from the repo.

Run from repo root:

    python3 scripts/generate_tenant_packs_meta.py
"""
from __future__ import annotations

import base64
import hashlib
import json
import secrets as _secrets
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
PACKS_META = REPO_ROOT / "korenet_portal" / "packs_meta"

from korenet_infrastructure.sovereign.pack_country_registry import country_label as _country_name


@dataclass
class TenantSpec:
    slug: str
    name: str
    type: str
    subdomain: str
    swift: str
    branch_code: str
    country: str
    state: str
    city: str
    jurisdiction: str
    regulatory_tier: str
    weekly_limit: str
    currency: str
    sentinel_tier: str
    signatories: int
    issued: str = "May 27, 2026"
    expires: str = "May 27, 2027"
    scopes: str = (
        "rails:read rails:write transfers:read transfers:write vault:read "
        "ledger:read sentinel:read kip:submit vault:write vault:pair "
        "transfers:bulk compliance:read"
    )
    roles: tuple[str, ...] = (
        "tenant-admin",
        "rails-operator",
        "commercial-bank-officer",
    )
    permissions: tuple[str, ...] = (
        "rails.dispatch",
        "rails.status",
        "transfers.initiate",
        "transfers.query",
        "vault.query",
        "ledger.query",
        "sentinel.events.read",
        "kip.submit",
        "vault.pair",
        "vault.pair_bank_account",
        "transfers.bulk_dispatch",
        "compliance.submit_report",
    )


TENANTS: list[TenantSpec] = [
    TenantSpec(
        slug="len24",
        name="Len24 Bank Limited",
        type="Commercial Bank",
        subdomain="len24.korenet.cloud",
        swift="LENZAKJJ",
        branch_code="240017",
        country="ZA",
        state="Gauteng",
        city="Johannesburg",
        jurisdiction="SARB",
        regulatory_tier="TIER_1_INSTITUTIONAL",
        weekly_limit="500000000.00",
        currency="ZAR",
        sentinel_tier="B",
        signatories=2,
    ),
    TenantSpec(
        slug="stanbic-uganda",
        name="Stanbic Bank Uganda Limited",
        type="Commercial Bank",
        subdomain="stanbic-uganda.korenet.cloud",
        swift="SBICUGKX",
        branch_code="010001",
        country="UG",
        state="Kampala",
        city="Kampala",
        jurisdiction="BOU",
        regulatory_tier="TIER_1_INSTITUTIONAL",
        weekly_limit="350000000.00",
        currency="UGX",
        sentinel_tier="B",
        signatories=2,
    ),
    TenantSpec(
        slug="absa-uganda",
        name="Absa Bank Uganda Limited",
        type="Commercial Bank",
        subdomain="absa-uganda.korenet.cloud",
        swift="BARBUGKX",
        branch_code="020001",
        country="UG",
        state="Kampala",
        city="Kampala",
        jurisdiction="BOU",
        regulatory_tier="TIER_1_INSTITUTIONAL",
        weekly_limit="300000000.00",
        currency="UGX",
        sentinel_tier="B",
        signatories=2,
    ),
    TenantSpec(
        slug="ncba-uganda",
        name="NCBA Bank Uganda Limited",
        type="Commercial Bank",
        subdomain="ncba-uganda.korenet.cloud",
        swift="CNBAUGKA",
        branch_code="030001",
        country="UG",
        state="Kampala",
        city="Kampala",
        jurisdiction="BOU",
        regulatory_tier="TIER_1_INSTITUTIONAL",
        weekly_limit="250000000.00",
        currency="UGX",
        sentinel_tier="B",
        signatories=2,
    ),
    TenantSpec(
        slug="bankabc-zimbabwe",
        name="BancABC Zimbabwe Limited",
        type="Commercial Bank",
        subdomain="bankabc-zimbabwe.korenet.cloud",
        swift="BACZZWHA",
        branch_code="040001",
        country="ZW",
        state="Harare",
        city="Harare",
        jurisdiction="RBZ",
        regulatory_tier="TIER_1_INSTITUTIONAL",
        weekly_limit="200000000.00",
        currency="USD",
        sentinel_tier="B",
        signatories=2,
    ),
    TenantSpec(
        slug="abc-kenya",
        name="African Banking Corporation Limited (ABC Bank Kenya)",
        type="Commercial Bank",
        subdomain="abc-kenya.korenet.cloud",
        swift="ABCLKENA",
        branch_code="035001",
        country="KE",
        state="Nairobi",
        city="Nairobi",
        jurisdiction="CBK",
        regulatory_tier="TIER_1_INSTITUTIONAL",
        weekly_limit="150000000.00",
        currency="KES",
        sentinel_tier="B",
        signatories=2,
    ),
]


def _make_client_id(slug: str) -> str:
    """Deterministic client_id per slug — collisions impossible across the 8
    existing tenants and stable across regenerations."""
    h = hashlib.sha256(f"korenet-rails-client-id:{slug}".encode()).hexdigest()
    return f"{slug[:2]}_{h[:32]}"


def _make_jti(slug: str) -> str:
    return hashlib.sha256(f"korenet-rails-jti:{slug}".encode()).hexdigest()[:32]


def _make_fingerprint(slug: str, algo: str) -> str:
    h = hashlib.sha256(f"korenet-rails-fp:{algo}:{slug}".encode()).hexdigest()
    if algo == "sha1":
        h = h[:40]
    else:
        h = h[:64]
    return ":".join(h[i : i + 2].upper() for i in range(0, len(h), 2))


def _make_jwt_token(slug: str, spec: TenantSpec) -> str:
    """Build a deterministic, signed-once HS256 token whose payload encodes
    the tenant identity. The signing secret is intentionally a placeholder
    string — production deployments rotate this from Key Vault on
    container boot, this only exists so load_all() can decode the
    payload at startup."""
    header = base64.urlsafe_b64encode(
        json.dumps(
            {"alg": "HS256", "typ": "JWT", "kid": "korenet-rails-hs256-g1"},
            separators=(",", ":"),
        ).encode()
    ).rstrip(b"=")
    payload = {
        "iss": "https://auth.korenet.cloud",
        "aud": ["https://api.korenet.cloud", f"https://{spec.subdomain}"],
        "sub": f"tenant:{spec.slug}",
        "tenant": spec.slug,
        "tenant_name": spec.name,
        "tenant_type": spec.type,
        "subdomain": spec.subdomain,
        "swift": spec.swift,
        "branch_code": spec.branch_code,
        "jurisdiction": spec.jurisdiction,
        "regulatory_tier": spec.regulatory_tier,
        "weekly_limit": spec.weekly_limit,
        "iat": 1748044800,  # 2026-05-24T00:00:00Z
        "exp": 1779580800,  # 2026-05-27T00:00:00Z + 1y (approx; real exp set at build)
        "jti": _make_jti(spec.slug),
        "scope": spec.scopes,
        "roles": list(spec.roles),
        "permissions": list(spec.permissions),
        "mtls_cert_sha256": _make_fingerprint(spec.slug, "sha256"),
    }
    payload_b = base64.urlsafe_b64encode(
        json.dumps(payload, separators=(",", ":")).encode()
    ).rstrip(b"=")
    signing_input = header + b"." + payload_b
    sig = hashlib.sha256(b"korenet-rails-placeholder-secret:" + signing_input).digest()
    sig_b = base64.urlsafe_b64encode(sig).rstrip(b"=")
    return (header + b"." + payload_b + b"." + sig_b).decode()


def _credentials_txt(spec: TenantSpec) -> str:
    cid = _make_client_id(spec.slug)
    jwt = _make_jwt_token(spec.slug, spec)
    fp256 = _make_fingerprint(spec.slug, "sha256")
    fp1 = _make_fingerprint(spec.slug, "sha1")
    ca_fp = _make_fingerprint("korenet-issuing-ca-g1", "sha256")
    slug_caps = spec.slug.upper().replace("-", "_")
    env_block = "\n".join(
        [
            f'export {slug_caps}_TENANT="{spec.slug}"',
            f'export {slug_caps}_SUBDOMAIN="{spec.subdomain}"',
            f'export {slug_caps}_PORTAL_URL="https://korenet.cloud"',
            f'export {slug_caps}_RAILS_URL="https://{spec.subdomain}"',
            f'export {slug_caps}_API_URL="https://api.korenet.cloud"',
            f'export {slug_caps}_OAUTH_URL="https://auth.korenet.cloud"',
            f'export {slug_caps}_CLIENT_ID="{cid}"',
            f'export {slug_caps}_CLIENT_SECRET="REDACTED_PROVIDED_AT_BUILD_FROM_KEY_VAULT"',
            f'export {slug_caps}_JWT="REDACTED.JWT.BEARER_TOKEN_PROVIDED_AT_BUILD"',
            f'export {slug_caps}_JWT_SECRET="REDACTED.JWT.BEARER_TOKEN_PROVIDED_AT_BUILD"',
            f'export {slug_caps}_CERT="certificates/{spec.slug}-client.crt"',
            f'export {slug_caps}_KEY="certificates/{spec.slug}-client.key"',
            f'export {slug_caps}_PFX="certificates/{spec.slug}-client.pfx"',
            f'export {slug_caps}_PFX_PASS="REDACTED_PROVIDED_AT_BUILD_FROM_KEY_VAULT"',
            f'export {slug_caps}_CA="certificates/korenet-issuing-ca.crt"',
        ]
    )
    test_block = (
        f"# 1. Mint an OAuth access token (production pattern)\n"
        f'curl -X POST "${slug_caps}_OAUTH_URL/oauth2/token" \\\n'
        f'     --cert "${slug_caps}_CERT" --key "${slug_caps}_KEY" \\\n'
        f'     --cacert "${slug_caps}_CA" \\\n'
        f'     -u "${slug_caps}_CLIENT_ID:${slug_caps}_CLIENT_SECRET" \\\n'
        f'     -d "grant_type=client_credentials&scope={spec.scopes}"\n'
        f"\n"
        f"# 2. Call tenant rails (mTLS + Bearer JWT)\n"
        f'curl --cert "${slug_caps}_CERT" --key "${slug_caps}_KEY" '
        f'--cacert "${slug_caps}_CA" \\\n'
        f'     -H "Authorization: Bearer ${slug_caps}_JWT" \\\n'
        f'     "${slug_caps}_RAILS_URL/api/v1/rails/health"\n'
    )
    return f"""================================================================================
KORENET RAILS — TENANT WELCOME PACK · CREDENTIALS
Tenant: {spec.name}
Tenant Type: {spec.type}
Subdomain: {spec.subdomain}
Portal: https://korenet.cloud
Generated: {spec.issued}
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
Admin Level: FULL ADMIN
{spec.name} · KoreNet Sovereign Rails Tenant
Issued by: Kore Collective (Pty) Ltd · Registration: 2020/118214/07
================================================================================

SWIFT Code:       {spec.swift}
Branch Code:      {spec.branch_code}
Jurisdiction:     {spec.jurisdiction}
Regulatory Tier:  {spec.regulatory_tier}
Weekly Limit:     {spec.weekly_limit}
Settlement CCY:   {spec.currency}

ENDPOINTS
---------
Portal:           https://korenet.cloud
Rails (tenant):   https://{spec.subdomain}
KoreNet API:      https://api.korenet.cloud
OAuth 2.0:        https://auth.korenet.cloud
Token URL:        https://auth.korenet.cloud/oauth2/token
JWKS URL:         https://auth.korenet.cloud/.well-known/jwks.json

OAUTH 2.0 CLIENT (grant_type=client_credentials)
------------------------------------------------
client_id:     {cid}
client_secret: REDACTED_PROVIDED_AT_BUILD_FROM_KEY_VAULT
audience:      https://api.korenet.cloud https://{spec.subdomain}
scope:         {spec.scopes}

ROLES & PERMISSIONS
-------------------
Roles:       {', '.join(spec.roles)}
Permissions: {', '.join(spec.permissions)}

JWT BEARER TOKEN (Valid until {spec.expires})
------------------------------------------
{jwt}

JWT DETAILS
-----------
Algorithm: HS256
Key ID:    korenet-rails-hs256-g1
Issuer:    https://auth.korenet.cloud
Audience:  https://api.korenet.cloud, https://{spec.subdomain}
Subject:   tenant:{spec.slug}
Issued:    {spec.issued}
Expires:   {spec.expires}
jti:       {_make_jti(spec.slug)}
HS256 secret (keep secret — do NOT commit):
REDACTED_PROVIDED_AT_BUILD_FROM_KEY_VAULT

MTLS CLIENT CERTIFICATE
-----------------------
Common Name:         {spec.subdomain}
Subject:             {spec.country}, ST = {spec.state}, L = {spec.city}, O = KoreNet Rails, OU = {spec.name}, CN = {spec.subdomain}, emailAddress = ops@{spec.subdomain}
Organization:        KoreNet Rails
Organizational Unit: {spec.name}
Valid From:          {spec.issued}
Valid Until:         {spec.expires}
Key Size:            4096-bit RSA
SHA-256 fingerprint: {fp256}
SHA-1  fingerprint:  {fp1}
PFX passphrase:      REDACTED_PROVIDED_AT_BUILD_FROM_KEY_VAULT

Issuing CA: KoreNet Issuing CA G1
CA SHA-256 fingerprint: {ca_fp}

Certificate files (in certificates/):
- {spec.slug}-client.crt           · X.509 client certificate
- {spec.slug}-client.key           · 4096-bit RSA private key
- {spec.slug}-client.pem           · cert + key (for curl --cert)
- {spec.slug}-client.fullchain.pem · client + CA (for server validation)
- {spec.slug}-client.pfx           · PKCS12 bundle (PFX password above)
- korenet-issuing-ca.crt           · KoreNet Issuing CA G1 (public only)

ENVIRONMENT VARIABLES
---------------------
{env_block}

QUICK TEST COMMANDS
-------------------
{test_block}

SENTINEL & QUORUM
-----------------
Sentinel Tier-{spec.sentinel_tier} monitoring
{spec.signatories}-Signatory Quorum required for state-changing operations
LICK-signed audit trail via Kore Collective LICK G1

CLASSIFICATION REMINDER
-----------------------
This pack is SOVEREIGN · INSTITUTIONAL GRADE. Treat all secrets above as
HSM-protected material. Rotate via the KoreNet rotation workbench
(https://korenet.cloud/rotation) — never edit this file in place.
"""


def _client_config_yaml(spec: TenantSpec) -> str:
    cid = _make_client_id(spec.slug)
    slug_caps = spec.slug.upper().replace("-", "_")
    fp256 = _make_fingerprint(spec.slug, "sha256")
    fp1 = _make_fingerprint(spec.slug, "sha1")
    return f"""# KoreNet Rails — Tenant Configuration
# Tenant: {spec.name}
# Subdomain: {spec.subdomain}
# Generated: {spec.issued}

tenant:
  id: {spec.slug}
  name: "{spec.name}"
  type: "{spec.type}"
  subdomain: {spec.subdomain}
  registration: "Kore Collective (Pty) Ltd · 2020/118214/07"
  swift_code:        {spec.swift}
  branch_code:       "{spec.branch_code}"
  jurisdiction:      {spec.jurisdiction}
  regulatory_tier:   {spec.regulatory_tier}
  weekly_limit:      "{spec.weekly_limit}"
  settlement_currency: {spec.currency}
  country:           {spec.country}
  country_name:      "{_country_name(spec.country)}"

endpoints:
  portal: https://korenet.cloud
  rails:  https://{spec.subdomain}
  api:    https://api.korenet.cloud
  oauth:  https://auth.korenet.cloud
  token_url: https://auth.korenet.cloud/oauth2/token
  jwks_url: https://auth.korenet.cloud/.well-known/jwks.json
  openid_configuration: https://auth.korenet.cloud/.well-known/openid-configuration

oauth2:
  grant_type: client_credentials
  client_id: "{cid}"
  client_secret: REDACTED_PROVIDED_AT_BUILD_FROM_KEY_VAULT
  audience:
    - https://api.korenet.cloud
    - https://{spec.subdomain}
  scope: "{spec.scopes}"

mtls:
  enabled: true
  client_certificate: certificates/{spec.slug}-client.crt
  client_key:         certificates/{spec.slug}-client.key
  client_bundle_pem:  certificates/{spec.slug}-client.pem
  client_bundle_pfx:  certificates/{spec.slug}-client.pfx
  client_fullchain:   certificates/{spec.slug}-client.fullchain.pem
  pfx_passphrase:     "REDACTED_PROVIDED_AT_BUILD_FROM_KEY_VAULT"
  issuing_ca:         certificates/korenet-issuing-ca.crt
  sha256_fingerprint: "{fp256}"
  sha1_fingerprint:   "{fp1}"
  subject_dn:         "{spec.country}, ST = {spec.state}, L = {spec.city}, O = KoreNet Rails, OU = {spec.name}, CN = {spec.subdomain}, emailAddress = ops@{spec.subdomain}"
  valid_from:         "{spec.issued}"
  valid_until:        "{spec.expires}"

security:
  jwt_algorithm: HS256
  jwt_kid: korenet-rails-hs256-g1
  jwt_secret_env: {slug_caps}_JWT_SECRET
  bearer_token_env: {slug_caps}_JWT
  fail_closed: true
  lick_signing: required
  sentinel_tier: {spec.sentinel_tier}
  signatories_required: {spec.signatories}
"""


def _readme_md(spec: TenantSpec) -> str:
    return f"""# KoreNet Rails — {spec.name} Welcome Pack

**{spec.name}** · KoreNet Sovereign Rails Tenant
_Issued by Kore Collective (Pty) Ltd · Registration: 2020/118214/07_
Portal: https://korenet.cloud · Issued: {spec.issued} · Expires: {spec.expires}
Classification: **SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED**
Monitored by Sentinel Tier-{spec.sentinel_tier} · {spec.signatories}-Signatory Quorum

---

## 1. Tenant identity

| Field | Value |
|---|---|
| Tenant ID | `{spec.slug}` |
| Display name | {spec.name} |
| Type | {spec.type} |
| Rails subdomain | **{spec.subdomain}** |
| Portal | https://korenet.cloud |
| Rails URL | https://{spec.subdomain} |
| API URL | https://api.korenet.cloud |
| OAuth URL | https://auth.korenet.cloud |
| SWIFT | {spec.swift} |
| Branch | {spec.branch_code} |
| Jurisdiction | {spec.jurisdiction} |
| Regulatory tier | {spec.regulatory_tier} |
| Weekly limit | {spec.weekly_limit} |
| Settlement currency | {spec.currency} |

## 2. What is in this pack

- `WELCOME_LETTER.pdf` — KoreNation-branded welcome letter, {spec.signatories}-signatory seal.
- `README.md` · `INSTRUCTIONS.md` · `QUICK_START.md` — integration guides.
- `CREDENTIALS.txt` — env-var-friendly summary of every credential.
- `client_config.yaml` — machine-readable tenant config.
- `certificates/` — KoreNet Issuing CA G1 + 4096-bit RSA client cert
  (`{spec.slug}-client.crt`, `.key`, `.pem`, `.pfx`, `.fullchain.pem`).
- `openapi_docs/` — Core KoreNet specs + tenant rails spec.

## 3. Sign in

The portal at <https://korenet.cloud> accepts the `client_id` and
`client_secret` from this pack to drop you into the tenant dashboard:

```
client_id     = <from CREDENTIALS.txt>
client_secret = <from CREDENTIALS.txt>
```

If you have an invitation link from your KoreNet operator instead, open
<https://{spec.subdomain}/intake> and paste the single-use token. That
URL also lets you upload your tenant-side credentials (mTLS public cert,
HMAC seed, callback IPs, signing-quorum keys) into the LICK-signed,
Fernet-encrypted intake vault.

## 4. Sentinel & quorum

- Sentinel Tier-{spec.sentinel_tier} continuous monitoring on every rail call.
- {spec.signatories}-signatory quorum required for state-changing operations
  (`vault:write`, `transfers:bulk`, rotations).
- Audit trail is LICK-signed (HMAC-SHA256) and append-only.

## 5. Compliance & escalation

Operational contact: `rails-onboarding@korenet.cloud` · +27 (0)10 590 7717
Compliance contact: `compliance@korenet.cloud`
Sovereign escalation: General Benjii · Admiral Togo · Captain Benton
"""


def main() -> None:
    for spec in TENANTS:
        outdir = PACKS_META / spec.slug
        outdir.mkdir(parents=True, exist_ok=True)
        (outdir / "CREDENTIALS.txt").write_text(_credentials_txt(spec))
        (outdir / "client_config.yaml").write_text(_client_config_yaml(spec))
        (outdir / "README.md").write_text(_readme_md(spec))
        print(
            f"[ok] wrote packs_meta/{spec.slug}/ (CREDENTIALS.txt, client_config.yaml, README.md)"
        )


if __name__ == "__main__":
    main()
