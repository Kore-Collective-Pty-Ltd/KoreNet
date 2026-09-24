# Investec Vault Inventory

Live read-only inventory captured 31 August 2026. Account numbers are masked.

## Funded Custody Vaults

| Vault ID | Name | Currency | Balance |
|---|---|---:|---:|
| `INVESTEC-NOSTRO-EUR-39` | Investec Nostro EUR | EUR | 5,000,000,000.00 |
| `INVESTEC-NOSTRO-*******8486` | Investec Nostro (account ending 8486) | ZAR | 5,000,000,000.00 |
| `INVESTEC-NOSTRO-MARJORIE-20B` | Investec Nostro Marjorie | ZAR | 20,000,000,000.00 |
| `INVESTEC-NOSTRO-USD-001` | Investec Nostro USD | USD | 5,000,000,000.00 |
| `INVESTEC-NOSTRO-ZAR-001` | Investec Nostro ZAR | ZAR | 10,000,000,000.00 |
| `INVESTEC-NOSTRO-ZAR-POOL` | Investec Nostro ZAR Pool | ZAR | 10,000,000,000.00 |
| `INVESTEC-SOVEREIGN-PERPETUAL-20251203` | Investec Bank Limited | ZAR | 1,000,000,000.00 |
| `KORE-VLT-65FAD9B7-919B` | Investec Bank Treasury | ZAR | 1,000,000,000.00 |
| `KORE-VLT-014A80F7-0E87` | Bryan Maiden Investec Sovereign Vault | ZAR | 0.00 |

## Canonical Nostro Records

| Nostro ID | Vault ID | Account | Currency | Balance | Status |
|---|---|---|---:|---:|---|
| `KORE-ENT-1EAE06AD-1D5F` | `INVESTEC-SOVEREIGN-PERPETUAL-20251203` | `*****************-001` | ZAR | 2,000,000,000.00 | ACTIVE |
| `KORE-ENT-70C59077-FC6F` | `INVESTEC-SOVEREIGN-PERPETUAL-20251203` | `************0662` | ZAR | 1,000,000,000.00 | ACTIVE |
| `KORE-ENT-710769F8-247F` | `INVESTEC-SOVEREIGN-PERPETUAL-20251203` | `*****************-001` | ZAR | 2,000,000,000.00 | ACTIVE |
| `KORE-ENT-D4173EBF-2C05` | `INVESTEC-SOVEREIGN-PERPETUAL-20251203` | `*****************-001` | ZAR | 2,000,000,000.00 | ACTIVE |
| `KORE-ENT-DFA77923-AA47` | `INVESTEC-NOSTRO-MARJORIE-20B` | `*******8486` | ZAR | 20,000,000,000.00 | ACTIVE |
| `NOSTRO-INVESTEC-ZAR-001` | `VAULT-KORE-TREASURY-ZAR` | `******2345` | ZAR | 175,000,000.00 | ACTIVE |

`NOSTRO-INVESTEC-ZAR-001` stores SWIFT `ABORZA01`, which does not match the other Investec records (`IVESZAJJ`/`IVESZAJJXXX`). Treat it as a data-quality exception pending reconciliation.

## Active Pairing-Only Vault IDs

The following 34 unique vault IDs have active Investec bank pairings. Most have no corresponding custody balance row and therefore are not assigned a balance here.

`IVESZAJJ_CORRIDOR`, `KORE-VLT-009BC75A-209F`, `KORE-VLT-00FAB163-15E1`, `KORE-VLT-0139DC2F-07D5`, `KORE-VLT-014A80F7-0E87`, `KORE-VLT-0153BCA7-10DD`, `KORE-VLT-01C546AB-1180`, `KORE-VLT-01DB54E4-1B9A`, `KORE-VLT-020B7AC5-0BDC`, `KORE-VLT-0210CA95-1079`, `KORE-VLT-02C80527-104C`, `KORE-VLT-02D87C85-1037`, `KORE-VLT-02F076F9-09AB`, `KORE-VLT-03A9D087-2042`, `KORE-VLT-03B0768F-1D05`, `KORE-VLT-03CE98EE-22F3`, `KORE-VLT-03EEB033-1B4F`, `KORE-VLT-042C6193-20F2`, `KORE-VLT-043A20B1-07BB`, `KORE-VLT-04C0D827-262F`, `KORE-VLT-04D18C46-0578`, `KORE-VLT-04D72749-1288`, `KORE-VLT-04EBF19E-1DCC`, `KORE-VLT-04EF568D-1FEB`, `KORE-VLT-04EF86BA-141D`, `KORE-VLT-0500F3DD-0D61`, `KORE-VLT-050C916A-1E62`, `KORE-VLT-05492725-1824`, `KORE-VLT-0579F583-064D`, `KORE-VLT-058E1E0E-0F74`, `KORE-VLT-0598267C-0713`, `KORE-VLT-05AA7B38-0482`, `KORE-VLT-05AD3641-04FE`, `KORE-VLT-05B29A95-1537`.

## Provenance

- Database: primary KoreNet Fabric PostgreSQL read plane
- Tables: `public."Vaults"`, `public."VaultBalances"`, `public."BankAccountPairings"`, `public.nostro_accounts`, `public.linked_bank_accounts`
- Query correlation IDs: `f3383391-cb6f-4e52-95b4-99f260ce4f06`, `50ae5902-3e98-465e-bc95-6442f4ad2e3d`, `5581512d-c302-432d-af18-d6db094348bc`
- Repository revision: `bb067506c89b333f9d6b45c9ab06aab12405fdc0`
