# Role Family — Technical Family — Orientation (KN-RF-TEC) — Laboratory Runbook

## 1. Abstract

This laboratory runbook is the sovereign procedural authority for hands-on exercises in the
Technical Family Orientation credential (`KN-RF-TEC`, full reference `KN-CM-RF-TEC-ORI-001`).
Every exercise is reproducible using the sandbox corridor `corridor:sandbox:technical-or`. Each
exercise maps to one or more of the fifteen named concepts in the credential's topic canon and
contributes to the continuous-assessment lab component worth forty percent of the total mark.

The runbook contains a Pre-Flight Checklist that must be completed and signed before any exercise
begins, a set of ten core exercises (L-01 through L-10), three advanced exercises (L-A1 through
L-A3), and a complete rubric per exercise. Every exercise follows the same structure: objective,
sovereign concepts exercised, pre-conditions, step-by-step procedure, expected output, evidence
bundle requirements, and rubric. Candidates must not improvise around a failure condition; they
must instead diagnose, document, and escalate per the doctrine.

The runbook is one of six artefacts in the credential pack for `KN-CM-RF-TEC-ORI-001`. Read the
student handbook (`02-handbook.md`) before attempting any exercise. Do not invoke any command not
listed in this runbook without Faculty authorisation.

---

## 2. Sovereign Pillars

1. Engineering boundaries — what TEC may author vs. what requires GOV consent.
2. Deployment entitlements and separation from production approvals.
3. Incident authoring and evidence discipline.
4. Sovereign code-review and sign-off cadence.
5. Postmortem ownership and corrective action doctrine.
6. Continuous re-attestation with manager + sovereign auditor.
7. Role conduct remains attributable under Bond of Honour discipline.

Additionally:

8. Evidence over assertion — every claim is backed by a LICK-signed, KoreChain-anchored record.
9. Fail-closed, not fail-open — when a control fails, the system halts; no exceptions.
10. Attribution is permanent — every action is attributable to a persona under Bond of Honour.

---

## 3. Corridor Topology

| Component | Sandbox address | Purpose |
|---|---|---|
| Gateway | `https://gw.sandbox.technical.kore.net` | All sovereign API calls |
| KoreChain reader | `https://chain.sandbox.technical.kore.net` | Anchor verification |
| Observability | `https://obs.sandbox.technical.kore.net` | Span tracing and Sentinel |
| Corridor handle | `corridor:sandbox:technical-or` | Entitlement scope for sandbox |
| Persona prefix | `persona:kn:sandbox:technical:or:candidate-<NNN>` | Individual sandbox identities |
| LICK key family | `lick-family:sandbox:technical:or:<NNN>` | Per-candidate key sponsorship |
| Sandbox entitlement | `entitlement:technical:sandbox:or` | Grants all sandbox operations |

All exercises run against the sandbox corridor exclusively. No production endpoint is accessible
from an Orientation-tier sandbox profile.

---

## 4. Pre-Flight Checklist

The following fifteen checks must be completed and signed by the candidate and countersigned by
the invigilator before any exercise begins in a session. A failing pre-flight check must be
documented in the session log; the exercise may not begin until the condition is resolved. Do not
workaround a failing check by proceeding without it.

**Instructions:** Execute each check in sequence. Record the result. Any `FAIL` result halts
further checks until the condition is resolved.

```bash
# PRE-FLIGHT CHECK SCRIPT
# Run: korecli preflight-check --profile ~/.korenet/candidate-NNN.toml
```

| Check | Command | Expected result | Status |
|---|---|---|---|
| PF-01 | `korecli version` | `korecli version 2.14.0` and `lick-support: HMAC-SHA256/RSA-4096` | PASS / FAIL |
| PF-02 | `korecli persona get-claim --persona <handle> --claim-type RoleClaim-TEC` | `claim_status: ACTIVE` | PASS / FAIL |
| PF-03 | `korecli lick check-key-status --persona <handle>` | `persona_key_status: ACTIVE` or `ROTATION_DUE` (if due, initiate rotation first) | PASS / FAIL |
| PF-04 | `korecli verify --profile <profile> --full` | All checks `PASSED`; no failures | PASS / FAIL |
| PF-05 | `curl -s https://gw.sandbox.technical.kore.net/v1/health` | HTTP 200 and `{"status":"ok"}` | PASS / FAIL |
| PF-06 | `korecli chain cadence-status --profile <profile>` | `cadence_interval_minutes: 15`; `pending_records: 0` | PASS / FAIL |
| PF-07 | `korecli obs sentinel-cases --persona <handle> --state OPEN` | `"open_cases": []` | PASS / FAIL |
| PF-08 | `korecli entitlement get-sandbox-envelope --persona <handle>` | `state: ACTIVE`; `corridor_ref` matches sandbox | PASS / FAIL |
| PF-09 | `korecli entitlement list-entitlements --persona <handle>` | `entitlement:technical:sandbox:or` listed and `ACTIVE` | PASS / FAIL |
| PF-10 | `korecli reattestation-window current --persona <handle>` | `state: COMPLETED` or `state: OPEN` (not `OVERDUE`) | PASS / FAIL |
| PF-11 | `korecli identity contributor-bond --persona <handle>` | `state: ACTIVE` | PASS / FAIL |
| PF-12 | `korecli chaos-drill-log last-entry --persona <handle>` | `conducted_at` within last 90 days | PASS / FAIL |
| PF-13 | `korecli obs slo-report --corridor corridor:sandbox:technical-or --window 24h` | `slo_write_compliance_pct: 100.0`; `slo_batch_compliance_pct: 100.0` | PASS / FAIL |
| PF-14 | `cat ~/.korenet/candidate-<NNN>.toml` | `persona_ref` matches candidate handle; `corridor` matches sandbox | PASS / FAIL |
| PF-15 | `mkdir -p ./evidence && echo "session start" > ./evidence/session-log.txt` | Directory created; log initialised | PASS / FAIL |

Candidate signature: _____________________________ Date: ___________

Invigilator countersignature: ___________________ Date: ___________

---

## 5. Core Exercises L-01 through L-10

---

### L-01 — RoleClaim (TEC) Verification and Evidence Capture

**Objective.** The candidate verifies their `RoleClaim (TEC)`, captures the evidence record, and
anchors the verification on KoreChain.

**Concepts exercised.** `RoleClaim (TEC)`, `ContributorBond`

**Pre-conditions.** Pre-flight checklist PF-01 through PF-04 passed.

**Procedure.**

Step 1: Retrieve and inspect the `RoleClaim (TEC)`.

```bash
korecli persona get-claim \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --claim-type RoleClaim-TEC \
  --out ./evidence/L01-role-claim.json
```

Step 2: Verify the `claim_status` field is `ACTIVE`. Record the `anchor_tx_id`.

```bash
cat ./evidence/L01-role-claim.json | python3 -m json.tool
```

Step 3: Verify the anchor on KoreChain using the `anchor_tx_id` from Step 2.

```bash
korecli chain check-anchor \
  --record-id $(jq -r '.anchor_tx_id' ./evidence/L01-role-claim.json) \
  --profile ~/.korenet/candidate-<NNN>.toml \
  --out ./evidence/L01-chain-verify.json
```

Step 4: Retrieve the `ContributorBond` and verify it is in `ACTIVE` state.

```bash
korecli identity contributor-bond \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --out ./evidence/L01-contributor-bond.json
```

Step 5: Record all three anchor references in the session log.

```bash
echo "L-01 complete. RoleClaim anchor: $(jq -r '.anchor_tx_id' ./evidence/L01-role-claim.json)" \
  >> ./evidence/session-log.txt
echo "L-01 chain verify: $(jq -r '.anchor_tx_id' ./evidence/L01-chain-verify.json)" \
  >> ./evidence/session-log.txt
echo "L-01 ContributorBond anchor: $(jq -r '.anchor_tx_id' ./evidence/L01-contributor-bond.json)" \
  >> ./evidence/session-log.txt
```

**Expected output — L01-role-claim.json:**

```json
{
  "persona_ref": "persona:kn:sandbox:technical:or:candidate-001",
  "claim_type": "RoleClaim(TEC)",
  "claim_status": "ACTIVE",
  "credential_ref": "KN-CM-RF-TEC-ORI-001",
  "issued_at": "2026-04-01T00:00:00Z",
  "expires_at": "2028-04-01T00:00:00Z",
  "anchor_tx_id": "kc-0x9b3cf1a28d4e7c0b"
}
```

**Expected output — L01-chain-verify.json:**

```json
{
  "record_id": "kc-0x9b3cf1a28d4e7c0b",
  "anchor_pending": false,
  "slo_write_met": true,
  "chain_block": 4890002,
  "anchored_at": "2026-04-01T00:01:15Z"
}
```

**Evidence bundle requirements.**

- `./evidence/L01-role-claim.json` — `claim_status: ACTIVE`, `anchor_tx_id` populated
- `./evidence/L01-chain-verify.json` — `anchor_pending: false`, `slo_write_met: true`
- `./evidence/L01-contributor-bond.json` — `state: ACTIVE`, `anchor_tx_id` populated
- Session log entry confirming completion

**Rubric.**

| Mark | Criterion |
|---|---|
| 4 | All three evidence files present; all anchor verifications pass; session log updated |
| 3 | Two of three evidence files correct; one anchor not verified |
| 2 | Role claim retrieved but chain verification missing; ContributorBond not attempted |
| 1 | Role claim retrieved; no chain verification; no ContributorBond; session log absent |
| 0 | No evidence files produced or all files empty / incorrect |

---

### L-02 — ChangeEnvelope Lifecycle

**Objective.** The candidate creates a `ChangeEnvelope`, advances it through the DRAFT →
UNDER_REVIEW → SEALED state machine, and captures the anchor reference at each transition.

**Concepts exercised.** `ChangeEnvelope`, `ReviewQuorum`

**Pre-conditions.** Pre-flight checklist PF-01 through PF-09 passed. L-01 completed.

**Procedure.**

Step 1: Create a `ChangeEnvelope` in DRAFT state.

```bash
korecli change create-envelope \
  --change-ref "LAB-L02-$(date +%Y%m%d%H%M%S)" \
  --corridor corridor:sandbox:technical-or \
  --description "L-02 laboratory change envelope for candidate <NNN>" \
  --out ./evidence/L02-envelope-draft.json
```

Step 2: Record the `envelope_id` and `anchor_tx_id` from the DRAFT record.

```bash
ENVELOPE_ID=$(jq -r '.envelope_id' ./evidence/L02-envelope-draft.json)
echo "L-02 DRAFT envelope_id: $ENVELOPE_ID" >> ./evidence/session-log.txt
```

Step 3: Submit the envelope for review.

```bash
korecli change submit-for-review \
  --envelope-id $ENVELOPE_ID \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --out ./evidence/L02-envelope-under-review.json
```

Step 4: Simulate a reviewer signature (sandbox uses a controlled test reviewer persona).

```bash
korecli review add-reviewer-signature \
  --envelope-id $ENVELOPE_ID \
  --reviewer-persona persona:kn:sandbox:technical:reviewer-01 \
  --out ./evidence/L02-reviewer-01.json

korecli review add-reviewer-signature \
  --envelope-id $ENVELOPE_ID \
  --reviewer-persona persona:kn:sandbox:technical:reviewer-02 \
  --code-custody \
  --out ./evidence/L02-reviewer-02.json
```

Step 5: Check that quorum is met.

```bash
korecli review quorum-check \
  --envelope-id $ENVELOPE_ID \
  --corridor corridor:sandbox:technical-or \
  --out ./evidence/L02-quorum-check.json
```

Step 6: Seal the envelope.

```bash
korecli change seal-envelope \
  --envelope-id $ENVELOPE_ID \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --out ./evidence/L02-envelope-sealed.json
```

Step 7: Retrieve and verify the audit trail.

```bash
korecli change get-audit-trail \
  --envelope-id $ENVELOPE_ID \
  --out ./evidence/L02-audit-trail.json
```

**Expected output — L02-quorum-check.json:**

```json
{
  "envelope_id": "<envelope_id>",
  "quorum_required": 2,
  "quorum_present": 2,
  "code_custody_present": true,
  "quorum_met": true,
  "anchor_tx_id": "kc-0x3b9a5c2f8d1e6a4b"
}
```

**Expected output — L02-envelope-sealed.json:**

```json
{
  "envelope_id": "<envelope_id>",
  "state": "SEALED",
  "sealed_at": "2026-04-29T10:15:00Z",
  "anchor_tx_id": "kc-0x6a2b3c8d4f1e9a7b"
}
```

**Evidence bundle requirements.**

- `L02-envelope-draft.json` — DRAFT state with `anchor_tx_id`
- `L02-envelope-under-review.json` — UNDER_REVIEW state with `anchor_tx_id`
- `L02-quorum-check.json` — `quorum_met: true`, `code_custody_present: true`
- `L02-envelope-sealed.json` — SEALED state with `anchor_tx_id`
- `L02-audit-trail.json` — four transitions recorded

**Rubric.**

| Mark | Criterion |
|---|---|
| 4 | All five files present; state machine complete; audit trail shows all four transitions |
| 3 | Four files present; sealed state reached; one audit trail entry missing |
| 2 | Envelope created and reviewed; seal not reached or quorum not recorded |
| 1 | Envelope created in DRAFT only; no transitions; partial evidence |
| 0 | No evidence produced or envelope_id not captured |

---

### L-03 — ReviewQuorum State Machine

**Objective.** The candidate opens a `ReviewQuorum` record, adds two reviewer signatures, verifies
quorum attainment, and records the sovereign signoff trail.

**Concepts exercised.** `ReviewQuorum`, `ChangeEnvelope`

**Pre-conditions.** Pre-flight PF-01 through PF-09 passed. L-02 may run in parallel or prior.

**Procedure.**

Step 1: Open a new ReviewQuorum for an independent change reference.

```bash
korecli review open-quorum \
  --change-ref "LAB-L03-$(date +%Y%m%d%H%M%S)" \
  --corridor corridor:sandbox:technical-or \
  --quorum-required 2 \
  --out ./evidence/L03-quorum-open.json
```

Step 2: Record the `quorum_id`.

```bash
QUORUM_ID=$(jq -r '.quorum_id' ./evidence/L03-quorum-open.json)
echo "L-03 quorum_id: $QUORUM_ID" >> ./evidence/session-log.txt
```

Step 3: Add the first reviewer signature.

```bash
korecli review sign-quorum \
  --quorum-id $QUORUM_ID \
  --reviewer-persona persona:kn:sandbox:technical:reviewer-01 \
  --out ./evidence/L03-sign-01.json
```

Step 4: Check quorum state after first reviewer (expect `quorum_met: false`).

```bash
korecli review get-quorum --quorum-id $QUORUM_ID --out ./evidence/L03-state-after-01.json
```

Step 5: Add the second reviewer signature with `CodeCustodyKey` authority.

```bash
korecli review sign-quorum \
  --quorum-id $QUORUM_ID \
  --reviewer-persona persona:kn:sandbox:technical:reviewer-02 \
  --code-custody \
  --out ./evidence/L03-sign-02.json
```

Step 6: Check quorum state after second reviewer (expect `quorum_met: true`).

```bash
korecli review get-quorum --quorum-id $QUORUM_ID --out ./evidence/L03-state-after-02.json
```

Step 7: Retrieve the full signoff trail.

```bash
korecli review signoff-trail --quorum-id $QUORUM_ID --out ./evidence/L03-signoff-trail.json
```

Step 8: Verify the quorum anchor on KoreChain.

```bash
korecli chain check-anchor \
  --record-id $(jq -r '.anchor_tx_id' ./evidence/L03-state-after-02.json) \
  --profile ~/.korenet/candidate-<NNN>.toml \
  --out ./evidence/L03-quorum-chain-verify.json
```

**Evidence bundle requirements.**

- `L03-quorum-open.json` — `state: OPEN`; `quorum_required: 2`
- `L03-state-after-01.json` — `quorum_met: false`; one reviewer present
- `L03-state-after-02.json` — `quorum_met: true`; `code_custody_present: true`; `anchor_tx_id`
- `L03-signoff-trail.json` — both signatures with timestamps
- `L03-quorum-chain-verify.json` — `anchor_pending: false`; `slo_write_met: true`

**Rubric.**

| Mark | Criterion |
|---|---|
| 4 | All five files present; intermediate state shows `quorum_met: false`; final state correct; chain verified |
| 3 | Four files present; quorum_met transition correct; chain verification not attempted |
| 2 | Quorum opened and closed; intermediate state not captured |
| 1 | Quorum opened but no signatures added; no state transitions |
| 0 | No evidence produced |

---

### L-04 — DeployEntitlement Verification

**Objective.** The candidate retrieves the sandbox `DeployEntitlement`, verifies its state,
scope, and anchor, and identifies the failure mode when a request is issued without a valid
entitlement.

**Concepts exercised.** `DeployEntitlement`, `SandboxEnvelope`

**Pre-conditions.** Pre-flight PF-01 through PF-10 passed.

**Procedure.**

Step 1: Retrieve the active `DeployEntitlement` for the sandbox corridor.

```bash
korecli entitlement get-deploy \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --corridor corridor:sandbox:technical-or \
  --out ./evidence/L04-deploy-entitlement.json
```

Step 2: Retrieve the active `SandboxEnvelope`.

```bash
korecli entitlement get-sandbox-envelope \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --out ./evidence/L04-sandbox-envelope.json
```

Step 3: Verify the `DeployEntitlement` anchor on KoreChain.

```bash
korecli chain check-anchor \
  --record-id $(jq -r '.anchor_tx_id' ./evidence/L04-deploy-entitlement.json) \
  --out ./evidence/L04-entitlement-chain.json
```

Step 4: Attempt a read-only platform call using the entitled persona (expect HTTP 200).

```bash
korecli platform status \
  --corridor corridor:sandbox:technical-or \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --out ./evidence/L04-entitled-call.json
```

Step 5: Attempt a call scoped to a production corridor (expect HTTP 403,
reason `corridor_out_of_scope`). This is an intentional failure-mode demonstration.

```bash
korecli platform status \
  --corridor corridor:production:payments \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --out ./evidence/L04-scoped-failure.json 2>&1 || true
```

Step 6: Record the failure-mode evidence and its diagnostic meaning in the session log.

```bash
echo "L-04 failure-mode: $(jq -r '.reason' ./evidence/L04-scoped-failure.json)" \
  >> ./evidence/session-log.txt
```

**Expected output — L04-scoped-failure.json:**

```json
{
  "http_status": 403,
  "reason": "corridor_out_of_scope",
  "message": "Persona does not hold DeployEntitlement for corridor:production:payments",
  "persona_ref": "persona:kn:sandbox:technical:or:candidate-001",
  "corridor_requested": "corridor:production:payments"
}
```

**Evidence bundle requirements.**

- `L04-deploy-entitlement.json` — `state: ACTIVE`; correct `corridor_ref`; `anchor_tx_id`
- `L04-sandbox-envelope.json` — `state: ACTIVE`; scope includes required operations
- `L04-entitlement-chain.json` — `anchor_pending: false`
- `L04-entitled-call.json` — HTTP 200 platform status
- `L04-scoped-failure.json` — HTTP 403; `reason: corridor_out_of_scope`

**Rubric.**

| Mark | Criterion |
|---|---|
| 4 | All five files present; success and failure cases both demonstrated; chain verified |
| 3 | Four files; one case (success or failure) not demonstrated |
| 2 | Entitlement retrieved; no corridor call attempts |
| 1 | Entitlement file only; no subsequent steps |
| 0 | No evidence produced |

---

### L-05 — Incident Dossier Stub Creation

**Objective.** The candidate simulates a first-responder incident scenario, opens an incident
dossier stub, records a Bond-attributed timeline entry, and verifies the stub anchor.

**Concepts exercised.** `IncidentScribe`, `OnCallManifest`

**Pre-conditions.** Pre-flight PF-01 through PF-11 passed. A simulated anchor SLO breach is
injected by the invigilator for this exercise.

**Procedure.**

Step 1: The invigilator injects a synthetic `CASE_OPEN` on the candidate's persona. The candidate
first checks the Sentinel dashboard to observe the open case.

```bash
korecli obs sentinel-cases \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --state OPEN \
  --out ./evidence/L05-sentinel-open.json
```

Step 2: Acknowledge the case within the 15-minute window.

```bash
CASE_ID=$(jq -r '.open_cases[0].case_id' ./evidence/L05-sentinel-open.json)
korecli incident acknowledge-case \
  --case-id $CASE_ID \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --out ./evidence/L05-acknowledgement.json
```

Step 3: Open an incident dossier stub.

```bash
korecli incident open-stub \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --corridor corridor:sandbox:technical-or \
  --trigger "anchor_slo_breach" \
  --description "L-05 simulated anchor SLO breach; record $(jq -r '.open_cases[0].related_record_id' ./evidence/L05-sentinel-open.json) pending beyond 300 seconds" \
  --out ./evidence/L05-dossier-stub.json
```

Step 4: Add a Bond-attributed timeline entry to the stub.

```bash
DOSSIER_ID=$(jq -r '.dossier_id' ./evidence/L05-dossier-stub.json)
korecli incident add-timeline-entry \
  --dossier-id $DOSSIER_ID \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --entry "First responder observed CASE_OPEN at $(date -u +%Y-%m-%dT%H:%M:%SZ). Acknowledged within 15-minute window. Dossier stub opened. Escalating to rostered IncidentScribe." \
  --out ./evidence/L05-timeline-entry.json
```

Step 5: Retrieve the current `OnCallManifest` to identify the rostered IncidentScribe.

```bash
korecli on-call-manifest current \
  --corridor corridor:sandbox:technical-or \
  --out ./evidence/L05-on-call-manifest.json
```

Step 6: Record the scribe persona and the escalation action in the session log.

```bash
echo "L-05 stub_id: $DOSSIER_ID; scribe: $(jq -r '.scribe_persona' ./evidence/L05-on-call-manifest.json)" \
  >> ./evidence/session-log.txt
```

**Evidence bundle requirements.**

- `L05-sentinel-open.json` — one `CASE_OPEN` present
- `L05-acknowledgement.json` — acknowledgement timestamp within 15 minutes of case open
- `L05-dossier-stub.json` — `state: STUB`; `scribe_required: true`; `anchor_tx_id` or `anchor_pending: true`
- `L05-timeline-entry.json` — entry with accurate timestamp and Bond attribution
- `L05-on-call-manifest.json` — `state: ACTIVE`; `scribe_persona` populated

**Rubric.**

| Mark | Criterion |
|---|---|
| 4 | All five files; acknowledgement within window; timeline entry Bond-attributed; scribe identified |
| 3 | Four files; acknowledgement within window; scribe not identified from manifest |
| 2 | Sentinel observed; stub opened; timeline entry missing or unattributed |
| 1 | Sentinel observed only; no stub; no escalation evidence |
| 0 | No evidence produced |

---

### L-06 — SandboxEnvelope Scope Verification and Expiry Handling

**Objective.** The candidate verifies the `SandboxEnvelope` scope, confirms operations are within
scope, and records the correct failure mode for an out-of-scope operation attempt.

**Concepts exercised.** `SandboxEnvelope`, `DeployEntitlement`

**Pre-conditions.** Pre-flight PF-01 through PF-09 passed.

**Procedure.**

Step 1: Retrieve and inspect the active `SandboxEnvelope`.

```bash
korecli entitlement get-sandbox-envelope \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --out ./evidence/L06-sandbox-envelope.json
```

Step 2: Perform a scope check for a permitted operation.

```bash
korecli entitlement sandbox-scope-check \
  --envelope-id $(jq -r '.envelope_id' ./evidence/L06-sandbox-envelope.json) \
  --operation write \
  --out ./evidence/L06-scope-check-write.json
```

Step 3: Perform a scope check for a non-permitted operation (for example, `admin`).

```bash
korecli entitlement sandbox-scope-check \
  --envelope-id $(jq -r '.envelope_id' ./evidence/L06-sandbox-envelope.json) \
  --operation admin \
  --out ./evidence/L06-scope-check-admin.json 2>&1 || true
```

Step 4: Verify the envelope anchor on KoreChain.

```bash
korecli chain check-anchor \
  --record-id $(jq -r '.anchor_tx_id' ./evidence/L06-sandbox-envelope.json) \
  --profile ~/.korenet/candidate-<NNN>.toml \
  --out ./evidence/L06-envelope-chain.json
```

Step 5: Record the expected scope entries and the scope violation reason in the session log.

```bash
echo "L-06 envelope scope: $(jq -r '.scope' ./evidence/L06-sandbox-envelope.json)" \
  >> ./evidence/session-log.txt
echo "L-06 scope-violation reason: $(jq -r '.reason' ./evidence/L06-scope-check-admin.json)" \
  >> ./evidence/session-log.txt
```

**Evidence bundle requirements.**

- `L06-sandbox-envelope.json` — `state: ACTIVE`; `scope` array with expected operations
- `L06-scope-check-write.json` — `in_scope: true`
- `L06-scope-check-admin.json` — `in_scope: false`; `reason: operation_out_of_scope`
- `L06-envelope-chain.json` — `anchor_pending: false`

**Rubric.**

| Mark | Criterion |
|---|---|
| 4 | All four files; both scope checks correct; chain verified |
| 3 | Three files; in-scope check correct; out-of-scope check missing |
| 2 | Envelope retrieved; no scope checks performed |
| 1 | Envelope retrieved; no subsequent steps |
| 0 | No evidence produced |

---

### L-07 — BuildProvenance Attestation

**Objective.** The candidate attests a build artefact by creating a `BuildProvenance` record,
providing an SBOM, and verifying that all dependencies are in the `KnownDependencyRegistry`.

**Concepts exercised.** `BuildProvenance`, `KnownDependencyRegistry`, `ArtefactAttestation`

**Pre-conditions.** Pre-flight PF-01 through PF-09 passed. A test build manifest is provided by
the invigilator at the session opening.

**Procedure.**

Step 1: Inspect the provided test SBOM (supplied by the invigilator).

```bash
cat ./lab-materials/L07-test-sbom.json | python3 -m json.tool | head -40
```

Step 2: Check that all SBOM dependencies have `KnownDependencyRegistry` entries.

```bash
korecli dependency-registry check-sbom \
  --sbom ./lab-materials/L07-test-sbom.json \
  --out ./evidence/L07-dependency-check.json
```

Step 3: For any `UNREVIEWED` dependency, register it (expected: one synthetic unreviewed entry).

```bash
UNREVIEWED=$(jq -r '.unreviewed_packages[0].package_name' ./evidence/L07-dependency-check.json)
korecli dependency-registry register \
  --package-name "$UNREVIEWED" \
  --package-type npm \
  --reviewed-by persona:kn:sandbox:technical:or:candidate-<NNN> \
  --out ./evidence/L07-dep-register.json

korecli dependency-registry approve \
  --dependency-id $(jq -r '.dependency_id' ./evidence/L07-dep-register.json) \
  --out ./evidence/L07-dep-approve.json
```

Step 4: Re-run the SBOM dependency check to confirm all entries are reviewed.

```bash
korecli dependency-registry check-sbom \
  --sbom ./lab-materials/L07-test-sbom.json \
  --out ./evidence/L07-dependency-check-final.json
```

Step 5: Attest the build provenance.

```bash
korecli build attest-provenance \
  --artefact-ref "build:sandbox:lab-l07:v1.0.0" \
  --commit-hash "aabbccdd1122334455667788990011aabbccdd11" \
  --sbom ./lab-materials/L07-test-sbom.json \
  --signer persona:kn:sandbox:technical:or:candidate-<NNN> \
  --pipeline-ref "pipeline:sandbox:lab:run-L07" \
  --out ./evidence/L07-build-provenance.json
```

Step 6: Create the `ArtefactAttestation`.

```bash
korecli build attest-artefact \
  --provenance-ref $(jq -r '.provenance_id' ./evidence/L07-build-provenance.json) \
  --corridor corridor:sandbox:technical-or \
  --out ./evidence/L07-artefact-attestation.json
```

**Evidence bundle requirements.**

- `L07-dependency-check.json` — at least one `UNREVIEWED` entry (pre-registration)
- `L07-dep-approve.json` — dependency approved; `anchor_tx_id` present
- `L07-dependency-check-final.json` — `all_dependencies_reviewed: true`
- `L07-build-provenance.json` — `all_dependencies_reviewed: true`; `anchor_tx_id`
- `L07-artefact-attestation.json` — `state: ATTESTED`; `anchor_tx_id`

**Rubric.**

| Mark | Criterion |
|---|---|
| 4 | All five files; dependency gap identified and resolved; provenance and attestation complete |
| 3 | Four files; dependency registered but not approved; attestation complete |
| 2 | Build provenance attested; dependency check not performed |
| 1 | SBOM inspected; no provenance attestation |
| 0 | No evidence produced |

---

### L-08 — ReattestationWindow Completion Simulation

**Objective.** The candidate simulates completing a `ReattestationWindow`, submitting evidence,
obtaining dual countersignatures, and verifying the resulting anchor.

**Concepts exercised.** `ReattestationWindow`, `ContributorBond`

**Pre-conditions.** Pre-flight PF-01 through PF-11 passed. The invigilator has opened a synthetic
re-attestation window for the candidate persona in the sandbox.

**Procedure.**

Step 1: Retrieve the current re-attestation window.

```bash
korecli reattestation-window current \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --out ./evidence/L08-window-current.json
```

Step 2: Submit re-attestation evidence.

```bash
WINDOW_ID=$(jq -r '.window_id' ./evidence/L08-window-current.json)
korecli reattestation-window complete \
  --window-id $WINDOW_ID \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --evidence-description "L-08 sandbox re-attestation: all entitlements current; Bond active; drill log current; no open Sentinel cases." \
  --out ./evidence/L08-window-complete.json
```

Step 3: Simulate manager countersignature (sandbox uses controlled persona).

```bash
korecli reattestation-window sign-manager \
  --window-id $WINDOW_ID \
  --manager-persona persona:kn:sandbox:technical:manager-01 \
  --out ./evidence/L08-manager-sign.json
```

Step 4: Simulate Sovereign Auditor countersignature.

```bash
korecli reattestation-window sign-auditor \
  --window-id $WINDOW_ID \
  --auditor-persona persona:kn:sandbox:technical:auditor-01 \
  --out ./evidence/L08-auditor-sign.json
```

Step 5: Retrieve the completed window record and verify the state is `COMPLETED`.

```bash
korecli reattestation-window get \
  --window-id $WINDOW_ID \
  --out ./evidence/L08-window-final.json
```

Step 6: Verify the anchor on KoreChain.

```bash
korecli chain check-anchor \
  --record-id $(jq -r '.anchor_tx_id' ./evidence/L08-window-final.json) \
  --out ./evidence/L08-chain-verify.json
```

**Evidence bundle requirements.**

- `L08-window-current.json` — `state: OPEN`; `window_id` populated
- `L08-window-complete.json` — submission confirmed
- `L08-manager-sign.json` — `manager_sign_ref` populated
- `L08-auditor-sign.json` — `auditor_sign_ref` populated
- `L08-window-final.json` — `state: COMPLETED`; both countersignatures; `anchor_tx_id`
- `L08-chain-verify.json` — `anchor_pending: false`; `slo_write_met: true`

**Rubric.**

| Mark | Criterion |
|---|---|
| 4 | All six files; state transitions correct; both countersignatures; chain verified |
| 3 | Five files; one countersignature missing; final state correct |
| 2 | Window completed; no countersignatures obtained |
| 1 | Window retrieved; not completed |
| 0 | No evidence produced |

---

### L-09 — ChaosDrillLog Entry and On-Call Manifest Verification

**Objective.** The candidate records a chaos drill log entry for the sandbox and verifies that
the current on-call manifest is signed, current, and anchored.

**Concepts exercised.** `ChaosDrillLog`, `OnCallManifest`

**Pre-conditions.** Pre-flight PF-01 through PF-12 passed. Invigilator has authorised a sandbox
chaos drill for the session.

**Procedure.**

Step 1: Record a chaos drill participation entry.

```bash
korecli chaos-drill-log record \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --drill-ref "DRILL-SANDBOX-L09-$(date +%Y%m%d)" \
  --corridor corridor:sandbox:technical-or \
  --outcome PASS \
  --lead-faculty persona:kn:sandbox:technical:faculty-lead-01 \
  --out ./evidence/L09-drill-entry.json
```

Step 2: Retrieve the most recent drill log entry to confirm recording.

```bash
korecli chaos-drill-log last-entry \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --out ./evidence/L09-drill-last-entry.json
```

Step 3: Retrieve the full drill history.

```bash
korecli chaos-drill-log history \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --out ./evidence/L09-drill-history.json
```

Step 4: Retrieve and verify the current on-call manifest.

```bash
korecli on-call-manifest current \
  --corridor corridor:sandbox:technical-or \
  --out ./evidence/L09-on-call-manifest.json
```

Step 5: Verify the manifest anchor.

```bash
korecli chain check-anchor \
  --record-id $(jq -r '.anchor_tx_id' ./evidence/L09-on-call-manifest.json) \
  --out ./evidence/L09-manifest-chain.json
```

**Evidence bundle requirements.**

- `L09-drill-entry.json` — `outcome: PASS`; `anchor_tx_id`; today's date
- `L09-drill-last-entry.json` — matches the entry just recorded
- `L09-drill-history.json` — at least one entry; sorted by most recent
- `L09-on-call-manifest.json` — `state: ACTIVE`; all three personnel fields populated
- `L09-manifest-chain.json` — `anchor_pending: false`

**Rubric.**

| Mark | Criterion |
|---|---|
| 4 | All five files; drill entry current and anchored; manifest verified against chain |
| 3 | Four files; drill entry correct; manifest chain not verified |
| 2 | Drill entry recorded; manifest not retrieved |
| 1 | Drill history retrieved; no new entry recorded |
| 0 | No evidence produced |

---

### L-10 — PerformanceBudgetContract SLO Compliance Report

**Objective.** The candidate retrieves the active `PerformanceBudgetContract` for the sandbox
corridor, reads the SLO compliance report, and interprets the metrics against sovereign SLO values.

**Concepts exercised.** `PerformanceBudgetContract`, `ChaosDrillLog`

**Pre-conditions.** Pre-flight PF-01 through PF-13 passed.

**Procedure.**

Step 1: Retrieve the active performance budget contract.

```bash
korecli performance-budget current \
  --corridor corridor:sandbox:technical-or \
  --out ./evidence/L10-budget-contract.json
```

Step 2: Read and interpret the key SLO values.

```bash
echo "L-10 write SLO: $(jq -r '.slo_write_seconds' ./evidence/L10-budget-contract.json) seconds" \
  >> ./evidence/session-log.txt
echo "L-10 batch SLO: $(jq -r '.slo_batch_seconds' ./evidence/L10-budget-contract.json) seconds" \
  >> ./evidence/session-log.txt
```

Step 3: Retrieve the SLO compliance report for the last 24 hours.

```bash
korecli performance-budget compliance-report \
  --contract-id $(jq -r '.contract_id' ./evidence/L10-budget-contract.json) \
  --window 24h \
  --out ./evidence/L10-compliance-report.json
```

Step 4: Retrieve the observability SLO report for the same window.

```bash
korecli obs slo-report \
  --corridor corridor:sandbox:technical-or \
  --window 24h \
  --out ./evidence/L10-obs-slo-report.json
```

Step 5: Verify the contract anchor.

```bash
korecli chain check-anchor \
  --record-id $(jq -r '.anchor_tx_id' ./evidence/L10-budget-contract.json) \
  --out ./evidence/L10-contract-chain.json
```

Step 6: Write a brief analytical note in the session log interpreting the results.

```bash
echo "L-10 interpretation: write_compliance=$(jq -r '.slo_write_compliance_pct' ./evidence/L10-compliance-report.json)%; batch_compliance=$(jq -r '.slo_batch_compliance_pct' ./evidence/L10-compliance-report.json)%. Sovereign SLOs: write<=90s, batch<=300s. $(date -u)" >> ./evidence/session-log.txt
```

**Evidence bundle requirements.**

- `L10-budget-contract.json` — `state: ACTIVE`; `slo_write_seconds: 90`; `slo_batch_seconds: 300`
- `L10-compliance-report.json` — compliance percentages for both SLO tiers
- `L10-obs-slo-report.json` — corroborating observability data
- `L10-contract-chain.json` — `anchor_pending: false`
- Session log analytical note

**Rubric.**

| Mark | Criterion |
|---|---|
| 4 | All four files; analytical note present and accurate; SLO values correctly stated |
| 3 | Three files; SLO values recorded; no analytical note |
| 2 | Contract retrieved; no compliance report |
| 1 | Only SLO report retrieved; no contract or chain verification |
| 0 | No evidence produced |

---

## 6. Advanced Exercises

---

### L-A1 — Full Evidence Bundle Construction

**Objective.** The candidate constructs a complete sovereign evidence bundle by assembling
artefacts from L-01 through L-10 into a structured directory, generating a bundle manifest, and
verifying that all mandatory artefacts are present.

**Concepts exercised.** All fifteen named concepts

**Pre-conditions.** L-01 through L-10 completed; all evidence files present in `./evidence/`.

**Procedure.**

Step 1: Verify all core exercise evidence files are present.

```bash
korecli evidence check-bundle \
  --bundle-dir ./evidence \
  --credential-ref KN-CM-RF-TEC-ORI-001 \
  --out ./evidence/LA1-bundle-check.json
```

Step 2: Generate the bundle manifest.

```bash
korecli evidence generate-manifest \
  --bundle-dir ./evidence \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --credential-ref KN-CM-RF-TEC-ORI-001 \
  --out ./evidence/LA1-bundle-manifest.json
```

Step 3: Sign the bundle manifest with the persona signing key.

```bash
korecli lick sign-envelope \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --body ./evidence/LA1-bundle-manifest.json \
  --persona-key ~/.korenet/persona-signing.pem \
  --output ./evidence/LA1-bundle-manifest-signed.json
```

Step 4: Submit the bundle for anchoring.

```bash
korecli evidence submit-bundle \
  --manifest ./evidence/LA1-bundle-manifest-signed.json \
  --out ./evidence/LA1-bundle-submission.json
```

Step 5: Verify the bundle anchor on KoreChain.

```bash
korecli chain check-anchor \
  --record-id $(jq -r '.anchor_tx_id' ./evidence/LA1-bundle-submission.json) \
  --out ./evidence/LA1-bundle-chain-verify.json
```

**Evidence bundle requirements.**

- `LA1-bundle-check.json` — all mandatory artefacts present; no missing items
- `LA1-bundle-manifest.json` — full artefact inventory
- `LA1-bundle-manifest-signed.json` — LICK-signed with RSA-4096 persona signature
- `LA1-bundle-submission.json` — `state: SUBMITTED`; `anchor_tx_id`
- `LA1-bundle-chain-verify.json` — `anchor_pending: false`

**Rubric.**

| Mark | Criterion |
|---|---|
| 5 | All five files; bundle complete; manifest signed; bundle anchored and chain-verified |
| 4 | Bundle check and manifest; signing not complete; submission attempted |
| 3 | Bundle assembled; manifest unsigned; no submission |
| 2 | Bundle check only; manifest not generated |
| 1 | Files present in directory; no bundle operations performed |
| 0 | No evidence produced |

---

### L-A2 — Anchor SLO Breach Diagnosis

**Objective.** The candidate diagnoses a synthetic anchor SLO breach injected by the invigilator,
identifies the affected record, determines whether the write SLO or batch SLO is violated, and
produces a structured diagnostic report.

**Concepts exercised.** `ChangeEnvelope`, `PerformanceBudgetContract`, `IncidentScribe`

**Pre-conditions.** L-05 completed. Invigilator injects a synthetic anchor lag for the exercise.

**Procedure.**

Step 1: Check cadence status for pending records.

```bash
korecli chain cadence-status \
  --profile ~/.korenet/candidate-<NNN>.toml \
  --out ./evidence/LA2-cadence-status.json
```

Step 2: Identify the pending record and check its anchor latency.

```bash
PENDING_ID=$(jq -r '.pending_record_ids[0]' ./evidence/LA2-cadence-status.json)
korecli chain check-anchor \
  --record-id $PENDING_ID \
  --out ./evidence/LA2-pending-anchor.json
```

Step 3: Compare the anchor latency against sovereign SLO thresholds.

```bash
LATENCY=$(jq -r '.anchor_latency_seconds' ./evidence/LA2-pending-anchor.json)
echo "L-A2 anchor_latency_seconds: $LATENCY" >> ./evidence/session-log.txt
echo "L-A2 write_slo_met: $(jq -r '.slo_write_met' ./evidence/LA2-pending-anchor.json)" >> ./evidence/session-log.txt
echo "L-A2 batch_slo_met: $(jq -r '.slo_batch_met' ./evidence/LA2-pending-anchor.json)" >> ./evidence/session-log.txt
```

Step 4: Open an incident dossier stub for the SLO breach.

```bash
korecli incident open-stub \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --corridor corridor:sandbox:technical-or \
  --trigger "anchor_slo_breach" \
  --description "L-A2 anchor SLO breach: record $PENDING_ID; latency ${LATENCY}s; batch SLO 300s exceeded" \
  --out ./evidence/LA2-incident-stub.json
```

Step 5: Generate a structured diagnostic report.

```bash
korecli obs slo-report \
  --corridor corridor:sandbox:technical-or \
  --window 1h \
  --out ./evidence/LA2-slo-report.json
```

**Evidence bundle requirements.**

- `LA2-cadence-status.json` — `pending_records > 0`
- `LA2-pending-anchor.json` — `slo_write_met` and/or `slo_batch_met: false`; latency recorded
- `LA2-incident-stub.json` — `state: STUB`; correct trigger
- `LA2-slo-report.json` — SLO compliance degraded in report window

**Rubric.**

| Mark | Criterion |
|---|---|
| 5 | All four files; SLO breach correctly classified (write or batch); stub correctly attributed |
| 4 | Three files; breach classified; stub trigger not matching breach type |
| 3 | Pending record found; no classification; stub not opened |
| 2 | Cadence status checked; no record identified |
| 1 | Any evidence file only; no diagnosis |
| 0 | No evidence produced |

---

### L-A3 — LICK Key Rotation Ceremony

**Objective.** The candidate initiates a persona key rotation, generates a new key pair, submits
it for family sponsorship, and verifies that the old key is deactivated and the new key is active.

**Concepts exercised.** `CodeCustodyKey`, `RoleClaim (TEC)`, `ContributorBond`

**Pre-conditions.** Pre-flight PF-01 through PF-04 passed. Invigilator has marked the candidate's
key as `ROTATION_DUE` in the sandbox for this exercise.

**Procedure.**

Step 1: Confirm the persona key is in `ROTATION_DUE` state.

```bash
korecli lick check-key-status \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --out ./evidence/LA3-key-status-before.json
```

Step 2: Generate the new persona signing key pair.

```bash
korecli lick generate-persona-key \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --algorithm RSA-4096 \
  --output ~/.korenet/persona-signing-new.pem
echo "L-A3 new key generated" >> ./evidence/session-log.txt
```

Step 3: Submit the new key for family sponsorship.

```bash
korecli lick submit-rotation \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --new-key ~/.korenet/persona-signing-new.pem \
  --old-key ~/.korenet/persona-signing.pem \
  --family-key-ref lick-family:sandbox:technical:or:<NNN> \
  --out ./evidence/LA3-rotation-submission.json
```

Step 4: Confirm the old key is deactivated and new key is active.

```bash
korecli lick check-key-status \
  --persona persona:kn:sandbox:technical:or:candidate-<NNN> \
  --out ./evidence/LA3-key-status-after.json
```

Step 5: Verify the rotation record anchor.

```bash
korecli chain check-anchor \
  --record-id $(jq -r '.anchor_tx_id' ./evidence/LA3-rotation-submission.json) \
  --out ./evidence/LA3-rotation-chain.json
```

Step 6: Replace the operational key reference.

```bash
mv ~/.korenet/persona-signing.pem ~/.korenet/persona-signing-old.pem
mv ~/.korenet/persona-signing-new.pem ~/.korenet/persona-signing.pem
echo "L-A3 key rotation complete; new key active" >> ./evidence/session-log.txt
```

**Evidence bundle requirements.**

- `LA3-key-status-before.json` — `persona_key_status: ROTATION_DUE`
- `LA3-rotation-submission.json` — `status: SPONSORED`; `anchor_tx_id`
- `LA3-key-status-after.json` — `persona_key_status: ACTIVE`
- `LA3-rotation-chain.json` — `anchor_pending: false`; `slo_write_met: true`

**Rubric.**

| Mark | Criterion |
|---|---|
| 5 | All four files; `ROTATION_DUE` → `ACTIVE` transition demonstrated; chain verified |
| 4 | Three files; rotation complete; chain not verified |
| 3 | Rotation submitted; key status not re-checked after rotation |
| 2 | Key status confirmed `ROTATION_DUE`; no rotation initiated |
| 1 | Any check only; no rotation action |
| 0 | No evidence produced |

---

## 7. Evidence Bundle Standards

Every evidence bundle submitted for assessment must satisfy the following standards. Failure to
meet any standard results in a mark deduction as specified in the rubric for the affected exercise.

1. Every JSON evidence file must be machine-readable (valid JSON; no truncation).
2. Every evidence file must contain a populated `anchor_tx_id` unless the file captures a
   transition state where `anchor_pending: true` is the expected and documented state.
3. The session log must contain one entry per exercise confirming completion and recording the
   primary anchor references.
4. All files must be named per the convention in this runbook; renamed files are treated as absent.
5. The complete evidence directory must be submitted as a compressed archive with a manifest signed
   by the candidate's persona signing key at session close.
6. Evidence capturing a failure mode must label the mode explicitly in the session log and quote
   the exact HTTP status and reason code.
7. Bond of Honour applies to evidence bundles: the candidate attests that all evidence is
   authentic, unaltered, and personally produced.

---

## 8. Marking Framework

### 8.1 Mark allocation per exercise

| Exercise | Max marks | Weight towards lab component |
|---|---|---|
| L-01 | 4 | 8% |
| L-02 | 4 | 8% |
| L-03 | 4 | 8% |
| L-04 | 4 | 8% |
| L-05 | 4 | 8% |
| L-06 | 4 | 8% |
| L-07 | 4 | 8% |
| L-08 | 4 | 8% |
| L-09 | 4 | 8% |
| L-10 | 4 | 8% |
| L-A1 | 5 | Distinction only |
| L-A2 | 5 | Distinction only |
| L-A3 | 5 | Distinction only |

### 8.2 Pass and distinction thresholds

| Grade | Lab component threshold | Condition |
|---|---|---|
| Pass | 60% of L-01–L-10 marks | All mandatory exercises attempted |
| Merit | 70% of L-01–L-10 marks | All mandatory exercises attempted |
| Distinction | 80% of total marks including L-A1–L-A3 | All exercises attempted |

### 8.3 Mandatory exercise rule

A candidate who does not attempt at least eight of the ten core exercises (L-01 through L-10)
fails the laboratory component irrespective of the marks attained on the exercises attempted.

---

*This laboratory runbook is a sovereign procedural authority of the Kore Nation Academy for the
`KN-CM-RF-TEC-ORI-001` credential. Every action taken during a laboratory session is under Bond
of Honour. Evidence is sovereign: it must be authentic, attributable, and LICK-signed.*
