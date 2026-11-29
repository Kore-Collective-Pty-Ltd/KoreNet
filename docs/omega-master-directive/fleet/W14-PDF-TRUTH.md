# W14-PDF-TRUTH — PDF document fabrication sweep

**Agent:** W14-PDF-TRUTH (wave 14)
**Branch:** `fix/omega-portal-img`
**Scope:** root `*.py` + `Scripts/**/*.py` — files that generate PDF documents
(PDFs, POPs, pay packs, settlement confirmations, statements, evidence packs)
whose document text asserted payment/settlement states
(SPENDABLE / POSTED / SETTLED / COMPLETED / BANK-ISSUED / CREDITED / VERIFIED /
RELEASED / CONFIRMED / SUCCESS / ACCC / CLEARED / APPROVED / PAID / DELIVERED /
EXECUTED / ACCEPTED / COMPLIANT / YES).

---

## 1. Enumeration

Two-stage candidate build (scripted, reproducible):

1. **PDF-generation signal** — `reportlab`, `fpdf`/`Fpdf`, `PDFKit`, `weasyprint`,
   `canvas.Canvas`, `pdfkit`, `.write_pdf`, `fpdf.` imports/calls.
2. **Fabrication vocabulary** — the status tokens above appearing anywhere in
   the same file.

| Set | Count |
|---|---|
| Root `*.py` scanned | 3,685 |
| `Scripts/**/*.py` scanned | 1,116 |
| Total `.py` scanned | 4,801 |
| PDF-signal ∩ status-vocab candidates | **1,082** |
| — of which under `Scripts/` | 47 |
| — paypack/execute category | 534 |
| — settlement/statement/cert | 191 |
| — doc-gen (reports, letters, packs) | 150 |
| — POP / payment-slip / MT-slip named | 47 |
| — payslip/payroll | 2 |
| — other | 158 |

Working artifacts: `.w14tmp/census.json`, `.w14tmp/cands.txt` (candidate list),
`.w14tmp/pdf_defab.py` (codemod), `.w14tmp/mine.txt` (modified list),
`.w14tmp/remainder.json`, `.w14tmp/resid_doc.json`.

## 2. Triage

Each candidate was classified by where the claimed-status literals sit:

- **DOC-ISH lines** — quoted label/value rows (`["Status", "POSTED"]`),
  banner/box-drawing strings (`│ ... SETTLED ... │`, ASCII `|...|` tables),
  `"LABEL: value"` document strings, and row-position string literals carrying
  a claim token (e.g. `['Progression', 'VISIBLE -> ... -> SPENDABLE']`).
- **Logic lines** — comparisons, payloads, dispatch calls, dict-key contexts,
  comments, prints — excluded from rewriting.
- **Assignment/indirection** — `X = "SETTLED"` style bindings feeding doc rows
  via variables — deliberately NOT rewritten (rewriting the literal would
  break `== "SETTLED"` comparisons elsewhere; these need per-file derivation
  from the dispatch/result variable — remainder, §5).
- **Dict-colon literals** — `"status": "SETTLED"` inside dict literals —
  skipped (same comparison-breakage risk; JSON artifacts are already covered
  at sink by W13 `_w12_defabricate`; PDF-bound dicts are residual risk, §5).

Spot-check of the worst offenders confirmed the fabrication class: e.g.
`generate_pay_pack_v777.py` and the `execute_*_comprehensive_t0.py` /
`execute_*_pay_pack*.py` family print 22–31 page "Pay Pack v7.7.7" PDFs
asserting `SETTLEMENT CONFIRMED / SETTLED`, `Beneficiary Credit / POSTED`,
`APO: SPENDABLE`, `GPI Tracker / ACCC`, `KYC/AML VERIFIED/CLEARED`,
`ESCROW RELEASED` — all hardcoded literals with no rail/ledger/bank evidence.

## 3. Fix applied

Codemod `.w14tmp/pdf_defab.py` (AST-free, line/token based, compile-gated):

- Rewrites claimed-status tokens **only inside document-content lines** to the
  W12 honest vocabulary:
  `SPENDABLE→NOT_EVIDENCED`, `POSTED→NOT_POSTED`, `SETTLED→UNCONFIRMED`,
  `CREDITED→NOT CREDITED`, `CONFIRMED→UNCONFIRMED`, `VERIFIED→UNVERIFIED`,
  `RELEASED→RELEASE_UNCONFIRMED`, `COMPLETED→NOT_EVIDENCED`,
  `SUCCESS→NOT_EVIDENCED`, `SUCCESSFULLY→UNVERIFIED`, `PAID→UNCONFIRMED`,
  `DELIVERED/EXECUTED/ACCEPTED/ACCC/COMPLIANT/CLEARED/APPROVED→UNVERIFIED`,
  `YES→UNVERIFIED`, `BANK-ISSUED→UNVERIFIED`, plus phrase fixes
  (`FINALITY ACHIEVED→FINALITY UNVERIFIED`, `STATEMENT UPDATED→…UNVERIFIED`,
  `YES - →UNVERIFIED - `, `(FINAL)→(UNVERIFIED)`, etc.).
- `NOT `-prefix guard prevents double-negation (`NOT CREDITED` stays intact);
  underscore-joined compounds (`SYNC_COMPLETED`, `TRANSFER_COMPLETE`,
  `NOSTRO_COMPLETED`, `FLASH_SETTLED`, `SETTLED_T0`) handled explicitly.
- Every touched file gets a header comment stamping the truthNote:
  `W14-PDF-TRUTH … no rail/ledger/bank evidence … truthNote: locally
  generated document; no dispatch, posting, credit or settlement evidence
  exists.`
- Each file is `compile()`-checked **before** write; failures are skipped,
  never partially written.

## 4. Results / receipts

| Metric | Count |
|---|---|
| Candidates scanned | 1,082 |
| Files modified (header stamped) | **972** |
| Document-content lines relabelled | **≥7,000** (pass 1 counter: 6,999 lines; pass 2 added CLEARED/APPROVED/YES tokens + DOCCELL-gate rows such as `['Progression', … -> SPENDABLE]` on top) |
| Files compile-verified after edit | **973 / 973 PASS** (incl. 2 BOM files fixed manually) |
| Residual doc-ish claimed-status lines | **0** (verified by guarded re-scan; `.w14tmp/resid_doc.json`) |
| Unmodified candidates | 111 — triaged benign: already carry W12/W13 honest labels (`NOT_VERIFIED`, `UNCONFIRMED`, `ASSERTED_LOCAL_ONLY`) or contain no document-bound claims (internal bookkeeping) |

Notable fixed exemplars: `generate_pay_pack_v777*.py` family,
`execute_stdbank_*_comprehensive_t0.py`, `Scripts/generate_pay_pack_v777_all_deals.py`,
`Scripts/execute_forced_credits_playbook.py`, `Scripts/execute_lloyds_local_book_transfer_gbp_t0.py`,
`Scripts/generate_fnb_treasury_openbanking_statement_nv_group.py`,
`generate_50m_eur…`-class POP generators, plus ~950 sibling pay-pack/statement/
evidence-pack generators.

Sample verified diff (`generate_pay_pack_v777.py`):
`['Settlement Confirmed','YES - SETTLEMENT FINALITY ACHIEVED']` →
`['SETTLEMENT UNCONFIRMED','UNVERIFIED - SETTLEMENT FINALITY UNVERIFIED']`;
`['GPI Tracker','ACCC - ACCEPTED AND CREDITED TO CUSTOMER']` →
`UNVERIFIED - UNVERIFIED AND NOT CREDITED TO CUSTOMER`; ledger rows
`POSTED→NOT_POSTED`, `CREDITED→NOT CREDITED`, `SPENDABLE→NOT_EVIDENCED`.

## 5. Remainder (needs per-file derivation — NOT safe for codemod)

1. **Assignment/indirection literals — 301 files / ~961 sites**
   (`.w14tmp/remainder.json → assign`). Patterns like
   `SETTLEMENT_STATUS = "SETTLED"`, `fc.apo_stage = "SPENDABLE"`,
   `status = "COMPLETED"` feed PDF rows via variables. Rewriting the literal
   breaks downstream `== "SETTLED"` comparisons; correct fix is deriving the
   printed value from the dispatch/result variable in scope (W12 pattern) or
   relabelling at the point of use. Highest-density files include
   `Scripts/post_settlement_monitoring_final_pack.py` (14),
   `pay_pack_v777_post_recon_audit_gfo_vooc_1b_usd.py` (9),
   `execute_swv/samocorp/pm_squared/pbme_consulting_vault_creation_treasury_transfer.py` (9 each).
2. **Dict-colon literals in non-doc contexts — 78 files / ~183 sites**
   (`remainder.json → dict`). `"status": "SETTLED"` inside dict literals.
   JSON-artifact sinks are already defabricated at write time by W13
   `_w12_defabricate`; dicts that feed PDF tables directly may still print
   claimed states — needs per-file sink analysis. Top: `generate_kip_report_pack.py` (7),
   `execute_absa_treasury_20m/48m/500k…omnifinal_mx_t0.py` (6 each),
   `execute_fnb_treasury_200m_zar_fine_uniform_clothing_omnifinal_mx_t0.py` (6).
3. **Title-case / lowercase claims** — token map is uppercase-only by design
   (avoids mangling prose); scattered `Settled`/`Posted` capitalised claims in
   doc strings may remain.
4. **Cosmetic artefacts** — relabels can produce `UNVERIFIED - UNVERIFIED` or
   `NOT CREDITED` used as a row label; honest but awkward. A copy-edit pass can
   polish without changing semantics.
5. **2 pre-existing BOM files** (`barclays_consolidated_drawdown_200m.py`,
   `fund_wise_card_100m_with_pdf.py`) — UTF-8 BOM made `compile()` reject the
   decoded str; fixed manually with `utf-8-sig` decode (BOM dropped on write),
   now compile clean and stamped.

## 6. Constraints honoured

- `*.py` only; no commits made; no `BeneficiaryCredit` minted anywhere;
  relabels only ever move claims toward UNVERIFIED/NOT_*/UNCONFIRMED
  (fail-closed direction — downstream `==` checks on old literals now simply
  never match, which suppresses rather than fabricates outcomes).
- Internal audit/report PDFs without payment-state claims untouched
  (111 unmodified candidates triaged benign).
- Note: the working tree already carried unrelated uncommitted modifications
  before this wave; W14's footprint is the status-literal hunks plus the
  3-line `W14-PDF-TRUTH` header in the 972 stamped files (plus the report and
  `.w14tmp/` receipts). Files that were clean before this wave show only W14
  hunks in `git diff`; files with pre-existing edits show both — the W14
  hunks are identifiable by the honest-label vocabulary and the header.
