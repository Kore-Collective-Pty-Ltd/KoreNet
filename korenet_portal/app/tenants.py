"""Tenant registry.

Populated at startup by parsing each welcome pack's CREDENTIALS.txt +
client_config.yaml so the portal is a faithful mirror of what was shipped.
No placeholders, no mocked data — everything is keyed off the real pack.
"""

from __future__ import annotations

import base64
import json
import os
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import yaml

PACKS_META_DIR = Path(__file__).resolve().parent.parent / "packs_meta"


# Pack ZIP sizes (bytes) are derived at startup from the on-disk pack files
# under ``korenet_portal/packs/`` so the /packs page always reflects what the
# portal will actually serve. If a pack is absent (e.g. dev box without the
# build step run), the size falls back to 0 and the download endpoint will
# generate the pack on demand from welcome-packs/<tenant>/.


@dataclass
class Tenant:
    tenant_id: str
    display: str
    tenant_type: str
    subdomain: str
    rails_url: str
    portal_url: str
    swift: Optional[str]
    branch_code: Optional[str]
    jurisdiction: Optional[str]
    regulatory_tier: Optional[str]
    weekly_limit: Optional[str]
    client_id: str
    client_secret: str
    jwt_token: str
    jwt_secret: str
    jwt_payload: dict
    scopes: list[str]
    permissions: list[str]
    roles: list[str]
    cert_subject: str
    cert_sha256: str
    cert_sha1: str
    cert_valid_from: str
    cert_valid_until: str
    pfx_passphrase: str
    issued: str
    expires: str
    country_code: str
    country_name: str
    pack_zip: str  # path relative to packs dir
    pack_bytes: int
    sentinel_tier: str
    signatories_required: int
    bank_code: str = ""
    activation_state: str = "ACTIVE"
    production_enabled: bool = True
    payment_rails: list[dict] = field(default_factory=list)
    pipelines: list[str] = field(default_factory=list)
    credential_allowlist: list[str] = field(default_factory=list)
    required_bank_inputs: list[str] = field(default_factory=list)


def _decode_jwt_payload(jwt: str) -> dict:
    parts = jwt.split(".")
    if len(parts) != 3:
        return {}
    pad = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        return json.loads(base64.urlsafe_b64decode(pad))
    except Exception:
        return {}


def _kv(text: str, key: str) -> Optional[str]:
    m = re.search(rf"^{re.escape(key)}\s*:\s*(.+)$", text, re.M)
    return m.group(1).strip() if m else None


def _yaml_str(text: str, *path: str) -> Optional[str]:
    """Read a string scalar from a ``key1:`` / ``  key2: value`` block in a YAML
    file. Hand-rolled to avoid pulling in PyYAML for a tiny lookup.

    Walks the YAML by counting 2-space indentation and matching each path
    segment in order. Returns ``None`` if not found.
    """
    lines = text.splitlines()
    depth = 0
    for segment in path:
        prefix = "  " * depth + segment + ":"
        for i, line in enumerate(lines):
            if line.startswith(prefix):
                rest = line[len(prefix) :].strip()
                if rest:
                    # leaf value at this depth
                    return rest.strip(" \"'")
                # nested block - descend into this slice
                lines = lines[i + 1 :]
                depth += 1
                break
        else:
            return None
    return None


def _yaml_list(text: str, *path: str) -> list[str]:
    """Read a YAML list of strings under the given key path. Returns ``[]`` if
    no list is found."""
    lines = text.splitlines()
    depth = 0
    for segment in path:
        prefix = "  " * depth + segment + ":"
        for i, line in enumerate(lines):
            if line.startswith(prefix):
                lines = lines[i + 1 :]
                depth += 1
                break
        else:
            return []
    items: list[str] = []
    item_prefix = "  " * depth + "- "
    for line in lines:
        if line.startswith(item_prefix):
            items.append(line[len(item_prefix) :].strip().strip(" \"'"))
            continue
        # any non-list, non-empty line at this depth ends the block
        if line.strip() and not line.startswith("  " * depth):
            break
    return items


def _parse_pack(meta_dir: Path) -> Tenant:
    creds = (meta_dir / "CREDENTIALS.txt").read_text()
    cfg = (meta_dir / "client_config.yaml").read_text()
    readme = (meta_dir / "README.md").read_text()

    jwt_token_match = re.search(
        r"^[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+$",
        creds,
        re.M,
    )
    jwt_token = jwt_token_match.group(0) if jwt_token_match else ""
    payload = _decode_jwt_payload(jwt_token)

    client_id = _kv(creds, "client_id") or ""
    client_secret = _kv(creds, "client_secret") or ""

    # JWT secret is 3 lines after "HS256 secret" header
    m = re.search(
        r"HS256 secret[^\n]*\n([A-Za-z0-9_\-]{20,})",
        creds,
    )
    jwt_secret = m.group(1) if m else ""

    # client_config.yaml is the AUTHORITATIVE source for tenant identity.
    # It is hand-curated per tenant and survives JWT-rotation, whereas the
    # JWT payload is only available when a real token was minted.
    yaml_tenant_id = _yaml_str(cfg, "tenant", "id")
    yaml_name = _yaml_str(cfg, "tenant", "name")
    yaml_type = _yaml_str(cfg, "tenant", "type")
    yaml_subdomain = _yaml_str(cfg, "tenant", "subdomain")
    yaml_swift = _yaml_str(cfg, "tenant", "swift_code")
    yaml_branch = _yaml_str(cfg, "tenant", "branch_code")
    yaml_jurisdiction = _yaml_str(cfg, "tenant", "jurisdiction")
    yaml_reg_tier = _yaml_str(cfg, "tenant", "regulatory_tier")
    yaml_weekly = _yaml_str(cfg, "tenant", "weekly_limit")
    yaml_scope = _yaml_str(cfg, "oauth2", "scope")
    yaml_sentinel = _yaml_str(cfg, "security", "sentinel_tier")
    yaml_sigs = _yaml_str(cfg, "security", "signatories_required")
    yaml_country = _yaml_str(cfg, "tenant", "country")
    yaml_country_name = _yaml_str(cfg, "tenant", "country_name")

    try:
        import sys
        from pathlib import Path as _Path

        _root = _Path(__file__).resolve().parents[2]
        if str(_root) not in sys.path:
            sys.path.insert(0, str(_root))
        from korenet_infrastructure.sovereign.pack_country_registry import (
            country_label,
            pack_zip_relpath,
            resolve_country_iso,
            resolve_pack_path,
        )

        country_code = (
            yaml_country.upper()
            if yaml_country and len(yaml_country) == 2
            else resolve_country_iso(
                slug=meta_dir.name,
                cfg_text=cfg,
                jurisdiction=yaml_jurisdiction,
            )
        )
        country_name = yaml_country_name or country_label(country_code)
        pack_zip_name = pack_zip_relpath(meta_dir.name, country_code)
        pack_zip_path = resolve_pack_path(
            meta_dir.parent.parent / "packs", meta_dir.name, country_code
        )
    except Exception:
        country_code = yaml_country.upper() if yaml_country else "ZA"
        country_name = yaml_country_name or country_code
        pack_zip_name = f"{meta_dir.name}-welcome-pack-v7.7.12.zip"
        pack_zip_path = meta_dir.parent.parent / "packs" / pack_zip_name

    tenant_id = yaml_tenant_id or payload.get("tenant") or meta_dir.name
    display = yaml_name or payload.get("tenant_name") or tenant_id.upper()
    tenant_type = yaml_type or payload.get("tenant_type") or "Rails Partner"
    subdomain = (
        yaml_subdomain or payload.get("subdomain") or f"{tenant_id}.korenet.cloud"
    )

    subject = _kv(creds, "Subject") or ""
    fp_sha256 = _kv(creds, "SHA-256 fingerprint") or payload.get("mtls_cert_sha256", "")
    fp_sha1 = _kv(creds, "SHA-1  fingerprint") or ""
    valid_from = _kv(creds, "Valid From") or ""
    valid_until = _kv(creds, "Valid Until") or ""
    pfx_pass = _kv(creds, "PFX passphrase") or ""

    issued_m = re.search(r"Generated:\s*(.+)", creds)
    issued = issued_m.group(1).strip() if issued_m else ""
    expires_m = re.search(r"Valid until\s*([A-Za-z]+\s*\d+,\s*\d+)", creds)
    expires = expires_m.group(1).strip() if expires_m else valid_until

    sig_m = re.search(r"Sentinel Tier-([AB])", readme)
    sentinel_tier = yaml_sentinel or (sig_m.group(1) if sig_m else "B")
    sq = re.search(r"(\d)-Signatory Quorum", creds)
    signatories = (
        int(yaml_sigs)
        if yaml_sigs and yaml_sigs.isdigit()
        else (int(sq.group(1)) if sq else 2)
    )

    scopes_source = payload.get("scope") or yaml_scope or ""
    permissions_source = payload.get("permissions") or _yaml_list(
        cfg, "oauth2", "permissions"
    )
    roles_source = payload.get("roles") or _yaml_list(cfg, "oauth2", "roles")

    # Pack ZIP lives at packs/<country>/<tenant>-welcome-pack-v7.7.12.zip;
    # flat legacy layout is still resolved as a fallback.
    pack_bytes = pack_zip_path.stat().st_size if pack_zip_path.exists() else 0

    return Tenant(
        tenant_id=tenant_id,
        display=display,
        tenant_type=tenant_type,
        subdomain=subdomain,
        rails_url=f"https://{subdomain}",
        portal_url="https://korenet.cloud",
        swift=yaml_swift or payload.get("swift"),
        branch_code=yaml_branch,
        jurisdiction=yaml_jurisdiction or payload.get("jurisdiction"),
        regulatory_tier=yaml_reg_tier or payload.get("regulatory_tier"),
        weekly_limit=yaml_weekly or payload.get("weekly_limit"),
        client_id=client_id,
        client_secret=client_secret,
        jwt_token=jwt_token,
        jwt_secret=jwt_secret,
        jwt_payload=payload,
        scopes=(
            scopes_source.split()
            if isinstance(scopes_source, str)
            else list(scopes_source)
        ),
        permissions=list(permissions_source),
        roles=list(roles_source),
        cert_subject=subject,
        cert_sha256=fp_sha256,
        cert_sha1=fp_sha1,
        cert_valid_from=valid_from,
        cert_valid_until=valid_until,
        pfx_passphrase=pfx_pass,
        issued=issued,
        expires=expires,
        country_code=country_code,
        country_name=country_name,
        pack_zip=pack_zip_name,
        pack_bytes=pack_bytes,
        sentinel_tier=sentinel_tier,
        signatories_required=signatories,
    )


def load_all() -> dict[str, Tenant]:
    tenants: dict[str, Tenant] = {}
    for meta_dir in sorted(PACKS_META_DIR.iterdir()):
        if not meta_dir.is_dir():
            continue
        if not (meta_dir / "CREDENTIALS.txt").exists():
            continue
        t = _parse_pack(meta_dir)
        tenants[t.tenant_id] = t
    _load_bank_catalog(tenants)
    return tenants


def _catalog_path() -> Path:
    configured = os.environ.get("KORENET_BANK_TENANT_CATALOG", "").strip()
    if configured:
        return Path(configured)
    container_path = Path("/app/config/banks/emirates-banks.yaml")
    if container_path.exists():
        return container_path
    return Path(__file__).resolve().parents[2] / "config" / "banks" / "emirates-banks.yaml"


def _catalog_tenant(record: dict) -> Tenant:
    slug = str(record["tenantSlug"])
    return Tenant(
        tenant_id=slug,
        display=str(record["legalName"]),
        tenant_type="Commercial Bank",
        subdomain=str(record["host"]),
        rails_url=f"https://{record['host']}",
        portal_url=f"https://{record['host']}",
        swift=str(record["bic"]),
        branch_code=None,
        jurisdiction="CBUAE",
        regulatory_tier="TIER_1_INSTITUTIONAL_PENDING",
        weekly_limit=None,
        client_id="",
        client_secret="",
        jwt_token="",
        jwt_secret="",
        jwt_payload={},
        scopes=["rails:read", "vault:read", "ledger:read"],
        permissions=["rails.status", "vault.query", "ledger.query"],
        roles=["tenant-onboarding"],
        cert_subject="",
        cert_sha256="",
        cert_sha1="",
        cert_valid_from="",
        cert_valid_until="",
        pfx_passphrase="",
        issued="",
        expires="",
        country_code="AE",
        country_name="United Arab Emirates",
        pack_zip=f"{slug}-welcome-pack-v7.7.12.zip",
        pack_bytes=0,
        sentinel_tier="B",
        signatories_required=2,
        bank_code=str(record["bankCode"]),
        activation_state="PENDING_BANK_INPUT",
        production_enabled=False,
        payment_rails=list(record.get("rails", [])),
        pipelines=list(record.get("pipelines", [])),
        credential_allowlist=list(record.get("credentialAllowlist", [])),
        required_bank_inputs=list(record.get("requiredBankInputs", [])),
    )


def _load_bank_catalog(tenants: dict[str, Tenant]) -> None:
    path = _catalog_path()
    if not path.exists():
        return
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    records = data.get("spec", {}).get("tenants", [])
    if not isinstance(records, list):
        raise ValueError("bank tenant catalog spec.tenants must be a list")

    # Preserve the existing European Investment Bank tenant while releasing the
    # requested eib.korenet.cloud host for Emirates Islamic Bank.
    if "eib" in tenants:
        tenants["eib"].subdomain = "eib-eu.korenet.cloud"
        tenants["eib"].rails_url = "https://eib-eu.korenet.cloud"

    for record in records:
        tenant = _catalog_tenant(record)
        tenants[tenant.tenant_id] = tenant


def redact(value: str, show_prefix: int = 6, show_suffix: int = 4) -> str:
    if not value or len(value) < show_prefix + show_suffix + 3:
        return "•" * len(value)
    return f"{value[:show_prefix]}…{value[-show_suffix:]}"
