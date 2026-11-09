#!/usr/bin/env python3
"""
Issue the four M1 supply-schedule beneficiary wallets (kusdv2-supply-schedule
signerKeyPolicy: "create NEW addresses for each signer, keys held in Key Vault").

One secp256k1 key per beneficiary role -> EVM/TRON/BTC addresses.
Full wallet (incl. private key) -> TEMP file -> Key Vault, then deleted.
Public manifest -> KoreNet.Blockchain/deployments/m1-beneficiary-wallets.json.
"""
import json
import secrets
import sys
from pathlib import Path

from eth_account import Account

from korenet_infrastructure.koresafe.wallet_provisioner import (
    DEFAULT_EVM_CHAINS,
    derive_btc_bech32_address,
    derive_tron_address,
)

KEYVAULT_NAME = "koreconfigsa"
KORECHAIN_ID = 7777
TEMP_DIR = Path("C:/Temp")
OUTPUT_FILE = Path(__file__).parent / "KoreNet.Blockchain" / "deployments" / "m1-beneficiary-wallets.json"

# schedule role -> (KV secret name, human purpose)  — entry order preserved
BENEFICIARIES = [
    ("LOCKED_SOVEREIGN_RESERVE", "m1-locked-sovereign-reserve-wallet",
     "2Q locked reserve token-side lock holder (pending KoreTimelock contract bind)"),
    ("ECONOMY_FLOAT", "m1-economy-float-wallet",
     "0.5Q Big Game float — pair-formation/ops distribution"),
    ("AFRICA_ALLOCATION", "m1-africa-allocation-wallet",
     "500T Africa allocation — CSRB initial holder (Kore Society)"),
    ("BANK_VAULT_SEEDING_M1", "m1-bank-vault-seeding-wallet",
     "2Q bank-vault seeding — m00 liqroot distribution source"),
]


def main() -> int:
    chains = dict(DEFAULT_EVM_CHAINS)
    chains["KORECHAIN"] = KORECHAIN_ID
    public = {"purpose": "M1 supply schedule beneficiaries (KUSDv2 / MonetaryLayerV2)",
              "chainId": KORECHAIN_ID, "keyVault": KEYVAULT_NAME, "wallets": {}}

    for role, secret_name, purpose in BENEFICIARIES:
        pk = secrets.token_bytes(32)
        pk_hex = "0x" + pk.hex()
        evm = Account.from_key(pk_hex).address
        tron = derive_tron_address(pk)
        btc = derive_btc_bech32_address(pk)

        full = {
            "privateKey": pk_hex,
            "address": evm,
            "addresses": {"EVM": evm, "TRON": tron, "BTC": btc},
            "chains": chains,
            "scheduleRole": role,
            "purpose": purpose,
            "keyVaultName": KEYVAULT_NAME,
            "keyVaultSecret": secret_name,
        }
        tmp = TEMP_DIR / f"{secret_name}.json"
        tmp.write_text(json.dumps(full))
        public["wallets"][role] = {
            "address": evm,
            "addresses": {"EVM": evm, "TRON": tron, "BTC": btc},
            "keyVaultSecret": f"https://{KEYVAULT_NAME}.vault.azure.net/secrets/{secret_name}",
            "purpose": purpose,
        }
        print(f"[OK] {role}")
        print(f"     secret : {secret_name}")
        print(f"     EVM    : {evm}")
        print(f"     TRON   : {tron}")
        print(f"     BTC    : {btc}")
        print(f"     tmp    : {tmp}")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(public, indent=2))
    print(f"\n[OK] Public manifest (addresses only): {OUTPUT_FILE}")
    print("\n[NEXT] Push each to Key Vault (file mode):")
    for _, secret_name, _ in BENEFICIARIES:
        print(f'  az keyvault secret set --vault-name {KEYVAULT_NAME} --name {secret_name} '
              f'--file "C:/Temp/{secret_name}.json" -o none')
    print('  Remove-Item "C:/Temp/m1-*-wallet.json" -Force')
    return 0


if __name__ == "__main__":
    sys.exit(main())
