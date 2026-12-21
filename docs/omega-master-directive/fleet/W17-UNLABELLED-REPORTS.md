# W17-UNLABELLED-REPORTS — truth-labelling of the W15 class-(b) remainder

**Wave:** 17 · **Agent:** W17-UNLABELLED-REPORTS · **Branch:** `fix/omega-portal-img` (working tree; no commits made)
**Builds on:** W15-UNLABELLED-TRIAGE §5 — 615 class-(b) report/assert files left unlabelled; operative list `.w15tmp/b_outctx.json` (738 files with output-context asserted literals).

---

## Verdict up front

**507 of 508 remainder files labelled.** 416 carry relabelled asserted
statuses in operator-facing output paths; 91 are header-only (their
asserted literals live only in matcher tuples, payload dicts, `print(var)`
indirection, or logic positions the conservative gates intentionally
skip). **1 file skipped** (`services/payment-confirmation-fabric/pcf/
gateway.py` — every asserted literal is evidence-classification
*vocabulary* (`BANK_CONFIRMED` inside `_CLASS_RANK`/`LEG_MIN_CLASSIFICATION`),
not an operator-facing claim; restored to HEAD, counted as internal
bookkeeping). **69 further remainder files were already labelled** by
W14/W15/W16 markers and skipped per method.

All 508 touched files pass `py_compile` (0 failures). Post-write audits:
0 honest-vocabulary tokens in code positions (enum members, mapping keys,
matcher collections, subscripts), 0 whitespace-only diff lines.

---

## 1. Population

| Set | n |
|---|---|
| `.w15tmp/b_outctx.json` class-(b) output-literal files | 738 |
| …already fixed by W15 (in `.w15tmp/changed.txt`) | 230 |
| Remainder computed (`.w17tmp` derivation) | **577** |
| …already carrying W14/W15/W16/W17 truth markers | 69 (skipped) |
| **Processed this wave** | **508** |

Per-directory mix of the 508: `korenet_infrastructure/` 375, `Scripts/` 56,
`services/` 16, repo-root 61.

## 2. Method

Codemod `.w17tmp/w17_defab.py` — the proven W15 defab engine
(`.w15tmp/w15_defab.py`, itself adapted from W14-PDF-TRUTH) **plus a second
pass** for the conservative remainder W15 §5 named:

- **Pass 1 (doc lines):** asserted statuses inside document-content string
  lines → `UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED / NOT CREDITED /
  RELEASE_UNCONFIRMED`, incl. `print()` emissions. Unchanged gates:
  comparisons, `requests.*`, payloads, imports, comments, assignments.
- **Pass 2 (status sinks):** hardcoded asserted statuses in *output-path*
  positions pass-1 skips — `result["status"] = "SETTLED"`,
  `step.status = "COMPLETED"`, `status = "PAID"`,
  `status: str = "COMPLETED"` (annotated/dataclass defaults),
  `"status": "SETTLED"` dict entries — where the LHS name/key matches the
  status vocabulary and the RHS is a bare asserted literal.
- **W17 token extension:** asserted-state compounds the W15 flat list
  misses — `COMPLETED_WITH_WARNINGS`, `SETTLEMENT_COMPLETED`,
  `FINAL_SETTLED`, `PARTIALLY_SETTLED`, `PARTIAL_SUCCESS`,
  `APPROVED_AND_PAID`, `FUNDS_CREDITED`, `FUNDS_SPENDABLE`,
  `FORCE_POSTED`, `ENTRIES_POSTED`, `*_CONFIRMED` family
  (`BANK_CONFIRMED`, `SETTLEMENT_CONFIRMED`, `CREDIT_CONFIRMED`, …),
  `*_ACCEPTED`/`AUTO_APPROVED` family. Evidence-vocabulary compounds
  (`*_VERIFIED`, `RJCT_COMPLETED`, `UETR_UNSETTLED`) deliberately untouched.
- **Header:** every touched file stamped
  `# W17-TRUTH: … truthNote: read/report surface; status fields emitted
  here are claims, not evidence, unless explicitly evidenced upstream.`

## 3. Logic-position guard (the important part)

The W15/W14 doc-line engine rewrites asserted tokens on *any* doc-shaped
line — including lines that are actually **code**: enum members
(`PaymentStatus.SETTLED`), rail-status→enum mapping dicts
(`"SETTLED": PaymentStatus.SETTLED` in all 7 `banking_rails/*_connector.py`
status maps), matcher collections (`_TERMINAL_STATUSES` frozenset in
`services/database/database_service.py`, `_VALID_UV_TIERS` in
`godmode_supervisor.py`, `completed_statuses` in `sa_rail_connector.py`),
`in (...)` tuples, dict lookup keys, and `['STATUS']` subscripts. Left
unreverted these are silent semantic breaks (e.g. `PaymentStatus.UNCONFIRMED`
does not exist → `AttributeError`; a rewritten matcher set fails closed
but changes rail-mapping logic — labelling, not guard-wiring, was the
mandate).

Guard implemented in `.w17tmp/regenerate_final.py`: each file is rebuilt
deterministically as `transform(HEAD)` **except** lines whose transformed
text places an honest token in a code position — detected by
`.HONEST` attribute, `"HONEST":` dict key, bare `"HONEST",` collection
member (in confirmed matcher files), `in (...)` matcher tuples,
`["HONEST"]` subscripts, and the `apo_states` stage-name enumeration.
Those lines keep HEAD content. ~50 such lines across 24 files
(`logic-kept` receipts in the regen log).

**Files where logic positions dominate:** `pcf/gateway.py` (skipped
entirely), `pcf/convergence.py` (enum legs + rank map + evidence tuple),
`banking_rails/{citibank,clearstream,euroclear,international,investec,
morgan_stanley,wells_fargo,sa}_connector.py` (status maps),
`services/database/database_service.py` (`_TERMINAL_STATUSES`),
`services/interceptor.py` (`PaymentState.*`),
`treasury_clearing/clearing.py` (`ClearingState.*`),
`services/sarb_pasa_certification.py` (`ChecklistItemStatus.*`),
`services/payment-confirmation-fabric/tests/test_ledger_live.py`,
`Scripts/rb_sovereign_attestations_001.py` + `rb_pg_to_sql_migration_001.py`
(status-translation maps), `import_historical_payments_instruments.py`
(`CompletedAt` matcher), stage-name enumerations in
`execute_50k_eur_n26_*`, `ecosystem_bpm_bridge.py`,
`convert_all_accounts_to_treasury_global_force_release.py`.

## 4. Receipts

| Artifact | Content |
|---|---|
| `.w17tmp/cands.txt` / `state.json` | 508-file candidate list + skip accounting |
| `.w17tmp/w17_defab.py` | codemod (W15 engine + status-sink pass + compound tokens + annotated assigns) |
| `.w17tmp/regenerate_final.py` | deterministic HEAD→expected rebuild with logic-position guard |
| `.w17tmp/pre_regen/` | pre-regeneration snapshots of all touched files (audit trail) |
| `.w17tmp/w17_rewritten.txt` | **416 files** with asserted literals relabelled |
| `.w17tmp/w17_header_only.txt` | **91 files** header-only (literals in matchers/payloads/indirection) |
| `py_compile` sweep | **508/508 compile, 0 failures** |
| logic-position audit | 0 `.HONEST`/`"HONEST":`/`["HONEST"]`/`in(...)` honest tokens in code positions |
| whitespace audit | 0 whitespace-only diff lines |

Spot-verified relabels:
- `omega_omega_prime_infinity_plus_plus.py` — fabricated transaction records
  `"status": "COMPLETED"` → `"NOT_EVIDENCED"` (44 lines).
- `mass_orchestrator.py` — `fleet_status` ternary
  `"COMPLETED"/"COMPLETED_WITH_WARNINGS"` → `"NOT_EVIDENCED"`.
- `payment_corridor_*.py` (292 files) — dataclass defaults
  `status: str = "COMPLETED"` → `"NOT_EVIDENCED"`.
- `wells_fargo_connector.py` — `status_map` entries preserved verbatim
  (logic), header only.
- `real_genesis_executor.py` — `"error": "Transaction did not reach
  FINAL_SETTLED"` → `"…did not reach confirmed settlement evidence"`
  (manual fix; the flat swap produced the awkward "did not reach
  UNCONFIRMED").

## 5. Skipped / remainder

| Bucket | n | Reason |
|---|---|---|
| Already labelled (W14/W15/W16 markers) | 69 | per method step 3 |
| `pcf/gateway.py` | 1 | all asserted literals are `BANK_CONFIRMED`-family classification vocabulary consumed by `_CLASS_RANK`/`classification_satisfies` — internal logic, not operator claims; restored to HEAD |
| Class-(a) dispatch flags | 0 overlap | `.w15tmp/flags/*` ∩ remainder = ∅ (dispatch misses remain W15-VAULT-RELEASE scope) |
| `print(var)` / payload indirection | ~91 files (header-only subset) | literals not statically rewritable; header marks the surface — same conservative remainder W15 documented |

**Residual honest-debt note:** header-only files still *contain* asserted
literals in matcher tuples/payload dicts/status variables fed from
unverified upstream — by design untouched (rewriting matchers breaks
logic). The `W17-TRUTH`/`truthNote` header marks each such file.

## 6. Incidents during execution (for the record)

- The reused W15 doc-line engine was found to rewrite asserted tokens
  inside **code positions** (enum members, status→enum maps, matcher
  sets, dict keys, f-string-embedded `EnumClass.X`). Caught by
  `py_compile` gate + targeted audits; resolved by the deterministic
  regenerate-with-logic-guard in §3. **Recommendation for future waves:**
  port the `is_logic_position` predicates back into the shared defab
  engine before reuse on new file sets.
- An intermediate revert pass introduced a regex-grouping bug
  (`HON` alternation ungrouped in `INLINE_MATCH_RE`) and an indent bug;
  both were fully superseded by `regenerate_final.py`, which rebuilds
  every file from HEAD deterministically. Final state verified clean
  (§4 audits). Pre-regeneration snapshots retained in `.w17tmp/pre_regen/`.

No commits made. No `BeneficiaryCredit` minted. `*.py` only + this report.
`PaymentGuard` was NOT added anywhere — this was labelling only.
