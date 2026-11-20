# Settlement Evidence Pack — ZAR 4,000,000 Cyrus (Cyrus Technology Pty Ltd)

**Prepared:** 2026-11-20 (UTC)
**Legs:** GAB fiat instruction (external bank rail) + KUSDv2 DLT transfer (internal leg)
**Status:** DLT leg **SETTLED on-chain**; GAB bank leg **AWAITING_SETTLEMENT — bank credit NOT confirmed**.

---

## 1. Payment summary

| Field | Value |
|---|---|
| Amount | ZAR 4,000,000.00 (fiat leg) / 229,758.017133 KUSDv2 (DLT leg) |
| FX basis | USD/ZAR 17.409621 (2026-11-20) — KUSDv2 is USD-denominated |
| Beneficiary | Cyrus Technology (Pty) Ltd |
| Bank leg beneficiary ref | `GAB-LGR-CYRUS-ZAR-201516062407` (Capitec `1053638477`, BIC `CABLZAJJ`) |
| DLT destination | owner_wallet `0xaAC15c77540e62dB653AbEBEe2852E2f4C00567f` (canonical treasury registry) |
| KoreNet leg ID | `KORE-GAB-CYRUS-ZAR-4000000` |
| UETR (remittance) | `c5a2c8b4-3f1e-4a9b-8c2d-9e7f5a1b2c3d` |

## 2. Leg A — GAB FIAT_CREDIT instruction (external bank rail)

| Field | Value |
|---|---|
| Runbook | `RB-GAB-CYRUS-ZAR-4000000-001` (CRITICAL, confirmation-phrase gated) |
| Endpoint | `POST https://h2h.aceudo.co.za/api/v1/fiat/instructions` |
| Idempotency-Key | `KORE_CYRUS_ZAR_4000000_20261119_01` |
| External reference | `KORE-CYRUS-ZAR-4000000-20261119-01` |
| Payload fingerprint | `sha256:ffc424699ff05730c731c2e4cac1360ac40b91cbfdc06f1c63973e2d79f7f70b` |
| Signing | GFS1 profile, Ed25519 Key Vault key `korenet-gab-b470063f9d6c6d17` |
| Approval | maker `devin`, checker `bryan` — RS256 envelopes, PNR armed, kill-switch clear |
| Runbook correlationId | `e8144da5-b761-47c7-9d1b-708a589bc3df` |

**GAB response (HTTP 202, ACCEPTED):**

- `instructionId`: `GFS-09406eac-0e50-4397-9832-ce6efb8a6f76`
- `settlementId`: `GSS-25bb65a9-01be-49c4-8d86-41dce2638a5c`
- `reconciliationId`: `GRC-2933b3ad-4af0-42d4-80a2-98f102cd8335`
- `gabCorrelationId`: `GFC-3ccadd47-9ba6-4d42-a3bf-af002707e011`
- `gabRequestId`: `00ce3310-a542-4781-a840-9a787f2ed6c7`
- `requestId`: `f809e233-a6fe-424c-b19f-0f0a49a4f1b9`

**Live status (queried post-execution):** `ACCEPTED` / `AWAITING_SETTLEMENT` / `PENDING_VERIFICATION` / `PENDING` / `NOT_POSTED`, `verifiedSettledAmount: null`. **This is instruction registration only — no bank credit claimed.**

Evidence: `rb-gab-cyrus-zar-4000000-001.evidence.json`; pod path `/var/lib/runbook-executor/evidence/gab_cyrus_zar_4000000/rb-gab-cyrus-zar-4000000-001.json`.

## 3. Leg B — KUSDv2 DLT transfer (internal leg, Ethereum)

| Field | Value |
|---|---|
| Token | KUSDv2 `0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1` (ERC-20, 6dp) |
| From | KoreCosignatoryMultisig `0xaf3e508335c7853ba433fa2543fa22db8cfbcec5` (2-of-3) |
| To | `0xaAC15c77540e62dB653AbEBEe2852E2f4C00567f` (owner_wallet) |
| Amount | 229,758.017133 KUSDv2 (= ZAR 4,000,000 @ 17.409621) |
| Multisig txId | 9 |
| Submit tx | `0xed4e0c3a8796f0fd2687f770425e749630c0cdfad2f65da0cfa6060b42956d91` |
| Confirm tx | `0x07f0b182d0a275caaf04d4fb7acd4d3c0fbadddf0baf714e45a45f17737ed447` |
| Signers | admin `0xEd157eFd7Bba38dB1e615409aD0125124D6ee49E` (submit) + Bryan `0xfded8728b1FD7518Be6E0945F14beF342C242721` (confirm) |
| Script | `KoreNet.Blockchain/scripts/rb_kusdv2_transfer_to_owner.js` |

**Balance proof (post-tx, chainHead ~26455784):**

- Multisig KUSDv2: 9,949,994,400.0 → 9,949,764,641.982867
- Destination KUSDv2: 600.0 → **230,358.017133** (delta exactly 229,758.017133)

Evidence: `kusdv2-cyrus-zar-equiv-transfer-1795171409039.json`.

## 4. Custody / key notes

- Multisig owner keys are LICK-encrypted KoreSafe keystores (`deployments/sovereign_evidence/cosignatories/*/koresafe/keystore.json`). Bryan's EVM key decrypts under KV secret `bryan-maiden-lick-key`; admin raw key in `koreconfigsa/monetary-layer-v2-admin-wallet`; deployer gas key `koreconfigsa/KORECHAIN-DEPLOYER-KEY`.
- No private key material appears in this pack or in committed files. Temporary key files were wiped after execution.
- Guy's keystore LICK key was not resolved; not needed (2-of-3 satisfied by admin + Bryan).

## 5. What this pack does NOT claim

- No Capitec bank credit has occurred or been confirmed — GAB holds the instruction in `AWAITING_SETTLEMENT`.
- The KUSDv2 transfer is an internal/DLT leg to the owner destination wallet; it is not itself evidence of the ZAR bank settlement.
- Settlement finality for the fiat leg requires GAB-side settlement evidence (pacs.002/statement credit), tracked under settlement `GSS-25bb65a9-…` / reconciliation `GRC-2933b3ad-…`.
