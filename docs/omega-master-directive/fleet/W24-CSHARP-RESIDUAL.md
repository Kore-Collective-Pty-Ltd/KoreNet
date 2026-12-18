# W24-CSHARP-RESIDUAL — wave-24 C#/SQL/PS1 residual remediation (agent B)

**Wave:** 24 · **Agent:** W24-B · **Mode:** fail-safe relabelling + gating (no commits)
**Basis:** `docs/omega-master-directive/fleet/W23-NONPY.md` §"Owner-gated" — owner
instructed "remediate all"; those items are now authorized for repo-side
remediation. All changes are fail-safe: simulated/fabricated paths either fail
closed by default or are explicitly labelled SIMULATED / NOT_EVIDENCED / UNCONFIRMED.

---

## 1. `Treasury.Module/Services/TreasuryCryptoService.cs` — FIXED

The Fedwire ack/settle stubs (`WaitForFedwireAckAsync`, `WaitForSettlementAsync`)
were `Task.Delay(100)` simulations whose results flowed into
`TreasuryTruthGuards.RecordEvidenceAsync(SettlementEvidenceClass.RailSettlement)`.

Changes:

- Added `private static bool SimulationAllowed` (~line 90): true only when env
  `KORENET_TREASURY_CRYPTO_SIMULATION=true|1` **and** neither
  `DOTNET_ENVIRONMENT` nor `ASPNETCORE_ENVIRONMENT` equals `Production`.
  Fails closed otherwise — the flag cannot run in production config.
- `InitiateFedwireTransferAsync`: the existing unconditional fail-closed return
  is now conditional on `!SimulationAllowed`. In sim mode the dead stub code is
  reachable and is labelled: audit event `FEDWIRE_INITIATED_SIMULATED`,
  `simulated=true` payload, message "SIMULATED Fedwire instruction".
- `WaitForFedwireAckAsync`: fails closed when `!SimulationAllowed`; in sim mode
  writes `fedwire.Status="SIMULATED_ACK"`, audit event
  `FEDWIRE_ACK_SIMULATED`, returns `FedwireAckResult(..., Simulated: true)`.
- `WaitForSettlementAsync`: same gate; writes `SIMULATED_SETTLED`, audit event
  `FEDWIRE_SETTLEMENT_SIMULATED`, `SettlementResult(..., Simulated: true)`.
- Call site (~lines 437–475): the intent-state transition triggers are now
  `SIMULATED_FEDWIRE_ACK` / `SIMULATED_SETTLEMENT` when simulated. **The
  `RailSettlement` evidence registration is skipped entirely for simulated
  results** — replaced by a `SIMULATED_SETTLEMENT_NOT_EVIDENCED` audit event +
  warning log. Simulated results can never mint settlement evidence.
- `FedwireAckResult` / `SettlementResult` records gained `bool Simulated = false`.

### Sibling sweep (same file, same defect class) — FIXED

The rest of the pipeline was unreachable only because `InitiateFedwireTransferAsync`
failed first; all three downstream steps were unconditional fabrications with no
connector:

- `CreditLiquidityPoolAsync` — wrote internal `CREDITED` state unconditionally →
  now fails closed unless `SimulationAllowed`; sim path audit event renamed
  `LIQUIDITY_CREDITED_SIMULATED` with `simulated=true`.
- `ExecuteMarketBuyAsync` — fabricated a `FILLED` Bybit order with hardcoded
  `avgPrice=1.0001` and synthetic external id → same gate; sim audit event
  `MARKET_ORDER_FILLED_SIMULATED`.
- `ExecuteWithdrawalAsync` — fabricated a `COMPLETE` withdrawal with synthetic
  `TxId` and `Confirmations=21` → same gate; sim audit event
  `WITHDRAWAL_COMPLETED_SIMULATED`.

Net effect: without the explicit non-production flag the entire execution path
fails closed at Fedwire initiation (as before); with the flag, every fabricated
step is labelled SIMULATED end-to-end and no rail/settlement evidence is minted.

## 2. `OmniView.Module/Services/UniversalVisibilityRepairService.cs` — FIXED

Force-SPENDABLE repair writer gated:

- `ExecuteSingleRepairAsync` (~line 640): computes `assertsSpendable` —
  fail-safe default `true` for every action **except** the two known
  non-money-claim repairs (`REBUILD_INDEX`, `FIX_BENEFICIARY_JOIN`, which only
  assert `VISIBLE`). All SPENDABLE-asserting actions are refused with
  `Success=false`, `NewVisibilityStatus="UNCONFIRMED"` and an explanatory
  `ErrorMessage` unless the operator override is present. Refusals persist as
  failed `AuditVisibilityRepairRecord`s — that is the audit event.
- Override requires BOTH `request.AllowSpendableAssertion == true` AND a
  non-empty `request.SpendableAssertionEvidenceRef`
  (`SpendableAssertionPermitted`). On permitted repairs the result `Details`
  are stamped `[OPERATOR_OVERRIDE spendable-assertion evidence=… by=…]` so the
  persisted audit record shows the claim was operator-asserted, not
  evidence-derived.
- `ExecuteCreateLedgerEntryRepairAsync`: the ledger event it creates no longer
  claims `IsReconciled=true` / `RECONCILED_BY_VISIBILITY_REPAIR` — now
  `IsReconciled=false`, `ReconciliationStatus="PENDING_EVIDENCE"`
  (`VisibilityState.Spendable` retained only on the override-gated path).
- `ReflectInReportingLayersAsync` (~line 1162, sibling fabrication found in
  sweep): wrote a `LedgerEvent` with `VisibilityState.Spendable` +
  `IsReconciled=true` for **every** successful repair. Now reflects the repair
  record's asserted `NewVisibilityStatus` (SPENDABLE only if the record says
  so — which itself requires the override) and sets `IsReconciled=false`,
  `ReconciliationStatus="PENDING_EVIDENCE"`.

Supporting model/API changes:
- `OmniView.Module/Interfaces/IOmniViewServices.cs`: `UniversalVisibilityRepairRequest`
  gained `AllowSpendableAssertion` (bool, default false) and
  `SpendableAssertionEvidenceRef` (string?).
- `OmniView.Module/Controllers/UniversalVisibilityRepairController.cs`:
  `ExecuteRepairsRequest` gained the same two fields and the `repair` endpoint
  passes them through. `ExecuteFromKRPTTriggerAsync` does **not** set the
  override — automated KRPT runs cannot self-authorize SPENDABLE assertions
  (fail-safe).

## 3. `Common.Fabric/Services/OmegaUltraVisibilityService.cs` — FIXED

`TransitionToFinalStateAsync` unconditionally walked any position to
`ApoState="SPENDABLE"`, `AvailableBalance=Amount`, `PendingBalance=0`,
`LastReconciled=now` — pure assertion.

- New `HasFinalStateEvidence(position)` gate: SPENDABLE requires a non-empty
  `BlockchainAnchor` AND a completed `UllBroadcastStatus`
  (`BROADCAST_COMPLETE`/`FINAL_BROADCAST_COMPLETE`/`BROADCASTED`) AND a
  non-null `LastReconciled`. Absent all three, the position is unevidenced.
- **NOT_EVIDENCED path** (default for all current positions — `EnumeratePositionsAsync`
  only produces hardcoded samples with `UNCONFIRMED` fields and no anchor):
  `VisibilityStatus="NOT_EVIDENCED"`, `RequiresAction=true`,
  `RequiredActionType="SETTLEMENT_EVIDENCE_REQUIRED"`, balances left
  untouched, metadata stamped `evidenceStatus=NOT_EVIDENCED` + evidence note,
  audit event records `newState="NOT_EVIDENCED"`, `evidencePresent=false`.
- Evidenced path unchanged except audit payload gains `evidencePresent=true`
  and metadata `evidenceStatus="EVIDENCED"`.

`RunFinalVisibilitySweepAsync` derived claims fixed (same defect class):
- `bank.OverallStatus` / `chain.SyncStatus` were hardcoded
  `"FINAL_VISIBILITY_COMPLETE"` → now `"FINAL_VISIBILITY_COMPLETE"` only when
  every transitioned position is actually SPENDABLE, else `"EVIDENCE_OUTSTANDING"`.
- `report.ComplianceStatus.Status` was hardcoded `"FINAL_VISIBILITY_CERTIFIED"`
  → `"FINAL_VISIBILITY_CERTIFIED"` or `"NOT_CERTIFIED_EVIDENCE_OUTSTANDING"`.
- `report.RequiredActions` was forced empty → now includes a HIGH-priority
  `SETTLEMENT_EVIDENCE_REQUIRED` action per non-SPENDABLE position.
- Audit-trail entries: added `evidenceGate` note, `positionsNotEvidenced`
  count, `finalState`/`certificationStatus` now report computed values;
  completion log message reports `AllSpendable` honestly.

## 4. `fund_card_database.sql` — FIXED (idempotent re-run)

- The unconditional `+5,000,000` `Balance`/`AvailableBalance` credit and the
  `CardTransactions` insert are now wrapped in a single `WITH ins AS (INSERT …
  ON CONFLICT ("Id") DO NOTHING RETURNING "Id") UPDATE "Cards" … WHERE EXISTS
  (SELECT 1 FROM ins)` statement.
- The transaction `Id` is now deterministic
  (`'a5a5a5a5-0000-4000-8000-000000000001'`); on re-run the insert conflicts
  and returns no row, so the balance credit is skipped — **no double-credit**.
- Header truthNote updated to document idempotency. `SettlementStatus='PENDING'`
  retained. Note: `"Status"='COMPLETED'` + `CompletedAt=NOW()` retained — the
  card-load operation itself completed (balance was credited); settlement
  remains PENDING. Flagged for owner awareness, not changed (consumer-visible
  status vocabulary).

## 5. `execute_18m_zar_standaard_agape_t0.ps1` — FIXED (honest banner)

- Success banner changed from green "SETTLEMENT COMPLETED SUCCESSFULLY" to
  yellow "WRAPPER EXITED 0 - SETTLEMENT NOT INDEPENDENTLY VERIFIED".
- Every "Post-Execution Status" line is now suffixed `(reported)` /
  `(reported, UNVERIFIED)` and the section header states the values are
  wrapper-reported only pending bank-side evidence (MT910/camt.054/gpi).
- The captured `$result` wrapper output tail (last 30 lines) is now printed
  for the record.
- Final footer relabelled "WRAPPER REPORTED COMPLETE (UNVERIFIED)".

## 6. Sibling sweep

- `Treasury.Module/Services/TreasuryService.cs` — no `Task.Delay` /
  SETTLED/SPENDABLE literals; clean.
- `UniversalVisibilityRepairService` — `REBUILD_INDEX` / `FIX_BENEFICIARY_JOIN`
  still assert `NewVisibilityStatus="VISIBLE"` on API success. VISIBLE is a
  portal-visibility claim (not a money-state claim) and reflects the repair
  API's reported outcome; left as-is, noted for owner awareness.
- `kapi-ctx*/`, `.acr-omega-ctx/` copies of the touched files are generated
  context snapshots, not canonical sources — not edited.
- `execute_18m_zar_standaard_agape_t0.py` (Python wrapper invoked by the ps1)
  is Python-scope — left for the Python agent; the ps1 no longer amplifies
  its exit code into a verified-settlement claim.

## Verification — `dotnet build`

| Project | Result |
|---|---|
| `Treasury.Module` | **0 errors**, 0 warnings (21.8s) — last wave's disk-space failure resolved; C: has ~66 GB free |
| `OmniView.Module` | **0 errors** (1 pre-existing MSB3277 Azure.Identity warning) |
| `Common.Fabric` | **0 errors**, 0 warnings |

PS1: banner edits are `Write-Host`/flow-only; no parse check run (no pwsh
invocation needed for string-literal changes). SQL reviewed for syntax;
`ON CONFLICT ("Id")` assumes `CardTransactions."Id"` is unique/PK (consistent
with `gen_random_uuid()` default PK pattern used throughout the schema).

## Still owner-gated (unchanged, from W23 §4)

- `korenet_portal/visibility_settlements.json`,
  `config/portal/visibility_settlements.json` (254× SPENDABLE served live),
  `config/blockchain/csrb-allocation-register.v1.25-amendments.json` (sealed),
  `deploy/staging/prod-configmap.yaml`.
- `GlobalForceReleaseService` remaining `apoState="SPENDABLE"` request
  payloads (~lines 464, 802, 1237, 1454) — gated-operation intent payloads,
  documented in W23.
