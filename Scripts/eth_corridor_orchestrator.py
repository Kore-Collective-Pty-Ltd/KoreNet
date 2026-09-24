#!/usr/bin/env python3
"""ETH withdrawal corridor: lockmint relay, optional USDC liquidity release, API swap."""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.request
from eth_account import Account
from eth_account.messages import encode_defunct
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

VAULT = "0x655354c01E6e1BC2EC2fdD8930d23611a57F2d85"
KUSDV2 = "0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
KORECHAIN_ID = 7777


def pk(raw: str) -> str:
    raw = raw.strip()
    return raw if raw.startswith("0x") else "0x" + raw


def http_json(method, url, body=None, token=None, timeout=180):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def parse_lock_from_receipt(w3, receipt, vault_addr):
    vault = Web3.to_checksum_address(vault_addr)
    vault_abi = [
        {
            "type": "event",
            "name": "Locked",
            "inputs": [
                {"name": "lockId", "type": "uint256", "indexed": True},
                {"name": "asset", "type": "address", "indexed": True},
                {"name": "depositor", "type": "address", "indexed": True},
                {"name": "amount", "type": "uint256", "indexed": False},
                {"name": "destChainId", "type": "uint256", "indexed": False},
                {"name": "destRecipient", "type": "bytes32", "indexed": False},
            ],
        }
    ]
    contract = w3.eth.contract(address=vault, abi=vault_abi)
    try:
        events = contract.events.Locked().process_receipt(receipt)
    except Exception as exc:
        print("process_receipt_failed", exc)
        events = []
    if not events:
        for i, log in enumerate(receipt["logs"]):
            addr = Web3.to_checksum_address(log["address"])
            if addr != vault:
                continue
            topics = [t.hex() if hasattr(t, "hex") else t for t in log["topics"]]
            print("vault_log", i, "topics", topics, "data", log["data"][:66])
        return None
    args = events[0]["args"]
    dest_recipient = args["destRecipient"]
    if isinstance(dest_recipient, str):
        dest_recipient = bytes.fromhex(
            dest_recipient[2:] if dest_recipient.startswith("0x") else dest_recipient
        )
    return {
        "lock_id": int(args["lockId"]),
        "asset": Web3.to_checksum_address(args["asset"]),
        "depositor": Web3.to_checksum_address(args["depositor"]),
        "amount": int(args["amount"]),
        "dest_chain_id": int(args["destChainId"]),
        "dest_recipient": bytes(dest_recipient),
    }


def recipient_from_bytes32(b: bytes) -> str:
    return Web3.to_checksum_address("0x" + b[-20:].hex())


def relay_mint(dst_w3, bridge_addr, deployer_pk, lock, origin_chain_id):
    bridge = Web3.to_checksum_address(bridge_addr)
    acct = Account.from_key(deployer_pk)
    bridge_abi = [
        {
            "inputs": [
                {"name": "originChainId", "type": "uint256"},
                {"name": "lockId", "type": "uint256"},
                {"name": "originToken", "type": "address"},
                {"name": "recipient", "type": "address"},
                {"name": "amount", "type": "uint256"},
                {"name": "signatures", "type": "bytes[]"},
            ],
            "name": "mintFromLock",
            "outputs": [],
            "stateMutability": "nonpayable",
            "type": "function",
        },
        {
            "inputs": [
                {"name": "originChainId", "type": "uint256"},
                {"name": "lockId", "type": "uint256"},
                {"name": "wrapped", "type": "address"},
                {"name": "recipient", "type": "address"},
                {"name": "amount", "type": "uint256"},
            ],
            "name": "mintDigest",
            "outputs": [{"type": "bytes32"}],
            "stateMutability": "view",
            "type": "function",
        },
        {
            "inputs": [{"name": "originChainId", "type": "uint256"}, {"name": "originToken", "type": "address"}],
            "name": "assetKey",
            "outputs": [{"type": "bytes32"}],
            "stateMutability": "pure",
            "type": "function",
        },
        {
            "inputs": [{"name": "", "type": "bytes32"}],
            "name": "registrations",
            "outputs": [
                {"name": "wrapped", "type": "address"},
                {"name": "originChainId", "type": "uint256"},
                {"name": "originToken", "type": "address"},
                {"name": "enabled", "type": "bool"},
            ],
            "stateMutability": "view",
            "type": "function",
        },
        {
            "inputs": [],
            "name": "threshold",
            "outputs": [{"type": "uint256"}],
            "stateMutability": "view",
            "type": "function",
        },
    ]
    c = dst_w3.eth.contract(address=bridge, abi=bridge_abi)
    recipient = recipient_from_bytes32(lock["dest_recipient"])
    ak = c.functions.assetKey(origin_chain_id, lock["asset"]).call()
    reg = c.functions.registrations(ak).call()
    wrapped = Web3.to_checksum_address(reg[0])
    if not reg[3]:
        raise RuntimeError(f"wrapped asset {wrapped} disabled on mainnet bridge")
    digest = c.functions.mintDigest(
        origin_chain_id, lock["lock_id"], wrapped, recipient, lock["amount"]
    ).call()
    sig = Account.sign_message(encode_defunct(primitive=bytes(digest)), private_key=deployer_pk).signature
    threshold = int(c.functions.threshold().call())
    fn = c.functions.mintFromLock(
        origin_chain_id,
        lock["lock_id"],
        lock["asset"],
        recipient,
        lock["amount"],
        [sig][:threshold],
    )
    tx = fn.build_transaction(
        {
            "from": acct.address,
            "nonce": dst_w3.eth.get_transaction_count(acct.address),
            "chainId": dst_w3.eth.chain_id,
            "gas": 900000,
            "gasPrice": dst_w3.eth.gas_price,
        }
    )
    signed = acct.sign_transaction(tx)
    tx_hash = dst_w3.eth.send_raw_transaction(signed.raw_transaction).hex()
    rc = dst_w3.eth.wait_for_transaction_receipt(tx_hash, timeout=300)
    print("mintFromLock", tx_hash, "status", rc.status)
    return tx_hash


def transfer_usdc(dst_w3, from_pk, to_addr, amount_raw):
    acct = Account.from_key(from_pk)
    abi = [
        {
            "constant": False,
            "inputs": [{"name": "_to", "type": "address"}, {"name": "_value", "type": "uint256"}],
            "name": "transfer",
            "outputs": [{"name": "", "type": "bool"}],
            "type": "function",
        },
        {
            "constant": True,
            "inputs": [{"name": "_owner", "type": "address"}],
            "name": "balanceOf",
            "outputs": [{"name": "balance", "type": "uint256"}],
            "type": "function",
        },
    ]
    token = dst_w3.eth.contract(address=Web3.to_checksum_address(USDC), abi=abi)
    bal = token.functions.balanceOf(acct.address).call()
    if bal < amount_raw:
        raise RuntimeError(f"liquidity USDC insufficient: {bal} < {amount_raw}")
    fn = token.functions.transfer(Web3.to_checksum_address(to_addr), amount_raw)
    tx = fn.build_transaction(
        {
            "from": acct.address,
            "nonce": dst_w3.eth.get_transaction_count(acct.address),
            "chainId": dst_w3.eth.chain_id,
            "gas": 120000,
            "gasPrice": dst_w3.eth.gas_price,
        }
    )
    signed = acct.sign_transaction(tx)
    tx_hash = dst_w3.eth.send_raw_transaction(signed.raw_transaction).hex()
    rc = dst_w3.eth.wait_for_transaction_receipt(tx_hash, timeout=180)
    print("usdc_transfer", tx_hash, "status", rc.status)
    return tx_hash


def main():
    kore_rpc = os.environ["KORECHAIN_RPC_URL"]
    infura = os.environ["INFURA_API_KEY"]
    mainnet_rpc = f"https://mainnet.infura.io/v3/{infura}"
    treasury = Web3.to_checksum_address(os.environ["ETHEREUM_TREASURY_ADDRESS"])
    dest = Web3.to_checksum_address(os.environ["DEST_ADDRESS"])
    usdc_amount = float(os.environ.get("USDC_AMOUNT", "387600"))
    amount_raw = int(usdc_amount * 1_000_000)
    lock_tx = os.environ.get("LOCK_TX_HASH", "").strip()
    bridge_addr = os.environ.get("ETHEREUM_LOCKMINT_BRIDGE", "0x71227fB374D6Ad79CcbC93769d305DA6aC737c7e")

    src = Web3(Web3.HTTPProvider(kore_rpc))
    src.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    dst = Web3(Web3.HTTPProvider(mainnet_rpc))
    deployer_pk = pk(os.environ["DEPLOYER_PRIVATE_KEY"])

    erc20_abi = [{"constant": True, "inputs": [{"name": "a", "type": "address"}], "name": "balanceOf", "outputs": [{"type": "uint256"}], "type": "function"}]
    usdc_c = dst.eth.contract(address=Web3.to_checksum_address(USDC), abi=erc20_abi)
    treasury_usdc = usdc_c.functions.balanceOf(treasury).call()
    treasury_eth = dst.eth.get_balance(treasury)
    print("treasury_usdc", treasury_usdc / 1e6, "treasury_eth", treasury_eth / 1e18)
    print("mainnet_bridge_code", len(dst.eth.get_code(Web3.to_checksum_address(bridge_addr))))

    lock = None
    if lock_tx:
        h = lock_tx if lock_tx.startswith("0x") else "0x" + lock_tx
        receipt = src.eth.get_transaction_receipt(h)
        lock = parse_lock_from_receipt(src, receipt, VAULT)
        print("parsed_lock", lock)
        if not lock:
            # Fallback: scan Locked events near the lock tx block for treasury recipient
            block = receipt["blockNumber"]
            vault_abi = [
                {
                    "type": "event",
                    "name": "Locked",
                    "inputs": [
                        {"name": "lockId", "type": "uint256", "indexed": True},
                        {"name": "asset", "type": "address", "indexed": True},
                        {"name": "depositor", "type": "address", "indexed": True},
                        {"name": "amount", "type": "uint256", "indexed": False},
                        {"name": "destChainId", "type": "uint256", "indexed": False},
                        {"name": "destRecipient", "type": "bytes32", "indexed": False},
                    ],
                }
            ]
            vault_c = src.eth.contract(address=Web3.to_checksum_address(VAULT), abi=vault_abi)
            dest_b32 = bytes.fromhex(treasury[2:].rjust(64, "0"))
            from_b = max(0, block - 5)
            logs = vault_c.events.Locked.get_logs(from_block=from_b, to_block=block + 5)
            for ev in reversed(logs):
                rec = ev["args"]["destRecipient"]
                if isinstance(rec, str):
                    rec_b = bytes.fromhex(rec[2:] if rec.startswith("0x") else rec)
                else:
                    rec_b = bytes(rec)
                if rec_b[-20:] != bytes.fromhex(treasury[2:]):
                    continue
                lock = {
                    "lock_id": int(ev["args"]["lockId"]),
                    "asset": Web3.to_checksum_address(ev["args"]["asset"]),
                    "depositor": Web3.to_checksum_address(ev["args"]["depositor"]),
                    "amount": int(ev["args"]["amount"]),
                    "dest_chain_id": int(ev["args"]["destChainId"]),
                    "dest_recipient": rec_b,
                }
                print("fallback_lock", lock)
                break

    if treasury_usdc < amount_raw * 0.99:
        bridge_code = dst.eth.get_code(Web3.to_checksum_address(bridge_addr))
        if len(bridge_code) > 2 and lock:
            try:
                relay_mint(dst, bridge_addr, deployer_pk, lock, KORECHAIN_ID)
            except Exception as exc:
                print("relay_mint_failed", exc)
        liq_pk = os.environ.get("BRIDGE_USDC_LIQUIDITY_PRIVATE_KEY", "").strip()
        if liq_pk:
            try:
                transfer_usdc(dst, pk(liq_pk), treasury, amount_raw)
            except Exception as exc:
                print("liquidity_usdc_failed", exc)
        treasury_usdc = usdc_c.functions.balanceOf(treasury).call()

    treasury_eth = dst.eth.get_balance(treasury)
    if treasury_usdc < amount_raw * 0.99:
        print("BLOCKED: treasury USDC still", treasury_usdc / 1e6)
        sys.exit(2)
    if treasury_eth < int(0.005 * 1e18):
        print("BLOCKED: treasury ETH for gas", treasury_eth)
        sys.exit(3)

    api = os.environ["KORENET_API_INTERNAL_URL"].rstrip("/")
    login = http_json(
        "POST",
        f"{api}/api/auth/login",
        {"email": os.environ["KORENET_ADMIN_EMAIL"], "password": os.environ["KORENET_ADMIN_PASSWORD"]},
    )
    token = login.get("token") or login.get("access_token") or login.get("sessionToken")
    swap = http_json(
        "POST",
        f"{api}/api/blockchain/atomic-swap",
        {
            "giveAsset": "USDC",
            "giveAmount": usdc_amount,
            "receiveAsset": "ETH",
            "fromAddress": dest,
            "network": "ethereum",
            "correlationId": os.environ.get("CORRELATION_ID", "eth-100-binance-20260612"),
        },
        token=token,
    )
    print("swap", json.dumps(swap, indent=2))
    tx = swap.get("transactionHash") or swap.get("txHash") or swap.get("transactionId")
    if not swap.get("success") or not (tx and str(tx).startswith("0x") and len(str(tx)) == 66):
        sys.exit(4)
    print("SUCCESS", tx)


if __name__ == "__main__":
    main()
