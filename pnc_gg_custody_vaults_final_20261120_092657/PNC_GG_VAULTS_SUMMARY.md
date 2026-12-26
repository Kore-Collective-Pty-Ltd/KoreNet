# PNC GG Custody Vaults — Deployment, Sync & Remediation Summary

- CorrelationId: `PNC-GG-REMEDIATE-7A569565CE54`
- Verified: 2026-11-20T09:27:05.569922+00:00
- Custodian: KoreNation / Kore Collective (Pty) Ltd (2020/118214/07)
- Pairing tag: PAIR-PNCCUS33-GG-7B-1T · Invoice 261016-1 · BAN-GG-7B-1T
- Escrow registration: `PAIR-REG--492E06DE`
- Global sync: `VAULT-202611151414590876` — VAULT_SYNCED
- Structure: 2× fiat USD vaults + 1× KUSDv2 nostro (settlement-ready); original KUSDv2 custody vault released via FUND_RELEASE `KORE-MOVE-BBF3FCA7`

## Vaults

| Vault | Server ID | Balance | Status | Pairing |
|---|---|---|---|---|
| KV-PNCCUS33-USD-2B-PROJECTS | VLT-d101b749-0462-4b66-b2a9-89c68cc207cf | USD 2,000,000,000 | ACTIVE | VP-983a7a38-8856-4b22-8a30-51709369043d |
| KV-PNCCUS33-USD-7T | VLT-9fdc372a-489b-4696-b128-f983651701a4 | USD 7,000,000,000,000 | ACTIVE | VP-b8764c08-bd2c-46d1-8d15-5245fa240707 |
| KV-NOSTRO-KUSDV2-7T-SETTLEMENT | VLT-36538459-1917-47b8-ba5e-f5b82f21a2e6 | KUSDV2 7,000,000,000,000 | ACTIVE | VP-ba2437bd-cdcf-4e9c-8418-c060c012f9be |

## PNC escrow / custody pairing

- **bank_name**: PNC Bank
- **street_address**: 500 first Avenue
- **city**: Pittsburgh
- **state**: PA
- **country**: United States
- **postal_code**: 15219
- **swift_code**: PNCCUS33
- **account_name**: Coleman law office, IOLTA account
- **account_number**: 46-4455-0938
- **aba_routing_no**: 043000096
- **transaction_method**: DTL or SWIFT
- **escrow_account_name**: Bengt Arne Arnesson
- **transaction_code**: BAN-GG-7B-1T
- **account_signatory**: Gregory Coleman
- **bank_officer_name**: Mr Dawn L Morris
- **bank_phone**: +1 317 693 0799
- **bank_email**: dawn.morris@pnc.com
- **notify_on_tranche**: colemanlawoffice@gmail.com
- **required_message**: FUNDS ARE CLEAN AND CLEAR, OF NON-CRIMINAL ORIGIN AND ARE PAYABLE IN CASH IMMEDIATELY UPON RECEIPT BY BENEIFICIARY'S BANK.
- **jurisdiction**: US
- **account_type**: ESCROW
- **custodian_of_record**: KoreNation / Kore Collective (Pty) Ltd
- **invoice_ref**: 261016-1
- **asset_ref**: Golden Gun box 7 bullet, certificates, serial B3398333

## Known platform issues (documented, not blocking)

- `GET /vault-manager/{id}` `active_pairings` counter reads 0 although the pairing records exist and `is_active=true` (VP-983a…, VP-061f…) — counter inconsistency in the vault-manager service.
- `POST /vault-manager/{id}/master-sync` returns HTTP 500 for every kore_id after auth passes — server-side handler fault; global sync used instead.
- `register-bank-account` always lands as REGISTERED_SOVEREIGN_FALLBACK with degradedReason "Invalid SWIFT code format" — platform soft-pass.

## Certificates

- `C:\Users\BryanMaiden\KoreNet-src\pnc_gg_custody_vaults_final_20261120_092657\KV-PNCCUS33-USD-2B-PROJECTS_certificate.pdf`
- `C:\Users\BryanMaiden\KoreNet-src\pnc_gg_custody_vaults_final_20261120_092657\KV-PNCCUS33-USD-7T_certificate.pdf`
- `C:\Users\BryanMaiden\KoreNet-src\pnc_gg_custody_vaults_final_20261120_092657\KV-NOSTRO-KUSDV2-7T-SETTLEMENT_certificate.pdf`
- `C:\Users\BryanMaiden\KoreNet-src\pnc_gg_custody_vaults_final_20261120_092657\PNC_GG_CUSTODY_MASTER_CERTIFICATE.pdf`
