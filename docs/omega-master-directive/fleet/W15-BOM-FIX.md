# W15-BOM-FIX — UTF-8 BOM Encoding Defect Remediation

**Wave:** 15 · **Agent:** W15-BOM-FIX · **Branch:** `fix/omega-portal-img`
**Scope:** `*.py` at repo root + `Scripts/**/*.py` (per W14-ARTIFACT-DEFAB residual)

## Background

W14-ARTIFACT-DEFAB §receipts recorded: *"8 BOM (U+FEFF) hyphenated files resist
`ast`-based tooling (pre-existing encoding defect, unchanged)"*. The report did
not name the files, so a full BOM + compile sweep was run per task METHOD.

## Method

1. `.w15tmp/bom_scan.py` — enumerated root `*.py` + `Scripts/**/*.py`, checked
   first 3 bytes for `EF BB BF`, then `py_compile` each BOM file.
2. `git status --short` on all candidates — all 34 were clean (not mid-edit by
   the parallel session).
3. `.w15tmp/strip_bom.py` — rewrote each file as `data[3:]` (byte-for-byte
   identical apart from BOM removal).
4. `.w15tmp/verify.py` — `ast.parse` under default UTF-8 + `py_compile` per file.
5. `.w15tmp/enc_scan.py` — re-scanned for BOM, UTF-16 (FF FE / FE FF / NUL head),
   and non-UTF-8 decodable content.

## Findings

- **34 BOM-encoded files found** (not 8 — W14's "8" was the subset that blocked
  defab injection among wired files; the full defect population is 34).
- Defect: UTF-8 BOM (`U+FEFF`) prepended to shebang line. Harmless to CPython
  runtime (`py_compile` passed pre-fix) but breaks naive AST/regex tooling that
  opens files under strict UTF-8.
- No UTF-16 files. No non-UTF-8 (latin-1) files. No NUL-byte files.

## Files fixed (34)

Root `*.py` (33):

```
check_domain_status.py
configure-absa-sovereign-kcsa-vault.py
create-sovereign-collateral-pairing.py
create_50m_usdt_escrow_marjorie_bingham_investec.py
create_banking_circle_dual_vaults.py
create_citibank_institutional_vault.py
create_equity_uganda_10b_vault_escrow.py
create_sovereign_perpetual_vaults.py
debug_payload_validation.py
execute-deutsche-nostro-infinity-pairing.py
execute-final-250b-withdrawal.py
execute-groenewald-kweekkraal-bonds-production.py
final_eth_transfer_report.py
generate_absa_consolidated_payment_pdfs.py
generate_azure_jwt_token.py
get-hamilton-mt103-trace.py
_bond_constraints_check.py
_check_crm.py
_check_schema.py
_crm_full_import.py
_diag_beneficiary.py
_dup_test.py
_find_blackstone.py
_fix_cins_token.py
_query_master_balance.py
_run_pal.py
_run_qsl.py
_run_sqgsl.py
_seed_sync_tables.py
_test_beneficiary.py
_test_beneficiary2.py
_verify_seed.py
_write03v2.py
```

`Scripts/` (1):

```
Scripts/create_bsuki_wise_vault.py
```

## Verification receipts

| Check | Result |
|---|---|
| Files with BOM before fix | 34 |
| `git status` clean pre-edit (no parallel-session conflict) | 34/34 |
| `git diff` per file | exactly 1 line each (shebang line, BOM byte only) — byte-for-byte content preserved |
| `ast.parse` (strict UTF-8) post-fix | **34/34 pass** |
| `py_compile` post-fix | **34/34 pass** |
| BOM remaining (root + Scripts) | **0** |
| UTF-16 / latin-1 / NUL defects | **0 found** |
| Repo-wide sweep (`git ls-files '*.py'`, 35,138 tracked files) | **0 BOM, 0 UTF-16 remaining** |

Note: `services/fnb-edge/app.py` shows a 16-line diff in `git diff --stat` —
that is a **pre-existing parallel-session change, not from this agent**.

## Constraints honoured

- Encoding-only changes; no content touched (verified via `git diff`: 1-line
  BOM-only diffs).
- `*.py` files only.
- **Nothing committed.**

## Working artifacts

`.w15tmp/bom_scan.py`, `.w15tmp/strip_bom.py`, `.w15tmp/verify.py`,
`.w15tmp/enc_scan.py` — scan/fix/verify scripts retained for audit.
