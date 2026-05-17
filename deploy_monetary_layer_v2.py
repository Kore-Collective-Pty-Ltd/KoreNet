"""
deploy_monetary_layer_v2.py

Deploys MonetaryLayerV2.sol to KoreChain (ChainID 7777), grants CONTROLLER_ROLE
on KoreStableV2 and KoreSovereignV2 to the new controller, then seeds the
genesis M0 sovereign reserve.

Usage:
    python deploy_monetary_layer_v2.py

Prerequisites:
    - Port-forward active: 127.0.0.1:18545 → korechain-besu:8545
    - Deployer key funded: 0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266
    - KoreStableV2 and KoreSovereignV2 already deployed (addresses below)
    - Hardhat artifacts compiled (npx hardhat compile in KoreNet.Blockchain/)
"""

import json
import sys
import time
from pathlib import Path

from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

# ─── Config ──────────────────────────────────────────────────────────────────

RPC_URL      = "http://127.0.0.1:18545"
CHAIN_ID     = 7777
DEPLOYER_KEY = "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"
DEPLOYER     = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"

# Update these after KoreStableV2 and KoreSovereignV2 are deployed
KORE_STABLE_V2_ADDRESS    = ""   # KUSDv2 (M1)
KORE_SOVEREIGN_V2_ADDRESS = ""   # KSOVv2 (M2) — optional wiring

# Genesis M0 sovereign reserve (6-decimal units, matches KUSDv2 precision)
# 1_000_000 KUSD base = 1_000_000_000_000 units (6 dec)
GENESIS_M0_AMOUNT_6DEC = 1_000_000 * 10**6

ARTIFACTS_ROOT  = Path(__file__).parent / "KoreNet.Blockchain" / "artifacts" / "contracts_v2"
ADDRESSES_FILE  = Path(__file__).parent / "deployments" / "korechain-mainnet" / "v2-addresses.json"

# ─── Helpers ─────────────────────────────────────────────────────────────────

def load_artifact(contract_name: str) -> dict:
    path = ARTIFACTS_ROOT / f"{contract_name}.sol" / f"{contract_name}.json"
    if not path.exists():
        raise FileNotFoundError(
            f"Artifact not found: {path}\n"
            "Run: cd KoreNet.Blockchain && npx hardhat compile"
        )
    return json.loads(path.read_text())


def make_w3() -> Web3:
    """Create a fresh authenticated web3 connection."""
    w3 = Web3(Web3.HTTPProvider(RPC_URL))
    w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    return w3


_CONN_ERRORS = ("RemoteDisconnected", "ConnectionError", "ConnectionRefused",
                "Connection refused", "RemoteError", "failed to establish",
                "ConnectionResetError", "BrokenPipe")


def wait_for_receipt(tx_hash_bytes, timeout: int = 120) -> dict:
    """Poll for tx receipt, auto-reconnecting if the port-forward drops."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            w3 = make_w3()
            remaining = max(5, int(deadline - time.time()))
            return w3.eth.wait_for_transaction_receipt(tx_hash_bytes, timeout=remaining)
        except Exception as e:
            err = str(e)
            if any(x.lower() in err.lower() for x in _CONN_ERRORS):
                print("  [RECONNECT] Connection dropped — reconnecting in 3s...")
                time.sleep(3)
            else:
                raise
    raise TimeoutError(f"Tx {tx_hash_bytes.hex()} not confirmed within {timeout}s")


def deploy(artifact: dict, *ctor_args) -> str:
    w3 = make_w3()
    contract = w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])
    tx = contract.constructor(*ctor_args).build_transaction({
        "from":     DEPLOYER,
        "nonce":    w3.eth.get_transaction_count(DEPLOYER),
        "gas":      4_000_000,
        "gasPrice": w3.eth.gas_price,
        "chainId":  CHAIN_ID,
    })
    signed  = w3.eth.account.sign_transaction(tx, DEPLOYER_KEY)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    receipt = wait_for_receipt(tx_hash)
    assert receipt.status == 1, f"Deploy failed: {tx_hash.hex()}"
    return receipt.contractAddress


def grant_role(token_artifact: dict, token_addr: str,
               role_name: str, grantee: str) -> str:
    w3 = make_w3()
    contract  = w3.eth.contract(address=token_addr, abi=token_artifact["abi"])
    role_hash = w3.keccak(text=role_name)
    tx = contract.functions.grantRole(role_hash, grantee).build_transaction({
        "from":     DEPLOYER,
        "nonce":    w3.eth.get_transaction_count(DEPLOYER),
        "gas":      200_000,
        "gasPrice": w3.eth.gas_price,
        "chainId":  CHAIN_ID,
    })
    signed  = w3.eth.account.sign_transaction(tx, DEPLOYER_KEY)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    receipt = wait_for_receipt(tx_hash)
    assert receipt.status == 1, f"grantRole failed: {tx_hash.hex()}"
    return tx_hash.hex()


def seed_genesis(controller_artifact: dict, controller_addr: str,
                 m0_amount: int) -> str:
    w3 = make_w3()
    contract = w3.eth.contract(address=controller_addr, abi=controller_artifact["abi"])
    tx = contract.functions.seedGenesis(m0_amount).build_transaction({
        "from":     DEPLOYER,
        "nonce":    w3.eth.get_transaction_count(DEPLOYER),
        "gas":      200_000,
        "gasPrice": w3.eth.gas_price,
        "chainId":  CHAIN_ID,
    })
    signed  = w3.eth.account.sign_transaction(tx, DEPLOYER_KEY)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    receipt = wait_for_receipt(tx_hash)
    assert receipt.status == 1, f"seedGenesis failed: {tx_hash.hex()}"
    return tx_hash.hex()


def read_policy_state(controller_artifact: dict, controller_addr: str) -> dict:
    w3 = make_w3()
    contract = w3.eth.contract(address=controller_addr, abi=controller_artifact["abi"])
    state    = contract.functions.policyState().call()
    return {
        "genesisSeedComplete":  state[0],
        "genesisM0Amount":      state[1] / 1e6,
        "genesisTimestamp":     state[2],
        "m0SovereignReserves":  state[3] / 1e6,
        "m1Circulating":        state[4] / 1e6,
        "m1TotalMinted":        state[5] / 1e6,
        "m1TotalBurned":        state[6] / 1e6,
        "reserveRatioBps":      state[7],
        "m1MintableHeadroom":   state[8] / 1e6,
        "reserveCoverage":      state[9],
        "totalBurnCycles":      state[10],
        "totalMintOperations":  state[11],
    }


# ─── Main ────────────────────────────────────────────────────────────────────

def main():
    # Auto-load addresses from v2-addresses.json if constants are blank
    stable_addr = KORE_STABLE_V2_ADDRESS
    sov_addr    = KORE_SOVEREIGN_V2_ADDRESS

    if not stable_addr or not sov_addr:
        if ADDRESSES_FILE.exists():
            saved = json.loads(ADDRESSES_FILE.read_text())
            if not stable_addr:
                stable_addr = saved.get("KoreStableV2", "")
            if not sov_addr:
                sov_addr    = saved.get("KoreSovereignV2", "")
            if stable_addr or sov_addr:
                print(f"[INFO] Loaded addresses from {ADDRESSES_FILE}")

    if not stable_addr:
        print("[ERROR] KORE_STABLE_V2_ADDRESS is not set and not found in v2-addresses.json.")
        print("        Run: python deploy_v2_tokens.py")
        sys.exit(1)

    w3 = make_w3()
    if not w3.is_connected():
        print(f"[ERROR] Cannot connect to {RPC_URL}. Is port-forward active?")
        sys.exit(1)

    block = w3.eth.block_number
    print(f"[OK] Connected to KoreChain. Block={block}, ChainId={w3.eth.chain_id}")

    # ── Step 1: Deploy MonetaryLayerV2 ────────────────────────────────────────
    print("\n[1/4] Deploying MonetaryLayerV2...")
    mlv2_artifact = load_artifact("MonetaryLayerV2")
    controller_addr = deploy(mlv2_artifact, DEPLOYER, stable_addr)
    print(f"      MonetaryLayerV2 deployed at: {controller_addr}")

    # ── Step 2: Grant CONTROLLER_ROLE on KoreStableV2 ────────────────────────
    print("\n[2/4] Granting CONTROLLER_ROLE on KoreStableV2 to MonetaryLayerV2...")
    stable_artifact = load_artifact("KoreStableV2")
    tx_hash = grant_role(stable_artifact, stable_addr, "CONTROLLER_ROLE", controller_addr)
    print(f"      CONTROLLER_ROLE granted. tx={tx_hash}")

    # ── Step 3: Grant CONTROLLER_ROLE on KoreSovereignV2 (if configured) ─────
    if sov_addr:
        print("\n[3/4] Granting CONTROLLER_ROLE on KoreSovereignV2 to MonetaryLayerV2...")
        sov_artifact = load_artifact("KoreSovereignV2")
        tx_hash = grant_role(sov_artifact, sov_addr, "CONTROLLER_ROLE", controller_addr)
        print(f"      CONTROLLER_ROLE granted. tx={tx_hash}")
    else:
        print("\n[3/4] KoreSovereignV2 address not set — skipping CONTROLLER_ROLE grant.")

    # ── Persist MonetaryLayerV2 address ───────────────────────────────────────
    if ADDRESSES_FILE.exists():
        saved = json.loads(ADDRESSES_FILE.read_text())
        saved["MonetaryLayerV2"] = controller_addr
        ADDRESSES_FILE.write_text(json.dumps(saved, indent=2))
        print(f"\n[SAVED] MonetaryLayerV2 address written to {ADDRESSES_FILE}")

    # ── Step 4: Seed genesis M0 reserve ──────────────────────────────────────
    print(f"\n[4/4] Seeding genesis M0 reserve: {GENESIS_M0_AMOUNT_6DEC / 1e6:,.0f} KUSD ({GENESIS_M0_AMOUNT_6DEC} raw)...")
    tx_hash = seed_genesis(mlv2_artifact, controller_addr, GENESIS_M0_AMOUNT_6DEC)
    print(f"      Genesis M0 seeded. tx={tx_hash}")

    # ── Read back policy state ────────────────────────────────────────────────
    print("\n── Post-Deploy Policy State ──────────────────────────────────────")
    state = read_policy_state(mlv2_artifact, controller_addr)
    for k, v in state.items():
        print(f"  {k:30s}: {v}")

    print(f"\n[DONE] MonetaryLayerV2 deployed and genesis seeded.")
    print(f"       Controller address: {controller_addr}")
    print(f"\n  Next steps:")
    print(f"    1. Set MONETARY_LAYER_V2_ADDRESS={controller_addr} in korenet config/secrets")
    print(f"    2. Grant OPERATOR_ROLE to your service accounts if needed")
    print(f"    3. Begin M1 minting via mintM1() or the C# MonetaryPolicyV2Service")


if __name__ == "__main__":
    main()
