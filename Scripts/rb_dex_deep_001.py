"""RB-DEX-LIQUIDITY-SEED-001 — IDEAL depth leg. 50M/50M add per chain.
Keys arrive on stdin (3 lines): ops, admin(KC), moneysupply(ETH). Never printed.
Stops on any revert."""
import sys, json
from web3 import Web3
from eth_account import Account
from eth_utils import keccak

OPS = Web3.to_checksum_address("0xFA10523EAf718E075C0B6A7837A487bb80F8c209")
ADMIN = Web3.to_checksum_address("0xEd157eFd7Bba38dB1e615409aD0125124D6ee49E")
MS_ETH = Web3.to_checksum_address("0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524")

KC = {
    "rpc": "https://rpc.korenet.cloud", "chainId": 7777, "gas": 0,
    "ml":   Web3.to_checksum_address("0xDB1f2eBAC21cF2Fc618a6e558D441b4561fa8A79"),
    "kusd": Web3.to_checksum_address("0x4E46a1Fc8f86e6eD9AeD7049db4e4E9e636F74Eb"),
    "ksov": Web3.to_checksum_address("0x572C02fdA78B51F6659c77A658f79E036171F74F"),
    "pair": Web3.to_checksum_address("0x034855030BaB3694d53f828edb5D384990b0E0FC"),
}
ETH = {
    "rpc": "https://ethereum-rpc.publicnode.com", "chainId": 1, "gas": None,
    "ml":   Web3.to_checksum_address("0xb28c23931275AbA9C791Ee6Eaa7A0dEF168C01D3"),
    "kusd": Web3.to_checksum_address("0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1"),
    "ksov": Web3.to_checksum_address("0x5b61f82e9d8495dd33957D449746780348e3F50b"),
    "pair": Web3.to_checksum_address("0xF655502509fEC2D7D15bf7a361F990A037850a28"),
}
AMT = 50_000_000 * 10**6
CTRL = keccak(text="CONTROLLER_ROLE")

ABI_ML = [{"inputs":[{"name":"to","type":"address"},{"name":"amountUsd6","type":"uint256"},{"name":"reason","type":"string"}],"name":"mintM1","outputs":[],"stateMutability":"nonpayable","type":"function"}]
ABI_TOK = [
    {"inputs":[{"name":"to","type":"address"},{"name":"amount","type":"uint256"},{"name":"reason","type":"string"}],"name":"mint","outputs":[],"stateMutability":"nonpayable","type":"function"},
    {"inputs":[{"name":"spender","type":"address"},{"name":"amount","type":"uint256"}],"name":"approve","outputs":[{"type":"bool"}],"stateMutability":"nonpayable","type":"function"},
    {"inputs":[{"name":"role","type":"bytes32"},{"name":"account","type":"address"}],"name":"grantRole","outputs":[],"stateMutability":"nonpayable","type":"function"},
    {"inputs":[{"name":"role","type":"bytes32"},{"name":"account","type":"address"}],"name":"revokeRole","outputs":[],"stateMutability":"nonpayable","type":"function"},
    {"inputs":[{"name":"account","type":"address"}],"name":"balanceOf","outputs":[{"type":"uint256"}],"stateMutability":"view","type":"function"},
]
ABI_PAIR = [
    {"inputs":[{"name":"amount0","type":"uint256"},{"name":"amount1","type":"uint256"}],"name":"addLiquidity","outputs":[],"stateMutability":"nonpayable","type":"function"},
    {"inputs":[],"name":"reserve0","outputs":[{"type":"uint256"}],"stateMutability":"view","type":"function"},
    {"inputs":[],"name":"reserve1","outputs":[{"type":"uint256"}],"stateMutability":"view","type":"function"},
    {"inputs":[{"name":"inputToken","type":"address"},{"name":"amountIn","type":"uint256"}],"name":"quote","outputs":[{"type":"uint256"}],"stateMutability":"view","type":"function"},
]

def send(w3, chainId, key, contract_fn, gas_hint):
    acct = Account.from_key(key)
    nonce = w3.eth.get_transaction_count(acct.address)
    tx = contract_fn.build_transaction({
        "from": acct.address, "nonce": nonce, "chainId": chainId,
        "gasPrice": w3.eth.gas_price if chainId == 1 else 0,
    })
    est = w3.eth.estimate_gas(tx)
    tx["gas"] = max(int(est * 15 // 10), gas_hint)
    signed = acct.sign_transaction(tx)
    h = w3.eth.send_raw_transaction(signed.raw_transaction)
    rc = w3.eth.wait_for_transaction_receipt(h, timeout=180)
    print(f"  tx {h.hex()[:16]}.. status={rc.status} gas={rc.gasUsed}", flush=True)
    if rc.status != 1:
        print("REVERT - aborting"); sys.exit(1)
    return h.hex()

def main():
    keys = [sys.stdin.readline().strip() for _ in range(3)]
    ops_k, adm_k, ms_k = keys
    assert Account.from_key(ops_k).address.lower() == OPS.lower(), "ops key mismatch"

    print("=== KORECHAIN ===", flush=True)
    w3 = Web3(Web3.HTTPProvider(KC["rpc"]))
    ml = w3.eth.contract(address=KC["ml"], abi=ABI_ML)
    ksov = w3.eth.contract(address=KC["ksov"], abi=ABI_TOK)
    kusd = w3.eth.contract(address=KC["kusd"], abi=ABI_TOK)
    pair = w3.eth.contract(address=KC["pair"], abi=ABI_PAIR)
    r0 = pair.functions.reserve0().call(); r1 = pair.functions.reserve1().call()
    print(f"pre reserves {r0/1e6} / {r1/1e6}", flush=True)
    send(w3, 7777, adm_k, ml.functions.mintM1(OPS, AMT, "LIQ-DEEP-KC-001"), 500000)
    send(w3, 7777, adm_k, ksov.functions.grantRole(CTRL, ADMIN), 200000)
    send(w3, 7777, adm_k, ksov.functions.mint(OPS, AMT, "LIQ-DEEP-KC-001"), 500000)
    send(w3, 7777, adm_k, ksov.functions.revokeRole(CTRL, ADMIN), 200000)
    send(w3, 7777, ops_k, kusd.functions.approve(KC["pair"], AMT), 200000)
    send(w3, 7777, ops_k, ksov.functions.approve(KC["pair"], AMT), 200000)
    send(w3, 7777, ops_k, pair.functions.addLiquidity(AMT, AMT), 500000)
    r0 = pair.functions.reserve0().call(); r1 = pair.functions.reserve1().call()
    q = pair.functions.quote(KC["kusd"], 10**6).call()
    print(f"KC post reserves {r0/1e6} / {r1/1e6}  quote 1 KUSD -> {q/1e6} KSOV", flush=True)

    print("=== ETHEREUM ===", flush=True)
    w3e = Web3(Web3.HTTPProvider(ETH["rpc"]))
    mle = w3e.eth.contract(address=ETH["ml"], abi=ABI_ML)
    ksove = w3e.eth.contract(address=ETH["ksov"], abi=ABI_TOK)
    kusde = w3e.eth.contract(address=ETH["kusd"], abi=ABI_TOK)
    paire = w3e.eth.contract(address=ETH["pair"], abi=ABI_PAIR)
    r0 = paire.functions.reserve0().call(); r1 = paire.functions.reserve1().call()
    print(f"pre reserves {r0/1e6} / {r1/1e6}", flush=True)
    send(w3e, 1, ms_k, mle.functions.mintM1(OPS, AMT, "LIQ-DEEP-ETH-001"), 500000)
    send(w3e, 1, ms_k, ksove.functions.mint(OPS, AMT, "LIQ-DEEP-ETH-001"), 500000)
    send(w3e, 1, ops_k, kusde.functions.approve(ETH["pair"], AMT), 200000)
    send(w3e, 1, ops_k, ksove.functions.approve(ETH["pair"], AMT), 200000)
    send(w3e, 1, ops_k, paire.functions.addLiquidity(AMT, AMT), 500000)
    r0 = paire.functions.reserve0().call(); r1 = paire.functions.reserve1().call()
    q = paire.functions.quote(ETH["kusd"], 10**6).call()
    print(f"ETH post reserves {r0/1e6} / {r1/1e6}  quote 1 KUSD -> {q/1e6} KSOV", flush=True)
    print("DONE", flush=True)

main()
