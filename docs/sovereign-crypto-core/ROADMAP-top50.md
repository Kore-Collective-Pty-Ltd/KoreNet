# Top-50 Blockchain / Crypto / Monetary Enhancements — Gap Analysis & Roadmap

Repository-first mapping of the 50 requested enhancements to existing KoreNet
modules, the missing components, and the delivery order. Legend for coverage:
🟢 substantial existing base · 🟡 partial · 🔴 greenfield.

## A. Existing modules that align

| Domain | Existing module(s) |
|---|---|
| 6-layer clearing, money, UETR, reconciliation, ISO 20022, queue | `korenet_infrastructure/treasury_clearing/*` |
| Bridge (LockMint), oracle drift, federation m-of-n | `bridges/life_bridge/*`, `bridges/lockmint_relayer.py`, `bridges/lockmint_genesis_orchestrator.py` |
| BTC federation multisig (secp256k1) | `korebtc/*`, `koresafe/kbtc_federation_wallet.py` |
| PQC algorithms + MPC signature shares | `engines/quantum_handshake_engine.py` |
| Instrument→funds backing coverage | `custody/instrument_backing.py` |
| Monetary layer genesis | `monetary/monetary_layer_genesis_orchestrator.py` |
| Banking rails connectors (fail-closed OAuth/mTLS) | `banking_rails/*` |
| KoreChain hash-chained ledger, KoreID, Q.U.E.S.T. | `services/shared/*` |
| Governance / runbook approval | `governance/*`, `runbook/*` |

## B. Gap analysis (enhancement → base → missing → phase)

| # | Enhancement | Base | Missing | Phase |
|---|---|---|---|---|
| 46 | API/protobuf normalization | 🟡 treasury_clearing DTOs | **canonical envelope (DONE)** | 1 |
| 34 | PQC crypto-agility | 🟡 quantum_handshake_engine | **provider abstraction (DONE)** | 1 |
| 35 | Hybrid signature migration | 🟡 quest LICK/JWT | **dual-verify (DONE)** | 1 |
| 39 | Finality abstraction | 🟡 finality_processor_r241 | **rail/asset/corridor registry (DONE)** | 1 |
| 16 | Unified custody policy | 🟡 custody/instrument_backing | **machine-readable engine (DONE)** | 1 |
| 6 | Parallel settlement planner | 🟡 queue.py | conflict detection, locking, rollback | 1 |
| 38 | Deterministic event-sourcing | 🟢 KoreChain | replay tooling, divergence detect | 1 |
| 27 | Drift-proof reconciliation | 🟢 reconciliation.py | layer-pair diffs, corrective plans, invariant proofs | 1 |
| 15 | Threshold sigs / MPC custody | 🟡 MPC shares, federation wallet | quorum policy binding, tamper-evident records | 2 |
| 9 | Trust-minimized bridge framework | 🟡 lockmint_relayer | unified proof/replay/allowlist/halt + risk scoring | 2 |
| 10 | Cross-chain messaging bus | 🟡 life_bridge oracle | canonical envelope + nonce/ack/expiry | 2 |
| 8 | ZK-proof verification gateway | 🔴 | verifier interfaces (SNARK/STARK) | 2 |
| 7 | DA / rollup settlement adapter | 🔴 | DA abstraction, proof finalization | 2 |
| 17 | BTC UTXO rail hardening | 🟡 korebtc | coin selection, RBF/CPFP, spend logs | 2 |
| 18 | BTC covenant-ready policy | 🔴 | covenant templates (flagged) | 2 |
| 19 | Lightning / channel factory | 🔴 | channel state, liquidity mgmt | 2 |
| 20 | Stablecoin issuance v2 | 🟡 monetary genesis | reserve policy, queues, breakers, freeze/seize | 2 |
| 21 | Tokenized deposit engine | 🟡 treasury_clearing | issuer partitioning, settlement legs | 2 |
| 22 | Singleness-of-money model | 🟡 monetary | par-value/redemption rules per class | 2 |
| 23 | Monetary policy sculpting | 🔴 | expand/contract/rebalance + caps/quorum | 2 |
| 25 | DvP/PvP atomic primitives | 🟡 atomic settlement MCP | generalized proof-linked symmetry | 2 |
| 40 | Reorg/rollback-safe monitor | 🟡 blockchain monitors | fork detect, reorg replay, quarantine | 2 |
| 42 | Vault/treasury movement hardening | 🟡 treasury_clearing gate | common quorum/cooldown/dual-confirm pattern | 2 |
| 24 | Multi-asset liquidity routing | 🟡 liquidity_engine | depth-aware routing, netting | 3 |
| 26 | Intraday liquidity optimizer | 🟢 forecasting/stress | predictive distribution feed | 3 |
| 28 | Reserve/solvency attestation | 🟡 instrument_backing | Merkle attestations, auditor bundles | 3 |
| 29 | Programmable escrow DSL | 🟡 escrow endpoints | policy language + interpreter | 3 |
| 30 | Compliance-proof attachments | 🟡 compliance endpoints | verifiable proof refs (envelope-ready) | 3 |
| 31 | Selective-disclosure compliance | 🔴 | ZK selective disclosure | 3 |
| 32 | Travel-rule message pack | 🟡 swift/* | regulated envelope attach/validate/replay | 3 |
| 33 | Risk-oracle mesh | 🟡 kore_oracle_client | pluggable risk feeds → verdicts | 3 |
| 1 | Smart-account / AA layer | 🔴 | wallet policy contracts + orchestration | 3 |
| 2 | Passkey / hardware-key onboarding | 🔴 | WebAuthn signers, attestation | 3 |
| 3 | Intent-based orchestration | 🟡 routing.py | intent model + planner + receipts | 3 |
| 4 | Gas abstraction / sponsorship | 🔴 | sponsor policy, quotas, budgets | 3 |
| 5 | Session-key framework | 🔴 | scoped expiring keys | 3 |
| 11 | Chain abstraction UX | 🔴 | chain-resolution middleware | 3 |
| 12 | Cross-domain address registry | 🟡 koreid | alias/canonical mapping + trust levels | 3 |
| 13 | MEV-aware routing | 🔴 | slippage/quote/anti-sandwich | 3 |
| 14 | Sequencer fallback abstraction | 🔴 | pluggable sequencing backends | 3 |
| 41 | Exchange/AMM adapter hardening | 🟡 adapters.py | signed command logs, venue scoring | 3 |
| 45 | Developer SDKs | 🔴 | .NET/Py/Go/TS client libs | 3 |
| 36 | Contract formal verification | 🟡 solidity | specs + CI symbolic checks | 4 |
| 37 | Property/fuzz testing | 🟡 tests | fuzzers for settlement/bridge/mint | 4 |
| 43 | Multi-region validator resiliency | 🟡 validators | health/quorum/failover jobs | 4 |
| 44 | Forward-only compensating settlement | 🟡 deadletter.py | compensating-entry generators | 4 |
| 47 | Observability / telemetry pack | 🟡 telemetry.py | dashboards/SLOs/traces | 4 |
| 48 | AI-assisted drift response | 🟡 ml_feedback | advisory explanations | 4 |
| 49 | Docs & ADR overhaul | 🟡 docs | diagrams/threat models/runbooks | 4 |
| 50 | Reference apps / golden paths | 🔴 | e2e example flows | 4 |

## C. Prioritized roadmap

- **Phase 1 — P0 security + settlement invariants (foundation):**
  #46, #34, #35, #39, #16 ✅ delivered (`sovereign_crypto_core`); then #6, #38, #27.
- **Phase 2 — P0/P1 custody + signing + finality + bridge/monetary hardening:**
  #15, #9, #10, #8, #7, #25, #40, #42, #17–#23.
- **Phase 3 — P1 chain abstraction + UX + compliance + SDKs:**
  #1–#5, #11–#14, #24, #26, #28–#33, #41, #45.
- **Phase 4 — P2 optimization + proofs + observability:**
  #36, #37, #43, #44, #47, #48, #49, #50.

## D. Delivered in this pass

Phase-1 foundation `korenet_infrastructure/sovereign_crypto_core/`:

- **Wave 1** — #46 envelope, #34 crypto-agility, #35 hybrid signature, #39
  finality, #16 custody policy (22 tests, `tests/test_sovereign_crypto_core.py`).
- **Wave 2** — #38 deterministic event-sourcing backbone (`event_sourcing.py`,
  hash-chained + replay + divergence), #6 parallel settlement planner
  (`planner.py`, conflict detection + deterministic batching + lock order),
  #27 drift-proof reconciliation (`drift.py`, layer-pair diffs + conservation
  proof + forward-only corrective plan) — 21 tests,
  `tests/test_sovereign_settlement_core.py`.

Total: **43 tests passing**, black + isort clean, no static errors. See ADR-0001.
Phase-1 (#46,#34,#35,#39,#16,#6,#38,#27) is complete; Phase-2 (bridge/monetary
hardening) builds directly on these primitives.

Phase-2 hardening (same package):

- **Wave 3** — #10 cross-chain message bus (`cross_chain_message.py`, replay +
  expiry fail-closed, per-(source,nonce) dedupe), #9 trust-minimized bridge
  (`bridge_framework.py`, lane allowlist + rate limit + proof gate +
  auto-quarantine), #25 atomic DvP/PvP engine (`dvp_pvp.py`, all-or-nothing
  two-leg settlement), #42 movement guard (`movement_guard.py`, custody +
  cooldown + multi-signer + dual-confirmation policy receipt) — 23 tests,
  `tests/test_sovereign_bridge_core.py`.
- **Wave 4** — #40 reorg / rollback-safe monitor (`reorg_monitor.py`, fork
  detection + reorg depth + burial-based rollback safety), #15 threshold/MPC
  custody quorum (`mpc_custody.py`, weighted m-of-n binding + tamper-evident
  quorum record), #33 pluggable risk-oracle mesh (`risk_oracle.py`, most-severe
  verdict wins, probe failure fails closed to BLOCK) — 22 tests,
  `tests/test_sovereign_reorg_core.py`.
- **Wave 5** — #8 ZK-proof verification gateway (`zk_gateway.py`, pluggable
  per-system verifiers, default `UnwiredZkVerifier` fail-closed, verifier
  exceptions reject), #7 DA / rollup settlement adapter (`da_adapter.py`, DA
  availability + validity-proof / optimistic challenge-window gating →
  OperationStatus), #17 BTC UTXO rail hardening (`btc_utxo.py`, deterministic
  smallest-first coin selection, dust-fold, RBF replacement tracking with
  higher-fee + input-conflict rules) — 28 tests,
  `tests/test_sovereign_settlement_adapters_core.py`.
- **Wave 6** — #20 stablecoin issuance v2 (`stablecoin_issuance.py`, reserve-ratio
  invariant in bps, freeze/unfreeze/seize, circuit breaker, fail-closed
  under-collateralized issuance), #21 tokenized deposit engine
  (`tokenized_deposit.py`, issuer-partitioned balances, intra-issuer transfer,
  cross-issuer movement expressed as BURN/MINT settlement legs not a token
  move), #22 singleness-of-money model (`singleness_of_money.py`, per-class par
  redemption rules with bounded deviation tolerance, de-peg refusal) — 24 tests,
  `tests/test_sovereign_monetary_core.py`.
- **Wave 7** — #18 BTC covenant policy (`covenant_policy.py`, composable
  unvault-delay / allowlist / value-cap / min-confirmation constraints, all-AND
  evaluation, unknown/constraintless covenants fail closed), #19 Lightning /
  channel factory (`lightning_channel.py`, channel state machine with
  balance-conservation + per-side reserve, batch channel factory conserving
  funding), #23 monetary policy sculpting (`monetary_policy.py`, quorum-gated
  bounded EXPAND/CONTRACT/REBALANCE over named buckets, supply-bound + single-
  action-delta enforcement, rebalance conserves total) — 30 tests,
  `tests/test_sovereign_phase2_final_core.py`.

Running total: **170 tests passing**, black + isort clean, no static errors.
**Phase-2 is COMPLETE** — delivered: #10, #9, #25, #42, #40, #15, #33, #8, #7,
#17, #20, #21, #22, #18, #19, #23. Next: Phase-3 (chain abstraction + UX +
compliance + SDKs).

### Phase-3 (chain abstraction + UX + compliance + SDKs)

- **Wave 8** — account-abstraction cluster: #1 smart-account / AA layer
  (`smart_account.py`, m-of-n owner authorization, target allowlist, rolling
  spending-limit window, replay protection, injected signature checker), #5
  session-key framework (`session_key.py`, scoped expiring delegation keys with
  target scope + per-call cap + validity window + call budget, revoke), #4 gas
  abstraction / sponsorship (`gas_sponsorship.py`, paymaster with per-account +
  global budgets, per-op cap, account allowlist, atomic charge) — 34 tests,
  `tests/test_sovereign_account_abstraction_core.py`.

Running total: **204 tests passing**, black + isort clean, no static errors.
Phase-3 delivered so far: #1, #5, #4.

- **Wave 9** — chain-abstraction / UX cluster: #11 chain abstraction
  (`chain_abstraction.py`, priority-ranked chain-resolution middleware with
  preferred-chain honouring + availability gating, fail-closed on no/all-
  unavailable routes), #12 cross-domain address registry
  (`address_registry.py`, per-domain alias→canonical mapping with trust levels,
  min-trust resolution, refuses silent trust downgrade, reverse lookup), #3
  intent-based orchestration (`intent_orchestration.py`, injected per-kind
  solvers compile Intents into contiguous ordered plans with a deterministic
  plan hash; deadline / no-solver / empty-plan / solver-exception all fail
  closed) — 28 tests, `tests/test_sovereign_chain_abstraction_core.py`.

Running total: **232 tests passing**, black + isort clean, no static errors.
Phase-3 delivered so far: #1, #5, #4, #11, #12, #3.

- **Wave 10** — compliance / attestation cluster: #28 reserve / solvency
  attestation (`reserve_attestation.py`, deterministic Merkle proof-of-
  liabilities with inclusion proofs + solvency check), #30 compliance-proof
  attachments (`compliance_proof.py`, required-kind bundle validation with
  expiry + injected verifier, fail-closed on missing/expired/invalid), #32
  travel-rule message pack (`travel_rule.py`, FATF R.16 originator/beneficiary
  VASP validation + threshold gating + submit replay protection) — 24 tests,
  `tests/test_sovereign_compliance_core.py`.

Running total: **260 tests passing**, black + isort clean, no static errors.
Phase-3 delivered so far: #1, #5, #4, #11, #12, #3, #28, #30, #32.

- **Wave 11** — routing / liquidity cluster: #24 liquidity-aware routing +
  #13 MEV-aware routing (`liquidity_router.py`, picks the lowest effective-cost
  venue — `fee_bps + mev_bps` — among venues with enough liquidity and within
  the caller's MEV tolerance; fail-closed on no venue / insufficient liquidity /
  MEV cap breach), #14 sequencer / relay failover (`sequencer_fallback.py`,
  highest-priority healthy sequencer per chain with sticky up/down marks;
  fail-closed when all down), #26 intraday liquidity optimizer
  (`intraday_optimizer.py`, greedy earliest-feasible placement of discretionary
  outflows against a projected balance curve that must stay `>= floor`;
  fail-closed on committed-curve breach or any unplaceable outflow) — 33 tests,
  `tests/test_sovereign_routing_core.py`.

Running total: **293 tests passing**, black + isort clean, no static errors.
Phase-3 delivered so far: #1, #5, #4, #11, #12, #3, #28, #30, #32, #24, #13, #14, #26.

- **Wave 12** — authorization / disclosure cluster: #2 passkey / WebAuthn-style
  assertion verification (`passkey_auth.py`, server-side state machine —
  challenge single-use + expiry, strictly-increasing signature counter for
  cloned-authenticator detection, injected signature verifier; fail-closed on
  unknown credential/challenge, wrong user, expired/used challenge, counter
  regression, or verifier false/raise), #29 declarative escrow condition DSL
  (`escrow_dsl.py`, AND-composed `DeadlineBefore` / `ApprovalQuorum` (m-of-n) /
  `HashLock` conditions; default-locked, refundable only past deadline;
  fail-closed on any unmet condition), #31 selective disclosure
  (`selective_disclosure.py`, Merkle commitment over named claims with per-claim
  inclusion proofs so a holder reveals a subset without exposing the rest;
  `verify_claim` returns `False` rather than raising on any mismatch) — 34 tests,
  `tests/test_sovereign_authorization_core.py`.

- **Wave 13** — execution / resiliency cluster: #41 exchange/AMM adapter
  hardening (`amm_adapter.py`, constant-product `x*y=k` pools with integer
  fee/slippage math, `min_amount_out` slippage guard, price-impact bps, deepest-
  venue selection, and a hash-chained + signed command log with tamper
  verification; fail-closed on unknown pool/asset, non-positive input, slippage
  breach, or signer failure), #43 multi-region validator resiliency
  (`validator_resiliency.py`, weighted quorum that requires both healthy weight
  >= threshold AND healthy validators spanning >= `min_regions` distinct regions,
  sticky down-set; fail-closed on unknown/dup validator or quorum loss), #44
  forward-only compensating settlement (`compensating_settlement.py`, computes a
  single new `DEBIT`/`CREDIT` compensating entry to converge an anchor's net to a
  target without ever mutating original entries; no-op when already converged;
  fail-closed on unknown anchor / dup entry) — 35 tests,
  `tests/test_sovereign_execution_resiliency_core.py`.

Running total: **399 tests passing**, black + isort clean, no static errors.
Phase-3 delivered so far: #1, #5, #4, #11, #12, #3, #28, #30, #32, #24, #13, #14, #26, #2, #29, #31, #41, #43, #44.

- **Wave 14** — assurance / observability cluster (Phase-4): #36 bounded,
  deterministic state-machine model checker (`model_checker.py`, exhaustive BFS
  over a `TransitionSystem` verifying named `Invariant`s and returning a concrete
  counterexample trace; fail-closed — only certifies `holds` when exploration is
  exhaustive within the `max_states`/`max_depth` bound, treats a raising
  invariant/transition and non-hashable states as failures), #37 deterministic
  property / fuzz harness (`property_harness.py`, seeded reproducible case
  generation with `integers`/`booleans`/`lists`/`sampled_from` generators and
  greedy counterexample shrinking to a minimal failing value; a raising property
  is a counterexample, a non-bool property is a harness error), #47 observability
  metrics registry (`observability.py`, thread-safe counter/gauge/histogram with
  Prometheus-style cumulative `le` buckets and a fully-ordered, audit-friendly
  deterministic snapshot; fail-closed on unknown/duplicate metric, negative
  counter increment, or non-increasing histogram bounds) — 39 tests,
  `tests/test_sovereign_assurance_core.py`.
- **Wave 15** — reference cluster (Phase-4): #48 drift-response policy engine
  (`drift_response.py`, integer drift-basis-point bands [0, 10000] tiled
  contiguously by a validated `DriftPolicy`, mapped to an ordered
  `ResponseAction` ladder MONITOR→THROTTLE→DEGRADE→QUARANTINE→HALT; the
  thread-safe `DriftResponseEngine` applies asymmetric hysteresis — escalation is
  immediate, de-escalation is gated behind a configurable run of consecutive
  calmer observations and any spike resets the dwell counter, so the engine
  fail-closed holds the more-severe posture; fully deterministic — identical
  score streams yield byte-identical decisions), #50 golden-path guarded
  inference gateway (`golden_path.py`, composes the drift engine with the Wave-14
  observability registry to admit/refuse/degrade requests against a
  QUARANTINE refusal floor, emitting `requests/admitted/refused/degraded`
  counters, a posture-rank gauge and a drift-score histogram; fail-closed on bad
  request id or out-of-range score, deterministic snapshot) — 35 tests,
  `tests/test_sovereign_reference_core.py`. Note: `drift_response.DriftBand` is
  exported from the package as `DriftResponseBand` to avoid collision with the
  Wave-… `drift.DriftBand`.

- **Wave 16** — documentation overhaul (Phase-4): #49 docs & ADR overhaul —
  `ADR-0002-assurance-reference.md` documents the Phase-4 assurance /
  observability / resiliency cluster and the reference golden-path that composes
  them (drift score → `DriftPolicy` → `DriftResponseEngine` hysteresis →
  `GuardedInferenceGateway` admit/refuse/degrade + metrics), with a full threat
  model (drift/poisoning, flapping-oscillation attack, silent invariant
  violation, region/validator outage, divergent ledger layers) and an
  operational deploy runbook note capturing the two pre-existing FastAPI image
  boot hazards (concurrent-replica schema-init `AccessExclusiveLock` deadlock;
  runtime `pip install` startup slowness). Documentation-only; no code change.
- **Wave 17** — developer SDK (Phase-3): #45 developer SDKs — Python client
  slice (`sdk.py`, `SovereignClient`) composing the primitives into the calls an
  application developer needs: `build_operation` (#46 envelope), `sign`/`verify`
  (#34 crypto-agility + #35 hybrid signature, classical + PQC-ready),
  `authorize_custody` (#16), `finality_status`/`is_final` (#39), and a headline
  `prepare_submission` one-call fail-closed gate (custody-authorize → build →
  sign → self-verify) returning a signed, authorized, submission-ready
  `SubmissionResult`. Fail-closed: refuses to construct without a signing
  backend, refuses to treat an unsigned envelope as verified, and never signs a
  custody-denied operation; the AUTHORIZED status is stamped **before** signing
  so the signature attests to the final state. Library-only, offline-testable,
  wire-compatible with future .NET/Go/TS ports (same canonical signing bytes) —
  16 tests, `tests/test_sovereign_sdk_core.py`.
- **Wave 18** — SDK receiving side (Phase-3, #45 completion): full envelope
  deserialization so a receiving party can rehydrate and verify a serialized
  operation. Added byte-faithful `from_dict` to `ProofReference`,
  `SignatureEnvelope` (incl. nested hybrid component) and `OperationEnvelope`
  (`operation`/`uetr`/`idempotencyKey`/`correlationId`/`payload`/`status`/
  `createdAt`/`causationId` restored exactly so the reconstructed
  `signing_bytes()` reproduces the original digest and any signature still
  verifies), plus SDK `SovereignClient.load_envelope` (parse-only) and
  `load_and_verify` (parse + end-to-end signature check) — the receiving-party
  counterpart of `prepare_submission`. Fail-closed on a missing required field,
  unknown status/proofType, malformed payload/arrays, or an absent/invalid
  signature — 11 tests (`tests/test_sovereign_sdk_core.py`,
  `tests/test_sovereign_crypto_core.py`).

Running total: **500 tests passing**, black + isort clean, no static errors.
Phase-4 delivered so far: #36, #37, #47, #48, #49, #50.
Phase-3 SDK (#45): Python client delivered end-to-end (build/sign/verify +
receive/rehydrate/verify); .NET/Go/TS ports remain as future language slices
that mirror the same canonical envelope/signing contract.
