#!/usr/bin/env python3
"""
Global bank onboarding — bank-facing-edge doc packs for every correspondent
bank in config/accounts/correspondents/*.json.

Per bank: enablement letter + account confirmation + statement per account +
corridor vault confirmation + summary. Per country: dir tree + ZIP + manifest.
Sanctioned/BLOCKED entries are skipped — no onboarding letter is sent to a
bank the platform itself marks blocked.

Priority countries get a larger per-country cap; DOMINICAN REPUBLIC (DO) is
priority. Credit unions worldwide are collected into CREDIT_UNIONS.
"""

import json
import os
import sys
import zipfile

import bank_edge_docs as bed

REPO = os.path.dirname(os.path.abspath(__file__))
CORR_DIR = os.path.join(REPO, "config", "accounts", "correspondents")
RESUME = "--resume" in sys.argv
_prev = sorted(d for d in os.listdir(REPO)
               if d.startswith("bank_edge_docs_global_"))
if RESUME and _prev:
    OUT_ROOT = os.path.join(REPO, _prev[-1])
else:
    OUT_ROOT = os.path.join(REPO, f"bank_edge_docs_global_{bed.TIMESTAMP_STR}")

# priority countries: (cap). All others get DEFAULT_CAP.
PRIORITY = {
    "DO": 40,  # Dominican Republic — very important
    "BH": 15, "OM": 15, "AE": 25, "LK": 15, "MV": 10, "ZW": 15,
    "SG": 20, "ID": 25, "MY": 20, "HK": 20, "CN": 30, "PL": 15,
    "CH": 20, "DE": 20, "BE": 15, "FR": 20, "IT": 20, "IE": 15,
    "ES": 20, "AT": 15, "LU": 15, "LI": 10, "VG": 10, "AG": 10,
    "MX": 20, "UG": 30, "ZA": 30, "NA": 15, "BW": 15, "SZ": 10,
    "LS": 10, "NL": 15, "GB": 25, "US": 40, "CA": 25, "AU": 20,
    "PH": 25, "CD": 10,
}
DEFAULT_CAP = 5
CU_CAP = 60  # credit unions

EXTRA_RAILS = {
    "BH": ["Fawri+", "BEFT", "SWIFT"], "OM": ["ACH/RTGS", "SWIFT"],
    "AE": ["UAEFTS/IPP", "SWIFT"], "LK": ["LankaSettle/SLIPS", "SWIFT"],
    "MV": ["MVRATS", "SWIFT"], "ZW": ["ZimSwitch RTGS", "SWIFT"],
    "SG": ["MEPS+/FAST/PayNow", "SWIFT"], "ID": ["BI-RTGS", "SKNBI", "SWIFT"],
    "MY": ["RENTAS", "IBG", "SWIFT"], "HK": ["CHATS RTGS", "FPS", "SWIFT"],
    "CN": ["CNAPS", "CIPS", "SWIFT"], "PL": ["SORBNET2", "TARGET2", "SWIFT"],
    "CH": ["SIC", "SWIFT"], "LI": ["SIC", "SWIFT"],
    "DE": ["TARGET2", "SEPA SCT", "SEPA SCT Inst", "SWIFT"],
    "BE": ["TARGET2", "SEPA SCT", "SEPA SCT Inst", "SWIFT"],
    "FR": ["TARGET2", "SEPA SCT", "SEPA SCT Inst", "SWIFT"],
    "IT": ["TARGET2", "SEPA SCT", "SEPA SCT Inst", "SWIFT"],
    "IE": ["TARGET2", "SEPA SCT", "SEPA SCT Inst", "SWIFT"],
    "ES": ["TARGET2", "SEPA SCT", "SEPA SCT Inst", "SWIFT"],
    "AT": ["TARGET2", "SEPA SCT", "SEPA SCT Inst", "SWIFT"],
    "LU": ["TARGET2", "SEPA SCT", "SEPA SCT Inst", "SWIFT"],
    "VG": ["SWIFT"], "AG": ["ECCB ECCU-RTGS", "SWIFT"],
    "MX": ["SPEI", "SPID", "SWIFT"], "DO": ["LBTR (RTGS)", "ACH", "SWIFT"],
    "PH": ["PhilPaSS RTGS", "PESONet", "InstaPay", "SWIFT"],
}
bed.COUNTRY_RAILS.update(EXTRA_RAILS)

CENTRAL_HINTS = ("central", "reserve bank", "national bank", "banque centrale",
                 "banco central", "state bank", "people's bank of china")
CU_HINTS = ("credit union", "co-op", "coop", "caisse", "volksbank",
            "raiffeisen", "people's choice", "federal credit union")


def is_cu(name):
    n = name.lower()
    return any(h in n for h in CU_HINTS)


def is_central(name):
    n = name.lower()
    return any(h in n for h in CENTRAL_HINTS)


def build_pack(entry, country):
    bic = entry["swiftBic"]
    ccy = entry.get("baseCurrency") or "USD"
    bank = dict(bed._BANK_DEFAULTS)
    bank.update({
        "bank_name": entry["bankName"].title(),
        "bank_legal_name": entry["bankName"].title(),
        "swift_code": bic,
        "branch_name": "Head Office",
        "branch_address": country,
        "regulatory_body": "National Regulator",
        "bank_code": entry.get("bankCode", bic),
        "country": country,
    })
    accts = entry.get("accounts") or {}
    accounts = []
    for role, cat in (("treasury", "TREASURY"), ("settlement", "OPERATIONAL"),
                      ("nostro", "OPERATIONAL")):
        acct_no = accts.get(role)
        if not acct_no:
            continue
        accounts.append(bed._norm_account({
            "account_id": acct_no,
            "account_number": acct_no,
            "account_holder": f"Kore Collective Pty Ltd - {bank['bank_name']}",
            "account_type": f"{role.title()} Account ({ccy})",
            "category": cat,
            "currency": ccy,
            "vault_id": f"{bic}_CORRIDOR",
            "status": "ACTIVE" if entry.get("status") != "PENDING" else "PENDING",
        }))
    vaults = [{
        "vault_id": f"{bic}_CORRIDOR",
        "vault_name": f"{bank['bank_name']} Corridor Vault",
        "vault_type": "Corridor Settlement",
        "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
        "bond_type": "Notarised Sovereign",
        "insurance_type": "Sovereign Surety",
        "currency": ccy,
        "total_value": "0.00",
        "status": "ACTIVE",
        "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
        "multi_sig_threshold": 2,
        "linked_accounts": [a["account_number"] for a in accounts],
    }]
    return {"bank": bank, "accounts": accounts, "vaults": vaults}


def ok_entry(e):
    if (e.get("status") or "").upper() == "BLOCKED":
        return False
    if (e.get("compliance") or {}).get("sanctionsScreening") == "SANCTIONED":
        return False
    return True


def main():
    os.makedirs(OUT_ROOT, exist_ok=True)
    by_country, credit_unions, skipped = {}, [], 0

    for fn in sorted(os.listdir(CORR_DIR)):
        if not fn.endswith(".json"):
            continue
        data = json.load(open(os.path.join(CORR_DIR, fn), encoding="utf-8"))
        corr = data.get("correspondents") or {}
        for bic, e in corr.items():
            if not isinstance(e, dict) or "swiftBic" not in e:
                continue
            if not ok_entry(e):
                skipped += 1
                continue
            c = (e.get("country") or "ZZ").upper()
            by_country.setdefault(c, []).append(e)
            if is_cu(e["bankName"]):
                credit_unions.append(e)

    # Sort each country: central banks first, then alphabetical
    for c in by_country:
        by_country[c].sort(key=lambda e: (not is_central(e["bankName"]),
                                          e["bankName"]))

    master = {"generated_at": bed.TIMESTAMP.isoformat(),
              "countries": {}, "skipped_sanctioned": skipped,
              "priority_countries": sorted(PRIORITY)}

    targets = dict(by_country)
    targets["CREDIT_UNIONS"] = credit_unions

    for country, entries in sorted(targets.items()):
        cap = CU_CAP if country == "CREDIT_UNIONS" else \
            PRIORITY.get(country, DEFAULT_CAP)
        # DO and named priorities are generated; non-priority get DEFAULT_CAP
        sel = entries[:cap]
        cdir = os.path.join(OUT_ROOT, country)
        cman_path = os.path.join(cdir, "manifest.json")
        if RESUME and os.path.exists(cman_path):
            with open(cman_path) as f:
                master["countries"][country] = json.load(f)
            print(f"{country}: resumed (complete), skipping")
            continue
        cman = {"country": country, "total_in_index": len(entries),
                "generated": len(sel), "banks": {}}
        zfiles = []
        for e in sel:
            pack = build_pack(e, country)
            bank = pack["bank"]
            bdir = os.path.join(cdir, bank["bank_code"])
            sub = {s: os.path.join(bdir, s) for s in
                   ("letters", "confirmations", "statements", "vaults")}
            for d in sub.values():
                os.makedirs(d, exist_ok=True)
            zfiles.append(bed.gen_enablement_letter(bank, sub["letters"], country))
            for a in pack["accounts"]:
                zfiles.append(bed.gen_account_confirmation(bank, a, sub["confirmations"]))
                zfiles.append(bed.gen_statement(bank, a, sub["statements"]))
            for v in pack["vaults"]:
                zfiles.append(bed.gen_vault_confirmation(bank, v, pack["accounts"], sub["vaults"]))
                zfiles.append(bed.gen_vault_summary(bank, v, pack["accounts"], sub["vaults"]))
            cman["banks"][bank["bank_code"]] = {
                "bank_name": bank["bank_name"], "swift": bank["swift_code"],
                "accounts": len(pack["accounts"]),
            }
        zpath = os.path.join(cdir, f"{country}_Bank_Edge_Docs_{bed.TIMESTAMP_STR}.zip")
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
            for fp in zfiles:
                zf.write(fp, os.path.relpath(fp, cdir))
        cman["zip"] = os.path.basename(zpath)
        cman["total_documents"] = len(zfiles)
        with open(os.path.join(cdir, "manifest.json"), "w") as f:
            json.dump(cman, f, indent=2)
        master["countries"][country] = cman
        print(f"{country}: {len(sel)}/{len(entries)} banks, {len(zfiles)} docs")

    with open(os.path.join(OUT_ROOT, "master_manifest.json"), "w") as f:
        json.dump(master, f, indent=2)
    total = sum(c["total_documents"] for c in master["countries"].values())
    print(f"\nDONE: {total} docs, {len(master['countries'])} groups, "
          f"{skipped} sanctioned entries skipped")
    print(f"Output: {OUT_ROOT}")


if __name__ == "__main__":
    main()
