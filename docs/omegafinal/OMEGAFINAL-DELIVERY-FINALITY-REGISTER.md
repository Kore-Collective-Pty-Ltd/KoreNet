# OMEGAFINAL — DELIVERY FINALITY REGISTER

**Run:** 2026-10-05 | Delivery finality per `bank-evidence-authority.v1.yaml` policy.
Internal assertions are reported as internal; only bank-authenticated evidence sets external flags.

| Item | SettlementFinal | BankReceived | BankGL | CustLedger | Visible | Available | Spendable | Reconciled | DELIVERY_FINAL | Classification |
|---|---|---|---|---|---|---|---|---|---|---|
| SBSA ZAR 7,777,777.77 | PROXY(bank-agent) | PROXY | PROXY | PROXY | PROXY | PROXY | UNOBSERVABLE | PROXY | **YES-proxy / independent: NOT_OBSERVED** | DELIVERED_AVAILABLE_RECONCILED (proxy) |
| JPM USD 7,777,777.77 | PROXY(bank-agent) | PROXY | PROXY | PROXY | PROXY | PROXY | UNOBSERVABLE | PROXY | **YES-proxy / independent: NOT_OBSERVED** | DELIVERED_AVAILABLE_RECONCILED (proxy) |
| Vale→Wise USD 10,000,000 | UNPROVEN | UNPROVEN | n/a | UNPROVEN | UNPROVEN | UNPROVEN | UNOBSERVABLE | UNRESOLVED | **NO** | UNKNOWN / ACCESS_REQUIRED |
| PAYROLL-2026-10 ×314 | PENDING | UNPROVEN | UNPROVEN | UNPROVEN | UNPROVEN | UNPROVEN | UNOBSERVABLE | PENDING | **NO** | SUBMITTED_AWAITING_CONFIRMATION |
| KORE-TXN-R500M-MARJORIE-BINGHAM (finality.payment_finality, sole row) | TRUE(SAMOS-RTGS ref SARB-20260205-78F6384A) | TRUE | TRUE | TRUE | TRUE | TRUE | TRUE | TRUE | **YES (policy-satisfied record)** | FINALISED* |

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
