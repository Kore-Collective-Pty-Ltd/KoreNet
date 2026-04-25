# Sovereign Production Audit

Date: 2026-04-25

## Scope

High-signal audit for runtime code paths related to:

- failovers and fallback execution
- mock, fake, stub, and placeholder behavior
- simulated execution in active services
- local generation and in-memory persistence in production-facing paths

This audit intentionally excluded archived artifacts, test-only fakes, generated evidence files, and developer-only docs unless they influenced an active runtime path.

## Findings

### Critical

1. `api/gateway/unified_gateway.py`
   - Real issue: health, search, analytics, and transaction paths contained mock/demo behavior and in-memory transaction storage.
   - Risk: production endpoints could present fabricated health or analytics state, or process “completed” transactions without sovereign backends.
   - Action taken: replaced health mocks with real upstream HTTP health probes; changed search, analytics, and unified transaction orchestration to fail closed instead of returning fabricated data.

2. `ALIE.Module/Services/LiquidityOptimizationService.cs`
   - Real issue: missing operational rails produced a fabricated `internal-fallback` optimization result.
   - Risk: routing could appear successful while carrying a non-real rail recommendation.
   - Action taken: removed fabricated fallback routing and made the service fail explicitly when no operational rail exists.

3. `Common.Fabric/Validators/AzureGlobalValidatorNetwork.cs`
   - Real issue: deployment/compliance methods were empty or unconditional success placeholders.
   - Risk: validator deployment and DR flows could report success without meaningful validation.
   - Action taken: added deployment precondition checks, endpoint and capability validation, region pairing enforcement, replication guards, and non-placeholder compliance validation.

4. `deploy/korenet-prod/scripts/adaptive_controller.py`
   - Real issue: rollout control used random simulated system state.
   - Risk: rollout decisions were detached from live production signals.
   - Action taken: replaced random simulation with configured signal endpoint polling and deterministic fail-closed state evaluation.

### High

5. `AdminPortal/src/services/mlApiClient.ts`
   - Real issue: runtime client retained mock fallback branches for ML and AI triage.
   - Risk: UI could silently degrade into synthetic operational intelligence.
   - Action taken: removed runtime mock fallback behavior and made endpoint failures surface explicitly.

6. `Common.Fabric/SettlementTruth/*`
   - Real issue: multiple active settlement-truth services kept authoritative runtime state in static in-memory dictionaries/lists.
   - Risk: production restarts or scale-out would fork settlement truth, node-desk, rail-crossing, dashboard, and ledger state.
   - Action taken: replaced the shared state owners used by `SettlementTruthDashboardService`, `SentinelEnforcementService`, `NodeDeskVerificationService`, and `CreditDebitLedgerService` with the Redis-backed repository and strengthened the production guard so these runtime owners now require Azure-managed Redis and reject local Redis, Postgres, or RabbitMQ-style endpoints in production.

7. `api/gateway/unified_gateway.py`
   - Real issue: the gateway still allowed localhost trusted hosts in all environments, accepted hard-coded demo bearer tokens, and exposed in-memory transaction status handling.
   - Risk: production traffic could rely on demo auth semantics or process-local transaction state rather than sovereign backends.
   - Action taken: made localhost trusted-host allowance non-production only, fail-closed unified auth in production until a real auth backend exists, rejected local Redis/Postgres/RabbitMQ environment endpoints in production, and fail-closed unified transaction status/notification paths instead of using in-memory state.

7. `execute_500k_gbp_server_side_fallback.py`
   - Real issue: the script minted its own production JWT, spoofed host and source IP headers, and iterated across IP/localhost fallback targets.
   - Risk: transfer execution could bypass normal production authentication and route through non-authoritative endpoints.
   - Action taken: removed self-issued token generation, removed IP and localhost fallback routing, required a real bearer token, and constrained execution to the configured HTTPS production API.

8. `execute_3t_barclays_treasury_coreledger_transfer.py`
   - Real issue: settlement, statement, account confirmation, credit line, and liquidity retrieval paths could fabricate successful local results when APIs failed.
   - Risk: treasury execution artifacts could claim authoritative proof without any live upstream confirmation.
   - Action taken: removed local settlement, statement, account confirmation, credit-line, and liquidity-pool generation and changed those paths to fail closed when upstream APIs reject or time out.

9. `create_los_reyes_50b_sovereign_vault.py`
   - Real issue: sovereign vault creation reported success even when the production API failed, by continuing with local generation.
   - Risk: vault provisioning could appear complete without any authoritative backend creation.
   - Action taken: removed the local-success branch so vault creation now returns failure unless the production API accepts the request.

10. `email_investec_1b_capitec_capiteus_release_codes.py`
   - Real issue: the runtime configuration defaulted to `http://localhost:8081` in development mode.
   - Risk: operational release-code delivery could be pointed at a localhost endpoint outside an explicitly gated dev workflow.
   - Action taken: made the production default HTTPS-only and added guards that reject localhost or plaintext endpoints outside development.

## Remaining Audit Backlog

The repo still contains many additional candidates, but they were not all safe to auto-rewrite in one pass because several are scripts, demos, archived assets, or require domain-specific backend contracts.

Highest remaining clusters:

- additional localhost and local-generation fallback scripts under repo-root operational Python tools beyond the four remediated in this pass
- in-memory production notes and temporary stores in other Common.Fabric settlement-truth services that do not yet read or write through the shared repository-backed state path
- simulation-oriented service boundaries in ESSL and selected blockchain helper scripts
- frontend fallbacks and seeded UI state in secondary portal or staging copies

The settlement-truth dashboard, sentinel enforcement, node-desk verification, and credit/debit ledger runtime stores are now repository-backed. Other settlement-truth services still need the same migration where they own authoritative state directly.

## Validation

- GBCC focused tests remain green from the earlier pass: 6 passed, 0 failed.
- Edited GBCC, gateway, ALIE, validator-network, adaptive-controller, and admin ML client files are clean in editor diagnostics.
- `dotnet build Common.Fabric/Common.Fabric.csproj` succeeded after the repository-backed settlement-truth changes.
- The build still reports the pre-existing `NU1902` warning for `OpenTelemetry.Api` 1.9.0.
- Python bytecode validation for the hardened scripts could not be executed in this shell because a real `python` or `py` launcher is not installed or is shadowed by the Microsoft Store stub.
- Gateway hardening now explicitly rejects local Redis, Postgres, and RabbitMQ-style endpoints in production and keeps demo auth tokens out of the production path.
