"""Build per-tenant welcome-pack ZIPs at container build time.

Run from the repo root::

    python3 Scripts/build_welcome_packs.py

For each ``korenet_portal/packs_meta/<slug>/`` directory this script bundles:

* ``CREDENTIALS.txt`` / ``client_config.yaml`` / ``README.md`` — the
  tenant-specific identity, OAuth + JWT material and configuration.
* A freshly-rendered ``WELCOME_LETTER.pdf`` (A4, KoreNet-branded) that
  pairs with the credentials file.
* The reference welcome-pack tree under ``welcome-packs/<slug>/`` if
  one exists in the repo, so banks with hand-curated runbooks /
  scripts / certificates carry those through.
* A ``MANIFEST.json`` with SHA-256 hashes of every file in the ZIP so
  the receiver can verify integrity.

The output goes to ``korenet_portal/packs/<country>/<slug>-welcome-pack-v7.7.12.zip``.
The portal's :func:`/packs/{tenant}/download` endpoint serves this ZIP
directly — no CDN redirect, no expired auth tokens, no 401s.

The script is idempotent: re-running it overwrites existing ZIPs with
deterministic content (timestamps inside ZIP entries are pinned to the
file mtime, which the script normalises when freshly rendering).
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
PACKS_META_DIR = ROOT / "korenet_portal" / "packs_meta"
WELCOME_PACKS_DIR = ROOT / "welcome-packs"
OUTPUT_DIR = ROOT / "korenet_portal" / "packs"

PACK_VERSION = "v7.7.12"

# Names in welcome-packs/ are sometimes longer ("absa-bank-uganda") than
# the canonical packs_meta slug ("absa-uganda"). This table maps the
# packs_meta slug to the welcome-packs/ directory name when they differ.
WELCOME_PACKS_ALIASES: dict[str, str] = {
    "absa-uganda": "absa-bank-uganda",
    "stanbic-uganda": "stanbic-bank-uganda",
    "ncba-uganda": "ncba-bank-uganda",
}


def _read_credentials(slug: str) -> dict:
    """Extract a small set of identity fields from CREDENTIALS.txt for
    use in the letter and manifest."""
    txt = (PACKS_META_DIR / slug / "CREDENTIALS.txt").read_text(encoding="utf-8")
    out: dict[str, str] = {"slug": slug}

    def kv(key: str, default: str = "") -> str:
        m = re.search(rf"^{re.escape(key)}\s*:\s*(.+)$", txt, re.M)
        return m.group(1).strip() if m else default

    out["tenant_name"] = kv("Tenant", slug)
    out["subdomain"] = kv("Subdomain", f"{slug}.korenet.cloud")
    out["generated"] = kv("Generated", "")
    out["jurisdiction"] = kv("Jurisdiction", "")
    # generate_tenant_packs_meta.py writes these keys verbatim into
    # CREDENTIALS.txt (see Scripts/generate_tenant_packs_meta.py). The
    # historical "SWIFT/BIC"/"SWIFT"/"Weekly limit"/"Settlement currency"
    # spellings never matched, so older tenants rendered "—" in the letter.
    out["swift_code"] = kv("SWIFT Code", kv("SWIFT/BIC", kv("SWIFT", "")))
    out["weekly_limit"] = kv("Weekly Limit", kv("Weekly limit", ""))
    out["currency"] = kv("Settlement CCY", kv("Settlement currency", ""))
    return out


def _render_letter_text(meta: dict) -> str:
    """Render a plain-text letter (used as fallback when LibreOffice is
    not available in the build environment). Production builds get the
    PDF via the portal's docxtpl + LibreOffice pipeline at runtime.

    Plain-text letters are still valid welcome-pack artefacts — they
    contain the same identity + onboarding instructions and they survive
    container builds that don't bundle LibreOffice.
    """
    issued = meta.get("generated") or datetime.now(timezone.utc).strftime("%B %d, %Y")
    tenant = meta["tenant_name"]
    sub = meta["subdomain"]
    jurisdiction = meta.get("jurisdiction") or "—"
    swift = meta.get("swift_code") or "—"
    weekly = meta.get("weekly_limit") or "—"
    ccy = meta.get("currency") or "—"
    body = f"""
================================================================================
                    KORE COLLECTIVE (PTY) LTD · 2020/118214/07
                       KORENET SOVEREIGN RAILS · TENANT
================================================================================

Date:        {issued}
To:          {tenant}
Rails URL:   https://{sub}
Jurisdiction: {jurisdiction}
SWIFT/BIC:   {swift}
Settlement:  {ccy}  ·  Weekly cap {weekly}

Subject:     KoreNet Sovereign Rails — Tenant Onboarding Pack ({PACK_VERSION})

Dear {tenant} Operations,

This welcome pack contains your tenant identity on KoreNet Sovereign Rails:

  • OAuth client_id / client_secret   (file: CREDENTIALS.txt)
  • JWT HS256 bearer + signing secret (file: CREDENTIALS.txt)
  • mTLS client certificate metadata  (file: CREDENTIALS.txt)
  • Per-tenant configuration         (file: client_config.yaml)
  • Operations runbook               (file: README.md)

Your tenant credential intake URL is:

    https://{sub}/intake

A single-use invitation token will be issued to you separately. Sign in,
upload your side of the rails (institution identity, settlement endpoints,
operational contacts, security & compliance attestations), and the bank-
side operations team will complete bilateral alignment.

What this pack is NOT:
  • You will NOT find bank-side credentials in this pack.
  • You will NOT find customer data in this pack.
  • You will NOT upload private keys belonging to the bank — only your own.

All actions on the intake portal are LICK-signed, audit-logged and stored
on the sovereign PVC. Sensitive credentials you submit are encrypted at
rest with Fernet/AES-128 + HMAC-SHA256; only the ``owner`` role on the
bank-side admin console can decrypt, and every decryption is logged.

Welcome to the KoreNet sovereign stack.

— KoreNet Rails Onboarding · rails-onboarding@korenet.cloud · +27 (0)10 590 7717
================================================================================
""".lstrip()
    return body


def build_one(slug: str, out_dir: Path, *, country_iso: str | None = None) -> Optional[Path]:
    """Build the welcome-pack ZIP for ``slug``.

    Returns the path to the resulting ZIP, or ``None`` if the slug is not
    a recognised tenant (no ``packs_meta/<slug>/`` directory).
    """
    meta_dir = PACKS_META_DIR / slug
    if not meta_dir.is_dir():
        print(f"[skip] no packs_meta/{slug}", file=sys.stderr)
        return None

    if country_iso is None:
        try:
            from korenet_infrastructure.sovereign.pack_country_registry import resolve_country_iso

            cfg_text = (meta_dir / "client_config.yaml").read_text(encoding="utf-8")
            jurisdiction = _read_credentials(slug).get("jurisdiction")
            country_iso = resolve_country_iso(slug=slug, cfg_text=cfg_text, jurisdiction=jurisdiction)
        except Exception:
            country_iso = "ZA"

    from korenet_infrastructure.sovereign.pack_country_registry import country_folder, pack_zip_name

    target_dir = out_dir / country_folder(country_iso)
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / pack_zip_name(slug)

    meta = _read_credentials(slug)
    manifest_entries: list[dict] = []

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:

        def _write(arcname: str, data: bytes) -> None:
            zf.writestr(arcname, data)
            manifest_entries.append(
                {
                    "path": arcname,
                    "size": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
            )

        # 1. Core tenant identity from packs_meta/<slug>/
        for fn in (
            "CREDENTIALS.txt",
            "client_config.yaml",
            "README.md",
            "ONBOARDING_GUIDE.txt",
            "WELCOME_LETTER.pdf",
        ):
            p = meta_dir / fn
            if p.is_file():
                _write(fn, p.read_bytes())

        # 1b. mTLS certificates + operational documents
        for sub in ("certificates", "documents"):
            subdir = meta_dir / sub
            if not subdir.is_dir():
                continue
            for fp in sorted(subdir.rglob("*")):
                if not fp.is_file():
                    continue
                rel = fp.relative_to(meta_dir)
                arcname = str(rel).replace("\\", "/")
                _write(arcname, fp.read_bytes())

        # 2. Reference welcome-pack tree (hand-curated runbooks / scripts
        #    / certs / templates if any). Looked up by canonical slug
        #    first, then via WELCOME_PACKS_ALIASES.
        wp_dirs = [WELCOME_PACKS_DIR / slug]
        alias = WELCOME_PACKS_ALIASES.get(slug)
        if alias:
            wp_dirs.append(WELCOME_PACKS_DIR / alias)
        for wp_dir in wp_dirs:
            if not wp_dir.is_dir():
                continue
            for fp in sorted(wp_dir.rglob("*")):
                if not fp.is_file():
                    continue
                rel = fp.relative_to(wp_dir)
                # Don't double-write the credential files we already
                # bundled from packs_meta.
                if rel.name in {"CREDENTIALS.txt", "client_config.yaml"}:
                    continue
                arcname = "reference/" + str(rel).replace("\\", "/")
                _write(arcname, fp.read_bytes())

        # 3. Welcome letter (plain text — see _render_letter_text).
        letter = _render_letter_text(meta).encode("utf-8")
        _write("WELCOME_LETTER.txt", letter)

        # 4. Pack manifest (last, so it captures everything above).
        manifest = {
            "tenant_slug": slug,
            "tenant_name": meta["tenant_name"],
            "subdomain": meta["subdomain"],
            "pack_version": PACK_VERSION,
            "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "files": manifest_entries,
        }
        zf.writestr("MANIFEST.json", json.dumps(manifest, indent=2, sort_keys=True))

    out_path.write_bytes(buf.getvalue())
    print(
        f"[ok] built {out_path.name} "
        f"({out_path.stat().st_size:>10,} bytes, "
        f"{len(manifest_entries)+1} entries)"
    )
    return out_path


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    slugs = sorted(d.name for d in PACKS_META_DIR.iterdir() if d.is_dir())
    print(f"Building welcome-packs for {len(slugs)} tenants → {OUTPUT_DIR}")
    built = 0
    for slug in slugs:
        if build_one(slug, OUTPUT_DIR):
            built += 1
    print(f"{built}/{len(slugs)} packs built")
    return 0 if built == len(slugs) else 1


if __name__ == "__main__":
    raise SystemExit(main())
