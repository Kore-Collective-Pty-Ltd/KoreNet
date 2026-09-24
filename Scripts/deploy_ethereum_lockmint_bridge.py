#!/usr/bin/env python3
"""Deploy Ethereum mainnet LockMintBridge + WrappedKUSD and register KUSDv2 corridor."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from eth_account import Account
from web3 import Web3

REPO = Path(__file__).resolve().parents[1]
BRIDGE_JSON = REPO / "KoreNet.Blockchain/artifacts/contracts/bridge/LockMintBridge.sol/LockMintBridge.json"
WRAPPED_JSON = REPO / "KoreNet.Blockchain/artifacts/contracts/bridge/WrappedAsset.sol/WrappedAsset.json"
KUSDV2 = "0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512"
KORECHAIN_ID = 7777
OUT = REPO / "KoreNet.Blockchain/deployments/lockmint-bridge-ethereum-mainnet.json"


def pk(raw: str) -> str:
    raw = raw.strip()
    return raw if raw.startswith("0x") else "0x" + raw


def deploy(w3, acct, artifact_path, *args):
    art = json.loads(artifact_path.read_text(encoding="utf-8"))
    contract = w3.eth.contract(abi=art["abi"], bytecode=art["bytecode"])
    tx = contract.constructor(*args).build_transaction(
        {
            "from": acct.address,
            "nonce": w3.eth.get_transaction_count(acct.address),
            "chainId": w3.eth.chain_id,
            "gasPrice": w3.eth.gas_price,
        }
    )
    if "gas" not in tx:
        tx["gas"] = 6_000_000
    signed = acct.sign_transaction(tx)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=300)
    if receipt.status != 1:
        raise RuntimeError(f"deploy reverted {tx_hash.hex()}")
    addr = receipt.contractAddress
    print("deployed", artifact_path.name, addr, tx_hash.hex())
    return Web3.to_checksum_address(addr)


def main():
    infura = os.environ["INFURA_API_KEY"]
    deployer_pk = pk(os.environ["DEPLOYER_PRIVATE_KEY"])
    w3 = Web3(Web3.HTTPProvider(f"https://mainnet.infura.io/v3/{infura}"))
    acct = Account.from_key(deployer_pk)
    bal = w3.eth.get_balance(acct.address)
    print("deployer", acct.address, "eth", bal / 1e18)
    min_wei = int(os.environ.get("MIN_DEPLOYER_ETH_WEI", str(int(0.05 * 1e18))))
    if bal < min_wei:
        print(f"AWAITING_FUNDING: need >= {min_wei} wei on {acct.address}")
        sys.exit(2)

    bridge_addr = os.environ.get("ETHEREUM_LOCKMINT_BRIDGE", "").strip()
    if bridge_addr:
        code = w3.eth.get_code(Web3.to_checksum_address(bridge_addr))
        if len(code) > 2:
            print("bridge_exists", bridge_addr)
            sys.exit(0)

    admin = acct.address
    threshold = 1
    bridge = deploy(w3, acct, BRIDGE_JSON, admin, threshold)
    wrapped = deploy(
        w3,
        acct,
        WRAPPED_JSON,
        "Kore Bridged KUSD",
        "kKUSD",
        6,
        KORECHAIN_ID,
        Web3.to_checksum_address(KUSDV2),
        admin,
    )

    bridge_art = json.loads(BRIDGE_JSON.read_text(encoding="utf-8"))
    bridge_c = w3.eth.contract(address=bridge, abi=bridge_art["abi"])
    relayer_role = bridge_c.functions.RELAYER_ROLE().call()
    bridge_role_fn = w3.eth.contract(
        address=wrapped, abi=json.loads(WRAPPED_JSON.read_text())["abi"]
    ).functions.BRIDGE_ROLE()

    for fn_name, args in [
        ("grantRole", (relayer_role, acct.address)),
        ("registerAsset", (KORECHAIN_ID, Web3.to_checksum_address(KUSDV2), wrapped)),
    ]:
        fn = bridge_c.functions[fn_name](*args)
        tx = fn.build_transaction(
            {
                "from": acct.address,
                "nonce": w3.eth.get_transaction_count(acct.address),
                "chainId": w3.eth.chain_id,
                "gas": 500000,
                "gasPrice": w3.eth.gas_price,
            }
        )
        signed = acct.sign_transaction(tx)
        h = w3.eth.send_raw_transaction(signed.raw_transaction)
        w3.eth.wait_for_transaction_receipt(h, timeout=180)
        print(fn_name, h.hex())

    wrapped_c = w3.eth.contract(
        address=wrapped, abi=json.loads(WRAPPED_JSON.read_text())["abi"]
    )
    br = wrapped_c.functions.BRIDGE_ROLE().call()
    fn = wrapped_c.functions.grantRole(br, bridge)
    tx = fn.build_transaction(
        {
            "from": acct.address,
            "nonce": w3.eth.get_transaction_count(acct.address),
            "chainId": w3.eth.chain_id,
            "gas": 200000,
            "gasPrice": w3.eth.gas_price,
        }
    )
    signed = acct.sign_transaction(tx)
    h = w3.eth.send_raw_transaction(signed.raw_transaction)
    w3.eth.wait_for_transaction_receipt(h, timeout=180)
    print("grantRole BRIDGE on wrapped", h.hex())

    OUT.write_text(
        json.dumps(
            {
                "network": {"chainId": 1, "name": "ethereum"},
                "deployer": acct.address,
                "contracts": {"LockMintBridge": bridge, "WrappedKUSD": wrapped},
                "originChainId": KORECHAIN_ID,
                "originToken": KUSDV2,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print("written", OUT)


if __name__ == "__main__":
    main()
