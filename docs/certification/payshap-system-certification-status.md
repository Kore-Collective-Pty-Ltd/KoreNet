# PayShap System Certification Status — Attestation

**Document type:** internal certification-status attestation
**Issued:** 2026-12-06
**Subject system:** PayShap adapter `payshap-za-v3` — KoreNet settlement platform
**Governing manifest:** `config/payments/manifests/kore-za-samos-iso20022-dlt-prod-003.json`
**Certification pack:** `config/certification/adapters/payshap-za-v3.certification.json`

> **IMPORTANT — this is not a certificate of completion.** No external
> authority, provider, or certification body has certified this integration.
> This document attests the truthful current state. A certificate asserting
> certification can only be issued by the PayShap scheme operator, the
> sponsoring bank, or an accredited test authority after their test cycle.

---

## Certified state: **CERTIFICATION OPEN — NOT CERTIFIED**

| Attribute | Value |
|---|---|
| Adapter enabled | **NO** — fail-closed |
| Production credentials | Not issued |
| Provider contract | Application prepared, not submitted (`docs/bank-onboarding/payshap-provider-contract-application-za.md`) |
| ISO 20022 gate | `GATE-PER-RAIL-ISO20022-CERTIFICATION` — PENDING_EVIDENCE |

## Requirement ledger

| Requirement | Status | Evidence |
|---|---|---|
| AUTHORIZED_PROVIDER_OR_BANK_PATH | PENDING_EVIDENCE | none — application prepared |
| PRODUCTION_CREDENTIALS | PENDING_EVIDENCE | none |
| PARTICIPANT_REACHABILITY_VERIFIED | **EVIDENCED** | `payshap-r50-livefire-20261005` — leg1+leg2 beneficiary bank-statement credits 2026-10-05 |
| AUTHENTICATED_PAYMENT_STATUS | **EVIDENCED** | bank acceptance ack UBP0249232676 / LE-GRR-20261006-085444-F8C9ED-0001 |
| SETTLEMENT_EVIDENCE | **EVIDENCED** | statement entries e22f8c93 / 2a2e977c + investec-10012696544-hawman-statement-2026-10-31.pdf |
| DUPLICATE_PROTECTION | PENDING_EVIDENCE | none |

Note: evidence references the controlled R50 live-fire payment chain of
2026-10-05 (`config/certification/evidence/payshap-r50-livefire-20261005/`).
EVIDENCED means evidence is filed — it does not mean the requirement is
certified; certification still requires the remaining requirements, the
full check battery, and gate pass under production authorization.

## Evidence-check categories (16)

| Category | Status |
|---|---|
| RECONCILIATION | **EVIDENCED** — payment record, ledger events, nostro-pair entries and beneficiary statement cross-matched |
| BUILD, UNIT, INTEGRATION, SECURITY, CRYPTO, POLICY, AUTHORIZATION, FAILURE, CHAOS, RECOVERY, SBOM, CONTAINER_SCAN, DEPLOYMENT, POST_DEPLOYMENT, AUDIT | NOT_RUN |

## Enforced invariants (verified by automated tests)

- Zero unexplained monetary variance tolerance; zero duplicate economic payments
- Unknown outcome → RECONCILING, no blind retry, no balance increase
- No payment release on pending/rejected settlement
- No secrets in any certification artifact
- Adapter cannot be marked certified or enabled by configuration alone
  (`tests/test_rail_adapter_certifications.py`)

## Attestation

This attestation records that the above statements are the current truthful
state of the certification record as at 2026-12-06. Any change of state
requires filed evidence in the certification pack; the test suite fails if a
`PASSED`/`CERTIFIED` state appears without evidence.

Provenance: LOCAL_IMPLEMENTATION — generated from the repository certification
record; not issued or endorsed by any external authority.
