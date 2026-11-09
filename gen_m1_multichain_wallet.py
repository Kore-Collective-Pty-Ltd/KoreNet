#!/usr/bin/env python3
"""
Generate a new multichain wallet for the M1 / MonetaryLayerV2 admin role.

One secp256k1 key derives:
  * one checksummed EVM address shared across ETH, POLYGON, BSC, ARBITRUM,
    OPTIMISM, BASE, AVALANCHE and KORECHAIN (chainId 7777)
  * one TRON Base58Check address (TRC-20 rails)
  * one BTC native-SegWit Bech32 address

Writes the full wallet (incl. private key) to a TEMP file for az CLI to push
to Key Vault, then deletes it. Only public addresses are written to
KoreNet.Blockchain/deployments/admin-wallet.json.
"""
import json
import sys
import secrets
from pathlib import Path

from eth_account import Account

from korenet_infrastructure.koresafe.wallet_provisioner import (
    DEFAULT_EVM_CHAINS,
    derive_btc_bech32_address,
    derive_tron_address,
)

KEYVAULT_NAME = "koreconfigsa"
SECRET_NAME = "monetary-layer-v2-admin-wallet"
KORECHAIN_ID = 7777

TEMP_WALLET_FILE = Path("C:/Temp/m1-multichain-wallet-kv.json")
OUTPUT_FILE = Path(__file__).parent / "KoreNet.Blockchain" / "deployments" / "admin-wallet.json"


def main() -> int:
    print("[Phase 1] Generating M1 multichain admin wallet...")

    private_key_bytes = secrets.token_bytes(32)
    private_key_hex = "0x" + private_key_bytes.hex()
    evm_address = Account.from_key(private_key_hex).address
    tron_address = derive_tron_address(private_key_bytes)
    btc_address = derive_btc_bech32_address(private_key_bytes)

    chains = dict(DEFAULT_EVM_CHAINS)
    chains["KORECHAIN"] = KORECHAIN_ID

    print(f"  [OK] EVM (ETH/POLYGON/BSC/ARB/OP/BASE/AVAX/KORECHAIN): {evm_address}")
    print(f"  [OK] TRON: {tron_address}")
    print(f"  [OK] BTC : {btc_address}")

    # Full wallet (private key + all addresses) — TEMP file for KV push only
    full_wallet = {
        "privateKey": private_key_hex,
        "address": evm_address,
        "addresses": {
            "EVM": evm_address,
            "TRON": tron_address,
            "BTC": btc_address,
        },
        "chains": chains,
        "purpose": "MonetaryLayerV2 DEFAULT_ADMIN_ROLE / M1 multichain admin",
        "chainId": KORECHAIN_ID,
        "network": "KoreChain",
        "keyVaultName": KEYVAULT_NAME,
        "keyVaultSecret": SECRET_NAME,
    }
    TEMP_WALLET_FILE.parent.mkdir(parents=True, exist_ok=True)
    TEMP_WALLET_FILE.write_text(json.dumps(full_wallet))  # single-line JSON for KV
    print(f"  [OK] Full wallet written to TEMP file: {TEMP_WALLET_FILE}")
    print("       (Will be deleted after Key Vault push)")

    # Public manifest — addresses only, backward-compatible `address` field
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    public_info = {
        "address": evm_address,
        "addresses": {
            "EVM": evm_address,
            "TRON": tron_address,
            "BTC": btc_address,
        },
        "chains": chains,
        "keyVaultSecret": f"https://{KEYVAULT_NAME}.vault.azure.net/secrets/{SECRET_NAME}",
        "purpose": "MonetaryLayerV2 DEFAULT_ADMIN_ROLE / M1 multichain admin",
        "chainId": KORECHAIN_ID,
    }
    OUTPUT_FILE.write_text(json.dumps(public_info, indent=2))
    print(f"  [OK] Public wallet info (addresses only) saved to: {OUTPUT_FILE}")

    print("\n[RESULT] M1 multichain admin wallet")
    print(f"  EVM : {evm_address}")
    print(f"  TRON: {tron_address}")
    print(f"  BTC : {btc_address}")
    print(f"\n[NEXT] Push private key to Key Vault (file mode — key never on cmdline):")
    print(
        f"  az keyvault secret set --vault-name {KEYVAULT_NAME} "
        f"--name {SECRET_NAME} --file \"{TEMP_WALLET_FILE}\" -o json"
    )
    print(f"  Remove-Item '{TEMP_WALLET_FILE}' -Force")
    return 0


if __name__ == "__main__":
    sys.exit(main())
