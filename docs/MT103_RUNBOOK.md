MT103 ZAR to Capitec (Production)

Prereqs
- VaultId: 151225/01-02-ZAR-A1B2-C3D4-E5F6789012AB
- Vault-transfer JWT stored in Azure Key Vault: koreconfigsa secret name JWT-API-Key
- Beneficiary: Bryan Wayne Maiden, 169 Trichardts Road, Parkrand, Boksburg, 1459, ZA
- Amount: 10,000 ZAR
- Account: Capitec 1560706447
- Optional LICK HMAC signing: secrets in Key Vault
  - KORE_LICK_HMAC_KEY
  - KORE_LICK_API_URL

Run (auto-fetch secrets if az is available)
VAULT_ID="151225/01-02-ZAR-A1B2-C3D4-E5F6789012AB" \
AMOUNT="10000" \
CURRENCY="ZAR" \
PURPOSE="loan" \
BEN_NAME="Bryan Wayne Maiden" \
BEN_ADDR1="169 Trichardts Road" \
BEN_ADDR2="Parkrand" \
BEN_CITY="Boksburg" \
BEN_POSTAL="1459" \
BEN_COUNTRY="ZA" \
CAPITEC_ACCOUNT="1560706447" \
bash scripts/run_capitec_mt103.sh

Manual override example
TOKEN="<vault-transfer-jwt>" \
API_BASE="https://api.korenet.cloud" \
bash scripts/run_capitec_mt103.sh

Auto-fire when API becomes available
TOKEN="<vault-transfer-jwt>" \
VAULT_ID="151225/01-02-ZAR-A1B2-C3D4-E5F6789012AB" \
AMOUNT="10000" CURRENCY="ZAR" PURPOSE="loan" \
BEN_NAME="Bryan Wayne Maiden" BEN_ADDR1="169 Trichardts Road" BEN_ADDR2="Parkrand" \
BEN_CITY="Boksburg" BEN_POSTAL="1459" BEN_COUNTRY="ZA" \
CAPITEC_ACCOUNT="1560706447" \
API_DOMAIN="https://api.korenet.cloud" \
bash scripts/poll_and_fire_mt103.sh

Verify
- Response includes MT103 details; Field 70 contains KoreID and purpose text
- Classification is domestic for ZA
- PDF is generated automatically by PdfConfirmationService
- ULL snapshot audit present (ULLSnapshotComputed)
