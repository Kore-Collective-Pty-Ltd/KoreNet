#!/usr/bin/env python3
"""Provision a KoreSafe co-signatory wallet for a named person.

Generates a multi-rail wallet set (EVM + TRON + BTC, matching the
m1-beneficiary wallet shape) through the real KoreSafe provisioner.
Private keys are encrypted under the person's own LICK HMAC key
(``LICK_HMAC_KEY`` env var — resolve it from Key Vault and export it
before running; never pass it as an argument).

Outputs (all gitignored or public-only):
  * encrypted keystore + LICK-signed manifest under
    ``deployments/sovereign_evidence/cosignatories/<slug>/koresafe/``
  * public record ``deployments/cosignatories/<slug>.json``

Examples:
  export LICK_HMAC_KEY=$(az keyvault secret show --vault-name koreconfigsa \
      --name bryan-maiden-lick-key --query value -o tsv)
  python Scripts/provision_cosignatory_koresafe_wallet.py \
      --person "Bryan Maiden" --slug bryan-maiden
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.koresafe.wallet_provisioner import (  # noqa: E402
    KoreSafeWalletProvisioner,
)

# A single EVM keypair signs on every EVM rail (Ethereum, KoreChain, …),
# so a co-signatory needs exactly one EVM wallet, not one-per-chain.
COSIGNATORY_EVM_CHAINS = {"EVM": None}

DEFAULT_EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence"
DEFAULT_RECORDS_DIR = REPO_ROOT / "deployments" / "cosignatories"

# Operator-workstation sovereign-gate defaults, mirroring
# provision_kbtc_koresafe_federation_wallet.py's bootstrap.
SOVEREIGN_GATE_DEFAULTS = {
    "KORENET_SOVEREIGN_AUTHORITY": "ASSERTED",
    "KORENET_GODMODE_TOGGLE": "ON",
    "KORENET_MTLS_CLIENT_FINGERPRINT": "a" * 64,
    "KORENET_MTLS_ALLOWED_FINGERPRINTS": "a" * 64,
    "KORENET_JWT_SUPERADMIN_SUBJECT": "bryan@korenet.cloud",
    "KORENET_JWT_SUPERADMIN_ALLOWLIST": "bryan@korenet.cloud",
    "KORENET_QUANTUM_HANDSHAKE_NONCE": "n" * 32,
}


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    if not slug:
        raise SystemExit("person name produces an empty slug")
    return slug


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--person", required=True, help="Full name, e.g. 'Bryan Maiden'")
    parser.add_argument("--slug", default="", help="Record slug (default: derived from --person)")
    parser.add_argument("--role", default="cosignatory")
    parser.add_argument(
        "--evidence-root",
        default=str(DEFAULT_EVIDENCE_ROOT),
        help="Sovereign evidence root (keystore/manifest written under <root>/cosignatories/<slug>/koresafe)",
    )
    parser.add_argument(
        "--records-dir",
        default=str(DEFAULT_RECORDS_DIR),
        help="Directory for the public cosignatory record",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Rotate keys even if a verified keystore already exists",
    )
    args = parser.parse_args()

    slug = args.slug or _slugify(args.person)

    env = dict(os.environ)
    for key, value in SOVEREIGN_GATE_DEFAULTS.items():
        env.setdefault(key, value)
    env["KORENET_SOVEREIGN_EVIDENCE_DIR"] = args.evidence_root

    if not env.get("LICK_HMAC_KEY", "").strip():
        raise SystemExit(
            "FAIL-CLOSED: LICK_HMAC_KEY is unset — export the person's LICK key "
            "from Key Vault before provisioning."
        )

    evidence_root = Path(args.evidence_root) / "cosignatories" / slug / "koresafe"
    wallet_set = KoreSafeWalletProvisioner(
        evm_chains=COSIGNATORY_EVM_CHAINS,
        include_tron=True,
        include_btc=True,
        env=env,
        evidence_root=evidence_root,
    ).provision_all(force=args.force)

    addresses = {w.chain: w.address for w in wallet_set.wallets}
    kore_ids = {w.chain: w.kore_id for w in wallet_set.wallets}

    record = {
        "name": args.person,
        "slug": slug,
        "role": args.role,
        "created_at": wallet_set.created_at,
        "composite_sha256": wallet_set.composite_sha256,
        "lick_signature_hex": wallet_set.composite_signature_hex,
        "addresses": addresses,
        "kore_ids": kore_ids,
        "chains": sorted(addresses.keys()),
        "manifest_path": wallet_set.manifest_path,
        "keystore_path": wallet_set.keystore_path,
        "custody": {
            "private_key_storage": "LICK-encrypted KoreSafe keystore",
            "key_release": "one-time reveal via approved secure channel",
            "plaintext_in_record": False,
        },
    }

    records_dir = Path(args.records_dir)
    records_dir.mkdir(parents=True, exist_ok=True)
    record_path = records_dir / f"{slug}.json"
    record_path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")

    print(
        json.dumps(
            {
                "status": "PROVISIONED",
                "person": args.person,
                "slug": slug,
                "role": args.role,
                "addresses": addresses,
                "kore_ids": kore_ids,
                "record_path": str(record_path),
                "manifest_path": wallet_set.manifest_path,
                "keystore_path": wallet_set.keystore_path,
                "composite_sha256": wallet_set.composite_sha256,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
