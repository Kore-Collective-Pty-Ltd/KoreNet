#!/usr/bin/env python3
"""
Generate bank-facing-edge document packs for every bank in scope:

Per bank, per country:
  - Bank-side enablement request letter (PDF)
  - Account confirmation PDF per account
  - Bank statement PDF per account
  - Vault confirmation + vault summary PDF per vault

Per country: one output tree + one ZIP + manifest.json
Top level:    master manifest

Sources:
  - _bank_accounts_*.py registry modules (rich account data)
  - config/accounts/*.yaml + config/banks/*.yaml (YAML-only banks)

Countries: ZA, NL, GB, US, CA, UG
"""

import json
import os
import zipfile

import bank_edge_docs as bed

REPO = os.path.dirname(os.path.abspath(__file__))
BANKS_DIR = os.path.join(REPO, "config", "banks")
ACCOUNTS_DIR = os.path.join(REPO, "config", "accounts")


def py(name):
    return ("py", os.path.join(REPO, f"_bank_accounts_{name}.py"))


def yml(name):
    return ("yaml", os.path.join(ACCOUNTS_DIR, name))


BANKS = {
    "UG": [
        py("bank_of_uganda"),
        py("stanbic_uganda"),
        py("equity_uganda"),
        py("absa_uganda"),
        py("diamond_trust_uganda"),
        py("exim_uganda"),
    ],
    "ZA": [
        py("absa"),
        py("african_bank"),
        py("bidvest"),
        py("capitec"),
        py("capitec_business"),
        py("fnb"),
        py("investec"),
        py("ithala"),
        py("nedbank"),
        py("standard_bank"),
        yml("_bank_accounts_rmb.yaml"),
        yml("tyme-bank.yaml"),
    ],
    "NL": [
        py("abn_amro"),
        py("ing"),
        yml("_bank_accounts_rabobank.yaml"),
    ],
    "GB": [
        py("barclays"),
        py("hsbc_uk"),
        py("lloyds"),
        py("revolut"),
        py("trust"),
        py("wise"),
    ],
    "US": [
        py("bank_of_america"),
        py("citibank_ny"),
        py("jpmorgan"),
        py("wells_fargo"),
        yml("_bank_accounts_truist.yaml"),
        yml("_bank_accounts_bny-mellon.yaml"),
        yml("_bank_accounts_morgan_stanley.yaml"),
    ],
    "CA": [
        yml("rbc.yaml"),
        yml("td-bank.yaml"),
    ],
    "CD": [
        py("central_bank_congo"),
    ],
    "NA": [
        py("bank_windhoek"),
        py("fnb_namibia"),
    ],
    "BW": [
        py("bank_of_botswana"),
        py("fnb_botswana"),
        py("standard_chartered_botswana"),
    ],
    "SZ": [
        py("central_bank_eswatini"),
        py("standard_bank_eswatini"),
        py("sbs_eswatini"),
    ],
    "LS": [
        py("central_bank_lesotho"),
        py("standard_lesotho"),
        py("fnb_lesotho"),
        py("nedbank_lesotho"),
    ],
}


def main():
    import sys

    only = {c.upper() for c in sys.argv[1:]} or set(BANKS)
    root = os.path.join(
        REPO, f"bank_edge_docs_{bed.TIMESTAMP_STR}"
    )
    os.makedirs(root, exist_ok=True)

    master = {"generated_at": bed.TIMESTAMP.isoformat(), "countries": {}}

    for country, entries in BANKS.items():
        if country not in only:
            continue
        cdir = os.path.join(root, country)
        os.makedirs(cdir, exist_ok=True)
        cman = {"country": country, "banks": {}}
        zf_paths = []

        for kind, path in entries:
            try:
                if kind == "py":
                    code = os.path.basename(path)[len("_bank_accounts_"):-3]
                    pack = bed.load_py_module(path, code, country)
                else:
                    code = (
                        os.path.basename(path)
                        .replace("_bank_accounts_", "")
                        .replace(".yaml", "")
                    )
                    pack = bed.load_yaml(path, code, country, BANKS_DIR)
            except Exception as e:
                print(f"!! LOAD FAIL {path}: {e}")
                cman["banks"][os.path.basename(path)] = {"error": str(e)}
                continue

            bank = pack["bank"]
            bdir = os.path.join(cdir, bank["bank_code"])
            sub = {s: os.path.join(bdir, s) for s in
                   ("letters", "confirmations", "statements", "vaults")}
            for d in sub.values():
                os.makedirs(d, exist_ok=True)

            print(f"\n[{country}] {bank['bank_name']} ({bank['swift_code']}) "
                  f"- {len(pack['accounts'])} accounts, {len(pack['vaults'])} vaults")

            files = []
            files.append(bed.gen_enablement_letter(bank, sub["letters"], country))
            for a in pack["accounts"]:
                files.append(bed.gen_account_confirmation(bank, a, sub["confirmations"]))
                files.append(bed.gen_statement(bank, a, sub["statements"]))
            for v in pack["vaults"]:
                files.append(bed.gen_vault_confirmation(bank, v, pack["accounts"], sub["vaults"]))
                files.append(bed.gen_vault_summary(bank, v, pack["accounts"], sub["vaults"]))

            zf_paths.extend(files)
            cman["banks"][bank["bank_code"]] = {
                "bank_name": bank["bank_name"],
                "swift_code": bank["swift_code"],
                "accounts": len(pack["accounts"]),
                "vaults": len(pack["vaults"]),
                "documents": len(files),
            }

        zip_path = os.path.join(
            cdir, f"{country}_Bank_Edge_Docs_{bed.TIMESTAMP_STR}.zip"
        )
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for fp in zf_paths:
                zf.write(fp, os.path.relpath(fp, cdir))
        cman["zip"] = os.path.basename(zip_path)
        cman["total_documents"] = len(zf_paths)

        with open(os.path.join(cdir, "manifest.json"), "w") as f:
            json.dump(cman, f, indent=2)
        master["countries"][country] = cman
        print(f"\n  {country}: {len(zf_paths)} documents -> {zip_path}")

    with open(os.path.join(root, "master_manifest.json"), "w") as f:
        json.dump(master, f, indent=2)

    total = sum(c["total_documents"] for c in master["countries"].values())
    print("\n" + "=" * 80)
    print(f"ALL DONE: {total} documents across {len(master['countries'])} countries")
    print(f"Output: {root}")


if __name__ == "__main__":
    main()
