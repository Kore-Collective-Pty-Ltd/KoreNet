# W3-RB-FIX — Remediation of RB-BLOCKED-REGISTER code gaps

**Agent:** W3 remediation pass (subagent of Devin)
**Date:** 2026-11-22 working tree `C:\Code\KoreNetFinal\KoreNet`
**Baseline:** `docs/omega-master-directive/fleet/RB-BLOCKED-REGISTER.md`
**Scope honoured:** no git commit; no FNB transmit adapter implemented (external bank dependency — documented only).

---

## Per-item status

| Register ref | Item | Status | What changed / remaining dependency |
|---|---|---|---|
| A4 | `Scripts/rb_csob_sk_multicash_submit_001.py` missing | **RESOLVED (code)** — still gated on external inputs | New fail-closed submit script created; wired into `scriptRunbookRegistry.ts` + `PROMOTED_SPEC_RUNBOOKS` registration in `index.ts`. Remaining external deps (unchanged, fail-closed at runtime): `CSOB_SK_SFTP_*` Key Vault creds + host-key pin, `CSOB_SK_H2H_ENABLED`, intermediated-route mandate artifact (`CSOB_SK_SUBMISSION_ROUTE_MANDATE_PATH`), statement evidence (`CSOB_SK_STATEMENT_EVIDENCE_PATH` SHA-256-bound), debtor mandate ref, independent beneficiary verification artifact, recorded confirmation path (`CSOB_SK_CONFIRMATION_PATH_REF`). |
| E1 | `Scripts/sync_emergency_payroll_crm_payment_status.py` missing (phase5 killer) | **RESOLVED** | New phase5 sync script created, modelled on `refresh_emergency_payroll_rail_recon.py` / `refresh_emergency_payroll_swift_gpi_recon.py`. Reads the emergency-payroll evidence pack + reconciliation report, pushes rows via `EmergencyPayrollCrmClient.sync_payroll_payment_status` + `update_case_status`, writes `crm_payment_status_sync.json`. Missing pack → exit 2; CRM failure → exit 1 (recorded, phase5 treats non-zero as non-fatal but now the file exists so `phase script missing` no longer fires). |
| A7 (partial) | `KoreNet.Blockchain/scripts/watch-univ3-usdt-fills.js` missing | **RESOLVED (code)** — runbook A7 remains blocked on other deps | New read-only watcher: polls USDT `Transfer` events to the settlement address (default cosignatory multisig `0xaf3e…cec5`, env `WATCH_ADDRESS`) + optional UniV3 pool `Swap` events (`UNIV3_USDT_POOL`). JSON-lines evidence output, `--once`/poll modes, no signing. Remaining A7 deps untouched: USD wire rail leg, Kraken credentials, whitelisted withdrawal address, executor binding for the 3-rail orchestrator. |
| B5 | RB-GENESIS-MASTER-SEQUENCE-001 handler never imported | **RESOLVED (wiring)** | `genesisMasterSequenceRunbook.ts` now imported in `index.ts`; registration entry added to `PROMOTED_SPEC_RUNBOOKS` (`disabledForExecution` default **true** — SPEC_LOCKED, owner arms via `RUNBOOK_DISABLE_GENESIS_MASTER_SEQUENCE`); dispatch branch added next to the other genesis handlers. Handler itself unchanged (already tested). |
| D12 | EMP-001 bound script RETIRED | **RESOLVED as truthful-BLOCKED** (no live script exists to repoint to) | `config/runbooks/rb-emp001-january-payroll-stdbank-treasury-001.yaml`: `status: EXECUTABLE → BLOCKED`, `executablePosture: live-production → blocked-retired-bound-script`, added `implementation` block documenting the retired binding (`Scripts/execute_emp001_january_payroll_stdbank_treasury.py` raises `RuntimeError("RETIRED…")` at import, line 43) and the live verification-only sibling `RB-EMP001-JAN-PAYROLL-VERIFY-001`. Registry binding left in place — dispatch fails closed at import. Unblock requires porting to KoreNetProd/Azure SQL or a new governed script (owner decision). |
| — | RB-FNB-KORE-COLLECTIVE-R25M-001 YAML↔handler contradiction | **RESOLVED** | YAML `manualSettlement` block claimed "KoreNet transmits nothing" while the bound handler `fnbKoreCollectiveR25mRunbook.ts` POSTs `api/v1/fnb/treasury/execute-bound-flow` and reports `bankInstructionSent:true, movementExecuted:true`. YAML now states the bound path transmits and marks `manualSettlement` as `permitted:false, wired:false` evidence-recording-only posture (no dispatcher implements it). |
| — | Two ZAR1 proving runbooks YAML said BLOCKED while registry says READY | **RESOLVED** | `rb-rmb-…` and `rb-standard-…` proving YAMLs: `registration.*` updated to `ACTIVE/READY, executable:true, scriptPath: Scripts/execute_zar1_proving_transaction.py, dispatcherBound:true`; `executionPreparation.status: BLOCKED → EVIDENCE_GATED` with `remainingExternalInputs` listing the still-external bank-evidence items. Execution remains fail-closed at runtime without the evidence artifacts (verified in script source). |
| D11 | payroll-prefund YAML claimed EXECUTABLE/live-production on a stub | **RESOLVED** | `rb-payroll-vault-prefund-multi-001.yaml` rewritten truthfully: `status: BLOCKED`, `executablePosture: blocked-stub-no-execute-path`, `dryRunByDefault: true`, documented `blockers` (NO_EXECUTE_PATH — bound `runbooks/RB-PAYROLL-VAULT-PREFUND-MULTI-001.py` is a ~23-line stub; NO_VAULT_TRANSFER_ADAPTER; AMOUNTS_UNRATIFIED ~ZAR 10B + 3×USD/EUR/GBP 1B legs). |

## Additional fix made inside the registry (required for the above to be real)

`Tools/runbook-executor/src/index.ts` — the generic `SCRIPT_RUNBOOK_SCRIPTS` dispatch
(~line 10100) spawned python with only `REPO_ROOT` in env, so script-bound runbooks
never received `KORENET_RUNBOOK_ID` / `KORENET_CONFIRMATION_PHRASE` /
`KORENET_RUNBOOK_PARAMETERS`. Every sibling script reads those env vars; without
them corridor-aware scripts (e.g. `execute_zar1_proving_transaction.py`) could not
identify their runbook and parameter-requiring scripts (the new CSOB submit) could
never receive approval-bound parameters. The generic dispatch now sets the same env
contract the dedicated dispatchers use. This also un-breaks the two ZAR1 proving
runbooks' parameter/evidence path at the transport level (they still fail closed
without bank-evidence artifacts, as designed).

## Files changed

- `Scripts/rb_csob_sk_multicash_submit_001.py` — **new** (538 lines)
- `Scripts/sync_emergency_payroll_crm_payment_status.py` — **new** (249 lines)
- `KoreNet.Blockchain/scripts/watch-univ3-usdt-fills.js` — **new** (214 lines)
- `Tools/runbook-executor/src/index.ts` — import, registration entries (GENESIS + CSOB), dispatch branch, generic-dispatch env contract
- `Tools/runbook-executor/src/scriptRunbookRegistry.ts` — CSOB script mapping
- `config/runbooks/RB-FNB-KORE-COLLECTIVE-R25M-001.yaml`
- `config/runbooks/rb-rmb-fnb-bw-maiden-zar1-proving-001.yaml`
- `config/runbooks/rb-standard-fnb-bw-maiden-zar1-proving-001.yaml`
- `config/runbooks/rb-payroll-vault-prefund-multi-001.yaml`
- `config/runbooks/rb-emp001-january-payroll-stdbank-treasury-001.yaml`

## Verification

- `python -m py_compile` — both new Python scripts: **OK**
- `node --check` — watcher: **OK**
- `npx tsc --noEmit` (Tools/runbook-executor) — only error is **pre-existing in HEAD** (`dispatchKcm1PayrollReadiness` undefined at index.ts:10124, unrelated to these edits; verified via `git show HEAD:`)
- Smoke: CSOB script fails closed correctly (phrase gate → intent gate → params gate); sync script exits 2 on missing evidence pack; all edited YAMLs parse.
- Note: `Scripts/` is gitignored (`/scripts/` rule); new scripts exist on disk (what the executor reads) but would need `git add -f` to be committed — no commit made per instructions.

## Still blocked (external dependencies — documented, not code gaps in scope)

- **A4 residual:** CSOB SFTP creds/host-key pin, intermediated-route mandate, statement/beneficiary/mandate evidence artifacts — all fail-closed runtime gates now enforced by the new script.
- **A7 residual:** FNB transmit adapter NOT implemented (explicitly out of scope — external bank dependency); Kraken creds + whitelisted address; 3-rail orchestrator binding.
- **D12 residual:** EMP-001 needs a KoreNetProd/Azure SQL port or new governed script — owner decision; verification-only sibling remains live.
- **D11 residual:** payroll-prefund needs real vault-transfer legs + ratified amounts — stub correctly marked BLOCKED.
- Register items not touched: A1–A3, A5, A6, A8, A9, B1–B4, B6, C1–C2, D1–D10, E2, F1–F4 (unchanged; several remain genuine external-dependency or owner-decision blocks).
