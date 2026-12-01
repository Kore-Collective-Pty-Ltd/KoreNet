#!/usr/bin/env python3
"""
Global Settlement Statements Generator
======================================

Generates one official bank-statement PDF per account across the whole
KoreNet estate — every sovereign treasury, nostro, vostro, settlement and
operational account defined in the canonical registries:

  1. config/accounts/_bank_accounts_*.yaml  (role-tagged account topology:
     sovereign_treasury, settlement, nostro, vostro, operating)
  2. config/accounts/*.yaml                 (per-bank account profiles:
     TREASURY / SETTLEMENT / NOSTRO / VOSTRO / OPERATING classes)
  3. config/nostro/nostro-accounts-global.yaml (global nostro registry,
     7.7.7 — all regions)
  4. config/vaults/*.yaml                   (vault pairing files carrying
     structured treasuryAccount / pairedAccounts references)

Output: statements_settlements_<TS>/<BANK_CODE>/<statement>.pdf
        + manifest.json (every account, sources, file, hash)

Rendering reuses bank_edge_docs.gen_statement — the same bank-facing-edge
document pipeline used for correspondent onboarding packs.
"""

import glob
import hashlib
import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone

import yaml

import bank_edge_docs as bed

REPO = os.path.dirname(os.path.abspath(__file__))
ACCOUNTS_DIR = os.path.join(REPO, "config", "accounts")
BANKS_DIR = os.path.join(REPO, "config", "banks")
NOSTRO_REGISTRY = os.path.join(REPO, "config", "nostro", "nostro-accounts-global.yaml")
VAULTS_DIR = os.path.join(REPO, "config", "vaults")

TS = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
OUT_ROOT = os.path.join(REPO, f"statements_settlements_{TS}")


def _slug(text: str) -> str:
    return (
        re.sub(r"[^A-Za-z0-9]+", "-", str(text or "")).strip("-").upper() or "UNKNOWN"
    )


def _bank_cfg(name, code=None, swift=None, country="", **extra):
    cfg = dict(bed._BANK_DEFAULTS)
    cfg.update(
        {
            "bank_name": name,
            "bank_legal_name": name,
            "swift_code": swift or "N/A",
            "bank_code": _slug(code or swift or name),
            "country": country or "GLOBAL",
            "branch_name": "Correspondent / Treasury Desk",
        }
    )
    cfg.update(extra)
    return cfg


def _acct(number, holder, atype, category, currency, **kw):
    a = {
        "account_id": number,
        "account_number": number,
        "account_holder": holder,
        "account_type": atype,
        "category": category,
        "currency": currency or "USD",
        "balance": "0.00",
        "credit_line": "0.00",
        "status": "ACTIVE",
        "apo_state": "SPENDABLE",
    }
    a.update(kw)
    return bed._norm_account(a)


# ---------------------------------------------------------------------------
# Source 1+2: config/accounts/*.yaml
# ---------------------------------------------------------------------------


def load_account_yamls():
    packs = []
    for path in sorted(glob.glob(os.path.join(ACCOUNTS_DIR, "*.yaml"))):
        base = os.path.basename(path)
        if base.startswith("_"):
            continue  # underscore files handled via load_yaml below
        try:
            with open(path, encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
        except Exception as exc:
            print(f"  ! skip {base}: {exc}")
            continue
        accts = data.get("accounts") or []
        if not accts:
            continue
        bank_name = data.get("bankName") or _slug(base)
        cfg = _bank_cfg(
            bank_name,
            code=data.get("bankCode"),
            swift=data.get("swiftCode"),
            country=data.get("jurisdictionLabel") or "",
        )
        base_ccy = data.get("baseCurrency") or "USD"
        for a in accts:
            number = a.get("accountId") or a.get("accountNumber")
            if not number:
                continue
            aclass = (
                a.get("accountClass") or a.get("accountType") or "OPERATING"
            ).upper()
            role = (a.get("role") or "").upper()
            category = (
                "TREASURY"
                if "TREASURY" in aclass or "TREASURY" in role
                else (
                    "NOSTRO"
                    if "NOSTRO" in aclass or "NOSTRO" in role
                    else (
                        "VOSTRO"
                        if "VOSTRO" in aclass or "VOSTRO" in role
                        else (
                            "SETTLEMENT"
                            if "SETTLEMENT" in aclass or "SETTLEMENT" in role
                            else aclass
                        )
                    )
                )
            )
            packs.append(
                (
                    cfg,
                    _acct(
                        str(number),
                        a.get("accountName")
                        or f"{bank_name} {category.title()} Account",
                        (a.get("accountType") or role or category)
                        .replace("_", " ")
                        .title(),
                        category,
                        a.get("currency") or base_ccy,
                        credit_line=str(a.get("overdraftLimit") or "0.00"),
                        credit_line_type="Overdraft Facility",
                        vault_id=a.get("vaultId") or "N/A",
                        status=a.get("status") or "ACTIVE",
                        apo_state=a.get("visibilityState") or "SPENDABLE",
                    ),
                    f"config/accounts/{base}",
                )
            )
    return packs


def load_bank_account_yamls():
    """config/accounts/_bank_accounts_*.yaml via the canonical loader."""
    packs = []
    for path in sorted(glob.glob(os.path.join(ACCOUNTS_DIR, "_bank_accounts_*.yaml"))):
        try:
            with open(path, encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
        except Exception as exc:
            print(f"  ! skip {os.path.basename(path)}: {exc}")
            continue
        code = str(data.get("bankCode") or "").upper()
        if not code:
            m = re.search(r"_bank_accounts_([a-z0-9-]+)\.yaml", os.path.basename(path))
            code = _slug(m.group(1)) if m else "UNKNOWN"
        try:
            pack = bed.load_yaml(
                path, code, data.get("jurisdictionLabel") or "", BANKS_DIR
            )
        except Exception as exc:
            print(f"  ! load_yaml failed {os.path.basename(path)}: {exc}")
            continue
        for a in pack["accounts"]:
            packs.append((pack["bank"], a, f"config/accounts/{os.path.basename(path)}"))
    return packs


# ---------------------------------------------------------------------------
# Source 3: global nostro registry
# ---------------------------------------------------------------------------


def load_nostro_registry():
    packs = []
    if not os.path.isfile(NOSTRO_REGISTRY):
        return packs
    with open(NOSTRO_REGISTRY, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    for n in data.get("nostroAccounts") or []:
        nid = n.get("nostroId")
        if not nid:
            continue
        bank_name = n.get("bankName") or n.get("bankCode") or "Correspondent Bank"
        cfg = _bank_cfg(
            bank_name,
            code=n.get("bankCode"),
            swift=n.get("swiftCode"),
            country=n.get("country") or "",
        )
        limits = n.get("limits") or {}
        packs.append(
            (
                cfg,
                _acct(
                    str(nid),
                    f"KoreNet Sovereign Nostro — {bank_name}",
                    f"{n.get('accountType', 'NOSTRO')} Nostro ({n.get('currency', 'USD')})",
                    "NOSTRO",
                    n.get("currency") or "USD",
                    credit_line=str(limits.get("maximumBalance") or "0.00"),
                    credit_line_type="Nostro Limit",
                    status=n.get("status") or "ACTIVE",
                    apo_state="AVAILABLE",
                ),
                "config/nostro/nostro-accounts-global.yaml",
            )
        )
    return packs


# ---------------------------------------------------------------------------
# Source 4: vault pairing files with structured account references
# ---------------------------------------------------------------------------


def load_vault_accounts():
    packs = []
    for path in sorted(glob.glob(os.path.join(VAULTS_DIR, "*.yaml"))):
        try:
            with open(path, encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        base = os.path.basename(path)
        bank_hint = (
            data.get("bank") or data.get("entityName") or data.get("holder") or {}
        )
        bic = (
            data.get("bic")
            or data.get("swiftBic")
            or (bank_hint.get("swift") if isinstance(bank_hint, dict) else None)
        )
        bank_name = (
            (bank_hint.get("name") if isinstance(bank_hint, dict) else None)
            or data.get("entityName")
            or _slug(base)
        )
        cfg = _bank_cfg(
            bank_name,
            swift=bic,
            country=data.get("jurisdictionLabel") or data.get("region") or "",
        )

        def emit(number, holder, atype, category, ccy, **kw):
            if not number:
                return
            packs.append(
                (
                    cfg,
                    _acct(str(number), holder, atype, category, ccy or "USD", **kw),
                    f"config/vaults/{base}",
                )
            )

        ta = data.get("treasuryAccount")
        if isinstance(ta, dict):
            emit(
                ta.get("accountNumber") or ta.get("accountId"),
                f"{bank_name} Sovereign Treasury",
                "Sovereign Treasury",
                "TREASURY",
                None,
                vault_id=ta.get("vaultId") or "N/A",
                status=ta.get("status") or "ACTIVE",
            )
        pa = data.get("pairedAccounts")
        if isinstance(pa, dict):
            for role, ref in pa.items():
                if not isinstance(ref, dict):
                    continue
                ref_no = (
                    ref.get("accountRef")
                    or ref.get("accountNumber")
                    or ref.get("accountId")
                )
                emit(
                    ref_no,
                    f"{ref.get('bank', bank_name)} {str(role).replace('_', ' ').title()}",
                    f"Paired {str(role).replace('_', ' ').title()}",
                    "NOSTRO" if "nostro" in str(role).lower() else "TREASURY",
                    ref.get("currency"),
                    vault_id=data.get("vaultId") or data.get("hubVaultId") or "N/A",
                )
    return packs


# ---------------------------------------------------------------------------
# Dedup + generate
# ---------------------------------------------------------------------------


def main():
    os.makedirs(OUT_ROOT, exist_ok=True)
    print(f"Collecting accounts into {OUT_ROOT}")

    packs = []
    packs += load_bank_account_yamls()
    packs += load_account_yamls()
    packs += load_nostro_registry()
    packs += load_vault_accounts()
    print(f"  raw account records: {len(packs)}")

    # Dedup on (bank swift-or-code, account number) — keep all source tags.
    seen = {}
    order = []
    for cfg, acct, src in packs:
        key = (
            (cfg.get("swift_code") or cfg.get("bank_code") or "").upper(),
            str(acct["account_number"]),
        )
        if key not in seen:
            seen[key] = {"cfg": cfg, "acct": acct, "sources": []}
            order.append(key)
        seen[key]["sources"].append(src)

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "output_root": os.path.basename(OUT_ROOT),
        "total_accounts": len(order),
        "statements": [],
        "errors": [],
    }

    for i, key in enumerate(order, 1):
        entry = seen[key]
        cfg, acct = entry["cfg"], entry["acct"]
        code = cfg["bank_code"]
        bdir = os.path.join(OUT_ROOT, code)
        os.makedirs(bdir, exist_ok=True)
        try:
            fp = bed.gen_statement(cfg, acct, bdir)
            with open(fp, "rb") as fh:
                sha = hashlib.sha256(fh.read()).hexdigest()
            manifest["statements"].append(
                {
                    "bank": cfg["bank_name"],
                    "bank_code": code,
                    "swift": cfg.get("swift_code"),
                    "account_number": acct["account_number"],
                    "account_holder": acct["account_holder"],
                    "account_type": acct["account_type"],
                    "category": acct["category"],
                    "currency": acct["currency"],
                    "sources": sorted(set(entry["sources"])),
                    "file": os.path.relpath(fp, OUT_ROOT),
                    "sha256": sha,
                }
            )
        except Exception as exc:  # noqa: BLE001 - record and continue
            manifest["errors"].append(
                {
                    "bank_code": code,
                    "account": acct["account_number"],
                    "error": str(exc),
                }
            )
            print(f"  ! statement failed {code}/{acct['account_number']}: {exc}")
        if i % 25 == 0:
            print(f"  ... {i}/{len(order)}")

    with open(os.path.join(OUT_ROOT, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(
        f"\nDONE: {len(manifest['statements'])} statements, "
        f"{len(manifest['errors'])} errors -> {OUT_ROOT}"
    )
    if manifest["errors"]:
        print("Errors:")
        for e in manifest["errors"][:20]:
            print("  ", e)


if __name__ == "__main__":
    main()
