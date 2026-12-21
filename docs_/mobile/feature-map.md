# KoreNet Mobile — Feature Map & Capability Matrix

Status legend: ✅ implemented · ◐ partial · ❌ not implemented · ⚠ backend dependency

## Foundation

| Capability | Mobile UI | API client | Production ready | Gap / action |
|---|---|---|---|---|
| Environment config | n/a | ✅ compiled per-env | ✅ | — |
| Typed API layer | n/a | ✅ `KoreNetApiClient` | ✅ | — |
| Correlation IDs | n/a | ✅ all requests | ✅ | — |
| Idempotency on mutations | n/a | ✅ `Idempotency-Key` | ◐ | ⚠ backend must honour the header |
| Read retry/backoff | n/a | ✅ GET-only | ✅ | — |
| Error model w/ references | n/a | ✅ classified | ✅ | — |
| Canonical status model | ✅ enum + labels | ✅ | ✅ | — |
| Provenance model | ✅ `DataProvenance` | ✅ parse/label | ◐ | ⚠ backend must emit provenance blocks |
| Feature flags | n/a | ✅ local+remote | ◐ | ⚠ remote config signing outstanding |

## Modules

| Capability | Mobile UI | API surface | Production ready | Gap / action |
|---|---|---|---|---|
| Login/session | ✅ LoginPage + auth-gated startup | ✅ login/refresh/logout | ◐ | MFA + enrolment flow |
| Biometrics/passkeys | ✅ Android step-up prompt | ⚠ | ◐ | ⚠ device verify; passkeys outstanding |
| Device enrolment/LICK | ❌ | ✅ signing impl | ◐ | ⚠ key-issuance endpoint |
| Organisations/entity switch | ❌ | ✅ `organisations` | ◐ | UI + acting-entity headers |
| Accounts view | ✅ AccountsPage | ✅ `accounts` | ◐ | provenance on balances |
| Vaults | ✅ list/detail | ✅ CRUD+fund | ◐ | provenance on balances |
| Payments | ✅ composer/list/detail | ✅ create/list/get | ◐ | fee/FX preview, review sheet |
| Payment approval | ✅ Approval Centre | ✅ decision endpoint | ◐ | biometric gate on decisions |
| Transfers | ✅ | ✅ | ◐ | same as payments |
| Beneficiaries | ✅ BeneficiariesPage | ✅ service | ◐ | verification flow |
| Ledger explorer | ✅ LedgerExplorerPage | ✅ `ledger/entries` | ◐ | ⚠ live backend verify |
| Universal settlement | ✅ SettlementPage | ✅ `settlement/instructions` | ◐ | ⚠ live backend verify |
| Confirmations (4-evidence) | ✅ quadrants on detail | ✅ `confirmations/payments` | ◐ | ⚠ live backend verify |
| Reconciliation centre | ✅ ReconciliationPage | ✅ `reconciliation/exceptions` | ◐ | ⚠ live backend verify |
| Nostro dashboard | ❌ | ⚠ not wired | ❌ | backend endpoint unknown |
| ISO 20022 view | ❌ | ⚠ | ❌ | backend endpoint unknown |
| Treasury workspace | ❌ | ⚠ | ❌ | backend endpoint unknown |
| Documents/receipts | ✅ DocumentsPage + server download | ✅ `documents` | ◐ | ⚠ live backend verify |
| Bulk payments/payroll | ❌ | ⚠ | ❌ | backend endpoint unknown |
| QR payments | ❌ | ⚠ | ❌ | camera permission reserved |
| Notifications | ❌ | ❌ | ❌ | push infra unchosen |
| KoreAgent | ❌ | ⚠ | ❌ | assistant backend unknown |
| Module health | ✅ real probes | ✅ | ◐ | registry hostnames must be published |
| Orchestration dashboard | ✅ real | ✅ | ◐ | workflow execute endpoint |
| Ledger sync view | ✅ real | ✅ `observability/*` | ◐ | observability endpoints |
| Operations centre | ◐ health screen | ◐ | ◐ | full ops surface |
| Settings | ✅ basic | ✅ | ◐ | devices/notifications/privacy panes |

## Removed as fabricated (see readiness report §security)

- Client-generated "payment proof" / "KIP pack" PDFs asserting completed KYC/AML,
  ledger sync, blockchain anchors, escrow protection.
- Quantum ledger screen: invented coherence metrics, block heights, "fund flow
  VERIFIED" traces, 100% sync button.
- Module health screen: all-modules-online with random response times.
- Cross-module workflow "execution" returning fabricated COMPLETED/SETTLED.
- Client-side `Status="Approved"` + PUT approval path.
