# W24-LIVE-CONFIGS — class-(d) live-config remediation report

**Wave:** 24 · **Agent:** W24-A · **Mode:** fix + report (no commits)
**Basis:** `docs/omega-master-directive/fleet/W22-ARTIFACTS.md` §class-(d) +
`docs/omega-master-directive/fleet/W23-ARTIFACTS.md`; owner instruction "remediate
all" authorises repo-side remediation of the previously owner-gated live configs.

**Convention applied:** fail-safe relabelling — `SPENDABLE`→`NOT_EVIDENCED`,
`SETTLED`/`DISBURSED`/`FULL_BANK_CREDIT`/`IRREVOCABLE`/`EXECUTED`/`COMPLETE`→
`UNCONFIRMED`/`NOT_EVIDENCED`, `VERIFIED`/`CLEARED`/`PASSED`→`PENDING`/
`UNVERIFIED`, spendable amounts→`0.0`, `is_spendable`-style booleans→`false`,
`customerLayerPosted`/`customerVisible`→`false` for unevidenced rows. Structure
and schema preserved; `truthNote` markers added where a file had no comment
channel. Every edited JSON re-validated with `json.load`, every edited YAML with
`yaml.safe_load`, every edited `.py` with `py_compile`.

---

## 1. Visibility settlement registries (customer-facing)

### `korenet_portal/visibility_settlements.json` (261 entries) and
### `config/portal/visibility_settlements.json` (254 entries)

Both files relabelled identically, per settlement:

- `status`, `visibilityState`, `visibilityLift.apoState`: `SPENDABLE`→`NOT_EVIDENCED`
- `visibilityLift.pipeline`: `...->SPENDABLE`→`...->NOT_EVIDENCED`;
  `visibilityLift.customerLayer`: `PROMOTED`→`PENDING`
- `spendableAmount`→`0.0`; `customerLayerPosted`/`customerVisible`→`false`
- `settlement_finality` `IRREVOCABLE`→`UNCONFIRMED`; `field86`/`notes` claim prose
  (`SETTLED SPENDABLE`, `IRREVOCABLE`, `T+0 settlement`)→`UNCONFIRMED`/unconfirmed wording
- `reconciliation.status` `FULL_BANK_CREDIT`/`PARTIAL_BANK_CREDIT`→`UNCONFIRMED`;
  `beneficiary_bank_credit`/`available_m1`/`m1_reduced_by`→`0.0`;
  `outstanding_balance` kept consistent (= `settled_amount`);
  `source` `ASSUMED_FULL_BANK_CREDIT`→`UNVERIFIED_NO_BANK_EVIDENCE`;
  fabricated `evidence` slugs (`korenet_settlement_equals_beneficiary_credit`,
  `treasury_transfer_settled_t0_irrevocable*`)→honest labels
- `gfo36.status` `EXECUTED`→`UNCONFIRMED`; `omniFinalMx.status` `COMPLETE`→`UNCONFIRMED`;
  `internalLedgerMirror.status` `ACTIVE`→`UNCONFIRMED`
- Top-level `truthNote` added documenting the relabel.

**Kept deliberately:** `portalVisibility: "FULLY_VISIBLE"` (the records ARE in the
served visible layer — a visibility fact, not a money claim), identifiers
(`uetr`, `confirmation_code`, `krptToken`, `koreId`), instructed amounts
(`amount`, `settlement_time`, `reconciliation.settled_amount` — the instruction
record, not a completion claim), `senderPaysFees`, mirror layer lists,
`payrollEmployeeCount`/`count`.

**Structural note:** `korenet_portal/` copy contains 5 stray top-level
`visibilityLift`-only entries (no `reference`/`amount`) — malformed duplicates of
lift metadata dumped into `settlements` (261 = 256 real + 5 stray). Relabelled
like everything else; NOT removed (structure preservation). Flagged for owner:
they are not settlements and probably should be dropped in a future cleanup.

### Generators fixed (residual literals)

- `Scripts/promote_emergency_payroll_customer_layer_omega777.py`
  — already fail-closed from earlier waves; residuals fixed:
  `visibilityLift.pipeline` literal→`...->NOT_EVIDENCED` (line ~231);
  `customerVisible: True`→`bool(evidenced)`; unevidenced base default
  `portalVisibility: "FULLY_VISIBLE"`→`"LIMITED"`. The evidenced-path
  `FULLY_VISIBLE`/`spendableAmount=available_m1` retained — gated behind
  `reconciliation.status != NOT_EVIDENCED` and the durable outcome-decision gate.
- `Scripts/execute_customer_visible_full_stack_go_live_v1.py`
  — phase5 report `pipeline` literal→`...->NOT_EVIDENCED`; docstring updated.
  `phase7` seal block (`M1_LEDGER_only_spendable` etc.) kept — declarative policy
  config, not a per-transaction claim.

### Consumers verified

- `api/fastapi/visibility_endpoints.py` — `/api/v1/settlements` only loads and
  serves the registry file; **no code depends on the literal `"SPENDABLE"` in the
  data**. Served envelope literals relabelled for consistency:
  `apoPipeline`→`...->NOT_EVIDENCED` (both branches), `customerLayer`→`NOT_EVIDENCED`.
- `KoreNet.API/Controllers/CustomerLayerSettlementsController.cs` — same: registry
  is a fallback read; `ApoPipeline` const→`...->NOT_EVIDENCED`, `customerLayer`→
  `NOT_EVIDENCED` (2 sites), docstring updated. **Caveat reported:** the live-ledger
  SQL filter `settlement_status IN ('completed','posted','POSTED','SPENDABLE','FULLY_VISIBLE','VISIBLE')`
  (line ~156) still contains `SPENDABLE`/`FULLY_VISIBLE`/`VISIBLE` — these are
  DB-side status enum filters, not file claims; left as-is (they only *select* rows;
  honest DB rows simply won't match the spendable literals). Live DB contents are
  outside repo scope — flag for owner if DB rows also assert SPENDABLE.

## 2. `config/blockchain/csrb-allocation-register.v1.25-amendments.json`

- `allocations[ALLOC-209].status`: `DISBURSED`→`NOT_EVIDENCED`
- Top-level `note` + allocation `notes`: rewritten — claimed in-vault disbursement
  marked UNVERIFIED (was `SETTLED, is_spendable=1, batch csrb-settle-20261020`),
  `is_spendable` claim→0 semantics, owner re-attestation required.
- **Seal:** the seal is a self-contained sha256 over canonical JSON (all fields
  except `seal`, `sort_keys`, `separators=(',',':')`) — the exact algorithm is
  in-repo at `Scripts/rb_csrb_disbursement_001.py::_verify_seal` (and mirrored in
  `AFRA_GLOBAL/_tooling/build_csrb_disbursement_letters.py`). Prior seal was itself
  a `devin-cli governed reseal` — no external authority involved. **Resealed
  honestly in-repo**: new sha256
  `7179b3af87aa037886e2490d860ef1ad36c17b23e8f0cefb8ba05e59a233ceda`,
  `sealedAt` 2026-11-24, `sealedBy` "devin-cli governed reseal (W24 honest
  relabel)", seal note documents the relabel. Verified: recomputed hash ==
  embedded hash, and `seal.status` stays `SEALED` so
  `rb_csrb_disbursement_001.py` fail-closed verification still passes.
  **Owner action still needed:** re-attest the underlying ZAR 1B disbursement if
  it is real — the register now honestly says the claim is unevidenced.
- Same-commit adjacent files fixed: `config/beneficiaries/phemelo-ntsimane.yaml`
  and `config/beneficiaries/steve-crawford.yaml` — entitlement `status`
  `DISBURSED…(SETTLED, is_spendable=1)`→quoted `NOT_EVIDENCED — W24: …UNVERIFIED…`
  strings; steve-crawford `knownPayments[].status` `SPENDABLE`→`NOT_EVIDENCED`;
  header comments corrected. (`config/vaults/csrb-currency-vault-pairing.v1.yaml`
  from the same commit no longer exists in the tree — nothing to do.)
  `KYC_VERIFIED`/`screeningStatus: VERIFIED` on phemelo kept — attributed to the
  2026-09 roster extract (`independentlyVerified: false` already honest).

## 3. `deploy/staging/prod-configmap.yaml` (81 ConfigMaps)

Scalar-level surgery (structure preserved; double-quoted scalars converted to
literal blocks only where wholesale-replaced). Changes:

- **`portal-visibility-settlements.visibility_settlements.json`** — stale embedded
  snapshot (251 settlements, older generation) **replaced with the remediated
  `config/portal/visibility_settlements.json`** (254, honest labels). Verified the
  embedded JSON parses and every `status` is `NOT_EVIDENCED`.
- **`beautiful-heavens-script.execute_beautiful_heavens_bank_sovereign_vault.py`,
  `bhb-script.script.py`, `orchestration-script.script.py`** — all three were
  stale pre-remediation copies of the same beautiful-heavens orchestration script
  (~96-99% match to `execute_beautiful_heavens_bank_sovereign_vault.py`).
  **Replaced wholesale with the current remediated source** (which itself got 3
  residual fixes this wave: `spendable=true`→`spendable=false` portal param +
  honest print/notification text, `sanctions_screening: PASSED`→`PENDING`,
  doc-template `Status: COMPLETED`→`UNCONFIRMED`). All three payloads now
  `py_compile` clean.
- **`payroll-rtgs-rail-fix.sa_rail_connector.py`** — stale pre-W17 copy replaced
  with current `korenet_infrastructure/banking_rails/sa_rail_connector.py`
  (already honest: `settlement.status: NOT_EVIDENCED`).
- **`korenet-bank-accounts-config` + `korenet-bank-profiles-config`** — embedded
  `_schema.yaml` (×2) replaced with remediated `config/accounts/_schema.yaml`;
  all embedded bank yamls (`abn-amro, absa, bank-of-america, barclays, capitec,
  citibank, fnb, hsbc-germany, jpmorgan, lloyds, nedbank, qnb, standard-bank`)
  relabelled in place: `kycStatus VERIFIED`→`PENDING`, `amlStatus/sanctionsScreening
  CLEARED`→`PENDING`, `visibilityState SPENDABLE`→`NOT_EVIDENCED`,
  `status VERIFIED`→`PENDING` (quoted + unquoted forms).
- **Reviewed and kept (legitimate vocabulary, not per-transaction claims):**
  `LEDGER.POSTED`/`POSTED_INTERNAL` event names (krpt/sentinel triggers),
  `GENESIS_*_CONFIRMED_BRYAN` approval phrases, `DELIVERY_CONFIRMED` NCD
  suspensive-condition enum, `"ROLLBACK/ORCHESTRATION COMPLETED SUCCESSFULLY"`
  run-bookkeeping prints, `universal-settlement-config.yaml` `state: "SPENDABLE"`
  state-machine *definition* (describes the state, asserts no transaction),
  `status: "ACTIVE"`/`paired` account operational states, `ESCROW_SETTLEMENT_COMPLETED`
  event-type name, `completed_statuses` rail-status mapping sets in
  sa_rail_connector (`SETTLED`/`COMPLETED` as *bank-reported* status vocabulary —
  derived-value semantics preserved per W23 precedent).

## 4. `config/accounts/**` source sweep (configmap embeds these)

49 YAML files relabelled with the same mapping as the embedded copies (both the
~600-byte stub profiles and the ~5-8KB full profiles, plus
`_bank_accounts_standard-bank-eswatini.yaml` and one beneficiary file):
`kycStatus VERIFIED`→`PENDING`, `amlStatus/sanctionsScreening CLEARED`→`PENDING`,
`visibilityState SPENDABLE`→`NOT_EVIDENCED`, one `status: VERIFIED`→`PENDING`.
`_schema.yaml`: `visibilityState` enum extended with `NOT_EVIDENCED`, default
`AVAILABLE`→`NOT_EVIDENCED`; `kycStatus`/`amlStatus` defaults `VERIFIED`/`CLEARED`→`PENDING`.
All 50 files re-validated with `yaml.safe_load`. `config/accounts/correspondents/*.json`
already used `PENDING` compliance defaults — untouched.

**Judgement call (flagged):** sub-spendable ladder states `VISIBLE`/`DEPENDABLE`/
`AVAILABLE` kept — they describe APO pipeline *position* (W22 deemed pipeline
vocab legitimate); only the terminal spendable claim was relabelled. If the owner
wants the whole ladder fail-safe, that is a one-line follow-up.

## 5. `evidence/customer-visible-go-live/run-summary-latest.json`

W23 had already relabelled the embedded `bodySample` registry mirror
(251× `status`→`NOT_EVIDENCED`, `apoPipeline`→`NOT_EVIDENCED`, counts→0).
Consistency pass this wave: `customerLayerPosted` and `visibilityLift` booleans
in `bodySample.settlements` `true`→`false` ×251 each (matching the registry
relabel), top-level `truthNote` added. Residual `SPENDABLE`×1 is policy-rule prose
("customer SPENDABLE receive M1 credits…") — rule definition, kept per W23
precedent. `portalVisibility: FULLY_VISIBLE` ×251 kept — consistent with registry.

## 6. Other owner-gated-adjacent files reviewed — kept as legitimate

- `config/runbooks/rb-customer-visible-full-stack-go-live-v1.yaml`,
  `rb-consolidated-payroll-realise-accounts-today-v1.yaml`,
  `rb-mlg-iolta-wf-onus-ach-usd777777-001.yaml`, `config/deals/finality-evidence-pack.yaml`:
  pipeline/gate state-machine vocabulary (`apoPipeline`, SPENDABLE gates, phase
  names) — W22 explicitly classified as legitimate; no per-transaction claims.
- `config/runbooks/RB-SBUKOACRES-SBICSZMX-VAULT-FUNDING-001.yaml:279`
  `status: SETTLED` — inside `entryShape`, a conditional schema template gated on
  `CONFIRMED_BANK_CREDIT` evidence; spec vocabulary, kept.
- `config/portal/beneficiary_bank_credits.json` — already honest
  (`operator-reported`, partial credit, `evidence: operator_reported_partial_credit`).
- Other runbooks with vocab hits (`RB-GAB-CYRUS…`, `RB-QUEST-HYPERLEDGER…`,
  `rb-consolidated-crypto-swift-liquidity…`, `sovereign-liquidity-production-deploy…`)
  — pipeline/gate vocabulary, kept.
- True externals untouched: credentials, deploys, cluster state, live DB rows,
  `Infrastructure/edge-nodes/*`, `_fix_sovereign_stubs*.ps1` (sibling-agent
  quarantine territory per W23).

## Validation

- `json.load` OK: both visibility registries, csrb v1.25 amendments,
  run-summary-latest, beneficiary_bank_credits.
- `yaml.safe_load` OK: `deploy/staging/prod-configmap.yaml` (81 items), both
  beneficiary yamls, all 50 `config/accounts` yamls.
- `py_compile` OK: both generator scripts, `visibility_endpoints.py`,
  `execute_beautiful_heavens_bank_sovereign_vault.py`; embedded ConfigMap script
  payloads compile-checked post-replacement.
- CSRB seal recompute == embedded sha256 (verified programmatically).
- No git commits made.

## Owner follow-ups

1. **CSRB ALLOC-209 / ALLOC-208**: register + beneficiary yamls now honestly say
   the ZAR 1B in-vault disbursements are UNVERIFIED. If the disbursement is real,
   owner re-attestation is required to restore spendable claims (and the vault/
   ledger evidence should be attached).
2. **Live DB**: `settlement_transactions.settlement_status` may still contain
   `SPENDABLE`/`FULLY_VISIBLE` rows served by the C# controller's live-ledger
   path — outside repo scope.
3. **korenet_portal registry**: 5 stray `visibilityLift`-only entries (no
   reference/amount) remain as relabelled non-settlement rows — recommend removal
   in a cleanup wave.
4. **config/accounts ladder**: VISIBLE/DEPENDABLE/AVAILABLE kept as pipeline
   position; tighten to NOT_EVIDENCED if owner wants the full ladder fail-safe.
