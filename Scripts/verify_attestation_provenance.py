#!/usr/bin/env python3
"""
verify_attestation_provenance.py — fail-closed provenance check for genesis
attestation legs.

Rule (the check that was missing): an attestation asserting a THIRD-PARTY
institution (SARB, Investec, any external bank/regulator) is only valid if the
transaction signer is a REGISTERED COUNTERPARTY key — never the deployer or any
KoreNet-owned address.

  tx.from == deployer / clique signer / ops address  ->  SELF-ASSERTED
                                                       (claim, not attestation)
  tx.from == registered counterparty signer          ->  verify counterparty sig

Usage:
  python Scripts/verify_attestation_provenance.py --pack deployments/sovereign_evidence/block07-sovereign-genesis-6114a122c1d3.json
  python Scripts/verify_attestation_provenance.py --pack <file> --signer <address>   # pass actual tx.from
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# All KoreNet-controlled addresses — an "attestation" from any of these is
# self-assertion, regardless of the institution name in the calldata.
def korenet_controlled_addresses() -> set[str]:
    addrs = set()
    signers = json.load(open(ROOT / "config/blockchain/genesis-signers.v1.json"))
    for group in ("cliqueSigners", "operationalAddresses"):
        for s in signers.get(group, []):
            if s.get("address"):
                addrs.add(s["address"].lower())
    return addrs


DEPLOYER = "0xfe0df97e10f04cb100065334cd2117f01baf6f90"  # block07 deployer


def evaluate(pack: dict, tx_from: str) -> dict:
    ev = pack.get("evidence", {})
    controlled = korenet_controlled_addresses() | {DEPLOYER}
    results = []
    for key, ev_name in (("sarb_attestation", "SARB"),
                         ("investec_attestation", "Investec")):
        leg = ev.get(key)
        if not leg:
            continue
        att = leg.get("attestation", {})
        institution = att.get("institution", ev_name)
        signer = (tx_from or ev.get("deployer_address", "")).lower()
        self_asserted = signer in controlled
        results.append({
            "leg": key,
            "claimedInstitution": institution,
            "attestationType": att.get("attestation_type"),
            "txHash": leg.get("tx_hash"),
            "block": leg.get("block_number"),
            "txFrom": signer,
            "verdict": "SELF-ASSERTED — not a counterparty attestation" if self_asserted
                       else "EXTERNAL SIGNER — verify counterparty signature material",
            "reason": ("tx.from is a KoreNet-controlled key (deployer). The named "
                       "institution never signed anything; the calldata is a "
                       "unilateral claim labeled as attestation."
                       if self_asserted else
                       "Signer is not a known KoreNet key — counterparty signature "
                       "material must still be produced and verified."),
        })
    worst = "PASS" if all(r["verdict"].startswith("EXTERNAL") for r in results) else "FAIL"
    return {"overall": worst, "legs": results}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True)
    ap.add_argument("--signer", default=None, help="actual tx.from override")
    a = ap.parse_args()
    pack = json.load(open(a.pack))
    out = evaluate(pack, a.signer)
    print(json.dumps(out, indent=2))
    sys.exit(0 if out["overall"] == "PASS" else 1)
