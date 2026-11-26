#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Build complete welcome-pack ZIPs for every South African bank on KoreNet.

For each SA bank (commercial + SARB regulator) this script:

1. Scaffolds ``korenet_portal/packs_meta/<slug>/`` (OAuth, JWT, mTLS metadata).
2. Generates 4096-bit RSA mTLS client certificates under ``certificates/``.
3. Writes ``ONBOARDING_GUIDE.txt`` (portal, PASA rails, LICK, deal flow, tokens).
4. Generates ``WELCOME_LETTER.pdf`` and vault location guide PDF (ReportLab).
5. Collects NCD / balance-sheet PDFs from the repo when present.
6. Builds ``korenet_portal/packs/<slug>-welcome-pack-v7.7.12.zip``.

Run from repo root::

    python Scripts/build_sa_bank_welcome_packs_complete.py
    python Scripts/build_sa_bank_welcome_packs_complete.py --only absa fnb sarb
"""

from __future__ import annotations

import argparse
import importlib.util
import io
import secrets
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from build_welcome_packs import (  # noqa: E402
    OUTPUT_DIR,
    PACK_VERSION,
    PACKS_META_DIR,
    WELCOME_PACKS_ALIASES,
    build_one,
)

# ---------------------------------------------------------------------------
# Load generate_tenant_packs_meta helpers
# ---------------------------------------------------------------------------
_meta_path = REPO_ROOT / "Scripts" / "generate_tenant_packs_meta.py"
_spec = importlib.util.spec_from_file_location("generate_tenant_packs_meta", _meta_path)
_meta_mod = importlib.util.module_from_spec(_spec)
sys.modules["generate_tenant_packs_meta"] = _meta_mod
assert _spec.loader is not None
_spec.loader.exec_module(_meta_mod)

TenantSpec = _meta_mod.TenantSpec
_credentials_txt = _meta_mod._credentials_txt
_client_config_yaml = _meta_mod._client_config_yaml
_readme_md = _meta_mod._readme_md

# ---------------------------------------------------------------------------
# SA bank registry
# ---------------------------------------------------------------------------
_registry_path = REPO_ROOT / "korenet_infrastructure" / "sovereign" / "sa_bank_registry.py"
_reg_spec = importlib.util.spec_from_file_location("sa_bank_registry", _registry_path)
_reg_mod = importlib.util.module_from_spec(_reg_spec)
sys.modules["sa_bank_registry"] = _reg_mod
assert _reg_spec.loader is not None
_reg_spec.loader.exec_module(_reg_mod)

SA_BANKS = _reg_mod.SA_BANKS

BRANCH_CODES: dict[str, str] = {
    "fnb": "250655",
    "standardbank": "051001",
    "nedbank": "198765",
    "absa": "632005",
    "capitec": "470010",
    "capitec-business": "450105",
    "rmb": "261251",
    "investec": "580105",
    "sarb": "000045",
}

SARB_SPEC = TenantSpec(
    slug="sarb",
    name="South African Reserve Bank",
    type="Sovereign Regulator",
    subdomain="sarb.korenet.cloud",
    swift="RESBZAJJ",
    branch_code="000045",
    country="ZA",
    state="Gauteng",
    city="Pretoria",
    jurisdiction="SARB",
    regulatory_tier="TIER_0_SOVEREIGN",
    weekly_limit="unlimited",
    currency="ZAR",
    sentinel_tier="A",
    signatories=4,
    scopes=(
        "rails:read rails:write transfers:read transfers:write vault:read vault:write "
        "ledger:read sentinel:read kip:submit vault:admin ncd:issue compliance:read "
        "compliance:write nostro:read nostro:write"
    ),
    roles=("sovereign-regulator", "sarb-supervisor", "vault-administrator", "lick-authority"),
    permissions=(
        "rails.dispatch",
        "vault.admin",
        "ncd.issue",
        "compliance.submit_report",
        "nostro.reconcile",
    ),
)

VAULT_GUIDE_DIR = REPO_ROOT / "deployments" / "bank_vault_guides"
NCD_GLOB_PATTERNS = (
    "**/*{slug}*NCD*.pdf",
    "**/*{name}*NCD*.pdf",
    "**/*{slug}*ncd*.pdf",
    "**/ncd*{slug}*.pdf",
)


def _sa_bank_to_tenant(bank) -> TenantSpec:
    slug = bank.slug
    return TenantSpec(
        slug=slug,
        name=bank.bank_name,
        type="Commercial Bank",
        subdomain=f"{slug}.korenet.cloud",
        swift=bank.swift,
        branch_code=BRANCH_CODES.get(slug, "000000"),
        country="ZA",
        state="Gauteng",
        city="Johannesburg",
        jurisdiction="SARB",
        regulatory_tier="TIER_1_INSTITUTIONAL",
        weekly_limit=f"{bank.overdraft_limit_zar}.00",
        currency="ZAR",
        sentinel_tier="B",
        signatories=2,
        scopes=(
            "rails:read rails:write transfers:read transfers:write vault:read "
            "ledger:read sentinel:read kip:submit vault:write vault:pair "
            "transfers:bulk compliance:read nostro:read deals:read deals:write "
            "settlement:read settlement:write"
        ),
    )


def _portal_login_block(spec: TenantSpec) -> str:
    user = f"{spec.slug}-ops@korenet.cloud"
    sandbox = f"https://sandbox.{spec.subdomain}"
    return f"""
PORTAL LOGIN (@korenet.cloud)
-------------------------------
Username:     {user}
Password:     REDACTED_PROVIDED_AT_BUILD_FROM_KEY_VAULT
M365 SSO:     Sign in with your @korenet.cloud account (Entra ID)

Tenant hub:   https://tenant.korenet.cloud  (multi-tenant aggregator)
Your site:    https://{spec.subdomain}
Tenant API:   https://{spec.subdomain}/api
Academy:      https://academy.korenet.cloud
Sandbox:      {sandbox}
Proof of Reserves: https://{spec.subdomain}/proof-of-reserves
Settlements:  https://{spec.subdomain}/settlements
Vault console: https://{spec.subdomain}/vault  (after mTLS + OAuth pairing)
"""


def _enrich_credentials(spec: TenantSpec, txt: str) -> str:
    return txt + _portal_login_block(spec)


def _issue_mtls_certs(spec: TenantSpec, cert_dir: Path) -> None:
    """Generate self-signed CA + client cert for onboarding (dev/build pack)."""
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.x509.oid import NameOID
    except ImportError:
        print(f"[warn] cryptography not installed - skip mTLS for {spec.slug}", file=sys.stderr)
        return

    cert_dir.mkdir(parents=True, exist_ok=True)
    key = rsa.generate_private_key(public_exponent=65537, key_size=4096)
    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=4096)
    now = datetime.now(timezone.utc)
    end = now + timedelta(days=365)

    ca_name = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "ZA"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "KoreNet Issuing CA G1"),
            x509.NameAttribute(NameOID.COMMON_NAME, "KoreNet Issuing CA G1"),
        ]
    )
    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(ca_name)
        .issuer_name(ca_name)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(end)
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .sign(ca_key, hashes.SHA256())
    )

    subj = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, spec.country),
            x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, spec.state),
            x509.NameAttribute(NameOID.LOCALITY_NAME, spec.city),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "KoreNet Rails"),
            x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, spec.name),
            x509.NameAttribute(NameOID.COMMON_NAME, spec.subdomain),
            x509.NameAttribute(NameOID.EMAIL_ADDRESS, f"ops@{spec.subdomain}"),
        ]
    )
    client_cert = (
        x509.CertificateBuilder()
        .subject_name(subj)
        .issuer_name(ca_name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(end)
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName(spec.subdomain)]),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )

    def _pem(obj, typ) -> bytes:
        if typ == "key":
            return obj.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.TraditionalOpenSSL,
                serialization.NoEncryption(),
            )
        return obj.public_bytes(serialization.Encoding.PEM)

    slug = spec.slug
    (cert_dir / f"{slug}-client.key").write_bytes(_pem(key, "key"))
    (cert_dir / f"{slug}-client.crt").write_bytes(_pem(client_cert, "cert"))
    (cert_dir / "korenet-issuing-ca.crt").write_bytes(_pem(ca_cert, "cert"))
    pem = _pem(client_cert, "cert") + _pem(key, "key")
    (cert_dir / f"{slug}-client.pem").write_bytes(pem)
    fullchain = _pem(client_cert, "cert") + _pem(ca_cert, "cert")
    (cert_dir / f"{slug}-client.fullchain.pem").write_bytes(fullchain)

    try:
        from cryptography.hazmat.primitives.serialization import pkcs12

        pfx_pass = secrets.token_urlsafe(16).encode()
        pfx = pkcs12.serialize_key_and_certificates(
            name=spec.subdomain.encode(),
            key=key,
            cert=client_cert,
            cas=[ca_cert],
            encryption_algorithm=serialization.BestAvailableEncryption(pfx_pass),
        )
        (cert_dir / f"{slug}-client.pfx").write_bytes(pfx)
        (cert_dir / "PFX_PASSPHRASE.txt").write_text(
            f"PFX passphrase for {spec.subdomain}: {pfx_pass.decode()}\n",
            encoding="utf-8",
        )
    except Exception as exc:
        print(f"[warn] PFX generation failed for {spec.slug}: {exc}", file=sys.stderr)


def _onboarding_guide(spec: TenantSpec, vault_id: str = "") -> str:
    slug = spec.slug
    sub = spec.subdomain
    vault_line = vault_id or f"{spec.swift}_CORRIDOR"
    return f"""================================================================================
KORENET SOVEREIGN RAILS - COMPLETE ONBOARDING GUIDE
{spec.name} - {sub}
Kore Collective (Pty) Ltd - Reg 2020/118214/07 - {PACK_VERSION}
================================================================================

1. YOUR TENANT SITE
-------------------
  Hub (all tenants):  https://tenant.korenet.cloud
  Your branded site:  https://{sub}
  JSON API:           https://{sub}/api
  OAuth / tokens:     https://auth.korenet.cloud

  Sign in with your @korenet.cloud credentials (see CREDENTIALS.txt) or OAuth
  client_id + client_secret with mTLS client certificate.

2. POSTING FUNDS & CROSSING PASA RAILS (NODE DESK)
--------------------------------------------------
  a) Pair your nostro at https://{sub}/vault using the mTLS cert in certificates/.
  b) Initiate a sovereign transfer via API:
       POST https://{sub}/api/v1/transfers/initiate
       Headers: Authorization: Bearer <JWT>, mTLS client cert
  c) At the PASA node desk, reference your UETR and KoreId from the deal feed.
  d) Funds post to corridor vault {vault_line} - locate via the Vault Location Guide PDF.
  e) Settlement confirms on https://{sub}/settlements with drill-down to deal documents.

3. RAIL SETUP
-------------
  - Upload your institution cert + callback IPs at https://{sub}/intake
  - Configure PASA RTGS / SWIFT {spec.swift} endpoints in client_config.yaml
  - Enable Sentinel Tier-{spec.sentinel_tier} monitoring (automatic once paired)
  - Sandbox: https://sandbox.{sub} - test without production ledger impact

4. LICK (SOVEREIGN SIGNING)
---------------------------
  Every state-changing API call must carry LICK HMAC headers:
    X-Kore-LICK-Signature, X-Kore-LICK-Timestamp, X-Kore-LICK-Nonce
  Set KORE_LICK_HMAC_KEY from CREDENTIALS.txt / Key Vault.
  Audit events anchor to KoreChain; verify via https://{sub}/sentinel

5. DEAL PROCESS - CREDIT LINE, TOKENS AND SETTLEMENT
---------------------------------------------------
  1) KoreNet treasury issues a sovereign credit line deed (PDF in deal bundle).
  2) Beneficiary bank posts funds / receives UIL attestation.
  3) M1 tokens mint against settled underlying - visible on deal detail page.
  4) Settlement row appears at /settlements; drill into deal for:
       - Nostro / ledger / credit line / token recon
       - Bank-issued and KoreNet-issued PDFs
       - Audit trail with UETR references
  5) Bank ops buttons: resend credit line, resend tokens, reprint documents,
     close deal (with reason), chat with treasury ops.

6. TOKEN OVERVIEW
-----------------
  M1 tokens represent spendable claims on settled underlying assets on KoreNet
  rails. Redeem via deal detail -> Redeem M1 for Asset. Tokens are LICK-signed,
  KoreChain-anchored, and reconciled against nostro + ledger positions.

7. ACADEMY AND SANDBOX
--------------------
  Training: https://academy.korenet.cloud (use same @korenet.cloud login)
  Sandbox rails: https://sandbox.{sub}

8. SUPPORT
----------
  Ops: rails-onboarding@korenet.cloud - +27 (0)10 590 7717
  Treasury desk: treasury@korenet.cloud
  Compliance: compliance@korenet.cloud
================================================================================
"""


def _render_welcome_pdf(spec: TenantSpec, out_path: Path) -> None:
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    except ImportError:
        print(f"[warn] reportlab not installed - skip PDF for {spec.slug}", file=sys.stderr)
        return

    out_path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("KORENET SOVEREIGN RAILS", styles["Title"]),
        Paragraph(f"Welcome Pack - {spec.name}", styles["Heading2"]),
        Spacer(1, 12),
        Paragraph(
            f"Tenant site: <b>https://{spec.subdomain}</b><br/>"
            f"Portal hub: https://tenant.korenet.cloud<br/>"
            f"API: https://{spec.subdomain}/api<br/>"
            f"SWIFT: {spec.swift} - Jurisdiction: {spec.jurisdiction}",
            styles["Normal"],
        ),
        Spacer(1, 12),
        Paragraph(
            "This pack contains OAuth client credentials, JWT bearer material, "
            "4096-bit mTLS client certificates, NCD / balance-sheet documents, "
            "vault location guide, and step-by-step instructions for PASA rails, "
            "LICK signing, deal settlement, and token operations.",
            styles["Normal"],
        ),
        Spacer(1, 12),
        Paragraph(
            "Sign in with your @korenet.cloud account or OAuth client_credentials + mTLS. "
            "See ONBOARDING_GUIDE.txt and CREDENTIALS.txt for full detail.",
            styles["Normal"],
        ),
        Spacer(1, 24),
        Paragraph(
            "- KoreNet Rails Onboarding - Kore Collective (Pty) Ltd - 2020/118214/07",
            styles["Italic"],
        ),
    ]
    SimpleDocTemplate(str(out_path), pagesize=A4).build(story)


def _find_ncd_pdfs(spec: TenantSpec) -> list[Path]:
    found: list[Path] = []
    name_slug = spec.name.replace(" ", "_").replace(",", "")
    for pattern in NCD_GLOB_PATTERNS:
        for p in REPO_ROOT.glob(pattern.format(slug=spec.slug, name=name_slug)):
            if p.is_file() and p.suffix.lower() == ".pdf":
                found.append(p)
    # Also match welcome-packs/<slug>/documents
    wp = REPO_ROOT / "welcome-packs" / spec.slug / "documents"
    alias = WELCOME_PACKS_ALIASES.get(spec.slug)
    if alias:
        wp = wp if wp.is_dir() else REPO_ROOT / "welcome-packs" / alias / "documents"
    if wp.is_dir():
        found.extend(wp.rglob("*.pdf"))
    return sorted(set(found))


def _ensure_vault_guide(spec: TenantSpec, *, generate: bool = False) -> Optional[Path]:
    slug = spec.slug
    candidates = [
        VAULT_GUIDE_DIR / f"{slug}_KoreNet_Vault_Location_Guide.pdf",
        VAULT_GUIDE_DIR / f"{slug.replace('standardbank', 'standard-bank')}_KoreNet_Vault_Location_Guide.pdf",
    ]
    for c in candidates:
        if c.is_file():
            return c
    if not generate:
        return None
    try:
        import subprocess

        subprocess.run(
            [sys.executable, str(REPO_ROOT / "Scripts" / "generate_bank_vault_location_guides.py"), "--only", slug],
            cwd=str(REPO_ROOT),
            check=False,
            capture_output=True,
        )
    except Exception:
        pass
    for c in candidates:
        if c.is_file():
            return c
    return None


def provision_tenant(spec: TenantSpec, *, vault_id: str = "", skip_existing_creds: bool = True) -> Path:
    outdir = PACKS_META_DIR / spec.slug
    outdir.mkdir(parents=True, exist_ok=True)
    cred_path = outdir / "CREDENTIALS.txt"
    if not skip_existing_creds or not cred_path.is_file():
        cred_path.write_text(_enrich_credentials(spec, _credentials_txt(spec)), encoding="utf-8")
    else:
        existing = cred_path.read_text(encoding="utf-8")
        if "@korenet.cloud" not in existing:
            cred_path.write_text(existing + _portal_login_block(spec), encoding="utf-8")
    (outdir / "client_config.yaml").write_text(_client_config_yaml(spec), encoding="utf-8")
    (outdir / "README.md").write_text(_readme_md(spec), encoding="utf-8")
    (outdir / "ONBOARDING_GUIDE.txt").write_text(_onboarding_guide(spec, vault_id), encoding="utf-8")
    _issue_mtls_certs(spec, outdir / "certificates")
    _render_welcome_pdf(spec, outdir / "WELCOME_LETTER.pdf")
    vg = _ensure_vault_guide(spec)
    if vg:
        (outdir / "documents").mkdir(exist_ok=True)
        dest = outdir / "documents" / vg.name
        if not dest.exists():
            dest.write_bytes(vg.read_bytes())
    ncd_dir = outdir / "documents" / "ncd"
    ncd_dir.mkdir(parents=True, exist_ok=True)
    for pdf in _find_ncd_pdfs(spec):
        dest = ncd_dir / pdf.name
        if not dest.exists():
            dest.write_bytes(pdf.read_bytes())
    print(f"[ok] provisioned packs_meta/{spec.slug}/")
    return outdir


def _all_sa_specs() -> list[tuple[TenantSpec, str]]:
    specs: list[tuple[TenantSpec, str]] = [(SARB_SPEC, "RESBZAJJ_CORRIDOR")]
    for bank in SA_BANKS:
        specs.append((_sa_bank_to_tenant(bank), bank.vault_id))
    return specs


def _institution_to_tenant(inst) -> TenantSpec:
    return TenantSpec(
        slug=inst.slug,
        name=inst.name,
        type=inst.institution_type,
        subdomain=f"{inst.slug}.korenet.cloud",
        swift=inst.swift,
        branch_code=inst.branch_code,
        country=inst.country,
        state=inst.city,
        city=inst.city,
        jurisdiction=inst.jurisdiction,
        regulatory_tier="TIER_1_INSTITUTIONAL",
        weekly_limit=inst.weekly_limit,
        currency=inst.currency,
        sentinel_tier=inst.sentinel_tier,
        signatories=inst.signatories,
    )


def _load_registry_specs(getter_name: str) -> list[tuple[TenantSpec, str]]:
    gi_path = REPO_ROOT / "korenet_infrastructure" / "sovereign" / "global_institution_registry.py"
    gi_spec = importlib.util.spec_from_file_location(f"global_institution_registry_{getter_name}", gi_path)
    gi_mod = importlib.util.module_from_spec(gi_spec)
    sys.modules[f"global_institution_registry_{getter_name}"] = gi_mod
    assert gi_spec.loader is not None
    gi_spec.loader.exec_module(gi_mod)
    getter = getattr(gi_mod, getter_name)
    return [(_institution_to_tenant(i), i.vault_id) for i in getter()]


def _all_global_specs() -> list[tuple[TenantSpec, str]]:
    return _load_registry_specs("global_institutions")


def _all_uganda_specs() -> list[tuple[TenantSpec, str]]:
    return _load_registry_specs("uganda_institutions")


def _all_namibia_specs() -> list[tuple[TenantSpec, str]]:
    return _load_registry_specs("namibia_institutions")


def _all_botswana_specs() -> list[tuple[TenantSpec, str]]:
    return _load_registry_specs("botswana_institutions")


def _all_kenya_specs() -> list[tuple[TenantSpec, str]]:
    return _load_registry_specs("kenya_institutions")


def _all_drc_specs() -> list[tuple[TenantSpec, str]]:
    return _load_registry_specs("drc_institutions")


def _collect_specs(scope: str) -> list[tuple[TenantSpec, str]]:
    scope_loaders = {
        "sa": _all_sa_specs,
        "global": _all_global_specs,
        "uganda": _all_uganda_specs,
        "namibia": _all_namibia_specs,
        "botswana": _all_botswana_specs,
        "kenya": _all_kenya_specs,
        "drc": _all_drc_specs,
    }
    if scope in scope_loaders:
        return scope_loaders[scope]()
    merged: dict[str, tuple[TenantSpec, str]] = {}
    for loader in scope_loaders.values():
        for spec, vault in loader():
            merged[spec.slug] = (spec, vault)
    return list(merged.values())


def main() -> int:
    parser = argparse.ArgumentParser(description="Build complete tenant welcome packs")
    parser.add_argument(
        "--scope",
        choices=("sa", "global", "uganda", "namibia", "botswana", "kenya", "drc", "all"),
        default="sa",
        help="Institution set to build (default: sa)",
    )
    parser.add_argument("--only", nargs="*", help="Limit to slug(s)")
    parser.add_argument("--skip-zip", action="store_true", help="Provision metadata only")
    args = parser.parse_args()
    only = set(args.only or [])
    specs = _collect_specs(args.scope)
    if only:
        specs = [(s, v) for s, v in specs if s.slug in only]
    print(f"Provisioning {len(specs)} tenant packs (scope={args.scope})...")
    for spec, vault_id in specs:
        provision_tenant(spec, vault_id=vault_id)
    if args.skip_zip:
        return 0
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    built = 0
    for spec, _ in specs:
        if build_one(spec.slug, OUTPUT_DIR, country_iso=spec.country):
            built += 1
    print(f"Built {built}/{len(specs)} ZIP packs -> {OUTPUT_DIR}")
    return 0 if built == len(specs) else 1


if __name__ == "__main__":
    raise SystemExit(main())
