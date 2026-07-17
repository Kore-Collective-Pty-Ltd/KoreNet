# Runbook - Comprehensive Internal Ledger Deposit Pack

1. Generate pack via `generate_fnb_sekudu_300k_zar_ledger_deposit_pack.py`
2. Never edit `ledger.csv` in place; append correction rows only
3. File bank POP under `00_INTERNAL_VERIFIABLE/evidence/` when received
4. Update manifest hashes after any append
5. Do not treat KoreID/UETR as bank SWIFT fields

Beneficiary: Daniel Sekudu | FNB | ****5498
Amount: R 300,000.00
Bank ref: Kore Collective for ledger beneficiary
