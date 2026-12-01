# W23-NONPY — wave-23 non-Python truth remediation (agent B)

**Wave:** 23 · **Agent:** W23-B · **Mode:** fail-safe relabelling + quarantine (no commits)
**Basis:** `docs/omega-master-directive/fleet/W22-ARTIFACTS.md` recommendations §3 and non-Python inventory.

---

## 1. Frontend fabricated mock data — FIXED

### `frontend/src/components/JPMorganTreasuryBlackscreen.tsx`

The only file under `frontend/src/` carrying claim vocabulary (verified by
`git grep` across all `*.ts`/`*.tsx` — no other frontend/src hits). The component
hardcoded an entire fake JPMorgan treasury dataset. All claim-bearing fields
relabelled; a `// W23-NONPY truthNote:` block was added above the dataset and in
`getApoStateClass`.

| Field | Was | Now |
|---|---|---|
| vault `status` | `"OPERATIONAL"` | `"UNCONFIRMED"` |
| `syncCycle` | `"7.77-second live treasury refresh"` | `"static demo dataset (no live sync)"` |
| `apoState` (×6) | `"SPENDABLE"` / `"AVAILABLE"` | `"UNCONFIRMED"` |
| account `status` (×6) | `"ACTIVE"` | `"UNCONFIRMED"` |
| Fedwire entry `status` (×3) | `"SETTLED"` | `"UNCONFIRMED"` |
| ledger-layer `status` (34× `"SYNCED"`) | `"SYNCED"` | `"UNCONFIRMED"` (`"PENDING"` kept) |
| escrow `status` (×2 `"LOCKED"`) | `"LOCKED"` | `"UNCONFIRMED"` (`"PENDING_RELEASE"` kept) |
| certification booleans | all `true` (rendered VERIFIED/COMPLIANT) | all `false` (renders PENDING / PENDING REVIEW) |
| connectivity (×5) | `"CONNECTED"`/`"RECONCILED"` | `"UNVERIFIED"` |
| footer disclaimer | "All values are live … synchronized with CHASUS33" | states values are static demo data, all states UNCONFIRMED |

Left as-is deliberately: `layerName: "L6"/"SPENDABLE"` (pipeline stage *name*,
not a per-record claim — its `status` is now UNCONFIRMED/PENDING), balances,
truncated placeholder hashes, IMAD/OMAD/UETR strings (illustrative placeholders,
now covered by the truthNote).

**Parse check:** `npx esbuild … --loader:.tsx=tsx` — clean.

Other `.ts`/`.tsx` claim-vocab carriers outside `frontend/src`:
`KoreNet.QuantumV13/dashboard/src/{engine.ts,types.ts,components/RoutingMap.tsx}`
— confirmed simulation/demo engine (`TxState` union, scripted `events.push`),
legitimate UI-sim vocabulary per W22. No other `.ts/.tsx` in the repo (1,171
files swept) carries `"SETTLED"`/`"SPENDABLE"`/`apoState` literals.

## 2. Re-fabrication vectors quarantined

`git ls-files | grep -i fix_sovereign` → exactly 5 variants, all at repo root.
Each was prepended with a `QUARANTINED` banner comment (reason + pointer here)
and renamed in place to `QUARANTINED__fix_sovereign_*.ps1.txt` — kept at root for
visibility/history, no longer executable as `.ps1`:

- `QUARANTINED__fix_sovereign_stubs.ps1.txt`
- `QUARANTINED__fix_sovereign_stubs2.ps1.txt`
- `QUARANTINED__fix_sovereign_stubs3.ps1.txt`
- `QUARANTINED__fix_sovereign_stubs4.ps1.txt`
- `QUARANTINED__fix_sovereign_remaining.ps1.txt`

All five inject `apoState = "SPENDABLE"` /
`pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE"` C# stub responses into
`KoreNet.API/Controllers` — confirmed by inspection (`_fix_sovereign_stubs.ps1`
replacement strings). Not deleted; quarantine rename chosen over relocation so
git history and the warning banner travel with the file.

## 3. Non-Python sweep — `.cs` spot-check (~30 files reviewed in depth)

`git grep '"SETTLED"' -- '*.cs'` → 173 files (W22 counted 271 for the broader
`SETTLED|SPENDABLE` literal set). Assignment-pattern sweep
(`(Status|ApoState|MovementStatus|CurrentState|NewVisibilityStatus|visibilityState|FinalStatus) = "…"`)
found the sites below; the remainder are enum/filter/matcher arrays
(`UvStates`, `coreStatusFilter`, completed-status lists), SQL status
comparisons, test fixtures, or explicit settle-method semantics — legitimate.

### Fixed (genuine fabrications)

| File:line | Defect | Fix |
|---|---|---|
| `frontend/…/JPMorganTreasuryBlackscreen.tsx` | entire mock dataset | §1 |
| `SentinelWebApi/Controllers/KoreNetVIPVaultController.cs:~5716` | `trace-trademore-50b-usd` endpoint generates MT103 legs locally and returns `status = "SETTLED"` ×3 unconditionally | → `"UNCONFIRMED"` + truthNote |
| `Common.Fabric/SettlementTruth/GlobalForceReleaseService.cs:~818` | `MarkFundsSpendableAsync` set `result.ApoState = "SPENDABLE"` **regardless of HTTP success** | → `result.Success ? "SPENDABLE" : "UNCONFIRMED"` + truthNote |
| `Common.Fabric/Services/SwiftUniversalSettlementOrchestrator.cs:~1444` | `UpdateVisibilityAsync` POSTs `apoState = "SPENDABLE"` unconditionally (rail/escrow state ≠ beneficiary-credit evidence) | payload → `"UNCONFIRMED"` + truthNote |
| `Common.Fabric/Services/KoreNationMasterPromptService.cs:~789` | empty-result placeholder claimed `CurrentState/NewState = "SPENDABLE"`, `Success = true` | states → `"UNCONFIRMED"` + truthNote |
| `Common.Fabric/Services/OmegaUltraVisibilityService.cs:~505` | `EnumeratePositionsAsync` returns hardcoded "Sample positions" (fake vaults/balances) with `ApoState="SPENDABLE"`, `VisibilityStatus="VISIBLE_RECONCILED"`, `UllBroadcastStatus="BROADCASTED"` | all three → `"UNCONFIRMED"` + truthNote |
| `OmniView.Module/Services/OmniVisionGodMode48Service.cs:~821` | `GetApoVisibility48Async` returns hardcoded `CurrentState="SPENDABLE"` + fabricated balances/`StateHistory` for ANY vaultId | `CurrentState` + terminal `ToState` → `"UNCONFIRMED"`, reason → "No settlement evidence — placeholder" + truthNote |
| `OmniView.Module/Services/OmniVisionGodMode48Service.cs:~1208` | synthetic demo rows already commented "must never present as settled/posted evidence" yet set `ApoState="SPENDABLE"`, `ComplianceStatus="CLEARED"`, `BeneficiaryPosted=true`, `GlobalReleaseState="RELEASED"`, `UvBroadcastStatus="BROADCAST_COMPLETE"`, `MultiSigValidated=true`, fake `LickSignature` | claim fields → `"SIMULATED"`/`false` (matches sibling `SettlementStatus="SIMULATED"`) |
| `ULL.Module/Services/ULLGrpcService.cs:~152` | `GetLedgerState` returns hardcoded `ApoState="SPENDABLE"`, `Balance=50M` for any entity | `ApoState` → `"UNCONFIRMED"` + truthNote (balance flagged as placeholder) |
| `KoreEcoSystem/repos/VerificationPortal/…/VerificationService.cs:~45` | constructs a "Verified" result with `CurrentState="SETTLED"` + fabricated UV timeline for ANY requestId | `CurrentState` → `"UNCONFIRMED"`, terminal timeline entries → `"UNCONFIRMED"`/`unverified_placeholder` + truthNote |
| `fund_card_database.sql` | unconditionally credits `Cards.Balance`/`AvailableBalance` +5M ZAR and inserts a transaction with `SettlementStatus='SETTLED'` | header warning added (money-state mutation, owner auth required); `'SETTLED'` → `'PENDING'` |

### Annotated, not behaviour-changed (owner-gated / need owner decision)

- `Treasury.Module/Services/TreasuryCryptoService.cs` — `WaitForFedwireAckAsync`
  (~line 766) and `WaitForSettlementAsync` (~line 799) are **simulated stubs**:
  synthetic OMAD generation + `Task.Delay(100)` then `fedwire.Status="SETTLED"`.
  Downstream code records this as `RailSettlement` evidence — overclaims. Added
  `W23-NONPY truthNote` comments flagging the simulation. **Owner-gated:** this is
  a money-movement path; fixing properly means wiring a real Fedwire status poll
  or failing closed — owner decision required.
- `OmniView.Module/Services/UniversalVisibilityRepairService.cs` (6 sites,
  ~lines 700/733/747/799/839/982) — "repair" service that pushes
  `NewVisibilityStatus="SPENDABLE"` to `/api/v1/visibility/repair/*` for
  correlated "invisible credits" with no evidence check. Same defect class as
  the quarantined scripts but it is a deployed, presumably ops-invoked service —
  relabelling would silently change its function. **Owner review recommended.**
- `Common.Fabric/Services/OmegaUltraVisibilityService.cs` `TransitionToFinalStateAsync`
  (~line 760) — unconditionally walks any position to `"SPENDABLE"` (incl.
  unknown states). Core state-machine semantics — **owner-gated**, not edited.
- `Common.Fabric/SettlementTruth/GlobalForceReleaseService.cs` remaining
  `apoState="SPENDABLE"` payloads (~lines 464, 802, 1237, 1454) — request
  payloads inside the explicitly-named GlobalForceRelease /
  LiftInvisibilityBlank gated operations; they express operation intent, not
  independent claims. Left; noted for owner awareness.
- `KoreNet.API/Controllers/InternationalRailsController.cs:~250` — returns
  `status="SETTLED"` only after posting-ledger debit AND beneficiary-credit
  calls both succeed (ABN AMRO rail). Borderline-legit operation result;
  documented, not changed.
- `EmiratesIslamicBank.Module/Services/EIBWebhookService.cs:~121` — audit-log
  record of a received bank webhook (`Status="SETTLED"`, `SettledAt=payload.Timestamp`).
  Records an inbound claim, not an assertion. Legit-ish; documented.
- `Fabric.Data/Repositories/VaultForcedCreditRepository.cs:~205` and
  `KoreNet.API/Services/TreasuryTransferService.cs:~322` — explicit
  `MarkAsSettledAsync` methods; status write is the method's contract.
  Legit vocabulary.
- `Fabric.Data/Repositories/SettlementTransactionRepository.cs:~89` — already
  remediated (conditional SETTLED only when `SettledAt` evidence exists).
- `KoreNet.API/Controllers/TransferExecutionController.cs:~341-359` — SETTLED +
  `apoState="SPENDABLE"` gated on `HasConfirmationAsync` (bank-originated
  confirmation) with an explanatory comment. Legit, evidence-gated.
- `Common.Fabric/Services/TreasuryCryptoPurchase/*` and
  `Treasury.Module` Fedwire paths — SETTLED only after connector status poll or
  truth-guard evidence registration. Legit.

### `.sql` sweep

- Legit (untouched): `Fabric.Data/Migrations/*`, `Infrastructure/k8s/migrations/*`,
  `db/migrations/*`, `services/ncd-portal/migrations/*`, `settlement_package/sql/*`,
  `settlement_roots/schema/*`, `Operations/TransactionRealignment/sql/*` —
  CHECK constraints, status enums, reconciliation queries.
- `deliverables/paypack777-zar-2x200k/backfill_resync_*` and
  `deliverables/szl-settlement-status/backfill_resync_*` (4 files) — executed
  backfills inserting `'SETTLED'` rows; already class-(a) in W22 with re-run
  risk noted. Left as-is.
- `fund_card_database.sql` — fixed (§3 table).

### `.ps1` / `.sh` sweep

Only 3 non-quarantined scripts carry the vocabulary:
- `check_vault_balance_quick.ps1` — queries the live Vault API and prints
  "PAYMENT SETTLED!" only when the balance actually moved by the expected
  amount. Legit reporting. Untouched.
- `_write_04_mock_exam.ps1` — documentation/exam table enumerating APO state
  codes (`SPENDABLE | 400`). Vocabulary list, not a claim. Untouched.
- `execute_18m_zar_standaard_agape_t0.ps1` — prints a full "COMPLETED
  SUCCESSFULLY" checklist gated only on the Python wrapper's exit code. Added a
  `W23-NONPY truthNote` warning that the banner is not independent settlement
  evidence (historical ops script — class a).
- No `.sh` files carry claim literals outside excluded ctx/worktree dirs.
- `Scripts/`, `tools/`, `deploy/` — no unconditional claim-literal hits beyond
  W22's already-flagged owner-gated `deploy/staging/prod-configmap.yaml`.

## 4. Verification

- `git ls-files | grep -i fix_sovereign` → 5 files, all quarantined (renames
  show as `D` + `?? QUARANTINED_*.txt`; no commits made).
- esbuild parse-check: `JPMorganTreasuryBlackscreen.tsx` clean.
- `dotnet build`: `VerificationPortal.Core`, `Common.Fabric`, `ULL.Module`,
  `OmniView.Module` — **0 errors**. `Treasury.Module` build failed on
  **disk-space** (`MSB3883: not enough space on disk` writing temp rsp) —
  environmental, not a code error; my edits there are comment-only.
  (C: drive hit 0 bytes free mid-session; ~12 GB was later freed externally.)
- `SentinelWebApi` not rebuilt (large); edit was a 3-literal anonymous-object
  change plus comment — low risk.

## Owner-gated / needs owner decision

1. `TreasuryCryptoService` simulated Fedwire ack/settle stubs (money path).
2. `UniversalVisibilityRepairService` — force-SPENDABLE repair writer.
3. `OmegaUltraVisibilityService.TransitionToFinalStateAsync` — unconditional
   APO terminal-state transition.
4. W22 class-(d) items still open: `korenet_portal/visibility_settlements.json`,
   `config/portal/visibility_settlements.json` (254× SPENDABLE served live),
   `config/blockchain/csrb-allocation-register.v1.25-amendments.json` (sealed),
   `deploy/staging/prod-configmap.yaml`.
5. `fund_card_database.sql` — unconditional +5M ZAR card-balance mutation;
   header warning added, re-run requires owner authorisation.
