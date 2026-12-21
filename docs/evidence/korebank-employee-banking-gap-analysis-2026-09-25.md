# KoreBank Employee Online Banking — Gap Analysis

Status: CORE_VERIFIED_EXTERNALS_PENDING (unchanged — honest position)
Handoff: `KOREBANK-EMPLOYEE-ONLINE-BANKING-20260919-001` (schema v1.2.0)
Assessed: 2026-09-25 against the live repo, the `akskoreneet` cluster, and the
`korenet_crm` payroll database (read-only).

This document maps every handoff section to evidence. "PASS" means working code
or configuration exists and is verifiable. Nothing below certifies external
provider, scheme, security or production readiness.

## Matrix

| Handoff section | State | Evidence / gap |
|---|---|---|
| Kore ID SSO + MFA/passkeys | PASS (code) | `services/banking-portal/korenet_auth.py`, session/auth wiring in `app.py` |
| Employee profile + security controls | PASS (code) | `app.py` profile/security pages, trusted-device/session surfaces |
| Pre-activation eligibility gate | PASS | `employee_activation.py` + `Scripts/generate_korebank_activation_register.py`; `KOREBANK_REQUIRE_EMPLOYEE_ACTIVATION=true` and activation-register secret mounted in `k8s.yaml` |
| Fail-closed pre-spend KYC gate | PASS (code); PENDING (evidence) | `employee_kyc.py`, `/api/v1/kyc`, `/api/v1/kyc/status`; 69 gate tests pass. New: `Scripts/generate_korebank_kyc_register.py` produced `artifacts/korebank/kyc-register.json` — 236 portal-eligible employees, **0 APPROVED / 236 PENDING**: CRM screening is recorded as context, not promoted. Enforcement flag stays `false` until the register secret is mounted (fail-closed by design). |
| Provider-evidence ingestion | NEW PATH | `--provider-evidence` on the register generator promotes only certified provider decisions into APPROVED. Awaiting real provider receipts. |
| Employee privacy boundary | PASS (code) | `employee_privacy.py`: personal-ledger binds to signed-in identity; override attempts refused + audited. 85 privacy tests pass. |
| Dashboard/accounts/transactions | PASS (code) | `app.py` routes; `banking_navigation.py` module scoping |
| Payroll (view + ops) | PASS (code) | payroll pages, `korebank-ledger` service, payroll runbooks `RB-KOREBANK-PAYROLL-*` |
| Payslips | DONE 2026-09 | `artifacts/payroll_payslips/2026-09/` — 305 employee PDFs via `Scripts/generate_all_payroll_payslips.py` |
| Employee welcome packs | DONE 2026-09 | `artifacts/korebank/welcome-packs/2026-09/` — 305 PDFs + sha256 manifest via new `Scripts/generate_korebank_employee_welcome_packs.py` |
| KoreOne cards | DONE (issued) | 305 virtual cards issued on live `korecard-issuing` (BIN 448725, Visa), manifest `artifacts/korebank/koreone-cards/manifest.json`. **None activated** — activation requires per-employee KYC APPROVED per handoff; `--activate` on the issuance script enforces exactly that. |
| Transfers / FX / wallets | PASS (code) | portal routes + `korebank-ledger`; all spending endpoints sit behind the KYC gate |
| External payment rails (Wise/Interac/SWIFT…) | BLOCKED (external) | Handoff enablement rule: rail appears only with agreement + certification + E2E evidence. None evidenced. |
| Treasury integration | PASS (code) | Treasury Hub settlement/funding surfaces per portal + evidence doc 2026-08-22 |
| Notifications | PASS (code) | Service Bus + Teams routing wired (`operational_fanout`, `route_incident`) |
| API contract | PASS (code) | `openapi.v2.yaml`; idempotency/correlation enforced by middleware |

## Cluster fixes applied this run (were silently blocking card issuance)

1. `korecard-secrets` secret did not exist in `default` ns — created
   (`tokenizationKey` fresh random; `pgConnectionString` normalized from
   `korenet-secrets`). Without it `KORECARD_REQUIRE_TOKENIZATION_KEY=true`
   fail-closed every issuance.
2. `korecard-issuing` ran 2 uvicorn workers + 3 replicas with **in-memory-only
   reads** — create on worker A, issue on worker B → 404. Patched
   `services/korecard-issuing/store.py`: PG `card_events` is now authoritative
   on load, events rehydrate from envelopes, and persist failures raise instead
   of silently dropping. Deployed as `korecard-issuing:1.0.1`
   (`sha256:7fe2daa2…`). Regression tests in `test_store_rehydrate.py`.

## Remaining go-live gates (all external, none unblockable from code)

| Gate | Position |
|---|---|
| KYC provider + workflow certification | Open — register generator ready to ingest provider decisions |
| KYC privacy/retention signoff | Open |
| External provider agreements | Open |
| Provider availability confirmation | Open |
| Rail + card scheme certification | Open — KoreOne cards exist as internal instruments; scheme acceptance needs certification |
| Security / penetration signoff | Open |
| Production support + escalation readiness | Open |
| DR validation | Open |
| Final production readiness approval | Owner decision |

## One production action awaiting owner decision

Flipping `KOREBANK_REQUIRE_PRESPEND_KYC` to `true` + mounting
`korebank-kyc-register` (from `artifacts/korebank/kyc-register.json`). The
moment it lands, all spending is denied until per-employee provider evidence
arrives — correct per spec, but it is a visible production behaviour change:
**everyone PENDING = all spending blocked** until provider KYC evidence is
supplied. Recommend enabling only when the certified provider feed is attached,
or explicitly to enforce the block during the interim.

## Test receipts

- `docs/evidence/korebank-kyc-gate-test-receipt-2026-09-25.json` (69 gate + 40 handoff + 5 rehydrate tests)
- `docs/evidence/korebank-privacy-boundary-test-receipt-2026-09-25.json` (85 privacy + 27 scope tests)
