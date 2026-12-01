#!/usr/bin/env python3
"""Regenerate bank-side enablement letters for banks with no credentials in
Key Vault koreconfigsa (register: bank_credentials_register_20261030.csv).

Adds the explicit online-banking-portal-user request (section 2) introduced
in bank_edge_docs.py. Writes into the existing bank_edge_docs tree.
"""

import os

import bank_edge_docs as bed
from generate_country_bank_docs import BANKS, BANKS_DIR

OUT_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "bank_edge_docs_20261030_100423")

# Banks with zero usable credentials in koreconfigsa (+ Macquarie, AU).
MISSING = {
    "UG": {"bank_of_uganda", "stanbic_uganda", "equity_uganda", "absa_uganda",
           "diamond_trust_uganda", "exim_uganda"},
    "NL": {"ing"},
    "GB": {"barclays", "hsbc_uk", "lloyds", "trust"},
    "US": {"wells_fargo"},
}

EXTRA = []


def key_of(path):
    base = os.path.basename(path)
    base = base[:-3] if base.endswith(".py") else base
    return base.replace("_bank_accounts_", "").replace(".yaml", "")


def main():
    produced = []
    for country, entries in BANKS.items():
        want = MISSING.get(country, set())
        for kind, path in entries:
            if key_of(path) not in want and os.path.basename(path) not in want:
                continue
            if kind == "py":
                code = key_of(path)
                pack = bed.load_py_module(path, code, country)
            else:
                code = os.path.basename(path).replace("_bank_accounts_", "").replace(".yaml", "")
                pack = bed.load_yaml(path, code, country, BANKS_DIR)
            out_dir = os.path.join(OUT_ROOT, country, pack["bank"]["bank_code"], "letters")
            os.makedirs(out_dir, exist_ok=True)
            print(f"[{country}] {pack['bank']['bank_name']}")
            produced.append(bed.gen_enablement_letter(pack["bank"], out_dir, country))

    for country, kind, rel, code in EXTRA:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), rel)
        pack = bed.load_py_module(path, code, country)
        out_dir = os.path.join(OUT_ROOT, country, pack["bank"]["bank_code"], "letters")
        os.makedirs(out_dir, exist_ok=True)
        print(f"[{country}] {pack['bank']['bank_name']}")
        produced.append(bed.gen_enablement_letter(pack["bank"], out_dir, country))

    print(f"\n{len(produced)} enablement letters regenerated")


if __name__ == "__main__":
    main()
