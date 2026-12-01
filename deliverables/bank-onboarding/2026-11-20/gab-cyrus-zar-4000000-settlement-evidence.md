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
| DLT destination (final) | Cyrus beneficiary Safe `0xBd74d25BB7ABE7C958c6be0A85efa0E3bC05b76A` (Etherscan-verified SafeProxy, owner-provided) |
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

## 3. Leg B — KUSDv2 DLT transfers (internal legs, Ethereum)

**3a. Final transfers to the Cyrus beneficiary Safe** (`0xBd74d25BB7ABE7C958c6be0A85efa0E3bC05b76A`, owner-provided address):

| Field | Leg B1 — ZAR 4M equiv | Leg B2 — USD 9.5M |
|---|---|---|
| Amount | 229,758.017133 KUSDv2 | 9,500,000.000000 KUSDv2 |
| Multisig txId | 10 | 11 |
| Submit tx | `0xb10176219d04ad035772c77fa4c17ed1f83c8fc4158108489052240f7f0ce880` | `0xe5a3bb2dd28420e4ecdf561f28aa3674047f5639aaddea8905fa313cecf72383` |
| Execute tx | `0x2340e6ba014f07820222f120461e7305155e78691cd1bb5b4fbfd4650ed6f0e3` | `0xedb33d089a8bd3c9234f1b9a2241df124b363de748993852948ec26eb6784339` |
| Counterpart | `RB-GAB-CYRUS-ZAR-4000000-001` / `GFS-09406eac-…` | `RB-GAB-CYRUS-USD-9500000-001` / `GFS-13a9df67-…` |

- Signers: admin `0xEd15…e49E` (submit) + Bryan `0xfded…2721` (confirm) — 2-of-3 on both
- Cyrus Safe KUSDv2 balance: **9,729,758.017133** (verified on-chain)
- Multisig KUSDv2: 9,940,034,883.965734
- Gas top-ups (deployer → owner EOAs): `0x88e4181e…` (Bryan), `0x93730102…` (admin)
- Evidence: `kusdv2-cyrus-safe-transfers-final.json`

**3b. Superseded transfer — kept for audit.** Multisig txId 9 earlier moved 229,758.017133 KUSDv2 to `owner_wallet` `0xaAC15c77540e62dB653AbEBEe2852E2f4C00567f` (submit `0xed4e0c3a…6d91`, confirm `0x07f0b182…d447`) before the Cyrus Safe address was provided. Those funds remain in owner custody; recovery or retention is an owner decision. Evidence: `kusdv2-cyrus-zar-equiv-transfer-1795171409039.json`.

## 4. Custody / key notes

- Multisig owner keys are LICK-encrypted KoreSafe keystores (`deployments/sovereign_evidence/cosignatories/*/koresafe/keystore.json`). Bryan's EVM key decrypts under KV secret `bryan-maiden-lick-key`; admin raw key in `koreconfigsa/monetary-layer-v2-admin-wallet`; deployer gas key `koreconfigsa/KORECHAIN-DEPLOYER-KEY`.
- No private key material appears in this pack or in committed files. Temporary key files were wiped after execution.
- Guy's keystore LICK key was not resolved; not needed (2-of-3 satisfied by admin + Bryan).

## 5. What this pack does NOT claim

- No Capitec bank credit has occurred or been confirmed — GAB holds the instruction in `AWAITING_SETTLEMENT`.
- The KUSDv2 transfer is an internal/DLT leg to the owner destination wallet; it is not itself evidence of the ZAR bank settlement.
- Settlement finality for the fiat leg requires GAB-side settlement evidence (pacs.002/statement credit), tracked under settlement `GSS-25bb65a9-…` / reconciliation `GRC-2933b3ad-…`.
