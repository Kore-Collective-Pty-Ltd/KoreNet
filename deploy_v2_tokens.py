"""
deploy_v2_tokens.py

Deploys KoreStableV2 (KUSDv2 / M1) and KoreSovereignV2 (KSOVv2 / M2) to
KoreChain (ChainID 7777) and writes their addresses to:

    deployments/korechain-mainnet/v2-addresses.json

These addresses are consumed by deploy_monetary_layer_v2.py (which deploys
the MonetaryLayerV2 controller, grants CONTROLLER_ROLE on both tokens, and
seeds the genesis M0 reserve).

Usage:
    python deploy_v2_tokens.py

Prerequisites:
    - Port-forward active: 127.0.0.1:18545 → korechain-besu:8545
    - Deployer key funded: 0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266
    - Hardhat artifacts compiled:
          cd KoreNet.Blockchain && npx hardhat compile
"""

import json
import sys
from pathlib import Path

from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

# ─── Config ──────────────────────────────────────────────────────────────────

RPC_URL      = "http://127.0.0.1:18545"
CHAIN_ID     = 7777
DEPLOYER_KEY = "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"
DEPLOYER     = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"

ARTIFACTS_ROOT  = Path(__file__).parent / "KoreNet.Blockchain" / "artifacts" / "contracts_v2"
DEPLOYMENTS_DIR = Path(__file__).parent / "deployments" / "korechain-mainnet"
ADDRESSES_FILE  = DEPLOYMENTS_DIR / "v2-addresses.json"

# ─── Helpers ─────────────────────────────────────────────────────────────────

def load_artifact(contract_name: str) -> dict:
    path = ARTIFACTS_ROOT / f"{contract_name}.sol" / f"{contract_name}.json"
    if not path.exists():
        raise FileNotFoundError(
            f"Artifact not found: {path}\n"
            "Run: cd KoreNet.Blockchain && npx hardhat compile"
        )
    return json.loads(path.read_text())


def deploy(w3: Web3, artifact: dict, *ctor_args) -> str:
    contract = w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])
    tx = contract.constructor(*ctor_args).build_transaction({
        "from":     DEPLOYER,
        "nonce":    w3.eth.get_transaction_count(DEPLOYER),
        "gas":      3_000_000,
        "gasPrice": w3.eth.gas_price,
        "chainId":  CHAIN_ID,
    })
    signed  = w3.eth.account.sign_transaction(tx, DEPLOYER_KEY)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=60)
    assert receipt.status == 1, f"Deploy failed: {tx_hash.hex()}"
    return receipt.contractAddress


def verify_token(w3: Web3, artifact: dict, address: str,
                 expected_symbol: str, expected_decimals: int) -> None:
    contract = w3.eth.contract(address=address, abi=artifact["abi"])
    symbol   = contract.functions.symbol().call()
    decimals = contract.functions.decimals().call()
    assert symbol   == expected_symbol,   f"Symbol mismatch: got {symbol}, expected {expected_symbol}"
    assert decimals == expected_decimals, f"Decimals mismatch: got {decimals}, expected {expected_decimals}"


# ─── Main ────────────────────────────────────────────────────────────────────

def main():
    w3 = Web3(Web3.HTTPProvider(RPC_URL))
    w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)

    if not w3.is_connected():
        print(f"[ERROR] Cannot connect to {RPC_URL}. Is port-forward active?")
        sys.exit(1)

    block = w3.eth.block_number
    print(f"[OK] Connected to KoreChain. Block={block}, ChainId={w3.eth.chain_id}")

    # ── Deploy KoreStableV2 (M1 / KUSDv2) ────────────────────────────────────
    print("\n[1/2] Deploying KoreStableV2 (KUSDv2 / M1)...")
    stable_artifact = load_artifact("KoreStableV2")
    stable_addr     = deploy(w3, stable_artifact, DEPLOYER)
    verify_token(w3, stable_artifact, stable_addr, "KUSDv2", 6)
    print(f"      KoreStableV2  deployed at: {stable_addr}")

    # ── Deploy KoreSovereignV2 (M2 / KSOVv2) ─────────────────────────────────
    print("\n[2/2] Deploying KoreSovereignV2 (KSOVv2 / M2)...")
    sov_artifact = load_artifact("KoreSovereignV2")
    sov_addr     = deploy(w3, sov_artifact, DEPLOYER)
    verify_token(w3, sov_artifact, sov_addr, "KSOVv2", 6)
    print(f"      KoreSovereignV2 deployed at: {sov_addr}")

    # ── Persist addresses ─────────────────────────────────────────────────────
    DEPLOYMENTS_DIR.mkdir(parents=True, exist_ok=True)
    addresses = {
        "network":             "korechain-mainnet",
        "chainId":             CHAIN_ID,
        "deployer":            DEPLOYER,
        "KoreStableV2":        stable_addr,
        "KoreSovereignV2":     sov_addr,
        "MonetaryLayerV2":     "",   # populated by deploy_monetary_layer_v2.py
        "blockDeployed": {
            "KoreStableV2":    w3.eth.block_number,
            "KoreSovereignV2": w3.eth.block_number,
        }
    }
    ADDRESSES_FILE.write_text(json.dumps(addresses, indent=2))
    print(f"\n[SAVED] Addresses written to {ADDRESSES_FILE}")

    # ── Summary ───────────────────────────────────────────────────────────────
    print("\n── V2 Token Deployment Complete ──────────────────────────────────")
    print(f"  KoreStableV2   (KUSDv2, M1, 6 dec):  {stable_addr}")
    print(f"  KoreSovereignV2 (KSOVv2, M2, 6 dec): {sov_addr}")
    print("\n  Next step:  python deploy_monetary_layer_v2.py")
    print("  (addresses will be loaded automatically from v2-addresses.json)")


if __name__ == "__main__":
    main()
