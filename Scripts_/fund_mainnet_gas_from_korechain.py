#!/usr/bin/env python3
"""KoreChain native ETH lock + mainnet LockMint relay for gas funding / withdrawals."""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.request
from pathlib import Path

from eth_account import Account
from eth_account.messages import encode_defunct
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

# W6-PY-EXEC: durable dedupe on the KoreBridge cross-chain release POST —
# keyed on the lock tx hash so a rerun cannot release the same lock twice.
from payment_idempotency import (  # noqa: E402
    PaymentGuard,
    record_script_decision,
)

_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD

KORECHAIN_ID = int(os.environ.get("KORECHAIN_ID", "7777"))
ARTIFACT_DIR = Path(os.environ.get("ARTIFACT_DIR", "/artifacts"))


def pk(raw: str) -> str:
    raw = raw.strip()
    return raw if raw.startswith("0x") else "0x" + raw


def send_tx(w3, acct, tx, timeout=600):
    signed = acct.sign_transaction(tx)
    h = w3.eth.send_raw_transaction(signed.raw_transaction)
    rc = w3.eth.wait_for_transaction_receipt(h, timeout=timeout)
    return h.hex(), rc


def parse_locked(w3, receipt, vault_addr):
    if receipt.logs:
        for log in receipt.logs:
            if len(log.topics) < 4:
                continue
            try:
                data = bytes(log.data)
                return {
                    "lock_id": int.from_bytes(log.topics[1], "big"),
                    "asset": Web3.to_checksum_address("0x" + log.topics[2].hex()[-40:]),
                    "depositor": Web3.to_checksum_address("0x" + log.topics[3].hex()[-40:]),
                    "amount": int.from_bytes(data[0:32], "big"),
                    "dest_chain_id": int.from_bytes(data[32:64], "big"),
                    "dest_recipient": data[64:96],
                }
            except Exception as exc:
                print("parse_log_warn", exc)
    return None


def ensure_keth_bridge_role(dst, deployer_pk, bridge_addr, keth_addr):
    acct = Account.from_key(deployer_pk)
    wa_abi = json.loads((ARTIFACT_DIR / "WrappedAsset.json").read_text(encoding="utf-8"))["abi"]
    wc = dst.eth.contract(address=Web3.to_checksum_address(keth_addr), abi=wa_abi)
    bridge_role = wc.functions.BRIDGE_ROLE().call()
    if wc.functions.hasRole(bridge_role, Web3.to_checksum_address(bridge_addr)).call():
        print("keth_bridge_role_ok")
        return
    fn = wc.functions.grantRole(bridge_role, Web3.to_checksum_address(bridge_addr))
    tx = fn.build_transaction({
        "from": acct.address,
        "nonce": dst.eth.get_transaction_count(acct.address, "pending"),
        "chainId": dst.eth.chain_id,
        "gas": 200000,
        "gasPrice": dst.eth.gas_price,
    })
    h, rc = send_tx(dst, acct, tx)
    print("grantBridge_keth", h, rc.status)


def ensure_bridge_relayer(dst, deployer_pk, bridge_addr, bridge_abi):
    acct = Account.from_key(deployer_pk)
    bc = dst.eth.contract(address=Web3.to_checksum_address(bridge_addr), abi=bridge_abi)
    relayer_role = bc.functions.RELAYER_ROLE().call()
    if bc.functions.hasRole(relayer_role, acct.address).call():
        print("bridge_relayer_ok")
        return
    for fn, label in [
        (bc.functions.addSigner(acct.address), "addSigner"),
        (bc.functions.grantRole(relayer_role, acct.address), "grantRelayer"),
    ]:
        try:
            tx = fn.build_transaction({
                "from": acct.address,
                "nonce": dst.eth.get_transaction_count(acct.address, "pending"),
                "chainId": dst.eth.chain_id,
                "gas": 300000,
                "gasPrice": dst.eth.gas_price,
            })
            h, rc = send_tx(dst, acct, tx, timeout=120)
            print(label, h, rc.status)
        except Exception as exc:
            print(label, "WARN", exc)


def relay_mint(dst, bridge_addr, bridge_abi, deployer_pk, lock):
    acct = Account.from_key(deployer_pk)
    c = dst.eth.contract(address=Web3.to_checksum_address(bridge_addr), abi=bridge_abi)
    recipient = Web3.to_checksum_address("0x" + lock["dest_recipient"][-20:].hex())
    ak = c.functions.assetKey(KORECHAIN_ID, lock["asset"]).call()
    reg = c.functions.registrations(ak).call()
    if not reg[3]:
        raise RuntimeError("wrapped asset disabled")
    digest = c.functions.mintDigest(KORECHAIN_ID, lock["lock_id"], reg[0], recipient, lock["amount"]).call()
    digest_bytes = bytes(digest) if not isinstance(digest, (bytes, bytearray)) else bytes(digest)
    sig = Account.sign_message(encode_defunct(primitive=digest_bytes), private_key=deployer_pk).signature
    threshold = int(c.functions.threshold().call())
    fn = c.functions.mintFromLock(
        KORECHAIN_ID, lock["lock_id"], lock["asset"], recipient, lock["amount"], [bytes(sig)][:threshold],
    )
    tx = fn.build_transaction({
        "from": acct.address,
        "nonce": dst.eth.get_transaction_count(acct.address, "pending"),
        "chainId": dst.eth.chain_id,
        "gas": 900000,
        "gasPrice": dst.eth.gas_price,
    })
    h, rc = send_tx(dst, acct, tx)
    print("mintFromLock", h, rc.status, "recipient", recipient, "amount", lock["amount"] / 1e18)
    if rc.status != 1:
        raise RuntimeError(f"mintFromLock reverted {h}")
    return h


def korebridge_eth_release(bridge_url, lock_hash, from_addr, to_addr, amount_eth):
    payload = {
        "koreId": f"ETH-WD-{lock_hash[2:10].upper()}",
        "sourceChain": "korechain",
        "destinationChain": "ethereum",
        "fromAddress": from_addr,
        "toAddress": to_addr,
        "amount": amount_eth,
        "currency": "ETH",
        "metadata": {"source_tx_hash": lock_hash, "escrow_tx_hash": lock_hash, "leg": "native-eth-withdrawal"},
        "enableEscrow": True,
        "enableOracle": True,
        "enableRouter": True,
        "enableKoreNow": True,
        "enableUniversalLick": True,
        "personaIds": ["koresafe", "korebridge"],
    }
    _payment_id = f"KOREBRIDGE-ETH-RELEASE:{lock_hash}:{to_addr}:{amount_eth}"
    _instruction = {
        "koreId": payload["koreId"], "sourceChain": "korechain",
        "destinationChain": "ethereum", "fromAddress": from_addr,
        "toAddress": to_addr, "amount": amount_eth, "currency": "ETH",
        "source_tx_hash": lock_hash,
    }
    try:
        _claim = _get_payment_guard().claim(
            _payment_id, _instruction, channel="CrossChain/transfer")
    except Exception as _gexc:
        raise RuntimeError(
            f"IDEMPOTENCY_GUARD {type(_gexc).__name__}: {_gexc}") from _gexc
    if _claim.status == "duplicate":
        print("korebridge SKIP: lock already released and acknowledged")
        return {"status": "ALREADY_DISPATCHED", "dedupeSkipped": True}
    if _claim.status == "indeterminate":
        raise RuntimeError(
            "IDEMPOTENCY_GUARD IndeterminateSubmission: prior release "
            "outcome unknown — reconcile, never auto-resubmit")

    req = urllib.request.Request(
        f"{bridge_url.rstrip('/')}/api/CrossChain/transfer",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            body = resp.read().decode()
            print("korebridge", body[:2500])
            _code = resp.status
            try:
                _get_payment_guard().finish(
                    _payment_id, _instruction, "acknowledged",
                    detail=f"HTTP {_code}")
            except Exception:
                pass
            record_script_decision(
                scope=f"korebridge-release:{lock_hash}",
                decision="accept_for_purpose",
                rule_id="CROSSCHAIN_ETH_RELEASE",
                evidence_ref=f"api:{payload['koreId']}",
                next_authorised_action=(
                    "verify destination-chain credit (native ETH or kETH) "
                    "before treating the release as settled"),
                service="fund_mainnet_gas_from_korechain",
            )
            return json.loads(body)
    except urllib.error.HTTPError as _he:
        try:
            _get_payment_guard().finish(
                _payment_id, _instruction,
                "rejected" if 400 <= _he.code < 500 else "indeterminate",
                detail=f"HTTP {_he.code}")
        except Exception:
            pass
        raise


def lock_native_eth_to_dest():
    kore_rpc = os.environ["KORECHAIN_RPC_URL"]
    eth_rpc = os.environ.get("ETHEREUM_RPC_URL", "https://ethereum-rpc.publicnode.com")
    dest = Web3.to_checksum_address(os.environ["DEST_ADDRESS"])
    native_eth = float(os.environ.get("LOCK_NATIVE_ETH", "1000"))
    wei = Web3.to_wei(native_eth, "ether")
    operator_pk = pk(os.environ["OPERATOR_PRIVATE_KEY"])
    deployer_pk = pk(os.environ.get("DEPLOYER_PRIVATE_KEY", os.environ["OPERATOR_PRIVATE_KEY"]))
    vault_addr = os.environ["KORECHAIN_ESCROW_VAULT"]
    bridge_addr = Web3.to_checksum_address(os.environ["ETHEREUM_LOCKMINT_BRIDGE"])
    keth_addr = Web3.to_checksum_address(os.environ.get("KETH_WRAPPED", "0xeEc6f8E8E653993880b80A530aBCB66F39B613ea"))

    src = Web3(Web3.HTTPProvider(kore_rpc))
    src.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    dst = Web3(Web3.HTTPProvider(eth_rpc))
    op = Account.from_key(operator_pk)
    bridge_abi = json.loads((ARTIFACT_DIR / "LockMintBridge.json").read_text(encoding="utf-8"))["abi"]
    keth_abi = [{"inputs": [{"name": "a", "type": "address"}], "name": "balanceOf", "outputs": [{"type": "uint256"}], "type": "function"}]
    keth_c = dst.eth.contract(address=keth_addr, abi=keth_abi)

    print("operator_kc", op.address, src.eth.get_balance(op.address) / 1e18)
    print("dest_before native", dst.eth.get_balance(dest) / 1e18, "kETH", keth_c.functions.balanceOf(dest).call() / 1e18)

    ensure_keth_bridge_role(dst, deployer_pk, bridge_addr, keth_addr)
    ensure_bridge_relayer(dst, deployer_pk, bridge_addr, bridge_abi)

    op_bal = src.eth.get_balance(op.address)
    gas_reserve = int(0.05 * 1e18)
    if op_bal < wei + gas_reserve:
        print("BLOCKED operator insufficient KoreChain ETH", op_bal / 1e18, "need", (wei + gas_reserve) / 1e18)
        sys.exit(3)

    vault_abi = [{
        "inputs": [{"name": "destChainId", "type": "uint256"}, {"name": "destRecipient", "type": "bytes32"}],
        "name": "lockNative",
        "outputs": [{"name": "lockId", "type": "uint256"}],
        "stateMutability": "payable",
        "type": "function",
    }]
    dest_recipient = b"\x00" * 12 + bytes.fromhex(dest[2:])
    vault = src.eth.contract(address=Web3.to_checksum_address(vault_addr), abi=vault_abi)
    tx = vault.functions.lockNative(1, dest_recipient).build_transaction({
        "from": op.address,
        "nonce": src.eth.get_transaction_count(op.address),
        "chainId": src.eth.chain_id,
        "gas": 300000,
        "gasPrice": src.eth.gas_price,
        "value": wei,
    })
    lh, lr = send_tx(src, op, tx)
    print("lock_native_tx", lh, lr.status, native_eth, "ETH to", dest)
    if lr.status != 1:
        print("BLOCKED lockNative failed")
        sys.exit(4)

    lock = parse_locked(src, lr, vault_addr)
    print("parsed_lock", lock)
    if not lock:
        print("BLOCKED parse lock")
        sys.exit(5)

    try:
        relay_mint(dst, bridge_addr, bridge_abi, deployer_pk, lock)
    except Exception as exc:
        print("relay_mint_failed", exc)

    bridge_url = os.environ.get("KOREBRIDGE_INTERNAL_URL", "").strip()
    if bridge_url:
        try:
            korebridge_eth_release(bridge_url, lh, op.address, dest, native_eth)
        except Exception as exc:
            print("korebridge_failed", exc)

    deadline = time.time() + int(os.environ.get("DEST_POLL_SECONDS", "900"))
    while time.time() < deadline:
        nat = dst.eth.get_balance(dest) / 1e18
        kbal = keth_c.functions.balanceOf(dest).call() / 1e18
        print("dest_poll native", nat, "kETH", kbal)
        if nat >= native_eth * 0.95 or kbal >= native_eth * 0.95:
            print("SUCCESS", dest, "native", nat, "kETH", kbal, "lock_tx", lh)
            return
        time.sleep(15)
    print("dest_after native", dst.eth.get_balance(dest) / 1e18, "kETH", keth_c.functions.balanceOf(dest).call() / 1e18)
    print("PARTIAL lock submitted; mainnet credit may be kETH not native ETH")
    sys.exit(6)


def main():
    if os.environ.get("RELAY_LOCKS_ONLY", "").strip().lower() in ("1", "true", "yes"):
        kore_rpc = os.environ["KORECHAIN_RPC_URL"]
        eth_rpc = os.environ.get("ETHEREUM_RPC_URL", "https://ethereum-rpc.publicnode.com")
        deployer_pk = pk(os.environ["DEPLOYER_PRIVATE_KEY"])
        vault_addr = os.environ["KORECHAIN_ESCROW_VAULT"]
        bridge_addr = Web3.to_checksum_address(os.environ["ETHEREUM_LOCKMINT_BRIDGE"])
        keth_addr = Web3.to_checksum_address(os.environ["KETH_WRAPPED"])
        dest = Web3.to_checksum_address(os.environ.get("DEST_ADDRESS", os.environ["TREASURY_ADDRESS"]))

        src = Web3(Web3.HTTPProvider(kore_rpc))
        src.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
        dst = Web3(Web3.HTTPProvider(eth_rpc))
        bridge_abi = json.loads((ARTIFACT_DIR / "LockMintBridge.json").read_text(encoding="utf-8"))["abi"]
        ensure_keth_bridge_role(dst, deployer_pk, bridge_addr, keth_addr)
        ensure_bridge_relayer(dst, deployer_pk, bridge_addr, bridge_abi)
        for h in os.environ.get("LOCK_TX_HASHES", "").split(","):
            h = h.strip()
            if not h:
                continue
            rc = src.eth.get_transaction_receipt(h)
            lock = parse_locked(src, rc, vault_addr)
            print("relay_lock", h, lock)
            if not lock:
                continue
            try:
                relay_mint(dst, bridge_addr, bridge_abi, deployer_pk, lock)
            except Exception as exc:
                print("relay_failed", h, exc)
        print("final dest native", dst.eth.get_balance(dest) / 1e18)
        return

    lock_native_eth_to_dest()


if __name__ == "__main__":
    main()
