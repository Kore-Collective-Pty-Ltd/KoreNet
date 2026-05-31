# Role Family — Technical Family — Orientation (KN-RF-TEC) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the Role Family Technical Family
Orientation credential (`KN-RF-TEC`, full reference `KN-CM-RF-TEC-ORI-001`). It is authored from
the production codebase and sovereign operating doctrine of the Kore Nation and carries candidates
from prerequisite literacy through doctrinal and practical competence at the Orientation tier.

The handbook covers the anchor modules — All core platform, DLT, and observability modules — and
the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim
is referenced to production code, a sovereign standard, or a regulatory obligation. The handbook is
the examiner's marking reference and the candidate's study text throughout the four-week programme.

The Orientation tier prepares candidates to build, operate, and evolve KoreNet subsystems under
sovereign discipline. A candidate completing this tier understands the LICK key family hierarchy,
can provision a KoreID persona, configure the sovereign SDK, invoke gateway APIs with LICK-signed
headers, verify evidence anchors on KoreChain, read the Sentinel dashboard, trace a span in the
observability tier, apply the entitlement model correctly, recognise an incident from a technical
perspective, and operate within the CI/CD policy for sovereign systems.

The handbook is one of six artefacts in the credential pack: `01-syllabus.md`, `02-handbook.md`
(this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and
`06-instructor-guide.md`. All six artefacts together constitute the credential pack for
`KN-CM-RF-TEC-ORI-001`. Faculty are expected to read this document cover-to-cover before
the first delivery session. Candidates are expected to read it in advance of each week's laboratory.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British
English. Commands appear in fenced code blocks; state machines and role matrices appear as tables;
doctrinal statements appear as numbered lists. No deviation from the doctrine herein is acceptable
in examination or in production.

---

## 2. Sovereign Pillars

1. Engineering boundaries — what TEC may author vs. what requires GOV consent.
2. Deployment entitlements and separation from production approvals.
3. Incident authoring and evidence discipline.
4. Sovereign code-review and sign-off cadence.
5. Postmortem ownership and corrective action doctrine.
6. Continuous re-attestation with manager + sovereign auditor.
7. Role conduct remains attributable under Bond of Honour discipline.

---

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the Technical Family corridor as a sovereign instrument — not a commercial
offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign
posture requires that operators understand, doctrinally, what they do when they act on this
corridor: not merely which commands they execute, but what sovereign obligations those commands
discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks
candidates against it; faculty calibrate rubrics against it; regulators observe its fidelity to
the production codebase. No deviation from the handbook's doctrine is acceptable in examination
or in production.

The handbook is structured around the fifteen named concepts in the topic canon (§6 of the
syllabus). Each concept has a sovereign definition, a doctrinal pillar, a regulatory anchor, an
evidence artefact, and a known failure mode. The candidate who can articulate all five dimensions
of each concept is prepared for the Orientation tier examination.

The handbook does not teach generic software engineering. It teaches sovereign discipline.
Candidates who arrive expecting a tutorial on programming will be disappointed; candidates who
arrive ready to absorb a structured account of how the Kore Nation governs its own technical
corridor will be well served.

### 3.2 Technical Role Family track overview

The Technical Family track carries the charter: *Builds, operates, and evolves KoreNet subsystems
under sovereign discipline.* Its anchor modules are All core platform, DLT, and observability
modules. Its fifteen governing concepts span the full operational arc: from role claiming through
change management, review governance, deployment entitlement, incident scribing, on-call discipline,
sandbox management, build provenance, re-attestation, code custody, chaos drill logging, dependency
management, performance budgeting, contributor bonding, and artefact attestation.

The Orientation tier is the entry point for all principals joining the Technical Family. It does
not grant independent production authority; it establishes sovereign literacy sufficient for
supervised work. Subsequent tiers — Practitioner, Senior, Principal — extend that literacy into
independent authority, architecture powers, and audit capabilities.

The track's regulatory anchors are five in number and are binding obligations on the Kore Nation
and on every holder of the `KN-RF-TEC` credential:

1. ISO/IEC 27001 (Information security management)
2. ISO/IEC 20000-1 (Service management)
3. NIST SP 800-53 (Security and Privacy Controls)
4. SOC 2 Type II — Security, Availability, Processing Integrity
5. BCBS 239 (Risk data aggregation)

Each anchor imposes specific evidence obligations on Technical Family operations. The Orientation
candidate learns which anchor governs which concept and what evidence each anchor requires. No
operation on this corridor is exempt from the regulatory framework.

### 3.3 Failure modes per concept

The handbook is structured in part defensively — organised around the failure modes the Kore Nation
guards against in this track. For each concept, the failure mode describes what goes wrong
operationally and evidentially when the concept is absent or mis-applied. Every described failure
mode has been observed in production-equivalent environments or regulatory inspections.

1. **`RoleClaim (TEC)` mishandling.** When the KoreID JSON claim marking a principal as Technical
   family is absent or corrupted, the gateway rejects the operation with HTTP 401 and Sentinel
   opens a `CASE_OPEN` on the calling persona. The evidence chain is broken from first contact.

2. **`ChangeEnvelope` mishandling.** When the signed change record covering a code or config change
   is missing, unsigned, or references an expired entitlement, the change is refused at the review
   layer. Unsigned envelopes are a Bond of Honour infraction and produce Board findings.

3. **`ReviewQuorum` mishandling.** When the two-reviewer minimum quorum with sovereign signoff
   trail is not satisfied, the change cannot be promoted. Attempts to bypass quorum are logged as
   sequence anomalies and escalated immediately to the Sovereign Auditor.

4. **`DeployEntitlement` mishandling.** When the entitlement permitting deploy to a specific
   sovereign corridor is absent, expired, or scoped to a different corridor, the deploy pipeline
   halts with a fail-closed state. The operator cannot self-approve; escalation to GOV is required.

5. **`IncidentScribe` mishandling.** When the role authoring incident dossiers for a fail-closed
   halt is exercised without a valid `RoleClaim (TEC)`, the dossier is refused. Incomplete dossiers
   leave the system in an unresolved halt state that escalates to `CASE_BOARD`.

6. **`OnCallManifest` mishandling.** When the signed manifest enumerating active on-call personas
   is stale or unsigned, the on-call system cannot attribute coverage. Sentinel escalates any
   unmatched alert immediately to the Sovereign Auditor.

7. **`SandboxEnvelope` mishandling.** When the signed sandbox entitlement with scope and expiry is
   exceeded in scope or duration, sandbox operations are refused. Scope overflow is a potential
   sovereignty breach and is reported to the Academy Registrar.

8. **`BuildProvenance` mishandling.** When the attested build provenance including SBOM and signer
   is absent from a production build artefact, the artefact cannot be deployed. The CI/CD pipeline
   halts at the provenance gate with a fail-closed state.

9. **`ReattestationWindow` mishandling.** When the monthly re-attestation window for TEC principals
   passes without completion, the principal's entitlements are automatically suspended. All
   subsequent operations are refused until re-attestation is completed and countersigned.

10. **`CodeCustodyKey` mishandling.** When the signing key ceremony bound to TEC family members is
    not performed with the correct quorum, code signing authority is not granted. Artefacts signed
    with an unceremonialized key are rejected by the gateway and the evidence engine.

11. **`ChaosDrillLog` mishandling.** When the ledger of chaos drills each TEC engineer has
    participated in is not current (last entry more than 90 days ago), the engineer cannot be
    rostered for production on-call. Stale drill logs are escalated at the annual re-attestation
    review and may delay credential renewal.

12. **`KnownDependencyRegistry` mishandling.** When the registry of third-party dependencies and
    their review status is not updated, a build may include an unreviewed or potentially malicious
    dependency. The build provenance gate fails if any dependency has no registry entry.

13. **`PerformanceBudgetContract` mishandling.** When the budget contract binding TEC deliverables
    to SLOs is not referenced in a change envelope, the change is not scoped against operational
    limits. SLO breaches that could have been predicted and prevented become Board findings.

14. **`ContributorBond` mishandling.** When the Bond of Honour extension for TEC contributors is
    not in place for a contributing principal, that principal's evidence is inadmissible for
    sovereign purposes. The Board treats unattested contributions as unsigned artefacts.

15. **`ArtefactAttestation` mishandling.** When the signed attestation of build and deploy
    artefacts is missing from the evidence bundle, the bundle is incomplete. No artefact without
    attestation may be submitted for Board or regulator inspection.

### 3.4 Regulatory posture

The Technical Family track is anchored to five sovereign standards. The Orientation candidate must
know, for each standard: (a) which concepts it primarily governs, (b) what evidence it requires,
and (c) that the minimum retention period is seven years across all standards.

| Standard | Primary concepts governed | Evidence category |
|---|---|---|
| ISO/IEC 27001 | `RoleClaim (TEC)`, `ChangeEnvelope`, `CodeCustodyKey`, `ContributorBond` | Access control, change, key custody |
| ISO/IEC 20000-1 | `IncidentScribe`, `OnCallManifest`, `ChangeEnvelope`, `ReattestationWindow` | Service management, incident, change |
| NIST SP 800-53 | `ReviewQuorum`, `BuildProvenance`, `KnownDependencyRegistry`, `DeployEntitlement` | Separation of duty, supply chain |
| SOC 2 Type II | `DeployEntitlement`, `ArtefactAttestation`, `SandboxEnvelope` | Trust Services Criteria |
| BCBS 239 | `PerformanceBudgetContract`, `ChaosDrillLog`, `ReattestationWindow` | Risk data accuracy and completeness |

Regulatory obligations are not aspirational guidelines; they are binding on the Kore Nation and, by
extension, on every holder of the `KN-RF-TEC` credential. Any candidate who treats a regulatory
anchor as a best-practice suggestion rather than a binding obligation has misunderstood the
sovereign posture and will not pass the examination.

---

## 4. LICK Key Family Hierarchy

### 4.1 Overview and purpose

LICK (Layered Identity and Custody Keys) is the cryptographic signing architecture underpinning
all sovereign evidence on the KoreNet platform. Every API call, every record write, every anchor
submission, and every artefact attestation is LICK-signed. The architecture uses HMAC-SHA256 for
message authentication at the transport layer and RSA-4096 for non-repudiation and key custody at
the identity layer.

The LICK key family is hierarchical. A root key sponsors family keys; family keys sponsor persona
keys; persona keys sign operational envelopes. No persona key is valid unless it traces back to an
active root key through an unbroken sponsorship chain. Any break in the chain causes all downstream
signatures to be treated as invalid by the gateway and the evidence engine, irrespective of the
content of the signed payload.

The sovereign requirement is clear: every operation that produces a sovereign evidence record must
be LICK-signed before it reaches the gateway. Operations received without a valid LICK signature
are refused at the gateway with HTTP 401 and a Sentinel `CASE_OPEN`. There are no exceptions and
no waivers for unsigned operations.

### 4.2 LICK key types and hierarchy

| Key type | Algorithm | Purpose | Rotation cadence | Custody location |
|---|---|---|---|---|
| Root Custody Key | RSA-4096 | Sponsors all family keys; used in ceremony only | Annual | Sovereign Hardware Security Module |
| Family Custody Key | RSA-4096 | Sponsors persona keys within a role family | Quarterly | Academy Registrar HSM |
| Persona Signing Key | RSA-4096 | Signs operational envelopes and evidence records | Monthly | Candidate workstation + HSM backup |
| Transport HMAC Key | HMAC-SHA256 | Authenticates API requests in transit | Per session | SDK-managed; ephemeral |
| CodeCustodyKey | RSA-4096 | Signs code artefacts for the TEC family | Per ceremony | Code custody HSM; TEC quorum |

The hierarchy is enforced by the gateway: a persona key without a valid family key sponsorship
chain is rejected at admission, not at the operation level. This means a key that has been
ceremonially revoked or whose sponsoring family key has expired causes all operations by that
persona to fail until the sponsorship chain is re-established.

### 4.3 LICK provisioning ceremony

The LICK provisioning ceremony for a new TEC principal proceeds in four stages. The Academy
Registrar initiates the ceremony; the principal generates the key pair; the ceremony manifest is
signed; and the family key countersignature is submitted.

```bash
# Stage 1 — Request family sponsorship (Academy Registrar action)
korecli lick request-sponsorship \
  --family technical \
  --persona persona:kn:technical:or:candidate-001 \
  --ceremony-ref CER-2026-TEC-001

# Stage 2 — Generate persona signing key pair (candidate action)
korecli lick generate-persona-key \
  --persona persona:kn:technical:or:candidate-001 \
  --algorithm RSA-4096 \
  --output ~/.korenet/persona-signing.pem

# Stage 3 — Sign the ceremony manifest
korecli lick sign-ceremony-manifest \
  --persona persona:kn:technical:or:candidate-001 \
  --ceremony-ref CER-2026-TEC-001 \
  --key ~/.korenet/persona-signing.pem \
  --output ~/.korenet/ceremony-manifest-signed.json

# Stage 4 — Submit for family key countersignature
korecli lick submit-ceremony \
  --manifest ~/.korenet/ceremony-manifest-signed.json \
  --family-key-ref lick-family:technical:2026-Q2
```

Expected output after Stage 4:

```json
{
  "ceremony_ref": "CER-2026-TEC-001",
  "persona_ref": "persona:kn:technical:or:candidate-001",
  "family_key_ref": "lick-family:technical:2026-Q2",
  "status": "SPONSORED",
  "anchor_tx_id": "kc-0x4a7f3c9d2e1b8f5a",
  "anchor_pending": false,
  "sponsored_at": "2026-04-29T09:15:00Z"
}
```

The `anchor_tx_id` field confirms that the sponsorship ceremony record has been anchored on
KoreChain within the 90-second write SLO. The `anchor_pending: false` state is required before
the persona is admitted to any sovereign operation.

### 4.4 Signing an operational envelope

Once the persona key is sponsored, every outbound API request is signed at two layers. The
SDK handles this automatically when the profile is configured correctly.

```bash
# Manually sign an envelope (for diagnostic purposes only)
korecli lick sign-envelope \
  --persona persona:kn:technical:or:candidate-001 \
  --body ./request-payload.json \
  --transport-key ~/.korenet/session-hmac.key \
  --persona-key ~/.korenet/persona-signing.pem \
  --output ./signed-envelope.json
```

The resulting `Authorization` header carries both signatures:

```
Authorization: LICK-HMAC
  persona="persona:kn:technical:or:candidate-001",
  alg="HMAC-SHA256",
  sig="<base64-hmac-signature>",
  persona-sig="<base64-rsa4096-signature>",
  ts="2026-04-29T09:30:00Z"
```

The gateway validates the HMAC-SHA256 transport signature first (replay protection), then the
RSA-4096 persona signature (non-repudiation). A request with a valid HMAC but an invalid persona
signature is rejected with HTTP 403 and reason `lick_persona_invalid`. A request with a valid
persona signature but an expired HMAC is rejected with HTTP 401 and reason `lick_hmac_expired`.

### 4.5 CodeCustodyKey integration

The `CodeCustodyKey` is the RSA-4096 key that signs build artefacts within the TEC family. It is
distinct from the persona signing key. The TEC family key quorum — a minimum of two members — must
be physically present for a `CodeCustodyKey` ceremony. The ceremony is recorded and anchored.

```bash
korecli lick code-custody-ceremony \
  --family technical \
  --quorum-members "persona:kn:technical:senior:lead-001,persona:kn:technical:senior:lead-002" \
  --ceremony-ref CCK-2026-TEC-001 \
  --output ~/.korenet/code-custody-key.pem
```

The `ChaosDrillLog` entry for each quorum member is checked during the ceremony. A member whose
drill log is stale is excluded from the quorum and the ceremony cannot proceed until a replacement
is identified. This design ensures that code-signing authority rests only with technically current
personnel.

### 4.6 Key rotation discipline

LICK key rotation follows a strict cadence. The SDK enforces rotation by refusing to sign with an
expired key and logging a warning 30 days before expiry.

```bash
# Check the status of all keys for a persona
korecli lick check-key-status \
  --persona persona:kn:technical:or:candidate-001
```

Expected output when rotation is due:

```json
{
  "persona_ref": "persona:kn:technical:or:candidate-001",
  "persona_key_status": "ROTATION_DUE",
  "persona_key_expires_at": "2026-04-30T00:00:00Z",
  "family_key_status": "ACTIVE",
  "family_key_expires_at": "2026-06-30T00:00:00Z",
  "root_key_status": "ACTIVE",
  "days_until_persona_expiry": 1,
  "rotation_ceremony_required": true
}
```

The candidate initiates rotation by generating a new key pair and submitting it for family key
countersignature. The old key remains valid for signature verification (evidence reading) for 90
days after rotation to allow historical evidence to be verified against the original signing key.
The old key cannot be used for new signing operations after its expiry date.

---

## 5. KoreID Persona Provisioning

### 5.1 Overview

KoreID is the sovereign identity layer for all KoreNet principals. Every person, system, or
automated agent that interacts with the platform is represented as a KoreID persona. The persona
has a handle (a URN-style identifier), a certificate, a set of claims, and an associated LICK key
sponsorship chain. The `RoleClaim (TEC)` is the JSON claim that marks a persona as belonging to
the Technical Family.

KoreID persona provisioning is gated by the Academy Registrar. No principal may operate on any
KoreNet corridor without an active KoreID persona carrying a valid claim for the appropriate role
family. This is not a recommendation; it is the sovereign admission requirement.

### 5.2 Persona handle format

KoreID persona handles follow the format:

```
persona:kn:<role-family>:<tier>:<identifier>
```

For the Technical Family Orientation tier, the format is:

```
persona:kn:technical:or:<identifier>
```

Production handles use a canonical identifier issued by the Academy Registrar. Sandbox handles
for the cohort use a sequential number:

```
persona:kn:sandbox:technical:or:candidate-<NNN>
```

The sandbox prefix `persona:kn:sandbox:` indicates that the persona is scoped to the sandbox
corridor and cannot be used for production operations under any circumstances.

### 5.3 RoleClaim (TEC) issuance

The `RoleClaim (TEC)` is a JSON Web Token claim issued by the Academy Registrar upon credential
enrolment. It asserts that the bearer is a member of the Technical Family and specifies the tier.

```json
{
  "sub": "persona:kn:technical:or:candidate-001",
  "iss": "https://id.kore.net/v1",
  "iat": 1746000000,
  "exp": 1809072000,
  "kn_role_family": "technical",
  "kn_role_tier": "orientation",
  "kn_role_claim": "RoleClaim(TEC)",
  "kn_credential_ref": "KN-CM-RF-TEC-ORI-001",
  "kn_lick_family_ref": "lick-family:technical:2026-Q2"
}
```

The claim is validated by the gateway on every request. An expired or missing `RoleClaim (TEC)`
results in HTTP 401 with reason `role_claim_invalid` and a Sentinel `CASE_OPEN`.

```bash
# Retrieve the current RoleClaim for a persona
korecli persona get-claim \
  --persona persona:kn:technical:or:candidate-001 \
  --claim-type RoleClaim-TEC
```

Expected output:

```json
{
  "persona_ref": "persona:kn:technical:or:candidate-001",
  "claim_type": "RoleClaim(TEC)",
  "claim_status": "ACTIVE",
  "credential_ref": "KN-CM-RF-TEC-ORI-001",
  "issued_at": "2026-04-01T00:00:00Z",
  "expires_at": "2028-04-01T00:00:00Z",
  "anchor_tx_id": "kc-0x9b3cf1a28d4e7c0b"
}
```

The candidate records the `claim_type`, `claim_status`, and `anchor_tx_id` in the evidence bundle.
The `anchor_tx_id` confirms that the claim issuance is anchored on KoreChain and is therefore
admissible as sovereign evidence.

### 5.4 Persona certificate lifecycle

| Phase | State | Trigger | SDK behaviour |
|---|---|---|---|
| Enrolment pending | `PENDING_CEREMONY` | Academy Registrar initiates | SDK refuses all operations |
| Active | `ACTIVE` | LICK ceremony complete and anchored | SDK accepts all entitled operations |
| Rotation due | `ROTATION_DUE` | 30 days before expiry | SDK permits but logs rotation warning |
| Expired | `EXPIRED` | Past expiry date | SDK refuses all operations; escalate |
| Suspended | `SUSPENDED` | Re-attestation overdue or compliance hold | SDK refuses; Sentinel `CASE_OPEN` |
| Revoked | `REVOKED` | Bond infraction upheld by Board | SDK refuses; irreversible until appeal |

A persona in `SUSPENDED` state may be reinstated once the causal condition is resolved and the
Academy Registrar confirms reinstatement in writing. A persona in `REVOKED` state requires a
formal appeal to the Board of Examiners before any reinstatement consideration.

### 5.5 Entitlement binding at Orientation tier

Upon persona activation, the Academy Registrar binds the following base entitlements to a TEC
Orientation principal. No additional entitlements are granted until a higher tier is attained.

```bash
korecli persona list-entitlements \
  --persona persona:kn:technical:or:candidate-001
```

Expected output:

```json
{
  "persona_ref": "persona:kn:technical:or:candidate-001",
  "entitlements": [
    "entitlement:technical:sandbox:or",
    "entitlement:technical:read:platform",
    "entitlement:technical:read:observability",
    "entitlement:technical:read:chain"
  ],
  "production_entitlements": []
}
```

Production entitlements are not granted at the Orientation tier. Any attempt to invoke an endpoint
gated by a production entitlement results in HTTP 403 with reason `entitlement_insufficient`.

---

## 6. Sovereign SDK Setup

### 6.1 Installation

The sovereign SDK is the canonical client library for all KoreNet platform interactions. It must
be installed at the version specified in the corridor manifest for the current cohort. Installing
a different version without Faculty approval is a protocol violation.

```bash
# Install the sovereign SDK on Linux or macOS
curl -sSL https://sdk.kore.net/install.sh | bash -s -- --version 2.14.0

# Verify the installation
korecli version
```

Expected output:

```
korecli version 2.14.0
platform: linux/amd64
lick-support: HMAC-SHA256/RSA-4096
chain-client: KoreChain v3.2
sdk-policy: sovereign-sdk-policy-2026-Q1
```

```powershell
# Install on Windows
Invoke-WebRequest -Uri "https://sdk.kore.net/releases/korecli-2.14.0-win-x64.msi" `
  -OutFile korecli.msi
Start-Process msiexec.exe -ArgumentList '/i korecli.msi /quiet' -Wait
korecli version
```

### 6.2 Configuration profile

The SDK is configured via a TOML profile file. The candidate profile is supplied by the Academy
Registrar at cohort opening.

```toml
[identity]
persona_ref       = "persona:kn:technical:or:candidate-001"
lick_key_path     = "~/.korenet/persona-signing.pem"
hmac_key_path     = "~/.korenet/session-hmac.key"
credential_ref    = "KN-CM-RF-TEC-ORI-001"

[gateway]
base_url          = "https://gw.sandbox.technical.kore.net"
corridor          = "corridor:sandbox:technical-or"
timeout_seconds   = 30
retry_max         = 3

[chain]
reader_url             = "https://chain.sandbox.technical.kore.net"
anchor_poll_interval_s = 30
anchor_slo_write_s     = 90
anchor_slo_batch_s     = 300

[observability]
endpoint         = "https://obs.sandbox.technical.kore.net"
span_sampling    = 1.0

[logging]
level            = "info"
sovereign_audit  = true
retention_days   = 2555
```

### 6.3 Full verification

```bash
# Verify the complete SDK configuration and connectivity
korecli verify --profile ~/.korenet/candidate-001.toml --full
```

Expected output — all checks passing:

```
SDK configuration  : VALID
Identity           : persona:kn:technical:or:candidate-001 [ACTIVE]
LICK persona key   : persona-signing.pem [ACTIVE, RSA-4096, expires 2026-05-29]
LICK transport key : session-hmac.key [ACTIVE, HMAC-SHA256, session-scoped]
Gateway            : https://gw.sandbox.technical.kore.net [REACHABLE, 200 OK]
Corridor           : corridor:sandbox:technical-or [ACTIVE]
KoreChain reader   : https://chain.sandbox.technical.kore.net [REACHABLE]
Last anchor        : 8 minutes ago [WITHIN 15-MINUTE CADENCE]
Observability      : https://obs.sandbox.technical.kore.net [REACHABLE]
Entitlements       : entitlement:technical:sandbox:or [ACTIVE]
All checks         : PASSED
```

If any check fails, the candidate must not proceed to laboratory exercises until the condition is
resolved. A failed `korecli verify` result must be documented as a pre-flight exception in the
session log with the invigilator's countersignature.

### 6.4 Sandbox versus production profile separation

The SDK enforces a strict boundary between sandbox and production profiles. A sandbox profile
cannot reach production endpoints; a production profile cannot reach sandbox endpoints. The
corridor value in the profile is the gating mechanism.

| Profile type | Corridor prefix | Gateway host prefix | Chain host prefix |
|---|---|---|---|
| Sandbox | `corridor:sandbox:` | `gw.sandbox.` | `chain.sandbox.` |
| Staging | `corridor:staging:` | `gw.staging.` | `chain.staging.` |
| Production | `corridor:production:` | `gw.production.` | `chain.production.` |

An Orientation-tier principal holds no `DeployEntitlement` for production corridors. Any attempt
to configure a production corridor in a sandbox profile results in SDK refusal at startup with
reason `corridor_profile_mismatch`.

---

## 7. Evidence Anchoring Mechanics

### 7.1 KoreChain architecture

KoreChain is the distributed ledger technology (DLT) fabric underlying all sovereign evidence
anchoring on the KoreNet platform. It is a permissioned ledger with sovereign governance: only
entities holding a valid `RoleClaim` with an appropriate tier may write anchor records. Every
anchor is a cryptographic commitment that the referenced evidence record existed at a specific
point in time and has not been tampered with since that commitment was accepted.

The anchor record contains: a hash of the canonical serialisation of the evidence record, the
submitting persona reference, the submission timestamp, and the resulting transaction identifier
(`anchor_tx_id`). Once the chain accepts the transaction, the `anchor_tx_id` can be used to
verify the anchor at any future point through the chain reader endpoint.

### 7.2 Evidence SLO: 90 seconds write / 300 seconds batch

The sovereign evidence SLO has two tiers. Both are enforced by the evidence engine and monitored
by the Sentinel dashboard.

| SLO tier | Maximum duration | Applies to |
|---|---|---|
| Write SLO | 90 seconds | Individual record anchors on create or update |
| Batch compaction SLO | 300 seconds | Periodic compaction batches |

If a record's `anchor_pending=true` persists beyond 90 seconds, the evidence engine escalates the
record to the compaction queue automatically. If the compaction SLO (300 seconds) is also breached,
a Sentinel `CASE_OPEN` is raised and the Sovereign Auditor is notified. A compaction-lag waiver
may extend the batch SLO to 600 seconds during documented high-load events; the waiver is itself
a sovereign record anchored on KoreChain.

```bash
# Check the anchor status of a specific evidence record
korecli chain check-anchor \
  --record-id a1b2c3d4-e5f6-7890-abcd-ef1234567890 \
  --profile ~/.korenet/candidate-001.toml
```

Expected output — anchor confirmed within write SLO:

```json
{
  "record_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "anchor_tx_id": "kc-0x7e9f2b4c1a8d3f6e",
  "anchor_pending": false,
  "anchored_at": "2026-04-29T09:30:45Z",
  "slo_write_met": true,
  "slo_batch_met": true,
  "anchor_latency_seconds": 45,
  "chain_block": 4891203
}
```

### 7.3 Anchor cadence: every 15 minutes

The KoreChain anchor daemon runs on a fixed 15-minute cadence. Every 15 minutes it sweeps the
pending anchor queue and submits all unanchored records as a compaction batch. This ensures that
even in low-traffic periods, all sovereign evidence is anchored within the batch SLO.

```bash
# View the current anchor cadence status
korecli chain cadence-status --profile ~/.korenet/candidate-001.toml
```

Expected output:

```json
{
  "cadence_interval_minutes": 15,
  "last_cadence_run": "2026-04-29T09:15:00Z",
  "next_cadence_run": "2026-04-29T09:30:00Z",
  "pending_records": 0,
  "last_batch_anchor_tx_id": "kc-0x3a1d9f7b5c2e8d4a",
  "last_batch_size": 12,
  "last_batch_duration_seconds": 18,
  "slo_batch_met": true
}
```

`pending_records: 0` confirms no records are awaiting anchoring. `last_batch_duration_seconds: 18`
confirms the batch SLO of 300 seconds was comfortably satisfied. If `pending_records > 0` after a
cadence run, the records are held over to the next cadence and the Sentinel dashboard shows a
pending-record warning.

### 7.4 anchor_tx_id lifecycle

| Phase | anchor_tx_id value | anchor_pending | Meaning |
|---|---|---|---|
| Record written | `null` | `true` | Anchor not yet submitted; within write SLO |
| Anchor submitted | `kc-0x...` (unconfirmed) | `true` | Submitted to chain; awaiting block confirmation |
| Anchor confirmed | `kc-0x...` (confirmed) | `false` | Accepted by KoreChain; evidence is sovereign |
| Anchor failed | `null` | `false` | `anchor_failed=true`; queued for re-submission |
| Re-anchor success | `kc-0x...` (new hash) | `false` | Re-submitted and confirmed |

A record with `anchor_tx_id=null` and `anchor_pending=false` and `anchor_failed=false` is in the
initial transient state and will be submitted at the next cadence run. A record with
`anchor_failed=true` requires manual intervention via the re-anchor command and must be reported
to the Sovereign Auditor.

### 7.5 Retention: seven years

All sovereign evidence records — anchor records, compaction manifests, waiver records, and the
evidence records themselves — are retained for a minimum of seven years. This retention period is
set by the intersection of the five regulatory anchors.

| Standard | Minimum retention |
|---|---|
| ISO/IEC 27001 | Duration of the management system plus audit period |
| ISO/IEC 20000-1 | Sufficient for service and audit purposes |
| NIST SP 800-53 | Organisational policy; sovereign minimum is 7 years |
| SOC 2 Type II | Audit period plus 5 years |
| BCBS 239 | 7 years minimum |

The sovereign minimum of seven years applies to every record in the Technical Family corridor
without exception. Moderation bundles and appeal records are held until the relevant process is
formally closed, irrespective of the seven-year floor.

---

## 8. Gateway API Reference

### 8.1 Authentication and mandatory headers

Every request to the sovereign gateway requires two headers. Requests missing either header are
refused with HTTP 401 and a Sentinel `CASE_OPEN` against the calling persona.

| Header | Required value |
|---|---|
| `Authorization` | `LICK-HMAC persona="<handle>", alg="HMAC-SHA256", sig="<b64>", persona-sig="<b64>", ts="<iso8601>"` |
| `X-Kore-Corridor` | `corridor:<type>:<track>[-<tier>]` matching the caller's entitlement scope |

### 8.2 Response codes

| HTTP code | Reason code | Meaning | Immediate action |
|---|---|---|---|
| 200 | — | Success | Record `anchor_tx_id` in evidence bundle |
| 202 | `anchor_pending` | Accepted; anchor in progress | Poll anchor status at next cadence |
| 400 | `request_malformed` | Request body invalid | Correct payload and resubmit |
| 401 | `lick_signature_missing` | Authorization header absent | Sign envelope; resubmit |
| 401 | `role_claim_invalid` | `RoleClaim (TEC)` absent or expired | Re-authenticate; escalate |
| 401 | `lick_hmac_expired` | HMAC timestamp outside replay window | Regenerate HMAC; resubmit |
| 403 | `entitlement_insufficient` | Entitlement not held for this operation | Escalate to GOV |
| 403 | `corridor_out_of_scope` | Corridor not in caller's entitlement | Check entitlement scope |
| 403 | `lick_persona_invalid` | RSA-4096 persona signature invalid | Re-provision key; escalate |
| 409 | `sequence_anomaly` | Event out of expected sovereign sequence | Halt; investigate; escalate |
| 429 | `rate_limited` | Rate limit exceeded | Back off per `Retry-After` header |
| 503 | `chain_unavailable` | KoreChain temporarily unreachable | Retry after cadence interval |

### 8.3 Core endpoint families for TEC Orientation

**Platform and corridor status:**
- `GET /v1/health` — Platform health check; unauthenticated
- `GET /v1/corridor/{corridor}/status` — Corridor status; requires `RoleClaim (TEC)`
- `GET /v1/persona/{handle}/entitlements` — Own entitlement list (own persona only)
- `GET /v1/persona/{handle}/claim/role-tec` — Retrieve `RoleClaim (TEC)` state

**Evidence and anchoring:**
- `GET /v1/evidence/{record_id}` — Retrieve a specific evidence record
- `GET /v1/evidence/{record_id}/anchor` — Check anchor status for a record
- `POST /v1/evidence/anchor` — Submit a record for explicit anchoring

**KoreChain reader:**
- `GET /v1/chain/anchor/{anchor_tx_id}` — Verify an anchor transaction on KoreChain
- `GET /v1/chain/cadence` — Check current anchor cadence status
- `GET /v1/chain/block/{block_number}` — Retrieve block metadata

**Observability:**
- `GET /v1/obs/spans/{trace_id}` — Retrieve a span trace by trace ID
- `GET /v1/obs/spans/persona/{handle}` — List recent spans for a persona
- `GET /v1/obs/sentinel/cases` — List Sentinel cases for own persona
- `GET /v1/obs/dashboard` — Retrieve Sentinel dashboard state
- `GET /v1/obs/slo-report` — SLO compliance report for a corridor

**Change management:**
- `POST /v1/technical/change-envelope/create` — Create a ChangeEnvelope in DRAFT state
- `POST /v1/technical/change-envelope/submit-for-review` — Transition to UNDER_REVIEW
- `GET /v1/technical/change-envelope/{id}` — Retrieve envelope state and audit trail

---

## 9. Entitlement Model

### 9.1 Entitlement hierarchy

Entitlements in the Technical Family corridor are structured as a strict hierarchy. No entitlement
at a lower tier grants capabilities reserved for a higher tier.

| Entitlement handle | Minimum tier | Grants |
|---|---|---|
| `entitlement:technical:sandbox:or` | Orientation | All sandbox operations in `corridor:sandbox:technical-or` |
| `entitlement:technical:read:platform` | Orientation | Read-only platform status access |
| `entitlement:technical:read:observability` | Orientation | Read-only Sentinel and span access |
| `entitlement:technical:read:chain` | Orientation | Read-only KoreChain anchor verification |
| `entitlement:technical:change:author` | Practitioner | Author `ChangeEnvelope` records |
| `entitlement:technical:deploy:staging` | Practitioner | Deploy to staging corridors |
| `entitlement:technical:deploy:production` | Senior | Deploy to production corridors |
| `entitlement:technical:arch:review` | Principal | Architecture review and ratification |
| `entitlement:technical:audit:read` | Principal | Audit-scoped read across corridors |

### 9.2 DeployEntitlement mechanics

`DeployEntitlement` is the entitlement record that permits a specific persona to deploy to a
specific sovereign corridor. It is distinct from the persona's `RoleClaim (TEC)`: the role claim
establishes family membership; the `DeployEntitlement` establishes corridor-specific deploy
authority. Both must be present and active for a deploy operation to proceed.

`DeployEntitlement` is issued only after GOV approval. The requesting persona submits a request;
GOV reviews the corridor scope, the persona's tier, and the `PerformanceBudgetContract` for the
target corridor; GOV countersigns the entitlement; the Academy Registrar activates it.

```bash
# Retrieve a DeployEntitlement record
korecli entitlement get-deploy \
  --persona persona:kn:technical:practitioner:engineer-007 \
  --corridor corridor:production:payments
```

Expected output:

```json
{
  "entitlement_id": "de-4a9fb2c18e3d7f5a",
  "persona_ref": "persona:kn:technical:practitioner:engineer-007",
  "corridor_ref": "corridor:production:payments",
  "state": "ACTIVE",
  "granted_at": "2026-03-01T12:00:00Z",
  "expires_at": "2026-09-01T12:00:00Z",
  "gov_approval_ref": "GOV-2026-0341",
  "anchor_tx_id": "kc-0x2b5f7d1a4c9e8b3f"
}
```

### 9.3 SandboxEnvelope mechanics

`SandboxEnvelope` is the signed record granting sandbox access with a specific scope and expiry.
For Orientation candidates, the sandbox envelope is issued by the Academy Registrar at cohort
opening and expires at cohort close.

```bash
korecli entitlement get-sandbox-envelope \
  --persona persona:kn:sandbox:technical:or:candidate-001
```

Expected output:

```json
{
  "envelope_id": "se-7c3b9a2f1d4e8c6b",
  "persona_ref": "persona:kn:sandbox:technical:or:candidate-001",
  "corridor_ref": "corridor:sandbox:technical-or",
  "scope": ["read", "write", "anchor", "observe"],
  "state": "ACTIVE",
  "issued_at": "2026-04-01T00:00:00Z",
  "expires_at": "2026-04-29T18:00:00Z",
  "anchor_tx_id": "kc-0x8e2c1b4d9f3a7e5c"
}
```

### 9.4 Entitlement revocation

Entitlements are revoked by the Academy Registrar or Sovereign Auditor in three circumstances:

1. The holder's `ReattestationWindow` closes without completion, causing automatic entitlement
   suspension until re-attestation is completed.
2. A Bond of Honour breach is upheld by the Board of Examiners, which results in immediate
   revocation of all entitlements pending the appeal process.
3. A sovereign audit finding requires suspension pending a formal investigation outcome.

Revocation is immediate and irreversible by the persona holder. Only the Academy Registrar may
reinstate a revoked entitlement, and only after the causal condition is formally resolved and
documented in a sovereign resolution record anchored on KoreChain.

---

## 10. Observability Basics

### 10.1 Span tracing

Every gateway request generates an OpenTelemetry-compatible span. The span is identified by a
trace ID and a span ID and carries the following attributes relevant to TEC Orientation.

| Attribute | Example value | Meaning |
|---|---|---|
| `trace_id` | `4bf92f3577b34da6a3ce929d0e0e4736` | Root trace for the operation |
| `span_id` | `00f067aa0ba902b7` | This span within the trace |
| `kn.persona_ref` | `persona:kn:technical:or:candidate-001` | Calling persona |
| `kn.corridor_ref` | `corridor:sandbox:technical-or` | Corridor in scope |
| `kn.concept` | `ChangeEnvelope` | Sovereign concept being exercised |
| `kn.anchor_tx_id` | `kc-0x4a7f3c9d2e1b8f5a` | Associated anchor reference |
| `kn.sentinel_case` | `null` | Sentinel case ID if raised; otherwise null |
| `http.status_code` | `200` | Gateway response status |
| `http.duration_ms` | `1234` | Request duration in milliseconds |

```bash
# Retrieve the most recent span for a persona
korecli obs get-span \
  --persona persona:kn:technical:or:candidate-001 \
  --last 1

# Retrieve a specific span by trace ID
korecli obs get-span \
  --trace-id 4bf92f3577b34da6a3ce929d0e0e4736
```

Expected output:

```json
{
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "operation_name": "POST /v1/technical/change-envelope/create",
  "start_time": "2026-04-29T09:30:00.000Z",
  "end_time": "2026-04-29T09:30:01.234Z",
  "duration_ms": 1234,
  "status": "OK",
  "attributes": {
    "kn.persona_ref": "persona:kn:technical:or:candidate-001",
    "kn.corridor_ref": "corridor:sandbox:technical-or",
    "kn.concept": "ChangeEnvelope",
    "kn.anchor_tx_id": "kc-0x4a7f3c9d2e1b8f5a",
    "kn.sentinel_case": null,
    "http.status_code": 200,
    "http.duration_ms": 1234
  }
}
```

The candidate records the `trace_id` and `kn.anchor_tx_id` in the evidence bundle for each
laboratory exercise. These identifiers link the observability record to the evidence record and
the KoreChain anchor, forming a complete sovereign evidence triad.

### 10.2 Sentinel dashboard

The Sentinel dashboard is the sovereign case management interface. It displays all open, elevated,
and recently closed cases for the corridor in scope. At Orientation tier, candidates have read-only
access to their own persona's cases.

```bash
# List all open Sentinel cases for own persona
korecli obs sentinel-cases \
  --persona persona:kn:technical:or:candidate-001 \
  --state OPEN
```

Expected output when no cases are open:

```json
{
  "persona_ref": "persona:kn:technical:or:candidate-001",
  "corridor_ref": "corridor:sandbox:technical-or",
  "open_cases": [],
  "elevated_cases": [],
  "closed_last_24h": 0,
  "dashboard_updated_at": "2026-04-29T09:31:00Z"
}
```

Expected output when a case is open:

```json
{
  "persona_ref": "persona:kn:technical:or:candidate-001",
  "corridor_ref": "corridor:sandbox:technical-or",
  "open_cases": [
    {
      "case_id": "CASE-2026-TEC-001",
      "state": "CASE_OPEN",
      "trigger": "lick_signature_missing",
      "opened_at": "2026-04-29T09:29:50Z",
      "related_record_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "acknowledgement_due": "2026-04-29T09:44:50Z"
    }
  ]
}
```

### 10.3 Sentinel case states

| State | Meaning | Acknowledgement deadline | Escalation trigger |
|---|---|---|---|
| `CASE_OPEN` | Anomaly detected; under investigation | 15 minutes | Unacknowledged → `CASE_ELEVATED` |
| `CASE_ELEVATED` | Unacknowledged or unresolved; Sovereign Auditor notified | 1 hour | Unresolved → `CASE_BOARD` |
| `CASE_BOARD` | Board of Examiners notified; formal investigation | Board timetable | Board determines outcome |
| `CASE_CLOSED` | Resolution accepted; evidence bundle archived | None | None |

The Orientation principal is expected to acknowledge `CASE_OPEN` cases within 15 minutes and to
escalate immediately to the rostered `IncidentScribe`. Failure to acknowledge within the deadline
causes the case to escalate automatically to `CASE_ELEVATED`, which notifies the Sovereign Auditor
irrespective of the cause.

### 10.4 Metrics and SLO compliance report

```bash
korecli obs slo-report \
  --corridor corridor:sandbox:technical-or \
  --window 24h
```

Expected output:

```json
{
  "corridor_ref": "corridor:sandbox:technical-or",
  "window": "24h",
  "slo_write_compliance_pct": 100.0,
  "slo_batch_compliance_pct": 100.0,
  "total_operations": 47,
  "failed_operations": 0,
  "anchor_latency_p50_seconds": 22,
  "anchor_latency_p99_seconds": 78,
  "open_cases": 0,
  "elevated_cases": 0
}
```

---

## 11. Incident Recognition

### 11.1 What constitutes an incident

From a Technical Family perspective, an incident is any event that satisfies one or more of the
following conditions:

1. A sovereign operation enters a fail-closed halt state and cannot self-recover.
2. A Sentinel case reaches `CASE_ELEVATED` or above for any persona in the corridor.
3. An evidence anchor fails or exceeds the batch SLO (300 seconds) without a documented waiver.
4. A sequence anomaly (`HTTP 409`) is returned by any corridor endpoint.
5. The `RoleClaim (TEC)` for any active persona enters a non-`ACTIVE` state unexpectedly.
6. Any `anchor_tx_id` that was previously confirmed is found to be invalid on KoreChain
   verification.

The Orientation principal is not the authoritative `IncidentScribe` — that authority begins at
Practitioner tier. However, the Orientation principal is frequently the first responder and must
recognise incident indicators, preserve evidence, and escalate within the prescribed time limits.

### 11.2 IncidentScribe obligations at Orientation tier

At Orientation tier, the principal's scribe obligations are bounded and specific:

1. Recognise the indicators of a fail-closed halt: Sentinel `CASE_ELEVATED`, repeated HTTP 409 or
   503 responses, `anchor_pending=true` beyond the batch SLO.
2. Preserve current state immediately: do not attempt recovery actions that would overwrite the
   evidence trail or modify the state of a partially-settled operation.
3. Open an incident dossier stub via the incident surface, attributing it to the correct persona.
4. Escalate to the rostered `IncidentScribe` (Practitioner tier or above) within 15 minutes of
   recognising the incident.
5. Record all actions taken under Bond of Honour in the dossier stub with accurate timestamps.
6. Remain available for the duration of the investigation to provide additional evidence or
   testimony.

```bash
# Open an incident dossier stub (Orientation tier — stub creation only)
korecli incident open-stub \
  --persona persona:kn:technical:or:candidate-001 \
  --corridor corridor:sandbox:technical-or \
  --trigger "anchor_slo_breach" \
  --description "Anchor pending for record a1b2c3d4 beyond 300s batch SLO" \
  --out ./evidence/incident-stub.json
```

Expected output:

```json
{
  "dossier_id": "INC-2026-TEC-0042",
  "state": "STUB",
  "persona_ref": "persona:kn:technical:or:candidate-001",
  "corridor_ref": "corridor:sandbox:technical-or",
  "trigger": "anchor_slo_breach",
  "opened_at": "2026-04-29T09:45:00Z",
  "scribe_required": true,
  "anchor_tx_id": null,
  "anchor_pending": true
}
```

The `scribe_required: true` field indicates that an authoritative `IncidentScribe` must be
rostered before the stub can be promoted to a full dossier and the investigation proceeds.

### 11.3 Incident classification

| Class | Sentinel state | Scribe authority required | Retention |
|---|---|---|---|
| Operational anomaly | `CASE_OPEN` | Orientation (stub creation only) | 7 years |
| Escalated incident | `CASE_ELEVATED` | Practitioner scribe | 7 years |
| Board incident | `CASE_BOARD` | Senior scribe; Board notified | 7 years |
| Sovereign breach | Board upheld; formal finding | Principal scribe; Sovereign Auditor | Indefinite |

### 11.4 Bond of Honour obligations during incident response

Every action taken during an incident response is under Bond of Honour without exception:

1. The Orientation principal does not conceal evidence of their own errors. All evidence,
   including evidence of mistakes, is attributed accurately.
2. All evidence artefacts captured during the response are attributed to the capturing persona.
3. The incident dossier stub is a sovereign record. Fabricating, omitting, or post-dating timeline
   entries is a Bond of Honour infraction subject to immediate escalation.
4. The principal may not serve as their own IncidentScribe; they are a witness and evidence
   preserver, not the investigator.
5. Any attempt to alter system state to pre-empt an investigation is a Bond infraction that
   results in immediate escalation to the Board of Examiners.

---

## 12. CI/CD Policy for Sovereign Systems

### 12.1 BuildProvenance

Every build artefact in the TEC corridor must carry a `BuildProvenance` record before it may
progress beyond the build stage. The provenance record links the artefact to its source commit,
its SBOM, its signer, and its pipeline run.

```bash
korecli build attest-provenance \
  --artefact-ref "build:payments:v2.4.1" \
  --commit-hash abc123def456789012345678901234567890abcd \
  --sbom ./build/sbom.json \
  --signer persona:kn:technical:practitioner:build-agent-001 \
  --pipeline-ref "pipeline:payments:build:run-4891" \
  --out ./build/provenance.json
```

Expected output:

```json
{
  "provenance_id": "bp-9c2a4f1b3e7d8c6a",
  "artefact_ref": "build:payments:v2.4.1",
  "commit_hash": "abc123def456789012345678901234567890abcd",
  "sbom_record_count": 147,
  "all_dependencies_reviewed": true,
  "signer_ref": "persona:kn:technical:practitioner:build-agent-001",
  "build_timestamp": "2026-04-29T08:00:00Z",
  "anchor_tx_id": "kc-0x5d3b8e2a1f7c4d9b",
  "anchor_pending": false
}
```

### 12.2 ArtefactAttestation

After `BuildProvenance` is established, each artefact must receive an `ArtefactAttestation` signed
with the `CodeCustodyKey` before it is admitted to the deploy pipeline.

```bash
korecli build attest-artefact \
  --provenance-ref bp-9c2a4f1b3e7d8c6a \
  --code-custody-key ~/.korenet/code-custody-key.pem \
  --corridor corridor:staging:payments \
  --out ./build/artefact-attestation.json
```

Expected output:

```json
{
  "attestation_id": "aa-7f3c2d9e1b5a8f4c",
  "provenance_ref": "bp-9c2a4f1b3e7d8c6a",
  "artefact_ref": "build:payments:v2.4.1",
  "corridor_ref": "corridor:staging:payments",
  "attested_at": "2026-04-29T08:05:00Z",
  "code_custody_key_ref": "CCK-2026-TEC-001",
  "anchor_tx_id": "kc-0x1a8c6f3d4b2e9a7c",
  "anchor_pending": false
}
```

### 12.3 ReviewQuorum in the pull request workflow

Every code change must pass through `ReviewQuorum` before a `ChangeEnvelope` may be created. The
minimum quorum is two reviewers; at least one must hold `CodeCustodyKey` authority. The quorum
signoff trail is recorded and anchored before the envelope is sealed.

```bash
korecli review quorum-check \
  --change-ref PR-4891 \
  --corridor corridor:staging:payments
```

Expected output — quorum met:

```json
{
  "change_ref": "PR-4891",
  "corridor_ref": "corridor:staging:payments",
  "quorum_required": 2,
  "quorum_present": 2,
  "code_custody_present": true,
  "reviewers": [
    {
      "persona": "persona:kn:technical:senior:reviewer-001",
      "code_custody_authority": true,
      "signed_at": "2026-04-29T07:30:00Z"
    },
    {
      "persona": "persona:kn:technical:practitioner:reviewer-002",
      "code_custody_authority": false,
      "signed_at": "2026-04-29T07:45:00Z"
    }
  ],
  "quorum_met": true,
  "anchor_tx_id": "kc-0x3b9a5c2f8d1e6a4b"
}
```

### 12.4 ChangeEnvelope generation after quorum

Once `ReviewQuorum` is confirmed, the pipeline generates a `ChangeEnvelope` linking the change to
its provenance record, quorum signoff, `DeployEntitlement`, and `PerformanceBudgetContract`.

```bash
korecli change create-envelope \
  --change-ref PR-4891 \
  --quorum-ref kc-0x3b9a5c2f8d1e6a4b \
  --provenance-ref bp-9c2a4f1b3e7d8c6a \
  --entitlement de-4a9fb2c18e3d7f5a \
  --budget-contract pbc-2026-payments-001 \
  --corridor corridor:staging:payments \
  --out ./build/change-envelope.json
```

Expected output:

```json
{
  "envelope_id": "ce-2b7d9f4a1c8e3b6d",
  "change_ref": "PR-4891",
  "quorum_ref": "kc-0x3b9a5c2f8d1e6a4b",
  "provenance_ref": "bp-9c2a4f1b3e7d8c6a",
  "entitlement_ref": "de-4a9fb2c18e3d7f5a",
  "budget_contract_ref": "pbc-2026-payments-001",
  "corridor_ref": "corridor:staging:payments",
  "state": "SEALED",
  "created_at": "2026-04-29T08:10:00Z",
  "anchor_tx_id": "kc-0x6a2b3c8d4f1e9a7b"
}
```

### 12.5 Pipeline invariants

The sovereign CI/CD pipeline enforces the following invariants. Any violation halts the pipeline
in a fail-closed state and raises a Sentinel `CASE_OPEN`.

1. No artefact without `BuildProvenance` may progress beyond the build stage.
2. No `ChangeEnvelope` may be created without a verified `ReviewQuorum` record.
3. No deploy may be initiated without a valid `DeployEntitlement` for the target corridor.
4. No deploy may proceed if any dependency in `KnownDependencyRegistry` is in `UNREVIEWED` state.
5. The `PerformanceBudgetContract` for the target corridor must be current and unviolated.
6. All pipeline records are LICK-signed and anchored on KoreChain within the write SLO.
7. The `ContributorBond` for every contributing persona must be in `ACTIVE` state.
8. The `ReattestationWindow` for the deploying persona must not be in `OVERDUE` state.
9. The `CodeCustodyKey` used for `ArtefactAttestation` must be the currently active key
   referenced in the `CodeCustodyKey` registry for the TEC family.
10. Each `SandboxEnvelope` used in pre-production testing must not have exceeded its scope.

---

## 13. Module Deep-Dives

This section provides sovereign reference deep-dives for each of the fifteen named concepts in the
credential's topic canon. Each deep-dive follows a consistent structure: sovereign definition;
doctrinal pillar; canonical data model; primary API surfaces; and a worked example with expected
output.

---

### 13.1 RoleClaim (TEC)

**Sovereign definition.** KoreID JSON claim marking a principal as Technical family.

**Doctrinal pillar.** Engineering boundaries — what TEC may author vs. what requires GOV consent.

**Data model.**

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `claim_id` | UUIDv4 PK | Unique claim record identifier | 7 years |
| `persona_ref` | varchar(128) | Bound KoreID persona handle | 7 years |
| `claim_type` | varchar(64) | Always `RoleClaim(TEC)` | 7 years |
| `credential_ref` | varchar(64) | Bound credential reference | 7 years |
| `state` | enum | `ACTIVE`, `EXPIRED`, `SUSPENDED`, `REVOKED` | 7 years |
| `issued_at` | timestamptz | Claim issuance timestamp | 7 years |
| `expires_at` | timestamptz | Claim expiry timestamp | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference | 7 years |

**Primary API surfaces.**

- `GET /v1/persona/{handle}/claim/role-tec` — Retrieve current claim state
- `POST /v1/identity/role-claim/issue` — Issue claim (Academy Registrar only)
- `POST /v1/identity/role-claim/renew` — Renew an approaching-expiry claim
- `POST /v1/identity/role-claim/suspend` — Suspend claim (Sovereign Auditor only)
- `POST /v1/identity/role-claim/revoke` — Revoke claim (Board resolution only)
- `GET /v1/identity/role-claim/{claim_id}/anchor` — Verify anchor for claim record

**Worked example.** The candidate invokes the claim retrieval endpoint and records the `anchor_tx_id`
and `claim_status` in the evidence bundle for exercise L-01. A `state: ACTIVE` with a populated
`anchor_tx_id` constitutes a sovereign pass criterion for this concept.

---

### 13.2 ChangeEnvelope

**Sovereign definition.** Signed change record covering a code or config change.

**Doctrinal pillar.** Deployment entitlements and separation from production approvals.

**Data model.**

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `envelope_id` | UUIDv4 PK | Unique envelope identifier | 7 years |
| `change_ref` | varchar(128) | Source change reference (PR, ticket) | 7 years |
| `quorum_ref` | varchar(128) | ReviewQuorum anchor reference | 7 years |
| `provenance_ref` | varchar(128) | BuildProvenance record reference | 7 years |
| `entitlement_ref` | varchar(128) | DeployEntitlement record reference | 7 years |
| `budget_contract_ref` | varchar(128) | PerformanceBudgetContract reference | 7 years |
| `corridor_ref` | varchar(64) | Target sovereign corridor | 7 years |
| `state` | enum | `DRAFT`, `UNDER_REVIEW`, `SEALED`, `DEPLOYED`, `REVERTED` | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference | 7 years |

**Primary API surfaces.**

- `POST /v1/technical/change-envelope/create` — Create new envelope in DRAFT state
- `POST /v1/technical/change-envelope/submit-for-review` — Transition to UNDER_REVIEW
- `POST /v1/technical/change-envelope/{id}/seal` — Seal after quorum is met
- `GET /v1/technical/change-envelope/{id}` — Retrieve envelope state
- `POST /v1/technical/change-envelope/{id}/revert` — Initiate a revert
- `GET /v1/technical/change-envelope/{id}/audit-trail` — Full immutable audit trail

**Worked example.** The candidate creates an envelope in DRAFT, submits it for review, and
records the `envelope_id` and each state-transition `anchor_tx_id`. The audit trail shows four
anchor references: DRAFT creation, UNDER_REVIEW submission, SEALED completion, and the quorum
confirmation. All four must be present in the evidence bundle for exercise L-02.

---

### 13.3 ReviewQuorum

**Sovereign definition.** Two-reviewer minimum quorum with sovereign signoff trail.

**Doctrinal pillar.** Incident authoring and evidence discipline.

**Data model.**

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `quorum_id` | UUIDv4 PK | Unique quorum record identifier | 7 years |
| `change_ref` | varchar(128) | Associated change reference | 7 years |
| `reviewers` | JSONB array | Reviewer persona handles with timestamps | 7 years |
| `quorum_required` | smallint | Minimum reviewer count (sovereign minimum: 2) | 7 years |
| `quorum_met` | boolean | True when quorum_required satisfied | 7 years |
| `code_custody_present` | boolean | At least one reviewer holds CodeCustodyKey authority | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference | 7 years |

**Primary API surfaces.**

- `POST /v1/technical/review-quorum/open` — Open a review quorum for a change
- `POST /v1/technical/review-quorum/{id}/sign` — Record a reviewer's signature
- `GET /v1/technical/review-quorum/{id}` — Retrieve quorum state
- `GET /v1/technical/review-quorum/{id}/signoff-trail` — Full signoff audit trail
- `POST /v1/technical/review-quorum/{id}/close` — Close quorum when threshold is met
- `POST /v1/technical/review-quorum/{id}/override-request` — Request GOV override (exceptional)

**Worked example.** The candidate observes the quorum state machine transition from `OPEN` to
`QUORUM_MET` as the second reviewer signs. The `anchor_tx_id` is populated at `QUORUM_MET` and
links the quorum record to the associated `ChangeEnvelope` for exercise L-03.

---

### 13.4 DeployEntitlement

**Sovereign definition.** Entitlement permitting deploy to a specific sovereign corridor.

**Doctrinal pillar.** Sovereign code-review and sign-off cadence.

**Data model.**

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `entitlement_id` | UUIDv4 PK | Unique entitlement identifier | 7 years |
| `persona_ref` | varchar(128) | Entitled persona | 7 years |
| `corridor_ref` | varchar(64) | Scoped sovereign corridor | 7 years |
| `state` | enum | `PENDING_GOV`, `ACTIVE`, `EXPIRED`, `REVOKED` | 7 years |
| `gov_approval_ref` | varchar(64) | GOV approval reference | 7 years |
| `granted_at` | timestamptz | Grant timestamp | 7 years |
| `expires_at` | timestamptz | Expiry timestamp | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference | 7 years |

**Primary API surfaces.**

- `GET /v1/technical/deploy-entitlement/{id}` — Retrieve entitlement state
- `POST /v1/technical/deploy-entitlement/request` — Request new entitlement (GOV-gated)
- `POST /v1/technical/deploy-entitlement/{id}/renew` — Renew approaching-expiry entitlement
- `POST /v1/technical/deploy-entitlement/{id}/revoke` — Revoke entitlement
- `GET /v1/technical/deploy-entitlement/list` — List own persona's entitlements
- `GET /v1/technical/deploy-entitlement/{id}/audit-trail` — Full entitlement audit trail

**Worked example.** The candidate retrieves the sandbox `DeployEntitlement` and verifies that
`state: ACTIVE`, `corridor_ref` matches the sandbox corridor, and `anchor_tx_id` is populated.
An entitlement in `PENDING_GOV` state means a deploy operation will fail with HTTP 403 at the
gateway, which is the expected behaviour the candidate must be able to diagnose.

---

### 13.5 IncidentScribe

**Sovereign definition.** Role authoring incident dossiers for a fail-closed halt.

**Doctrinal pillar.** Postmortem ownership and corrective action doctrine.

**Data model.**

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `dossier_id` | varchar(32) | Unique dossier ID: `INC-<year>-<track>-<seq>` | 7 years |
| `scribe_persona` | varchar(128) | Authorising IncidentScribe persona | 7 years |
| `corridor_ref` | varchar(64) | Affected corridor | 7 years |
| `state` | enum | `STUB`, `OPEN`, `UNDER_INVESTIGATION`, `RESOLVED`, `BOARD_ESCALATED` | 7 years |
| `trigger` | varchar(128) | Triggering event or Sentinel state | 7 years |
| `timeline` | JSONB array | Timestamped entries authored under Bond | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference | 7 years |

**Primary API surfaces.**

- `POST /v1/incident/open-stub` — Open a dossier stub (Orientation first responder)
- `POST /v1/incident/promote-to-open` — Promote stub to OPEN (Practitioner scribe)
- `POST /v1/incident/{id}/add-timeline-entry` — Add a Bond-attributed timeline entry
- `GET /v1/incident/{id}` — Retrieve dossier and timeline
- `POST /v1/incident/{id}/resolve` — Mark resolved with resolution record
- `POST /v1/incident/{id}/escalate-board` — Escalate to Board (Senior scribe)

---

### 13.6 OnCallManifest

**Sovereign definition.** Signed manifest enumerating active on-call personas.

**Doctrinal pillar.** Continuous re-attestation with manager + sovereign auditor.

**Data model.**

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `manifest_id` | UUIDv4 PK | Unique manifest identifier | 7 years |
| `corridor_ref` | varchar(64) | Covered corridor | 7 years |
| `rotation_start` | timestamptz | Rotation start time | 7 years |
| `rotation_end` | timestamptz | Rotation end time | 7 years |
| `primary_persona` | varchar(128) | Primary on-call persona | 7 years |
| `secondary_persona` | varchar(128) | Secondary on-call persona | 7 years |
| `scribe_persona` | varchar(128) | Rostered IncidentScribe for the rotation | 7 years |
| `signed_by` | varchar(128) | Signing authority (Lead Faculty or Sovereign Auditor) | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference | 7 years |

**Primary API surfaces.**

- `POST /v1/technical/on-call-manifest/publish` — Publish a new manifest
- `GET /v1/technical/on-call-manifest/current` — Retrieve the current active manifest
- `GET /v1/technical/on-call-manifest/{id}` — Retrieve a specific manifest
- `POST /v1/technical/on-call-manifest/{id}/amend` — Amend manifest (Lead Faculty only)
- `GET /v1/technical/on-call-manifest/history` — Historical manifest listing
- `GET /v1/technical/on-call-manifest/{id}/anchor` — Verify manifest anchor on KoreChain

---

### 13.7 SandboxEnvelope

**Sovereign definition.** Signed sandbox entitlement with scope and expiry.

**Doctrinal pillar.** Engineering boundaries — what TEC may author vs. what requires GOV consent.

**Data model.**

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `envelope_id` | UUIDv4 PK | Unique envelope identifier | 7 years |
| `persona_ref` | varchar(128) | Entitled persona | 7 years |
| `corridor_ref` | varchar(64) | Sandbox corridor | 7 years |
| `scope` | JSONB array | Permitted operation types | 7 years |
| `state` | enum | `ACTIVE`, `EXPIRED`, `REVOKED` | 7 years |
| `issued_at` | timestamptz | Issuance timestamp | 7 years |
| `expires_at` | timestamptz | Expiry timestamp | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference | 7 years |

**Primary API surfaces.**

- `GET /v1/technical/sandbox-envelope/current` — Retrieve own active envelope
- `POST /v1/technical/sandbox-envelope/issue` — Issue new envelope (Academy Registrar only)
- `POST /v1/technical/sandbox-envelope/{id}/extend` — Extend expiry (Lead Faculty only)
- `POST /v1/technical/sandbox-envelope/{id}/revoke` — Revoke immediately
- `GET /v1/technical/sandbox-envelope/{id}/scope-check` — Verify that an operation is in scope
- `GET /v1/technical/sandbox-envelope/{id}/anchor` — Verify envelope anchor on KoreChain

---

### 13.8 BuildProvenance

**Sovereign definition.** Attested build provenance including SBOM and signer.

**Doctrinal pillar.** Deployment entitlements and separation from production approvals.

**Data model.**

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `provenance_id` | UUIDv4 PK | Unique provenance identifier | 7 years |
| `artefact_ref` | varchar(128) | Build artefact reference | 7 years |
| `commit_hash` | varchar(64) | Source commit hash at build time | 7 years |
| `sbom_ref` | varchar(128) | SBOM record reference | 7 years |
| `signer_ref` | varchar(128) | Build agent persona | 7 years |
| `pipeline_ref` | varchar(128) | CI/CD pipeline run reference | 7 years |
| `all_dependencies_reviewed` | boolean | True if all SBOM entries have registry entries | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference | 7 years |

**Primary API surfaces.**

- `POST /v1/technical/build-provenance/attest` — Attest a new provenance record
- `GET /v1/technical/build-provenance/{id}` — Retrieve provenance record
- `GET /v1/technical/build-provenance/{id}/sbom` — Retrieve the associated SBOM
- `POST /v1/technical/build-provenance/{id}/validate` — Validate against KnownDependencyRegistry
- `GET /v1/technical/build-provenance/{id}/anchor` — Verify provenance anchor
- `GET /v1/technical/build-provenance/list` — List provenance records for a corridor

---

### 13.9 ReattestationWindow

**Sovereign definition.** Monthly re-attestation window for TEC principals.

**Doctrinal pillar.** Incident authoring and evidence discipline.

**Data model.**

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `window_id` | UUIDv4 PK | Unique window identifier | 7 years |
| `persona_ref` | varchar(128) | Re-attesting persona | 7 years |
| `window_open` | timestamptz | Window opening timestamp | 7 years |
| `window_close` | timestamptz | Window closing timestamp | 7 years |
| `state` | enum | `OPEN`, `COMPLETED`, `OVERDUE`, `WAIVED` | 7 years |
| `manager_sign_ref` | varchar(128) | Manager countersignature reference | 7 years |
| `auditor_sign_ref` | varchar(128) | Sovereign Auditor countersignature reference | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference | 7 years |

**Primary API surfaces.**

- `GET /v1/technical/reattestation-window/current` — Retrieve current window for own persona
- `POST /v1/technical/reattestation-window/complete` — Submit re-attestation evidence
- `POST /v1/technical/reattestation-window/{id}/sign-manager` — Manager countersignature
- `POST /v1/technical/reattestation-window/{id}/sign-auditor` — Auditor countersignature
- `POST /v1/technical/reattestation-window/{id}/waive` — Waive window (Sovereign Auditor only)
- `GET /v1/technical/reattestation-window/history` — Historical window list for own persona

---

### 13.10 CodeCustodyKey

**Sovereign definition.** Signing key ceremony bound to TEC family members.

**Doctrinal pillar.** Sovereign code-review and sign-off cadence.

**Data model.**

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `key_ref` | varchar(64) | Key ceremony reference: `CCK-<year>-<track>-<seq>` | 7 years |
| `family` | varchar(32) | Role family scope | 7 years |
| `quorum_members` | JSONB array | Participating persona handles | 7 years |
| `ceremony_date` | date | Date of key ceremony | 7 years |
| `key_fingerprint` | varchar(128) | RSA-4096 public key fingerprint | 7 years |
| `state` | enum | `ACTIVE`, `ROTATED`, `REVOKED` | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference | 7 years |

**Primary API surfaces.**

- `POST /v1/technical/code-custody-key/ceremony` — Initiate a key ceremony
- `POST /v1/technical/code-custody-key/{ref}/sign-quorum` — Add a quorum member's signature
- `GET /v1/technical/code-custody-key/{ref}` — Retrieve key record and state
- `POST /v1/technical/code-custody-key/{ref}/rotate` — Initiate key rotation
- `POST /v1/technical/code-custody-key/{ref}/revoke` — Revoke key immediately
- `GET /v1/technical/code-custody-key/active` — Retrieve the currently active key for the family

---

### 13.11 ChaosDrillLog

**Sovereign definition.** Ledger of chaos drills each TEC engineer has participated in.

**Doctrinal pillar.** Postmortem ownership and corrective action doctrine.

**Data model.**

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `drill_id` | UUIDv4 PK | Unique drill entry identifier | 7 years |
| `persona_ref` | varchar(128) | Participating persona | 7 years |
| `drill_ref` | varchar(64) | Drill scenario reference | 7 years |
| `corridor_ref` | varchar(64) | Corridor in scope for the drill | 7 years |
| `outcome` | enum | `PASS`, `FAIL`, `PARTIAL`, `OBSERVER` | 7 years |
| `conducted_at` | date | Drill date | 7 years |
| `lead_faculty` | varchar(128) | Lead Faculty persona authorising the drill | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference | 7 years |

**Primary API surfaces.**

- `POST /v1/technical/chaos-drill-log/record` — Record a drill participation entry
- `GET /v1/technical/chaos-drill-log/{persona}/history` — Retrieve full drill history
- `GET /v1/technical/chaos-drill-log/{persona}/last-entry` — Most recent drill entry
- `POST /v1/technical/chaos-drill-log/{drill_id}/verify` — Verify against onboarding requirement
- `GET /v1/technical/chaos-drill-log/overdue` — List personas with stale drill logs
- `GET /v1/technical/chaos-drill-log/{drill_id}/anchor` — Verify drill log anchor on KoreChain

---

### 13.12 KnownDependencyRegistry

**Sovereign definition.** Registry of third-party dependencies and their review status.

**Doctrinal pillar.** Continuous re-attestation with manager + sovereign auditor.

**Data model.**

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `dependency_id` | UUIDv4 PK | Unique registry entry identifier | 7 years |
| `package_name` | varchar(256) | Package name and pinned version | 7 years |
| `package_type` | enum | `npm`, `pip`, `maven`, `go`, `nuget` | 7 years |
| `review_state` | enum | `UNREVIEWED`, `UNDER_REVIEW`, `APPROVED`, `REJECTED`, `DEPRECATED` | 7 years |
| `reviewed_by` | varchar(128) | Reviewing persona | 7 years |
| `review_date` | date | Date of most recent review | 7 years |
| `cve_scan_ref` | varchar(128) | Most recent CVE scan record reference | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference | 7 years |

**Primary API surfaces.**

- `POST /v1/technical/dependency-registry/register` — Register a new dependency entry
- `POST /v1/technical/dependency-registry/{id}/approve` — Approve a reviewed dependency
- `POST /v1/technical/dependency-registry/{id}/reject` — Reject a dependency
- `GET /v1/technical/dependency-registry/{id}` — Retrieve a registry entry
- `GET /v1/technical/dependency-registry/search` — Search by package name or version
- `POST /v1/technical/dependency-registry/{id}/cve-scan` — Trigger a fresh CVE scan

---

### 13.13 PerformanceBudgetContract

**Sovereign definition.** Budget contract binding TEC deliverables to SLOs.

**Doctrinal pillar.** Engineering boundaries — what TEC may author vs. what requires GOV consent.

**Data model.**

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `contract_id` | UUIDv4 PK | Unique contract identifier | 7 years |
| `corridor_ref` | varchar(64) | Covered corridor | 7 years |
| `slo_write_seconds` | integer | Maximum write anchor latency (sovereign default: 90) | 7 years |
| `slo_batch_seconds` | integer | Maximum batch anchor latency (sovereign default: 300) | 7 years |
| `throughput_ops_per_second` | integer | Maximum sustained operation rate | 7 years |
| `latency_budget_p99_ms` | integer | P99 API latency budget in milliseconds | 7 years |
| `state` | enum | `DRAFT`, `ACTIVE`, `VIOLATED`, `EXPIRED` | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference | 7 years |

**Primary API surfaces.**

- `POST /v1/technical/performance-budget/create` — Create a new contract
- `GET /v1/technical/performance-budget/{id}` — Retrieve contract state
- `POST /v1/technical/performance-budget/{id}/activate` — Activate contract (GOV co-signature required)
- `GET /v1/technical/performance-budget/{id}/compliance-report` — SLO compliance report
- `POST /v1/technical/performance-budget/{id}/violation-report` — Record an SLO violation event
- `GET /v1/technical/performance-budget/current` — Retrieve active contract for a corridor

---

### 13.14 ContributorBond

**Sovereign definition.** Bond of Honour extension for TEC contributors.

**Doctrinal pillar.** Deployment entitlements and separation from production approvals.

**Data model.**

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `bond_id` | UUIDv4 PK | Unique bond record identifier | 7 years |
| `persona_ref` | varchar(128) | Bonded persona | 7 years |
| `family` | varchar(32) | Role family — always `technical` for TEC | 7 years |
| `state` | enum | `ACTIVE`, `SUSPENDED`, `BREACHED`, `CLOSED` | 7 years |
| `issued_at` | timestamptz | Bond issuance timestamp | 7 years |
| `manager_ref` | varchar(128) | Line manager persona who countersigned | 7 years |
| `auditor_ref` | varchar(128) | Sovereign Auditor reference | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference | 7 years |

**Primary API surfaces.**

- `POST /v1/identity/contributor-bond/issue` — Issue a new bond (Academy Registrar only)
- `GET /v1/identity/contributor-bond/{id}` — Retrieve bond record and state
- `GET /v1/identity/contributor-bond/persona/{handle}` — Retrieve active bond for a persona
- `POST /v1/identity/contributor-bond/{id}/acknowledge` — Candidate acknowledgement of bond
- `POST /v1/identity/contributor-bond/{id}/suspend` — Suspend bond (Sovereign Auditor only)
- `POST /v1/identity/contributor-bond/{id}/breach` — Record a breach finding (Board only)

---

### 13.15 ArtefactAttestation

**Sovereign definition.** Signed attestation of build and deploy artefacts.

**Doctrinal pillar.** Incident authoring and evidence discipline.

**Data model.**

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `attestation_id` | UUIDv4 PK | Unique attestation identifier | 7 years |
| `provenance_ref` | varchar(128) | BuildProvenance record reference | 7 years |
| `artefact_ref` | varchar(128) | Build artefact reference | 7 years |
| `corridor_ref` | varchar(64) | Target corridor | 7 years |
| `code_custody_key_ref` | varchar(64) | CodeCustodyKey ceremony reference | 7 years |
| `attested_at` | timestamptz | Attestation timestamp | 7 years |
| `attested_by` | varchar(128) | Attesting persona | 7 years |
| `state` | enum | `ATTESTED`, `INVALIDATED`, `SUPERSEDED` | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference | 7 years |

**Primary API surfaces.**

- `POST /v1/technical/artefact-attestation/attest` — Create a new attestation record
- `GET /v1/technical/artefact-attestation/{id}` — Retrieve attestation state
- `POST /v1/technical/artefact-attestation/{id}/invalidate` — Invalidate an attestation
- `GET /v1/technical/artefact-attestation/{id}/verify` — Verify attestation integrity
- `GET /v1/technical/artefact-attestation/list` — List attestations for a corridor
- `GET /v1/technical/artefact-attestation/{id}/anchor` — Verify anchor on KoreChain

---

## 14. Compliance and Regulatory Obligations

### 14.1 ISO/IEC 27001 — Information security management

ISO/IEC 27001 requires that information security risks are identified, assessed, and treated. In
the Technical Family corridor, the following concepts satisfy ISO/IEC 27001 obligations:

- `RoleClaim (TEC)` satisfies access control requirements by ensuring only authorised principals
  have access to technical corridor operations.
- `ChangeEnvelope` satisfies change management requirements by ensuring all changes are authorised,
  documented, and traceable to a responsible persona.
- `CodeCustodyKey` satisfies key management requirements by ensuring code signing keys are held
  under formal quorum-based ceremony with documented custody.
- `ContributorBond` satisfies personnel security requirements by binding contributors formally to
  sovereign behavioural obligations.

Evidence requirements: access control records, change records, and key ceremony logs must be LICK-
signed, anchored on KoreChain, and retained for seven years.

### 14.2 ISO/IEC 20000-1 — Service management

ISO/IEC 20000-1 requires formal service management processes including change management, incident
management, and service continuity management:

- `IncidentScribe` ensures that incidents are formally authored, dossierised, and resolved through
  an attributable process with a chain of custody.
- `OnCallManifest` ensures that service coverage is documented, signed, and attributable at all
  times.
- `ChangeEnvelope` provides the formal change record required by the ISO/IEC 20000-1 change
  management process.
- `ReattestationWindow` ensures that personnel competence is reassessed regularly, satisfying
  personnel management requirements.

Evidence requirements: incident dossiers must be complete, authored under Bond, and anchored;
on-call manifests must be signed, current, and anchored.

### 14.3 NIST SP 800-53 — Security and Privacy Controls

NIST SP 800-53 requires comprehensive access control, audit, and supply-chain risk management:

- `ReviewQuorum` satisfies the separation-of-duty requirement (AC-5) and the review and approval
  requirement (CM-3) for changes to sovereign systems.
- `BuildProvenance` satisfies supply-chain risk management (SR-3) and system integrity requirements
  (SI-7) by attesting the origin and integrity of every build artefact.
- `KnownDependencyRegistry` satisfies supply-chain risk assessment (SR-6) by maintaining a current
  reviewed inventory of third-party dependencies.
- `DeployEntitlement` satisfies the least-privilege principle (AC-6) by ensuring deploy authority
  is formally scoped to specific corridors.

Evidence requirements: review trails, SBOM records, and dependency assessments must be machine-
verifiable and anchored on KoreChain within the write SLO.

### 14.4 SOC 2 Type II — Security, Availability, Processing Integrity

SOC 2 Type II requires evidence of operating effectiveness over an audit period. The following
concepts provide that evidence in the Technical Family corridor:

- `DeployEntitlement` demonstrates that deploy authority is formally granted and corridor-scoped,
  satisfying the logical and physical access controls criterion (CC6.1).
- `ArtefactAttestation` demonstrates that only attested artefacts are deployed, satisfying the
  system operations criterion (CC7.2).
- `SandboxEnvelope` demonstrates that non-production access is formally bounded in scope and time,
  satisfying the access restriction criterion (CC6.6).

Evidence requirements: entitlement logs and attestation bundles must be continuously available for
the audit period and retained for seven years post-audit period close.

### 14.5 BCBS 239 — Risk data aggregation

BCBS 239 requires that risk data is accurate, complete, and timely. In the Technical Family
corridor, the following concepts satisfy BCBS 239 obligations:

- `PerformanceBudgetContract` ensures that operational SLOs are documented and monitored, providing
  a documented basis for risk-data timeliness commitments.
- `ChaosDrillLog` demonstrates that recovery capabilities are regularly tested and evidenced,
  supporting the accuracy of risk-system availability representations.
- `ReattestationWindow` ensures that personnel competence is re-examined monthly, supporting the
  completeness and accuracy of risk-data governance attestations.

Evidence requirements: performance records, drill logs, and re-attestation artefacts must be
complete, timely, LICK-signed, and anchored on KoreChain.

---

## 15. Orientation Role Obligations

The following table defines the sovereign obligations of a Technical Family Orientation principal,
mapped to the seven doctrinal pillars, the governing regulatory anchor, the required evidence
artefact, and the obligation frequency.

| Obligation | Pillar | Regulatory anchor | Evidence artefact | Frequency |
|---|---|---|---|---|
| Maintain active `RoleClaim (TEC)` | 1 | ISO/IEC 27001 | Claim record with anchor | Continuous |
| Ensure all changes have a sealed `ChangeEnvelope` | 2 | ISO/IEC 20000-1 | Sealed envelope with anchor | Per change |
| Ensure `ReviewQuorum` is satisfied before sealing | 3 | NIST SP 800-53 | Quorum record with signoff trail | Per change |
| Hold valid `DeployEntitlement` before deploying | 4 | SOC 2 Type II | Entitlement record with anchor | Per deploy |
| Open incident dossier stub when first responder | 5 | ISO/IEC 20000-1 | Dossier stub with anchor | Per incident |
| Maintain `ChaosDrillLog` entry (under 90 days) | 5 | BCBS 239 | Drill log entry with anchor | Quarterly minimum |
| Complete `ReattestationWindow` before close | 6 | BCBS 239 | Re-attestation with dual countersign | Monthly |
| Maintain `ContributorBond` in ACTIVE state | 7 | ISO/IEC 27001 | Bond record with anchor | Continuous |
| Ensure `SandboxEnvelope` is in scope for session | 1 | SOC 2 Type II | Sandbox envelope record | Per session |
| Verify `BuildProvenance` before artefact submission | 2 | NIST SP 800-53 | Provenance record with SBOM | Per build |
| Maintain `KnownDependencyRegistry` entries | 6 | NIST SP 800-53 | Registry entries with CVE scan | Per new dependency |
| Reference `PerformanceBudgetContract` in envelopes | 1 | BCBS 239 | Contract reference in envelope | Per change |
| Produce `ArtefactAttestation` before deploy | 3 | SOC 2 Type II | Attestation record with anchor | Per artefact |
| Participate in `CodeCustodyKey` ceremony when rostered | 4 | ISO/IEC 27001 | Ceremony record with anchor | Per ceremony |
| Acknowledge `OnCallManifest` when rostered | 6 | ISO/IEC 20000-1 | Manifest acknowledgement record | Per rotation |

---

## 16. Complete Failure-Mode Matrix

The following matrix maps each named concept's primary failure mode to the resulting evidence gap,
the Sentinel response, the escalation path, and the recovery discipline. Every failure mode in
this matrix has been observed in production-equivalent assessments; none is hypothetical.

| Concept | Primary failure mode | Evidence gap | Sentinel response | Escalation path | Recovery discipline |
|---|---|---|---|---|---|
| `RoleClaim (TEC)` | Absent or expired claim | No identity anchor; operation rejected | `CASE_OPEN` | Academy Registrar | Re-authenticate; re-anchor; document gap |
| `ChangeEnvelope` | Unsigned or missing envelope | Change has no sovereign record | `CASE_OPEN` | Lead Faculty | Create and seal envelope; re-submit |
| `ReviewQuorum` | Quorum threshold not met | Change proceeds without dual review | `CASE_ELEVATED` | Sovereign Auditor | Halt change; convene quorum; re-seal |
| `DeployEntitlement` | Absent, expired, or wrong corridor | Deploy lacks corridor authority | `CASE_ELEVATED` | GOV | Request entitlement; await GOV approval |
| `IncidentScribe` | No authoritative scribe rostered | Dossier stub only; unresolved halt | `CASE_ELEVATED` | Lead Faculty | Roster Practitioner scribe immediately |
| `OnCallManifest` | Stale or unsigned manifest | Coverage not attributable | `CASE_OPEN` | Lead Faculty | Publish fresh signed manifest |
| `SandboxEnvelope` | Expired or scope exceeded | Sandbox access ungated | `CASE_OPEN` | Academy Registrar | Request new envelope; halt operations |
| `BuildProvenance` | Missing SBOM or unsigned | Artefact has no supply-chain record | `CASE_OPEN` | Build agent lead | Re-attest provenance; halt deploy |
| `ReattestationWindow` | Window closes without completion | Competence not current; entitlements suspended | `CASE_OPEN` | Manager and Auditor | Complete re-attestation; restore entitlements |
| `CodeCustodyKey` | Ceremony not completed with quorum | Code signing lacks quorum authority | `CASE_ELEVATED` | Sovereign Auditor | Convene ceremony; re-sign affected artefacts |
| `ChaosDrillLog` | Entry stale (over 90 days) | Recovery readiness not evidenced | Warning; on-call ineligibility | Lead Faculty | Participate in drill; record signed entry |
| `KnownDependencyRegistry` | Dependency in UNREVIEWED state | Build provenance incomplete | `CASE_OPEN`; build halted | Build agent lead | Review dependency; update registry |
| `PerformanceBudgetContract` | Not referenced in change envelope | Change lacks SLO context | Warning | Lead Faculty | Amend envelope; add contract reference |
| `ContributorBond` | Suspended or BREACHED | Contributions inadmissible | `CASE_BOARD` | Board of Examiners | Await Board resolution; no corridor operations |
| `ArtefactAttestation` | Missing from evidence bundle | Deploy lacks sovereign sign-off | `CASE_ELEVATED` | Sovereign Auditor | Attest artefact; resubmit evidence bundle |

---

*This handbook is a sovereign institutional document of the Kore Nation Academy. It is the
examiner's marking reference and the candidate's study text throughout the programme. No deviation
from the doctrine herein is acceptable in examination or in production. Every holder of the
`KN-RF-TEC` credential (`KN-CM-RF-TEC-ORI-001`) acts under Bond of Honour in every corridor act.*
