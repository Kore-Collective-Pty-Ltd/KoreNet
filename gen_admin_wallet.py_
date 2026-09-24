#!/usr/bin/env python3
"""
Generate a new Ethereum wallet for MonetaryLayerV2 admin role.
Writes wallet to C:\\Temp\\admin-wallet-kv.json for az CLI to push to Key Vault.
"""
import json
import sys
import secrets
from pathlib import Path

from eth_account import Account

KEYVAULT_NAME   = "koreconfigsa"
SECRET_NAME     = "monetary-layer-v2-admin-wallet"

# Where to write the full wallet (TEMP — deleted after KV push)
TEMP_WALLET_FILE = Path("C:/Temp/admin-wallet-kv.json")
# Where to write public info (address only) for deployment scripts
OUTPUT_FILE = Path(__file__).parent / "KoreNet.Blockchain" / "deployments" / "admin-wallet.json"

def main():
    print("[Phase 1] Generating MonetaryLayerV2 admin wallet...")

    private_key_bytes = secrets.token_bytes(32)
    private_key_hex = "0x" + private_key_bytes.hex()
    account = Account.from_key(private_key_hex)
    address = account.address

    print(f"  [OK] Address: {address}")

    # Write FULL wallet (including private key) to temp file for KV push
    # Must be single-line JSON — PowerShell truncates multiline strings on CLI pass
    full_wallet = {
        "address": address,
        "privateKey": private_key_hex,
        "purpose": "MonetaryLayerV2 DEFAULT_ADMIN_ROLE",
        "chainId": 7777,
        "network": "KoreChain",
        "keyVaultName": KEYVAULT_NAME,
        "keyVaultSecret": SECRET_NAME
    }
    TEMP_WALLET_FILE.write_text(json.dumps(full_wallet))  # minified: single line, no newlines
    print(f"  [OK] Full wallet written to TEMP file: {TEMP_WALLET_FILE}")
    print(f"       (Will be deleted after Key Vault push)")

    # Save public info (address only) for deployment scripts
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    public_info = {
        "address": address,
        "keyVaultSecret": f"https://{KEYVAULT_NAME}.vault.azure.net/secrets/{SECRET_NAME}",
        "purpose": "MonetaryLayerV2 DEFAULT_ADMIN_ROLE",
        "chainId": 7777
    }
    OUTPUT_FILE.write_text(json.dumps(public_info, indent=2))
    print(f"  [OK] Public wallet info (address only) saved to: {OUTPUT_FILE}")

    print(f"\n[RESULT] Admin wallet address: {address}")
    print(f"\n[NEXT] Run from PowerShell to push private key to Key Vault:")
    print(f"  $w = Get-Content '{TEMP_WALLET_FILE}' -Raw")
    print(f"  az keyvault secret set --vault-name {KEYVAULT_NAME} --name {SECRET_NAME} --value $w --output json")
    print(f"  Remove-Item '{TEMP_WALLET_FILE}' -Force")
    return 0

if __name__ == "__main__":
    sys.exit(main())
