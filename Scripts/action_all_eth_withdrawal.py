#!/usr/bin/env python3
"""Action-all ETH withdrawal corridor: deploy bridge, lock, relay, gas, swap."""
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

VAULT_DEFAULT = "0x655354c01E6e1BC2EC2fdD8930d23611a57F2d85"
KORECHAIN_BRIDGE_DEFAULT = "0x0B306BF915C4d645ff596e518fAf3F9669b97016"
KUSDV2 = "0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
KORESAFE = "0x5b73C48d5829F8454B4f7087535480B55EA1Fc25"
KORECHAIN_ID = 7777
ARTIFACT_DIR = Path(os.environ.get("ARTIFACT_DIR", "/artifacts"))


def pk(raw: str) -> str:
    raw = raw.strip()
    return raw if raw.startswith("0x") else "0x" + raw


def http_json(method, url, body=None, token=None, timeout=300):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def send_tx(w3, acct, tx):
    signed = acct.sign_transaction(tx)
    h = w3.eth.send_raw_transaction(signed.raw_transaction)
    rc = w3.eth.wait_for_transaction_receipt(h, timeout=300)
    return h.hex(), rc


def deploy_contract(w3, acct, artifact_name, *args):
    art = json.loads((ARTIFACT_DIR / artifact_name).read_text(encoding="utf-8"))
    c = w3.eth.contract(abi=art["abi"], bytecode=art["bytecode"])
    tx = c.constructor(*args).build_transaction(
        {
            "from": acct.address,
            "nonce": w3.eth.get_transaction_count(acct.address),
            "chainId": w3.eth.chain_id,
            "gasPrice": w3.eth.gas_price,
            "gas": 6_000_000,
        }
    )
    h, rc = send_tx(w3, acct, tx)
    if rc.status != 1:
        raise RuntimeError(f"deploy {artifact_name} reverted {h}")
    addr = Web3.to_checksum_address(rc.contractAddress)
    print("deployed", artifact_name, addr, h)
    return addr, art["abi"]


def parse_locked(w3, receipt, vault_addr):
    abi = [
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
    c = w3.eth.contract(address=Web3.to_checksum_address(vault_addr), abi=abi)
    try:
        evs = c.events.Locked().process_receipt(receipt)
    except Exception as exc:
        print("process_receipt", exc)
        evs = []
    if not evs:
        return None
    a = evs[0]["args"]
    rec = a["destRecipient"]
    if isinstance(rec, str):
        rec = bytes.fromhex(rec[2:] if rec.startswith("0x") else rec)
    return {
        "lock_id": int(a["lockId"]),
        "asset": Web3.to_checksum_address(a["asset"]),
        "depositor": Web3.to_checksum_address(a["depositor"]),
        "amount": int(a["amount"]),
        "dest_chain_id": int(a["destChainId"]),
        "dest_recipient": bytes(rec),
    }


def ensure_korechain_vault(src, operator_pk):
    """Deploy EscrowVault on KoreChain when registry address has no bytecode."""
    vault_addr = os.environ.get("KORECHAIN_ESCROW_VAULT", VAULT_DEFAULT).strip()
    code = src.eth.get_code(Web3.to_checksum_address(vault_addr))
    if len(code) > 2:
        print("korechain_vault_exists", vault_addr)
        return vault_addr
    print("deploying_korechain_escrow_vault...")
    acct = Account.from_key(operator_pk)
    addr, abi = deploy_contract(src, acct, "EscrowVault.json", acct.address, 1)
    c = src.eth.contract(address=addr, abi=abi)
    for fn, label in [
        (c.functions.addSigner(acct.address), "addSigner"),
        (
            c.functions.setAssetEnabled(Web3.to_checksum_address(KUSDV2), True),
            "enable_kusdv2",
        ),
        (
            c.functions.setAssetEnabled(
                "0x0000000000000000000000000000000000000000", True
            ),
            "enable_native",
        ),
    ]:
        tx = fn.build_transaction(
            {
                "from": acct.address,
                "nonce": src.eth.get_transaction_count(acct.address),
                "chainId": src.eth.chain_id,
                "gas": 300000,
                "gasPrice": src.eth.gas_price,
            }
        )
        h, _ = send_tx(src, acct, tx)
        print(label, h)
    return addr


def relocate_and_lock(src, operator_pk, ksafe, treasury, amount_raw, vault_addr):
    op = Account.from_key(operator_pk)
    token_abi = [
        {
            "inputs": [
                {"name": "from", "type": "address"},
                {"name": "amount", "type": "uint256"},
                {"name": "reason", "type": "string"},
            ],
            "name": "burn",
            "outputs": [],
            "stateMutability": "nonpayable",
            "type": "function",
        },
        {
            "inputs": [
                {"name": "to", "type": "address"},
                {"name": "amount", "type": "uint256"},
                {"name": "reason", "type": "string"},
            ],
            "name": "mint",
            "outputs": [],
            "stateMutability": "nonpayable",
            "type": "function",
        },
        {
            "constant": False,
            "inputs": [
                {"name": "spender", "type": "address"},
                {"name": "value", "type": "uint256"},
            ],
            "name": "approve",
            "outputs": [{"type": "bool"}],
            "type": "function",
        },
    ]
    vault_abi = [
        {
            "inputs": [
                {"name": "token", "type": "address"},
                {"name": "amount", "type": "uint256"},
                {"name": "destChainId", "type": "uint256"},
                {"name": "destRecipient", "type": "bytes32"},
            ],
            "name": "lockERC20",
            "outputs": [{"name": "lockId", "type": "uint256"}],
            "stateMutability": "nonpayable",
            "type": "function",
        }
    ]
    token = src.eth.contract(address=Web3.to_checksum_address(KUSDV2), abi=token_abi)
    vault = src.eth.contract(
        address=Web3.to_checksum_address(vault_addr), abi=vault_abi
    )
    reason = "ACTION-ALL-ETH-WD-100"
    nonce = src.eth.get_transaction_count(op.address)
    gas = src.eth.gas_price

    burn_tx = token.functions.burn(
        Web3.to_checksum_address(ksafe), amount_raw, reason
    ).build_transaction(
        {
            "from": op.address,
            "nonce": nonce,
            "chainId": src.eth.chain_id,
            "gas": 500000,
            "gasPrice": gas,
        }
    )
    bh, _ = send_tx(src, op, burn_tx)
    print("burn", bh)
    nonce += 1
    mint_tx = token.functions.mint(op.address, amount_raw, reason).build_transaction(
        {
            "from": op.address,
            "nonce": nonce,
            "chainId": src.eth.chain_id,
            "gas": 500000,
            "gasPrice": gas,
        }
    )
    mh, _ = send_tx(src, op, mint_tx)
    print("mint", mh)
    nonce += 1
    approve_tx = token.functions.approve(
        Web3.to_checksum_address(vault_addr), amount_raw
    ).build_transaction(
        {
            "from": op.address,
            "nonce": nonce,
            "chainId": src.eth.chain_id,
            "gas": 120000,
            "gasPrice": gas,
        }
    )
    ah, _ = send_tx(src, op, approve_tx)
    print("approve", ah)
    nonce += 1
    dest_recipient = b"\x00" * 12 + bytes.fromhex(treasury[2:])
    lock_tx = vault.functions.lockERC20(
        Web3.to_checksum_address(KUSDV2), amount_raw, 1, dest_recipient
    ).build_transaction(
        {
            "from": op.address,
            "nonce": nonce,
            "chainId": src.eth.chain_id,
            "gas": 500000,
            "gasPrice": gas,
        }
    )
    lh, lr = send_tx(src, op, lock_tx)
    print("lock", lh, "status", lr.status, "logs", len(lr.logs))
    return lh, lr


def relay_mint(dst, bridge_addr, bridge_abi, deployer_pk, lock, origin_chain_id):
    acct = Account.from_key(deployer_pk)
    c = dst.eth.contract(address=Web3.to_checksum_address(bridge_addr), abi=bridge_abi)
    recipient = Web3.to_checksum_address("0x" + lock["dest_recipient"][-20:].hex())
    ak = c.functions.assetKey(origin_chain_id, lock["asset"]).call()
    reg = c.functions.registrations(ak).call()
    wrapped = Web3.to_checksum_address(reg[0])
    if not reg[3]:
        raise RuntimeError("wrapped asset disabled")
    digest = c.functions.mintDigest(
        origin_chain_id, lock["lock_id"], wrapped, recipient, lock["amount"]
    ).call()
    sig = Account.sign_message(
        encode_defunct(primitive=bytes(digest)), private_key=deployer_pk
    ).signature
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
            "nonce": dst.eth.get_transaction_count(acct.address),
            "chainId": dst.eth.chain_id,
            "gas": 900000,
            "gasPrice": dst.eth.gas_price,
        }
    )
    h, rc = send_tx(dst, acct, tx)
    print("mintFromLock", h, rc.status)
    return h


def transfer_usdc(dst, from_pk, to_addr, amount_raw):
    acct = Account.from_key(from_pk)
    abi = [
        {
            "constant": False,
            "inputs": [
                {"name": "_to", "type": "address"},
                {"name": "_value", "type": "uint256"},
            ],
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
    t = dst.eth.contract(address=Web3.to_checksum_address(USDC), abi=abi)
    bal = t.functions.balanceOf(acct.address).call()
    if bal < amount_raw:
        raise RuntimeError(f"USDC balance {bal} < {amount_raw}")
    fn = t.functions.transfer(Web3.to_checksum_address(to_addr), amount_raw)
    tx = fn.build_transaction(
        {
            "from": acct.address,
            "nonce": dst.eth.get_transaction_count(acct.address),
            "chainId": dst.eth.chain_id,
            "gas": 120000,
            "gasPrice": dst.eth.gas_price,
        }
    )
    h, rc = send_tx(dst, acct, tx)
    print("usdc_transfer", h, rc.status)
    return h


def main():
    kore_rpc = os.environ["KORECHAIN_RPC_URL"]
    infura = os.environ["INFURA_API_KEY"]
    mainnet = f"https://mainnet.infura.io/v3/{infura}"
    treasury = Web3.to_checksum_address(os.environ["ETHEREUM_TREASURY_ADDRESS"])
    dest = Web3.to_checksum_address(os.environ["DEST_ADDRESS"])
    usdc_amount = float(os.environ.get("USDC_AMOUNT", "387600"))
    amount_raw = int(usdc_amount * 1_000_000)
    operator_pk = pk(os.environ["OPERATOR_PRIVATE_KEY"])
    deployer_pk = pk(
        os.environ.get("DEPLOYER_PRIVATE_KEY", os.environ["OPERATOR_PRIVATE_KEY"])
    )

    src = Web3(Web3.HTTPProvider(kore_rpc))
    src.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    dst = Web3(Web3.HTTPProvider(mainnet))
    op = Account.from_key(operator_pk)
    dep = Account.from_key(deployer_pk)

    vault_addr = ensure_korechain_vault(src, operator_pk)

    erc20_abi = [
        {
            "constant": True,
            "inputs": [{"name": "a", "type": "address"}],
            "name": "balanceOf",
            "outputs": [{"type": "uint256"}],
            "type": "function",
        }
    ]
    usdc_c = dst.eth.contract(address=Web3.to_checksum_address(USDC), abi=erc20_abi)
    print("operator_korechain", op.address, "native", src.eth.get_balance(op.address))
    print(
        "deployer_mainnet", dep.address, "eth", dst.eth.get_balance(dep.address) / 1e18
    )
    print("treasury_usdc", usdc_c.functions.balanceOf(treasury).call() / 1e6)
    print("treasury_eth", dst.eth.get_balance(treasury) / 1e18)

    bridge_addr = os.environ.get("ETHEREUM_LOCKMINT_BRIDGE", "").strip()
    bridge_abi = None
    if bridge_addr:
        bridge_addr = Web3.to_checksum_address(bridge_addr)
    else:
        bridge_addr = None

    if bridge_addr and len(dst.eth.get_code(bridge_addr)) <= 2:
        bridge_addr = None

    if bridge_addr is None and dst.eth.get_balance(dep.address) >= int(0.03 * 1e18):
        print("deploying_mainnet_bridge...")
        bridge_addr, bridge_abi = deploy_contract(
            dst, dep, "LockMintBridge.json", dep.address, 1
        )
        wrapped, wabi = deploy_contract(
            dst,
            dep,
            "WrappedAsset.json",
            "Kore Bridged KUSD",
            "kKUSD",
            6,
            KORECHAIN_ID,
            Web3.to_checksum_address(KUSDV2),
            dep.address,
        )
        bc = dst.eth.contract(address=bridge_addr, abi=bridge_abi)
        wc = dst.eth.contract(address=wrapped, abi=wabi)
        relayer_role = bc.functions.RELAYER_ROLE().call()
        for fn, args in [
            (bc.functions.grantRole(relayer_role, dep.address), "grantRelayer"),
            (
                bc.functions.registerAsset(
                    KORECHAIN_ID, Web3.to_checksum_address(KUSDV2), wrapped
                ),
                "registerAsset",
            ),
            (
                wc.functions.grantRole(wc.functions.BRIDGE_ROLE().call(), bridge_addr),
                "grantBridge",
            ),
        ]:
            tx = fn.build_transaction(
                {
                    "from": dep.address,
                    "nonce": dst.eth.get_transaction_count(dep.address),
                    "chainId": 1,
                    "gas": 500000,
                    "gasPrice": dst.eth.gas_price,
                }
            )
            h, _ = send_tx(dst, dep, tx)
            print(args, h)
        print("ETHEREUM_LOCKMINT_BRIDGE", bridge_addr)
    elif bridge_addr:
        bridge_abi = json.loads((ARTIFACT_DIR / "LockMintBridge.json").read_text())[
            "abi"
        ]

    treasury_usdc = usdc_c.functions.balanceOf(treasury).call()
    lock = None
    if treasury_usdc < amount_raw * 0.99:
        lh, lr = relocate_and_lock(
            src, operator_pk, KORESAFE, treasury, amount_raw, vault_addr
        )
        lock = parse_locked(src, lr, vault_addr)
        print("parsed_lock", lock)
        if lock and bridge_addr and bridge_abi:
            try:
                relay_mint(
                    dst, bridge_addr, bridge_abi, deployer_pk, lock, KORECHAIN_ID
                )
            except Exception as exc:
                print("relay_mint_failed", exc)
        liq = os.environ.get("BRIDGE_USDC_LIQUIDITY_PRIVATE_KEY", "").strip()
        if liq:
            try:
                transfer_usdc(dst, pk(liq), treasury, amount_raw)
            except Exception as exc:
                print("liquidity_transfer_failed", exc)
        treasury_usdc = usdc_c.functions.balanceOf(treasury).call()

    treasury_eth = dst.eth.get_balance(treasury)
    if treasury_eth < int(0.005 * 1e18) and src.eth.get_balance(op.address) > int(
        0.02 * 1e18
    ):
        vault_abi = [
            {
                "inputs": [
                    {"name": "destChainId", "type": "uint256"},
                    {"name": "destRecipient", "type": "bytes32"},
                ],
                "name": "lockNative",
                "outputs": [{"name": "lockId", "type": "uint256"}],
                "stateMutability": "payable",
                "type": "function",
            }
        ]
        vault = src.eth.contract(
            address=Web3.to_checksum_address(vault_addr), abi=vault_abi
        )
        wei = Web3.to_wei(0.02, "ether")
        dest_recipient = b"\x00" * 12 + bytes.fromhex(treasury[2:])
        tx = vault.functions.lockNative(1, dest_recipient).build_transaction(
            {
                "from": op.address,
                "nonce": src.eth.get_transaction_count(op.address),
                "chainId": src.eth.chain_id,
                "gas": 300000,
                "gasPrice": src.eth.gas_price,
                "value": wei,
            }
        )
        gh, gr = send_tx(src, op, tx)
        print("lock_native_gas", gh, gr.status)
        if bridge_addr and bridge_abi and gr.logs:
            gl = parse_locked(src, gr, vault_addr)
            if gl:
                try:
                    relay_mint(
                        dst, bridge_addr, bridge_abi, deployer_pk, gl, KORECHAIN_ID
                    )
                except Exception as exc:
                    print("relay_native_failed", exc)
        treasury_eth = dst.eth.get_balance(treasury)

    treasury_usdc = usdc_c.functions.balanceOf(treasury).call()
    print("pre_swap treasury_usdc", treasury_usdc / 1e6, "eth", treasury_eth / 1e18)
    if treasury_usdc < amount_raw * 0.99:
        print("BLOCKED: no USDC on treasury")
        sys.exit(2)
    if treasury_eth < int(0.003 * 1e18):
        print("BLOCKED: no ETH gas on treasury")
        sys.exit(3)

    api = os.environ["KORENET_API_INTERNAL_URL"].rstrip("/")
    login = http_json(
        "POST",
        f"{api}/api/auth/login",
        {
            "email": os.environ["KORENET_ADMIN_EMAIL"],
            "password": os.environ["KORENET_ADMIN_PASSWORD"],
        },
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
            "correlationId": os.environ.get(
                "CORRELATION_ID", "eth-100-binance-20260612"
            ),
        },
        token=token,
    )
    print("swap", json.dumps(swap, indent=2))
    tx = swap.get("transactionHash") or swap.get("txHash") or swap.get("transactionId")
    if not swap.get("success") or not (
        tx and str(tx).startswith("0x") and len(str(tx)) == 66
    ):
        sys.exit(4)
    print("SUCCESS", tx)


if __name__ == "__main__":
    main()
