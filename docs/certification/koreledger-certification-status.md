# KoreLedger Certification Status — Attestation

**Document type:** internal certification-status attestation
**Issued:** 2026-12-06
**Subject system:** KoreLedger `koreledger-v1` — correlated operational subledger and evidence index
**Governing manifest:** `config/payments/manifests/kore-za-samos-iso20022-dlt-prod-003.json`
**Certification pack:** `config/certification/adapters/koreledger-v1.certification.json`
**Governing gate:** `GATE-IDEMPOTENCY-DOUBLE-ENTRY` — PENDING_TEST

> **IMPORTANT — this is not a certificate of completion.** KoreLedger does not
> assert external settlement: the bank ledger remains authoritative for bank
> money, SAMOS/SADC-RTGS evidence for RTGS settlement, and the DLT ledger for
> on-network state. KoreLedger is an internal operational subledger. This
> document attests its truthful current certification state.

---

## Certified state: **CERTIFICATION OPEN — NOT CERTIFIED**

| Attribute | Value |
|---|---|
| Adapter enabled | **NO** — fail-closed |
| Role | CORRELATED_OPERATIONAL_SUBLEDGER_AND_EVIDENCE_INDEX |
| Production authorization | Not granted |

## Requirement ledger

| Requirement | Status | Evidence |
|---|---|---|
| DUPLICATE_REPLAY_ONE_ECONOMIC_EFFECT | PENDING_EVIDENCE | none |
| BALANCED_POSTING | PENDING_EVIDENCE | none |
| TRANSACTIONAL_OUTBOX | PENDING_EVIDENCE | none |
| CORRELATED_SUBLEDGER_ONLY | PENDING_EVIDENCE | none |
| ZERO_UNEXPLAINED_VARIANCE | PENDING_EVIDENCE | none |
| IMMUTABLE_RECEIPT | PENDING_EVIDENCE | none |

## Evidence-check categories (16) — all NOT_RUN

BUILD, UNIT, INTEGRATION, SECURITY, CRYPTO, POLICY, AUTHORIZATION,
RECONCILIATION, FAILURE, CHAOS, RECOVERY, SBOM, CONTAINER_SCAN, DEPLOYMENT,
POST_DEPLOYMENT, AUDIT — no evidence filed for any category.

## Enforced invariants (verified by automated tests)

- Exactly-once economic effect; duplicate events acknowledged without second posting
- Never posts on unauthenticated webhook, UI-only status, internal assertion without source receipt, or timeout with unknown outcome
- No synthetic bank posting or settlement
- Zero unexplained monetary variance / duplicates / orphaned ledger entries
- Unknown outcome → RECONCILING, no blind retry
- Cannot be marked certified or enabled by configuration alone
  (`tests/test_rail_adapter_certifications.py`)

## Attestation

This attestation records that the above statements are the current truthful
state of the certification record as at 2026-12-06. The gate
`GATE-IDEMPOTENCY-DOUBLE-ENTRY` can only pass on filed test evidence:
duplicate-replay-one-economic-effect, balanced posting, and transactional
outbox must each be demonstrated and the evidence filed.

Provenance: LOCAL_IMPLEMENTATION — generated from the repository certification
record; not issued or endorsed by any external authority.
