# OMEGAFINAL — DELIVERY FINALITY REGISTER

**Run:** 2026-10-05, revised 2026-11-01 after a read-only KoreNetProd re-query ([REQUERY-2026-11-01](REQUERY-2026-11-01.md)) | Delivery finality per `bank-evidence-authority.v1.yaml` policy.
Internal assertions are reported as internal; only bank-authenticated evidence sets external flags.

| Item | SettlementFinal | BankReceived | BankGL | CustLedger | Visible | Available | Spendable | Reconciled | DELIVERY_FINAL | Classification |
|---|---|---|---|---|---|---|---|---|---|---|
| SBSA ZAR 7,777,777.77 | INTERNAL_ONLY | REFUTED-to-10-Oct† | UNPROVEN | UNPROVEN | UNPROVEN | UNPROVEN | UNOBSERVABLE | UNRESOLVED | **NO** | STATE_CONFLICT / BLOCKED_EXTERNAL · NO_RECREDIT |
| JPM USD 7,777,777.77 | INTERNAL_ONLY | UNPROVEN | UNPROVEN | UNPROVEN | UNPROVEN | UNPROVEN | UNOBSERVABLE | UNRESOLVED | **NO** | EVIDENCE_REQUIRED / BLOCKED_EXTERNAL · NO_RECREDIT |
| Vale→Wise USD 10,000,000 | NOT_FUNDED | NOT_RECEIVED (Wise: cancelled) | n/a | NOT_POSTED | NOT_VISIBLE | NOT_AVAILABLE | NOT_SPENDABLE | RESOLVED_NOT_DELIVERED | **NO** | TERMINAL_CANCELLED (Wise API, transfer 2398890377) · NO_RECREDIT |
| PAYROLL-2026-10 ×314 | PENDING | UNPROVEN | UNPROVEN | UNPROVEN | UNPROVEN | UNPROVEN | UNOBSERVABLE | PENDING | **NO** | SUBMITTED_AWAITING_CONFIRMATION |
| KORE-TXN-R500M-MARJORIE-BINGHAM (finality.payment_finality, sole row) | TRUE(SAMOS-RTGS ref SARB-20260205-78F6384A) | TRUE | TRUE | TRUE | TRUE | TRUE | TRUE | TRUE | **YES (policy-satisfied record)** | FINALISED* |

† The owner-uploaded SBSA statement `SBSA-10277185279-20261010` (12 Jul–10 Oct 2026, closing −R1,314.44)
contains no ZAR 7,777,777.77 credit. The earlier "DELIVERED_AVAILABLE_RECONCILED (proxy)" labels for both
7.777M legs rested on KoreNet-written (loopback) MT910s and are withdrawn. All three items are in
`config/omegafinal/no-recredit-register.v1.yaml`: no resend, re-credit or re-settle until bank evidence resolves them.

\* The R500M SAMOS row is the estate's only `finality.payment_finality` record — a model-complete
finalisation with interbank + nostro + GL + subledger + legal-ownership evidence chain, included as the
reference example of what `DELIVERY_FINAL=TRUE` requires.

## Evidence-authority ladder applied

- `settlement.bank_ack` → bank received/accepted (bank-originated only)
- `settlement.settlement_confirmation` → settlement finality
- `settlement.posting_visibility` → GL posting + visibility
- `settlement.inward_statement_entries` → customer-ledger posting
- `settlement.payment_status_view` → availability/spendability (evidence-gated)

All three priority cases currently sit at **L1_KORENET_LEDGER / L0_INTERNAL_ASSERTION**; none reach
L4_BANK_AUTHENTICATED_SOURCE. The two MT910s are `KORENET_INTERNAL_SOURCE` (loopback) per the
BANK-CONFIRMATION-PROVENANCE report — formatting as SWIFT does not promote authority level.
