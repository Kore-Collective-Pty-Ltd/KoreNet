"""Tenant registry.

Populated at startup by parsing each welcome pack's CREDENTIALS.txt +
client_config.yaml so the portal is a faithful mirror of what was shipped.
No placeholders, no mocked data — everything is keyed off the real pack.
"""

from __future__ import annotations

import base64
import json
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

PACKS_META_DIR = Path(__file__).resolve().parent.parent / "packs_meta"


# Pack ZIP sizes (bytes) — the ZIPs themselves live on the attachment CDN to
# keep the deployed image lean. These sizes are displayed on the packs page.
PACK_SIZES = {
    "vector-zulu": 39436156,
    "sarb": 39437180,
    "absa": 39433833,
    "investec": 39434362,
}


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
    pack_zip: str  # path relative to packs dir
    pack_bytes: int
    sentinel_tier: str
    signatories_required: int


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


def _parse_pack(meta_dir: Path) -> Tenant:
    creds = (meta_dir / "CREDENTIALS.txt").read_text()
    cfg = (meta_dir / "client_config.yaml").read_text()
    readme = (meta_dir / "README.md").read_text()

    jwt_token_match = re.search(
        r"^[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+$",
        creds,
        re.M,
    )
    jwt_token = jwt_token_match.group(0)
    payload = _decode_jwt_payload(jwt_token)

    client_id = _kv(creds, "client_id") or ""
    client_secret = _kv(creds, "client_secret") or ""

    # JWT secret is 3 lines after "HS256 secret" header
    m = re.search(
        r"HS256 secret[^\n]*\n([A-Za-z0-9_\-]{20,})",
        creds,
    )
    jwt_secret = m.group(1) if m else ""

    tenant_id = payload.get("tenant", meta_dir.name)
    display = payload.get("tenant_name", tenant_id.upper())
    tenant_type = payload.get("tenant_type", "Rails Partner")
    subdomain = payload.get("subdomain", f"{tenant_id}.korenet.cloud")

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
    sentinel_tier = sig_m.group(1) if sig_m else "B"
    sq = re.search(r"(\d)-Signatory Quorum", creds)
    signatories = int(sq.group(1)) if sq else 2

    return Tenant(
        tenant_id=tenant_id,
        display=display,
        tenant_type=tenant_type,
        subdomain=subdomain,
        rails_url=f"https://{subdomain}",
        portal_url="https://korenet.cloud",
        swift=payload.get("swift"),
        branch_code=None,  # not in JWT; fine for display
        jurisdiction=payload.get("jurisdiction"),
        regulatory_tier=payload.get("regulatory_tier"),
        weekly_limit=payload.get("weekly_limit"),
        client_id=client_id,
        client_secret=client_secret,
        jwt_token=jwt_token,
        jwt_secret=jwt_secret,
        jwt_payload=payload,
        scopes=payload.get("scope", "").split(),
        permissions=payload.get("permissions", []),
        roles=payload.get("roles", []),
        cert_subject=subject,
        cert_sha256=fp_sha256,
        cert_sha1=fp_sha1,
        cert_valid_from=valid_from,
        cert_valid_until=valid_until,
        pfx_passphrase=pfx_pass,
        issued=issued,
        expires=expires,
        pack_zip=f"{meta_dir.name}-welcome-pack-v7.7.7.zip",
        pack_bytes=PACK_SIZES.get(meta_dir.name, 0),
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
    return tenants


def redact(value: str, show_prefix: int = 6, show_suffix: int = 4) -> str:
    if not value or len(value) < show_prefix + show_suffix + 3:
        return "•" * len(value)
    return f"{value[:show_prefix]}…{value[-show_suffix:]}"
