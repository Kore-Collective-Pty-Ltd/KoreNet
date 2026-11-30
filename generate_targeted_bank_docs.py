#!/usr/bin/env python3
"""Generate bank_edge_docs_all packs for specific correspondent BICs.

Targets the banks that have live KoreNet namespaces but were cut by the
per-country caps in generate_global_bank_docs.py:

  BOJPJPJT  Bank of Japan            (ASIA/Japan (JP))
  BOTKJPJT  MUFG Bank                (ASIA/Japan (JP))
  MHCBJPJT  Mizuho Bank              (ASIA/Japan (JP))
  SMBCJPJT  Sumitomo Mitsui Banking  (ASIA/Japan (JP))
  BBVAESMM  BBVA S.A. (Spain)        (EUROPE/Spain (ES))
  BCMRMXMM  BBVA Mexico              (AMERICAS/Mexico (MX))

Output goes straight into bank_edge_docs_all/<CONTINENT>/<Country (CC)>/
<Bank Name (BIC)>/{letters,confirmations,statements,vaults} matching the
combine_bank_edge_docs.py layout. Idempotent: existing bank dirs are replaced.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bank_edge_docs as bed
from generate_global_bank_docs import build_pack, ok_entry, CORR_DIR

REPO = os.path.dirname(os.path.abspath(__file__))
OUT_ROOT = os.path.join(REPO, "bank_edge_docs_all")

CONTINENT = {
    "JP": "ASIA", "ES": "EUROPE", "MX": "AMERICAS",
}
ISO = {"JP": "Japan", "ES": "Spain", "MX": "Mexico"}

TARGETS = ["BOJPJPJT", "BOTKJPJT", "MHCBJPJT", "SMBCJPJT",
           "BBVAESMM", "BCMRMXMM"]


def find_entry(bic):
    for fn in os.listdir(CORR_DIR):
        if not fn.endswith(".json"):
            continue
        d = json.load(open(os.path.join(CORR_DIR, fn), encoding="utf-8"))
        e = d.get("correspondents", {}).get(bic)
        if e:
            return e, fn
    return None, None


def bank_dir_name(entry):
    name = (entry.get("bankName") or entry["swiftBic"]).title()
    bad = '<>:"/\\|?*'
    name = "".join(" " if ch in bad else ch for ch in name).strip()
    return f"{name} ({entry['swiftBic']})"


def main():
    made = []
    for bic in TARGETS:
        entry, src = find_entry(bic)
        if not entry:
            print(f"{bic}: NOT FOUND in correspondents")
            continue
        if not ok_entry(entry):
            print(f"{bic}: skipped (blocked/sanctioned)")
            continue
        country = (entry.get("country") or "").upper()
        cont = CONTINENT.get(country, "OTHER")
        cdir = os.path.join(OUT_ROOT, cont, f"{ISO.get(country, country)} ({country})")
        bdir = os.path.join(cdir, bank_dir_name(entry))
        if os.path.exists(bdir):
            import shutil
            shutil.rmtree(bdir)
        sub = {s: os.path.join(bdir, s) for s in
               ("letters", "confirmations", "statements", "vaults")}
        for d in sub.values():
            os.makedirs(d, exist_ok=True)
        pack = build_pack(entry, country)
        bank = pack["bank"]
        files = [bed.gen_enablement_letter(bank, sub["letters"], country)]
        for a in pack["accounts"]:
            files.append(bed.gen_account_confirmation(bank, a, sub["confirmations"]))
            files.append(bed.gen_statement(bank, a, sub["statements"]))
        for v in pack["vaults"]:
            files.append(bed.gen_vault_confirmation(bank, v, pack["accounts"], sub["vaults"]))
            files.append(bed.gen_vault_summary(bank, v, pack["accounts"], sub["vaults"]))
        made.append((bic, entry.get("bankName"), bdir, len(files), src))
        print(f"{bic}: {len(files)} docs -> {os.path.relpath(bdir, REPO)}")

    print(f"\n{len(made)} packs generated")


if __name__ == "__main__":
    main()
