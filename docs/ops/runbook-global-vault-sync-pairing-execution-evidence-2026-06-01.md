# Global Vault Sync & Pairing — Execution Evidence (2026-06-01)

This document records a **successful gated execution** of the global vault sync/pairing runbook via `mcp-runbook-executor`.

## Execution identity

- **runbookId:** `RB-GLOBAL-VAULT-SYNC-PAIRING-001`
- **confirmationPhrase:** `CONFIRM RUNBOOK EXECUTION: RB-GLOBAL-VAULT-SYNC-PAIRING-001`
- **correlationId:** `2e6f9e8d-2605-4bf9-8ab3-8c8ebaa68f4a`
- **severity:** `HIGH`
- **execution status:** `COMPLETED`
- **script exit code:** `0`
- **executedAt (UTC):** `2026-06-01T00:31:26.627Z`

## Runtime/deployment context

- **executor deployment:** `deployment/mcp-runbook-executor` (`korenet-copilot` namespace)
- **rolled image tag:** `korenetsacr.azurecr.io/mcp/runbook-executor:1.1.1-globalvault-20260601022750`
- **image digest:** `sha256:c5ad835618379b8b3e15a4624e8cc59e79ba86fd0d7fb161b508a5a036b7e6e3`

## Cluster log evidence

Observed in executor logs (same correlation ID):

- `Runbook execution AUTHORIZED: RB-GLOBAL-VAULT-SYNC-PAIRING-001`
- `Runbook execution completed: RB-GLOBAL-VAULT-SYNC-PAIRING-001`
- completion metadata included `status: COMPLETED` and `scriptExitCode: 0`

## Workflow summary emitted by script

- Vaults processed: `39`
- Fund releases: `39`
- Pairings dissolved: `39`
- Vault syncs: `39`
- Currency corridor syncs: `5`
- Ledger syncs: `5`
- ULL broadcasts: `10`
- Pairings reinstated: `39`
- Documents generated: `39`
- Preserved accounts not touched: `8`
- Overall status: `COMPLETED`

## Notes

- Dispatcher and registration for `RB-GLOBAL-VAULT-SYNC-PAIRING-001` were added in `Tools/runbook-executor/src/index.ts`.
- Container image was updated to include `execute_global_vault_sync_and_pairing_release.py`.
- Dispatcher executes this runbook from writable `/tmp` (`RUNBOOK_WORKDIR` override supported) to avoid read-only filesystem failures under `/app`.
