#!/usr/bin/env python3
"""
Build the korechain-mainnet genesis.json for chainId 7777.

Clique PoA genesis:
  - 3 signers baked into extraData (Zaheer, BryanMaiden, Guy)
  - 5-second block period (matches protocol 7.7.7 spec)
  - KoreStableV2 predeployed in alloc when compiled bytecode +
    storage layout is supplied (M1 must exist before block 7)

Inputs (env or CLI):
  SIGNER_ZAHEER, SIGNER_BRYAN, SIGNER_GUY   - checksummed addresses
  M1_CODE_FILE                             - path to compiled runtime bytecode hex
  M1_STORAGE_FILE                          - optional JSON storage layout
  LOCK_VAULT_ADDRESS, FLOAT_ADDRESS        - ETH-funded ops/vault accounts
  GENESIS_OUT                              - output path (default config/blockchain/korechain-mainnet-genesis.json)

The output is a Besu-compatible genesis file. Code hash verification
against the estate declaration happens in RB-KORECHAIN-MONETARY-REDEPLOY-001
(PREDEPLOYED mode).
"""
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO_ROOT / "config" / "blockchain" / "korechain-mainnet-genesis.json"

CHAIN_ID = 7777
BLOCK_PERIOD = 5
EPOCH_LENGTH = 30000

# Default signers from genesis_signer_keygen.py run 2026-09-25
DEFAULT_SIGNERS = {
    "Zaheer": "0x6DCd384aC1B1ad5E49C62250F592a8f46CBE3D3F",
    "BryanMaiden": "0x51773816C630EAa6bE4C4D6578E63421C376C60a",
    "Guy": "0x0147853dD3C10852a865f9A423Ef8B2B98a8a314",
}

M1_PRECOMPILE_SLOT = "0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512"  # historical M1 address - reuse for registry continuity


def clique_extra_data(signers: list[str]) -> str:
    vanity = "0" * 64
    seal = "0" * 130
    return "0x" + vanity + "".join(s.lower().replace("0x", "") for s in signers) + seal


def main() -> int:
    signers = [
        os.environ.get("SIGNER_ZAHEER", DEFAULT_SIGNERS["Zaheer"]),
        os.environ.get("SIGNER_BRYAN", DEFAULT_SIGNERS["BryanMaiden"]),
        os.environ.get("SIGNER_GUY", DEFAULT_SIGNERS["Guy"]),
    ]

    alloc: dict[str, dict] = {}
    # Gas funding for signers + ops addresses (zero-gas network but balances
    # keep tooling sane).
    gas_balance = hex(10**24)  # 1M ETH-equivalent wei
    for addr in signers:
        alloc[addr.lower()] = {"balance": gas_balance}
    for env_name in ("LOCK_VAULT_ADDRESS", "FLOAT_ADDRESS", "SUPERADMIN_ADDRESS"):
        addr = os.environ.get(env_name)
        if addr:
            alloc[addr.lower()] = {"balance": gas_balance}

    # M1 predeploy — runtime code must be supplied post-compile; storage
    # carries the genesis supply distribution matching the supply schedule.
    code_file = os.environ.get("M1_CODE_FILE")
    if code_file:
        code = Path(code_file).read_text().strip()
        if not code.startswith("0x"):
            code = "0x" + code
        entry: dict = {"balance": "0x0", "code": code}
        storage_file = os.environ.get("M1_STORAGE_FILE")
        if storage_file:
            entry["storage"] = json.loads(Path(storage_file).read_text())
        alloc[M1_PRECOMPILE_SLOT.lower()] = entry
    else:
        print("[warn] M1_CODE_FILE not set - genesis will have NO predeployed "
              "M1; ceremony must then use DEPLOY_JOB mode in blocks 1-5", file=sys.stderr)

    genesis = {
        "config": {
            "chainId": CHAIN_ID,
            "homesteadBlock": 0,
            "eip150Block": 0,
            "eip155Block": 0,
            "eip158Block": 0,
            "byzantiumBlock": 0,
            "constantinoplefixBlock": 0,
            "istanbulBlock": 0,
            "berlinBlock": 0,
            "londonBlock": 0,
            "zeroBaseFee": True,
            "clique": {
                "blockperiodseconds": BLOCK_PERIOD,
                "epochlength": EPOCH_LENGTH,
            },
        },
        "nonce": "0x0",
        "timestamp": "0x0",
        "extraData": clique_extra_data(signers),
        "gasLimit": "0x1fffffffffffff",
        "difficulty": "0x1",
        "mixHash": "0x0000000000000000000000000000000000000000000000000000000000000000",
        "coinbase": "0x0000000000000000000000000000000000000000",
        "alloc": alloc,
    }

    out = Path(os.environ.get("GENESIS_OUT", DEFAULT_OUT))
    out.write_text(json.dumps(genesis, indent=2))
    print(json.dumps({
        "out": str(out),
        "chainId": CHAIN_ID,
        "signers": signers,
        "extraData": genesis["extraData"],
        "m1Predeployed": bool(code_file),
        "allocEntries": len(alloc),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
