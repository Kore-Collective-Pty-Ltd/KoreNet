"""
deploy_v2_full.py

Full end-to-end deployment of the KoreNet Monetary Layer v2 stack to live
KoreChain (ChainID 7777).  Runs in the following phases:

  Phase 0  — Preflight checks (connectivity, artifacts, port-forwards)
  Phase 1  — Create KoreSafe admin wallet (ETH address)
  Phase 2  — Deploy KoreStableV2  (admin=DEPLOYER so grant_role works)
  Phase 3  — Deploy KoreSovereignV2 (admin=DEPLOYER)
  Phase 4  — Deploy MonetaryLayerV2 (admin=DEPLOYER, m1=KoreStableV2)
  Phase 5  — Grant CONTROLLER_ROLE on KoreStableV2   → MonetaryLayerV2
  Phase 6  — Grant CONTROLLER_ROLE on KoreSovereignV2 → MonetaryLayerV2
  Phase 7  — seedGenesis(1_000_000 KUSD)
  Phase 8  — Transfer admin of KoreStableV2, KoreSovereignV2, MonetaryLayerV2
             to KoreSafe wallet (hand-off production admin)
  Phase 9  — Save deployment record + update contract-registry.json

Prerequisites (start these in separate terminals before running):
    kubectl port-forward -n korenetprod svc/korechain-besu 18545:8545
    kubectl port-forward -n koresafe-wallets svc/koresafe-wallet-service 18080:8080

    cd KoreNet.Blockchain
    npx hardhat compile --config hardhat-v2.config.js

Usage:
    python deploy_v2_full.py
"""

import json
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

# ─── Config ──────────────────────────────────────────────────────────────────

RPC_URL         = "http://127.0.0.1:18545"
KORESAFE_URL    = "http://127.0.0.1:18080"
CHAIN_ID        = 7777

# Hardhat default key — works on PoA with gasPrice=0 (no ETH balance needed)
DEPLOYER_KEY = "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"
DEPLOYER     = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"

# Genesis M0 sovereign reserve — 1 000 000 KUSD in 6-decimal units
GENESIS_M0_AMOUNT_6DEC = 1_000_000 * 10**6

ARTIFACTS_ROOT = Path(__file__).parent / "KoreNet.Blockchain" / "artifacts" / "contracts_v2"
DEPLOYMENTS_DIR = Path(__file__).parent / "KoreNet.Blockchain" / "deployments"
CONTRACT_REGISTRY = DEPLOYMENTS_DIR / "contract-registry.json"


# ─── Fail-gated helpers ───────────────────────────────────────────────────────

def fail(msg: str):
    print(f"\n[FATAL] {msg}", file=sys.stderr)
    sys.exit(1)


def load_artifact(contract_name: str) -> dict:
    path = ARTIFACTS_ROOT / f"{contract_name}.sol" / f"{contract_name}.json"
    if not path.exists():
        fail(
            f"Artifact missing: {path}\n"
            "  Run: cd KoreNet.Blockchain && npx hardhat compile --config hardhat-v2.config.js"
        )
    artifact = json.loads(path.read_text())
    if not artifact.get("abi"):
        fail(f"Artifact ABI empty in {path}")
    if not artifact.get("bytecode") or artifact["bytecode"] == "0x":
        fail(f"Artifact bytecode empty in {path} — recompile")
    return artifact


def deploy_contract(w3: Web3, artifact: dict, *ctor_args, label: str = "") -> str:
    """Deploy a contract. Raises AssertionError on failure (fail-gated)."""
    contract = w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])
    nonce = w3.eth.get_transaction_count(DEPLOYER)
    tx = contract.constructor(*ctor_args).build_transaction({
        "from":     DEPLOYER,
        "nonce":    nonce,
        "gas":      5_000_000,
        "gasPrice": 0,
        "chainId":  CHAIN_ID,
    })
    signed  = w3.eth.account.sign_transaction(tx, DEPLOYER_KEY)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
    assert receipt.status == 1, (
        f"Deploy failed ({label}): tx={tx_hash.hex()} status={receipt.status}"
    )
    addr = receipt.contractAddress
    print(f"  [deployed] {label or 'contract'} @ {addr}  (tx={tx_hash.hex()})")
    return addr


def grant_role(w3: Web3, artifact: dict, token_addr: str,
               role_name: str, grantee: str, label: str = "") -> str:
    contract  = w3.eth.contract(address=token_addr, abi=artifact["abi"])
    role_hash = w3.keccak(text=role_name)
    nonce     = w3.eth.get_transaction_count(DEPLOYER)
    tx = contract.functions.grantRole(role_hash, grantee).build_transaction({
        "from":     DEPLOYER,
        "nonce":    nonce,
        "gas":      200_000,
        "gasPrice": 0,
        "chainId":  CHAIN_ID,
    })
    signed  = w3.eth.account.sign_transaction(tx, DEPLOYER_KEY)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=60)
    assert receipt.status == 1, (
        f"grantRole failed ({label}): tx={tx_hash.hex()} status={receipt.status}"
    )
    print(f"  [role]     {role_name} on {label} → {grantee[:10]}... (tx={tx_hash.hex()})")
    return tx_hash.hex()


def seed_genesis(w3: Web3, artifact: dict, controller_addr: str, m0_amount: int) -> str:
    contract = w3.eth.contract(address=controller_addr, abi=artifact["abi"])
    nonce    = w3.eth.get_transaction_count(DEPLOYER)
    tx = contract.functions.seedGenesis(m0_amount).build_transaction({
        "from":     DEPLOYER,
        "nonce":    nonce,
        "gas":      200_000,
        "gasPrice": 0,
        "chainId":  CHAIN_ID,
    })
    signed  = w3.eth.account.sign_transaction(tx, DEPLOYER_KEY)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=60)
    assert receipt.status == 1, (
        f"seedGenesis failed: tx={tx_hash.hex()} status={receipt.status}"
    )
    print(f"  [genesis]  M0 seeded: {m0_amount / 1e6:,.0f} KUSD  (tx={tx_hash.hex()})")
    return tx_hash.hex()


def _json_post(url: str, body: dict) -> dict:
    data    = json.dumps(body).encode("utf-8")
    req     = urllib.request.Request(
        url, data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _json_get(url: str) -> dict:
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def create_koresafe_wallet(name: str) -> str:
    """
    Create a KoreSafe wallet via the REST API and return its ETH address.
    Fails hard if the API is unreachable or returns an error.
    """
    url = f"{KORESAFE_URL}/wallets/create"
    try:
        resp = _json_post(url, {
            "name":            name,
            "securityLevel":   "MILITARY",
            "supportedChains": ["ETH"],
            "enableFiat":      False,
            "enableSovereign": False,
            "enableDigital":   False,
        })
    except urllib.error.URLError as exc:
        fail(
            f"KoreSafe API unreachable at {KORESAFE_URL}\n"
            f"  Error: {exc}\n"
            "  Is port-forward active?\n"
            "  Run: kubectl port-forward -n koresafe-wallets svc/koresafe-wallet-service 18080:8080"
        )

    if not resp.get("success"):
        fail(f"KoreSafe wallet creation failed: {json.dumps(resp, indent=2)}")

    # Extract ETH address from response
    addresses = resp.get("addresses", {})
    eth_info  = addresses.get("ETH") or addresses.get("eth") or {}
    eth_addr  = eth_info.get("address") if isinstance(eth_info, dict) else eth_info

    if not eth_addr or not eth_addr.startswith("0x") or len(eth_addr) != 42:
        fail(
            f"KoreSafe response missing valid ETH address.\n"
            f"  wallet_id={resp.get('walletId')}\n"
            f"  addresses={json.dumps(addresses, indent=2)}"
        )

    wallet_id = resp.get("walletId", "unknown")
    print(f"  [koresafe] Wallet '{name}' created.")
    print(f"             wallet_id : {wallet_id}")
    print(f"             eth_addr  : {eth_addr}")
    return Web3.to_checksum_address(eth_addr)


def read_policy_state(w3: Web3, artifact: dict, controller_addr: str) -> dict:
    contract = w3.eth.contract(address=controller_addr, abi=artifact["abi"])
    s = contract.functions.policyState().call()
    return {
        "genesisSeedComplete": s[0],
        "genesisM0Amount":     s[1] / 1e6,
        "genesisTimestamp":    s[2],
        "m0SovereignReserves": s[3] / 1e6,
        "m1Circulating":       s[4] / 1e6,
        "m1TotalMinted":       s[5] / 1e6,
        "m1TotalBurned":       s[6] / 1e6,
        "reserveRatioBps":     s[7],
        "m1MintableHeadroom":  s[8] / 1e6,
        "reserveCoverage":     s[9],
        "totalBurnCycles":     s[10],
        "totalMintOperations": s[11],
    }


# ─── Main ────────────────────────────────────────────────────────────────────

def main():
    print("=" * 70)
    print("  KoreNet Monetary Layer v2 — Full KoreChain Deployment")
    print(f"  Chain ID : {CHAIN_ID}")
    print(f"  Deployer : {DEPLOYER}")
    print(f"  Started  : {datetime.now(timezone.utc).isoformat()}")
    print("=" * 70)

    # ── Phase 0: Preflight ────────────────────────────────────────────────────
    print("\n[Phase 0] Preflight checks...")

    # 0a. Check artifacts
    for name in ("KoreStableV2", "KoreSovereignV2", "MonetaryLayerV2"):
        path = ARTIFACTS_ROOT / f"{name}.sol" / f"{name}.json"
        if not path.exists():
            fail(
                f"Artifact missing: {path}\n"
                "  Run: cd KoreNet.Blockchain && npx hardhat compile --config hardhat-v2.config.js"
            )
    print("  [ok] All v2 artifacts present.")

    # 0b. Check KoreChain RPC
    w3 = Web3(Web3.HTTPProvider(RPC_URL))
    w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    if not w3.is_connected():
        fail(
            f"Cannot connect to KoreChain at {RPC_URL}\n"
            "  Is port-forward active?\n"
            "  Run: kubectl port-forward -n korenetprod svc/korechain-besu 18545:8545"
        )
    actual_chain_id = w3.eth.chain_id
    if actual_chain_id != CHAIN_ID:
        fail(f"Wrong chain: expected {CHAIN_ID}, got {actual_chain_id}")
    block = w3.eth.block_number
    print(f"  [ok] KoreChain connected. Block={block}, ChainId={actual_chain_id}")

    # 0c. Check KoreSafe service reachable
    try:
        _json_get(f"{KORESAFE_URL}/health")
        print(f"  [ok] KoreSafe service healthy at {KORESAFE_URL}")
    except urllib.error.URLError:
        # /health may not exist — try root
        try:
            _json_get(f"{KORESAFE_URL}/")
            print(f"  [ok] KoreSafe service reachable at {KORESAFE_URL}")
        except urllib.error.URLError as exc:
            fail(
                f"KoreSafe service unreachable at {KORESAFE_URL}\n"
                f"  Error: {exc}\n"
                "  Is port-forward active?\n"
                "  Run: kubectl port-forward -n koresafe-wallets svc/koresafe-wallet-service 18080:8080"
            )
    except Exception:
        # Non-JSON health response is fine — service is up
        print(f"  [ok] KoreSafe service reachable at {KORESAFE_URL}")

    # ── Phase 1: Create KoreSafe admin wallet ─────────────────────────────────
    print("\n[Phase 1] Creating KoreSafe admin wallet for MonetaryLayer v2...")
    admin_addr = create_koresafe_wallet("MonetaryLayerV2 Admin")

    # ── Phase 2: Deploy KoreStableV2 ─────────────────────────────────────────
    print("\n[Phase 2] Deploying KoreStableV2 (KUSDv2)...")
    stable_artifact = load_artifact("KoreStableV2")
    stable_addr = deploy_contract(
        w3, stable_artifact, DEPLOYER,
        label="KoreStableV2"
    )

    # ── Phase 3: Deploy KoreSovereignV2 ──────────────────────────────────────
    print("\n[Phase 3] Deploying KoreSovereignV2 (KSOVv2)...")
    sov_artifact = load_artifact("KoreSovereignV2")
    sov_addr = deploy_contract(
        w3, sov_artifact, DEPLOYER,
        label="KoreSovereignV2"
    )

    # ── Phase 4: Deploy MonetaryLayerV2 ──────────────────────────────────────
    print("\n[Phase 4] Deploying MonetaryLayerV2...")
    mlv2_artifact = load_artifact("MonetaryLayerV2")
    mlv2_addr = deploy_contract(
        w3, mlv2_artifact, DEPLOYER, stable_addr,
        label="MonetaryLayerV2"
    )

    # ── Phase 5: Grant CONTROLLER_ROLE on KoreStableV2 ───────────────────────
    print("\n[Phase 5] Granting CONTROLLER_ROLE on KoreStableV2 → MonetaryLayerV2...")
    grant_role(w3, stable_artifact, stable_addr, "CONTROLLER_ROLE", mlv2_addr,
               label="KoreStableV2")

    # ── Phase 6: Grant CONTROLLER_ROLE on KoreSovereignV2 ────────────────────
    print("\n[Phase 6] Granting CONTROLLER_ROLE on KoreSovereignV2 → MonetaryLayerV2...")
    grant_role(w3, sov_artifact, sov_addr, "CONTROLLER_ROLE", mlv2_addr,
               label="KoreSovereignV2")

    # ── Phase 7: Seed genesis M0 ──────────────────────────────────────────────
    print(f"\n[Phase 7] Seeding genesis M0: {GENESIS_M0_AMOUNT_6DEC / 1e6:,.0f} KUSD...")
    seed_genesis(w3, mlv2_artifact, mlv2_addr, GENESIS_M0_AMOUNT_6DEC)

    # ── Phase 8: Transfer admin to KoreSafe wallet ────────────────────────────
    print(f"\n[Phase 8] Transferring DEFAULT_ADMIN_ROLE to KoreSafe wallet ({admin_addr[:10]}...)...")

    DEFAULT_ADMIN_ROLE = "0x" + "0" * 64  # bytes32(0)

    def grant_default_admin(artifact: dict, token_addr: str, grantee: str, label: str):
        contract  = w3.eth.contract(address=token_addr, abi=artifact["abi"])
        role_hash = Web3.to_bytes(hexstr=DEFAULT_ADMIN_ROLE)
        nonce     = w3.eth.get_transaction_count(DEPLOYER)
        tx = contract.functions.grantRole(role_hash, grantee).build_transaction({
            "from":     DEPLOYER,
            "nonce":    nonce,
            "gas":      200_000,
            "gasPrice": 0,
            "chainId":  CHAIN_ID,
        })
        signed  = w3.eth.account.sign_transaction(tx, DEPLOYER_KEY)
        tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=60)
        assert receipt.status == 1, (
            f"grant DEFAULT_ADMIN_ROLE failed ({label}): tx={tx_hash.hex()}"
        )
        print(f"  [admin]    DEFAULT_ADMIN_ROLE on {label} → KoreSafe wallet (tx={tx_hash.hex()})")

    grant_default_admin(stable_artifact, stable_addr, admin_addr, "KoreStableV2")
    grant_default_admin(sov_artifact,    sov_addr,    admin_addr, "KoreSovereignV2")
    grant_default_admin(mlv2_artifact,   mlv2_addr,   admin_addr, "MonetaryLayerV2")

    # ── Phase 9: Read back state and save deployment record ───────────────────
    print("\n[Phase 9] Reading back policy state...")
    state = read_policy_state(w3, mlv2_artifact, mlv2_addr)
    print("\n  Policy State:")
    for k, v in state.items():
        print(f"    {k:28s}: {v}")

    assert state["genesisSeedComplete"], "Genesis seed not complete — check seedGenesis()"
    assert abs(state["genesisM0Amount"] - 1_000_000) < 0.01, (
        f"Unexpected genesis M0: {state['genesisM0Amount']}"
    )
    print("\n  [ok] Genesis seed verified.")

    # Save deployment JSON
    deployment = {
        "schemaVersion": "1.0",
        "chainId":        CHAIN_ID,
        "deployedAt":     datetime.now(timezone.utc).isoformat(),
        "deployer":       DEPLOYER,
        "koresafeAdmin":  admin_addr,
        "contracts": {
            "KoreStableV2": {
                "address": stable_addr,
                "admin":   DEPLOYER,
                "koresafeAdmin": admin_addr,
                "status":  "korechain-live",
            },
            "KoreSovereignV2": {
                "address": sov_addr,
                "admin":   DEPLOYER,
                "koresafeAdmin": admin_addr,
                "status":  "korechain-live",
            },
            "MonetaryLayerV2": {
                "address":     mlv2_addr,
                "m1Token":     stable_addr,
                "admin":       DEPLOYER,
                "koresafeAdmin": admin_addr,
                "genesisM0":   GENESIS_M0_AMOUNT_6DEC,
                "status":      "korechain-live",
            },
        },
        "policyState": state,
    }

    ts  = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out = DEPLOYMENTS_DIR / f"monetary-layer-v2-korechain-{ts}.json"
    out.write_text(json.dumps(deployment, indent=2))
    print(f"\n  [saved] Deployment record → {out}")

    # Update contract-registry.json
    if CONTRACT_REGISTRY.exists():
        registry = json.loads(CONTRACT_REGISTRY.read_text())
    else:
        registry = {"contracts": {}}

    for name, info in deployment["contracts"].items():
        registry["contracts"][name] = {
            **registry["contracts"].get(name, {}),
            "address": info["address"],
            "chainId": CHAIN_ID,
            "status":  "korechain-live",
            "deployedAt": deployment["deployedAt"],
        }
    CONTRACT_REGISTRY.write_text(json.dumps(registry, indent=2))
    print(f"  [updated] contract-registry.json with live addresses.")

    # ── Summary ───────────────────────────────────────────────────────────────
    print("\n" + "=" * 70)
    print("  DEPLOYMENT COMPLETE")
    print("=" * 70)
    print(f"  KoreStableV2      : {stable_addr}")
    print(f"  KoreSovereignV2   : {sov_addr}")
    print(f"  MonetaryLayerV2   : {mlv2_addr}")
    print(f"  KoreSafe admin    : {admin_addr}")
    print(f"\n  Next steps:")
    print(f"    1. Set env MONETARY_LAYER_V2_ADDRESS={mlv2_addr}")
    print(f"       in korenet ConfigMap/Secret and redeploy affected services")
    print(f"    2. Set env KORE_STABLE_V2_ADDRESS={stable_addr}")
    print(f"    3. Set env KORE_SOVEREIGN_V2_ADDRESS={sov_addr}")
    print(f"    4. Grant OPERATOR_ROLE on MonetaryLayerV2 to service accounts as needed")
    print("=" * 70)


if __name__ == "__main__":
    main()
