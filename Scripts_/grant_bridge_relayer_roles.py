#!/usr/bin/env python3
"""
Grant least-privilege LockMint bridge roles to the relayer federation/submitter.

This script is run by the **bridge DEFAULT_ADMIN key holder** (currently
0xF20C7A7EC13B326736DD34AeB036D4978f17FFc4). It grants:

  * SIGNER_ROLE  to each of the 3 federation addresses (via addSigner)
  * RELAYER_ROLE to the submitter address (via grantRole)
  * sets the M-of-N threshold (default 2)

on both EscrowVault and LockMintBridge. It does NOT grant DEFAULT_ADMIN to any
relayer key — relayers must never hold bridge governance.

Security / safety:
  * The admin private key is read from KORE_BRIDGE_ADMIN_KEY (or a file via
    KORE_BRIDGE_ADMIN_KEY_FILE) and is NEVER printed or logged.
  * Fail-closed: aborts before sending any tx if the admin key does not actually
    hold DEFAULT_ADMIN_ROLE on a contract.
  * Idempotent: skips any role already granted; safe to re-run.
  * Only public addresses, tx hashes, and resulting role booleans are printed.

Required env:
  KORE_BRIDGE_ADMIN_KEY            0x-prefixed admin private key (or use *_FILE)
Optional env (sane defaults shown):
  KORE_BRIDGE_RPC                  default https://rpc.korenet.cloud
  KORE_BRIDGE_ESCROW_VAULT         default 0x655354c01E6e1BC2EC2fdD8930d23611a57F2d85
  KORE_BRIDGE_LOCK_MINT_BRIDGE     default 0x71227fB374D6Ad79CcbC93769d305DA6aC737c7e
  KORE_BRIDGE_SUBMITTER            default 0xE2eb33397e23ae07C1d42Abd9550a6D690e3179f
  KORE_BRIDGE_FEDERATION           comma-separated 3 addresses (defaults below)
  KORE_BRIDGE_THRESHOLD            default 2
  KORE_BRIDGE_GAS_PRICE_GWEI       default: node-suggested gas price
  KORE_BRIDGE_DRY_RUN              "true" = report planned actions, send nothing

Usage:
  export KORE_BRIDGE_ADMIN_KEY=0x...        # admin key, never committed/printed
  python Scripts/grant_bridge_relayer_roles.py
"""
from __future__ import annotations

import os
import sys
from typing import List

try:
    from eth_account import Account
    from web3 import Web3
    from web3.middleware import ExtraDataToPOAMiddleware
except Exception as exc:  # pragma: no cover
    print("ERROR: web3 + eth-account are required: pip install web3 eth-account", file=sys.stderr)
    raise SystemExit(2) from exc


DEFAULTS = {
    "RPC": "https://rpc.korenet.cloud",
    "ESCROW_VAULT": "0x655354c01E6e1BC2EC2fdD8930d23611a57F2d85",
    "LOCK_MINT_BRIDGE": "0x71227fB374D6Ad79CcbC93769d305DA6aC737c7e",
    "SUBMITTER": "0xE2eb33397e23ae07C1d42Abd9550a6D690e3179f",
    "FEDERATION": ",".join([
        "0x3f2c0207CfA86a7530Fb49a96AbbDACc8A488801",
        "0xE55848e3bb5750039c102AE72Ae3959ce386B169",
        "0xB7ADb6aA6A6089168eb4cffb83b982ECD22541De",
    ]),
    "THRESHOLD": "2",
}

# Minimal ABI covering AccessControl + federation management on both contracts.
ABI = [
    {"type": "function", "name": "hasRole", "stateMutability": "view",
     "inputs": [{"type": "bytes32"}, {"type": "address"}], "outputs": [{"type": "bool"}]},
    {"type": "function", "name": "threshold", "stateMutability": "view",
     "inputs": [], "outputs": [{"type": "uint256"}]},
    {"type": "function", "name": "signerCount", "stateMutability": "view",
     "inputs": [], "outputs": [{"type": "uint256"}]},
    {"type": "function", "name": "addSigner", "stateMutability": "nonpayable",
     "inputs": [{"name": "signer", "type": "address"}], "outputs": []},
    {"type": "function", "name": "setThreshold", "stateMutability": "nonpayable",
     "inputs": [{"name": "newThreshold", "type": "uint256"}], "outputs": []},
    {"type": "function", "name": "grantRole", "stateMutability": "nonpayable",
     "inputs": [{"type": "bytes32"}, {"type": "address"}], "outputs": []},
]


def _read_admin_key() -> str:
    key = os.environ.get("KORE_BRIDGE_ADMIN_KEY", "").strip()
    if not key:
        path = os.environ.get("KORE_BRIDGE_ADMIN_KEY_FILE", "").strip()
        if path and os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as fh:
                key = fh.read().strip()
    if not key:
        print(
            "FATAL (fail-closed): admin key not provided. Set KORE_BRIDGE_ADMIN_KEY "
            "(or KORE_BRIDGE_ADMIN_KEY_FILE). The key is never printed.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    if not key.startswith("0x"):
        key = "0x" + key
    return key


def main() -> int:
    rpc = os.environ.get("KORE_BRIDGE_RPC", DEFAULTS["RPC"]).strip()
    threshold = int(os.environ.get("KORE_BRIDGE_THRESHOLD", DEFAULTS["THRESHOLD"]))
    dry_run = os.environ.get("KORE_BRIDGE_DRY_RUN", "").strip().lower() == "true"
    submitter = Web3.to_checksum_address(
        os.environ.get("KORE_BRIDGE_SUBMITTER", DEFAULTS["SUBMITTER"]))
    federation = [
        Web3.to_checksum_address(a.strip())
        for a in os.environ.get("KORE_BRIDGE_FEDERATION", DEFAULTS["FEDERATION"]).split(",")
        if a.strip()
    ]
    if len(set(federation)) != 3:
        print(f"FATAL: expected 3 distinct federation addresses, got {federation}", file=sys.stderr)
        return 2

    contracts = {
        "EscrowVault": Web3.to_checksum_address(
            os.environ.get("KORE_BRIDGE_ESCROW_VAULT", DEFAULTS["ESCROW_VAULT"])),
        "LockMintBridge": Web3.to_checksum_address(
            os.environ.get("KORE_BRIDGE_LOCK_MINT_BRIDGE", DEFAULTS["LOCK_MINT_BRIDGE"])),
    }

    w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 30}))
    w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    if not w3.is_connected():
        print(f"FATAL: cannot connect to RPC {rpc}", file=sys.stderr)
        return 2

    admin = Account.from_key(_read_admin_key())  # key stays in memory only
    chain_id = w3.eth.chain_id
    gp_gwei = os.environ.get("KORE_BRIDGE_GAS_PRICE_GWEI", "").strip()
    gas_price = w3.to_wei(gp_gwei, "gwei") if gp_gwei else w3.eth.gas_price

    DEFAULT_ADMIN_ROLE = b"\x00" * 32
    SIGNER_ROLE = w3.keccak(text="SIGNER_ROLE")
    RELAYER_ROLE = w3.keccak(text="RELAYER_ROLE")

    print(f"RPC={rpc}  chainId={chain_id}  block={w3.eth.block_number}")
    print(f"Admin signer: {admin.address}  (gasPrice={w3.from_wei(gas_price,'gwei')} gwei)")
    print(f"Submitter:    {submitter}")
    print(f"Federation:   {federation}")
    print(f"Threshold:    {threshold}   dry_run={dry_run}\n")

    nonce = w3.eth.get_transaction_count(admin.address, "pending")
    failures = 0

    def send(contract, fn_name, *args, label=""):
        nonlocal nonce, failures
        fn = getattr(contract.functions, fn_name)(*args)
        if dry_run:
            print(f"  [DRY-RUN] would send {label}")
            return
        tx = fn.build_transaction({
            "from": admin.address,
            "nonce": nonce,
            "chainId": chain_id,
            "gasPrice": gas_price,
        })
        # estimate gas with a safety buffer
        try:
            tx["gas"] = int(w3.eth.estimate_gas(tx) * 1.25)
        except Exception:
            tx["gas"] = 250000
        signed = admin.sign_transaction(tx)
        h = w3.eth.send_raw_transaction(signed.raw_transaction)
        rcpt = w3.eth.wait_for_transaction_receipt(h, timeout=120)
        nonce += 1
        ok = rcpt.status == 1
        failures += 0 if ok else 1
        print(f"  {'OK ' if ok else 'FAIL'} {label}  tx={h.hex()} block={rcpt.blockNumber}")

    for name, addr in contracts.items():
        c = w3.eth.contract(address=addr, abi=ABI)
        print(f"=== {name} {addr} ===")

        # Fail-closed: admin key MUST be the on-chain DEFAULT_ADMIN.
        if not c.functions.hasRole(DEFAULT_ADMIN_ROLE, admin.address).call():
            print(f"  ABORT: {admin.address} is NOT DEFAULT_ADMIN on {name}; "
                  f"refusing to send (fail-closed).")
            failures += 1
            continue

        cur_signers = c.functions.signerCount().call()
        cur_threshold = c.functions.threshold().call()
        print(f"  current signerCount={cur_signers} threshold={cur_threshold}")

        # 1) federation signers
        for fed in federation:
            if c.functions.hasRole(SIGNER_ROLE, fed).call():
                print(f"  skip addSigner({fed}) — already SIGNER")
            else:
                send(c, "addSigner", fed, label=f"addSigner({fed})")

        # 2) submitter relayer role
        if c.functions.hasRole(RELAYER_ROLE, submitter).call():
            print(f"  skip grantRole(RELAYER,{submitter}) — already RELAYER")
        else:
            send(c, "grantRole", RELAYER_ROLE, submitter,
                 label=f"grantRole(RELAYER_ROLE,{submitter})")

        # 3) threshold (only if changed and not exceeding signerCount)
        new_signer_count = c.functions.signerCount().call() if not dry_run else cur_signers + len(federation)
        if threshold > new_signer_count:
            print(f"  skip setThreshold({threshold}) — exceeds signerCount {new_signer_count}")
        elif c.functions.threshold().call() == threshold:
            print(f"  skip setThreshold({threshold}) — already set")
        else:
            send(c, "setThreshold", threshold, label=f"setThreshold({threshold})")
        print()

    # Verification pass
    print("=== verification ===")
    for name, addr in contracts.items():
        c = w3.eth.contract(address=addr, abi=ABI)
        print(f"[{name}] threshold={c.functions.threshold().call()} "
              f"signerCount={c.functions.signerCount().call()}")
        print(f"  submitter {submitter} RELAYER={c.functions.hasRole(RELAYER_ROLE, submitter).call()}")
        for fed in federation:
            print(f"  {fed} SIGNER={c.functions.hasRole(SIGNER_ROLE, fed).call()}")

    if failures:
        print(f"\nCompleted with {failures} failure(s).", file=sys.stderr)
        return 1
    print("\nAll grants applied / already present.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
