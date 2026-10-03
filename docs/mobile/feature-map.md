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
| Login/session | ◐ (no login page yet) | ✅ login/refresh/logout | ◐ | login page + enrolment flow |
| Biometrics/passkeys | ❌ | ⚠ | ❌ | gated — backend support needed |
| Device enrolment/LICK | ❌ | ✅ signing impl | ◐ | ⚠ key-issuance endpoint |
| Organisations/entity switch | ❌ | ✅ `organisations` | ◐ | UI + acting-entity headers |
| Accounts view | ❌ | ✅ `accounts` | ◐ | UI screen |
| Vaults | ✅ list/detail | ✅ CRUD+fund | ◐ | provenance on balances |
| Payments | ✅ composer/list | ✅ create/list/get | ◐ | fee/FX preview, review sheet |
| Payment approval | ◐ service | ✅ decision endpoint | ◐ | approval centre UI |
| Transfers | ✅ | ✅ | ◐ | same as payments |
| Beneficiaries | ❌ | ✅ service | ◐ | UI + verification flow |
| Ledger explorer | ❌ | ✅ `ledger/entries` | ◐ | UI + filters |
| Universal settlement | ❌ | ✅ `settlement/instructions` | ◐ | UI + lifecycle viz |
| Confirmations (4-evidence) | ❌ | ✅ `confirmations/payments` | ◐ | UI |
| Reconciliation centre | ❌ | ✅ `reconciliation/exceptions` | ◐ | UI |
| Nostro dashboard | ❌ | ⚠ not wired | ❌ | backend endpoint unknown |
| ISO 20022 view | ❌ | ⚠ | ❌ | backend endpoint unknown |
| Treasury workspace | ❌ | ⚠ | ❌ | backend endpoint unknown |
| Documents/receipts | ◐ internal PDF | ✅ download | ◐ | document centre UI |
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
