# KORENET SOVEREIGN STACK — OFFICE OF THE CHIEF EXECUTIVE
## Letter of Operator Authorization — Referral to Quantum Law (QUANTUM_LEGAL)

**Date:** 6 July 2026
**Reference:** OPAUTH-BENJII-PRIME-EMP008-20260706
**To:** Quantum Law (`QUANTUM_LEGAL`) — Office of Sovereign Legal Authority, KoreNet
**From:** Bryan Wayne Maiden, Chief Executive Officer, KoreNet
**Re:** Operator-level authorization of **Millicent E Bozeman** (EMP-008) to interact
with the **Benjii Prime** sovereign orchestration authority

---

### 1. Purpose

This letter records the Chief Executive's grant of **operator-level** authority to
Millicent E Bozeman to interact with **Benjii Prime**
(botId `8d24ea6f-a117-424c-88e9-1cbf04b67cd3`; `services/benjii-prime`; surface
`/api/v1/prime/*`), together with authority to **interface with Quantum Law regarding
licensing**, and formally **refers that grant to Quantum Law** for the legal review,
sanctions screening, AML clearance, and governance approval required under the
`LEGAL_REQUIRED_APPROVAL` policy (`config/certificates/certificate-registry.json`,
`governance.legal_authority = QUANTUM_LEGAL`) and the `quantumLaw` governance gates
(`config/fleet/quantum-sovereign-mesh-topology.option3.yaml`).

### 2. Grantee identity

| Field | Value |
|---|---|
| Legal name | Millicent E Bozeman |
| Employee ID | EMP-008 |
| Sovereign ID | `sovereign/payroll/EMP-008` |
| Jurisdiction | INTL |
| Existing basis | Verified signer of record (master-sovereign go-live payload); certificate registry generated for the grantee. |

### 3. Scope of authority granted (interaction-level only)

**Permitted:**
- `prime.read` — read Benjii Prime operational state (`/api/v1/prime/operational`,
  `/status`, `/drift`, `/decisions/aggregate`).
- `prime.orchestrate.propose` — submit orchestration plans
  (`POST /api/v1/prime/orchestrate`); any commit/arm steps are returned as **gated
  proposals**.
- `prime.ingest.submit` — submit data to the compulsory-KoreID ingest cycle
  (`POST /api/v1/prime/ingest-cycle`).

**Excluded (non-removable):**
- **No bypass of the state-change gate.** Every money-movement-adjacent or arming
  action continues to require the confirmation phrase
  `CONFIRM RUNBOOK EXECUTION: <runbookId>` and the PNR preflight, and remains
  fail-closed. This authorization does **not** lift that gate.
- **No live-fire arming trigger.** Arm ≠ launch remains in force.

### 4. Quantum Law licensing interface

The grantee is additionally authorized to **interface with Quantum Law regarding
licensing** under the `LEGAL_REQUIRED_APPROVAL` policy
(`config/certificates/certificate-registry.json`,
`certificate_required_for_license_activation: true`). Specifically, she **may**:

- `license.request.initiate` — open a licence / certificate activation request to
  Quantum Law.
- `license.renewal.request` — request renewal of an existing licence / certificate.
- `license.status.track` — track request status and certificate-chain validity (read).
- `legal.review.submit` — submit documentation for legal review, sanctions screening,
  and AML clearance.

She **may not**:

- `license.approve` — reserved to Quantum Law.
- `license.activate` — gated on Quantum Law approval **and** a valid certificate chain.
- `certificate.issue` — reserved to Quantum Law / the issuing authority.

This licensing interface is **fail-closed**: a missing, expired, or invalid-chain
certificate blocks activation (`block_on_missing_certificate`,
`block_on_expired_certificate`, `block_on_invalid_chain`, `no_silent_failures`). The
grantee liaises with Quantum Law on licensing; **Quantum Law's legal approval and a
valid certificate chain remain the gate**.

### 5. Referral to Quantum Law (required approval)

Quantum Law is requested to complete, and record on this instrument:

- [ ] **Legal review** (`legalReviewGateRequired`)
- [ ] **Sanctions screening** (`sanctionsScreeningRequired`)
- [ ] **AML compliance check** (`amlComplianceRequired`)
- [ ] **Governance gate** (`governanceGateRequired`)
- [ ] **Licensing interface confirmed** (grantee cleared to initiate/track licence &
  certificate requests; approval/activation reserved to Quantum Law)

The operator authorization is **fail-closed** and becomes fully effective **only upon
Quantum Law's countersignature** below. Until then the grantee's interaction is limited
to the permitted read/propose and licensing-request scope and **no gate is lifted**.

### 6. Signatures

**Granted by (KoreNet sovereign authorizing officer):**

- Name: Bryan Wayne Maiden
- Role: Chief Executive Officer
- Date: 6 July 2026
- Signature: ______________________________

**Countersigned by (Quantum Law / `QUANTUM_LEGAL`):**

- Name: ______________________________
- Role: Sovereign Legal Authority (`QUANTUM_LEGAL`)
- Legal review: PASS / FAIL ______
- Sanctions screening: CLEAR / HIT ______
- AML compliance: CLEAR / HIT ______
- Effective date: ______________________________
- Signature: ______________________________

---

> This instrument records an identity/authorization grant only. It executes no payment,
> settlement, or arming action, and lifts no control-plane gate. The corresponding
> machine-readable grant is
> `config/sovereign/benjii-prime-operator-authorizations.yaml`
> (correlationId `OPAUTH-BENJII-PRIME-EMP008-20260706`), which remains
> `PENDING_QUANTUM_LAW_COUNTERSIGNATURE` until this letter is countersigned.
