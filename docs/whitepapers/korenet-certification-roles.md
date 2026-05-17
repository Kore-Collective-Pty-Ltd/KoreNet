# KoreNet Certification — Role Families

**Publication.** KN-WP-024 · Certification · Role Families
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · operated by the Kore Academy Secretariat under Board of Examiners quorum.

![KoreNet Certification — Role Families — sovereign hero plate](assets/heroes/korenet-certification-roles.png)

> *Every hand that touches the Kore Nation acts in a named capacity. The role is attested; the capacity is enforced.*

## 1. Abstract

The Kore Academy programme (KN-WP-022) and the KoreChain-DLT Certification
(KN-WP-023) cut the certification corpus along two axes: **seniority**
(Associate → Practitioner → Engineer → Architect → Sovereign Auditor)
and **substrate** (the seven Academy tracks and five DLT tracks). This
paper — KoreNet Certification, Role Families — introduces the third and
final constitutional axis: the **role family** a credentialed operator
acts in.

The Kore Nation recognises four role families, each with its own
doctrinal mandate, entitlement surface, LICK signing authority, KoreID
role claim, and evidence posture:

- **Technical** — builds and operates the substrate. `engineering.*`,
  `ledger.*`, `observability.*`, `ops-technical.*` scopes.
- **Administrative** — runs the day-to-day instrumented operation of
  the programme: candidate management, examination logistics,
  accreditation records, regulatory filings, registry hygiene.
  `admin.*`, `registry.*`, `filings.*` scopes.
- **Governance** — holds the attesting and approving authority: Board
  of Examiners, Sovereign Council, KoreNation jurisdiction officers,
  Sovereign Auditor corpus, Bond-of-Honour adjudication.
  `governance.*`, `board.*`, `attest.*`, `council.*` scopes.
- **Operative** — runs the rails in production under policy: corridor
  operators, bank-liaison desks, card-ops, dispatch, incident
  commanders, 24×7 sovereign duty watch. `ops.*`, `corridor.*`,
  `dispatch.*`, `card.*`, `watch.*` scopes.

Every Academy or DLT credential issued after the publication of this
paper carries a `role_family` field in its canonical envelope; every
KoreID persona carries a `role_claims[]` array; and every production
EntitlementDecision inside KoreNet.API composes `track`, `level`, and
`role_family` jointly. A Practitioner on the Settlement, Card & Rails
(SCR) track acting in the **Operative** family may book an MT103 on her
approved corridor; the same credential acting in the **Technical**
family may not, because dispatch is not her attested capacity — the
EntitlementResolver will fail-close with `policy.denied.role_family`.

This paper is not an organogram and it is not an HR document. It is the
sovereign role doctrine of the Kore Nation: a constitutional instrument
co-signed by the Academy, KoreID, LICK, Sentinel, and KoreChain, anchored
on the double-anchored ledger, and enforced at the edge of KoreNet.API.

---

> *A credential answers the question "what can they do?". A role family answers the question "in whose name do they do it?".*

---

## 2. Sovereign Pillars

KoreNet Certification — Role Families carries the weight of the
programme along the following doctrinal pillars. Each pillar is a
standing commitment — never an aspiration — with enforcement attested
across KoreID, Sentinel, the Academy Board, and the KoreNation
jurisdiction matrix.

| Pillar | Doctrine |
|---|---|
| Role-Bound Authority | Every production act is bound to a named role family |
| Separation of Duties | No single person may hold Governance + Technical in the same module |
| KoreID Role Claims | Role family is stamped into the KoreID persona, not bolted on |
| LICK-Signed Role Envelope | Every role claim is LICK-signed and KoreChain-anchored |
| Fail-Closed Role Composition | Missing or mismatched role family → policy denial at the edge |
| Recusal by Design | Governance role-holders recuse from every matter they have Technical interest in |
| Bond of Honour | Every role-holder at Engineer-equivalent and above signs a family-specific Bond |

## 3. Scope & Positioning

**KoreNet Certification — Role Families is** the canonical role
doctrine of the Kore Nation ecosystem. It is operated by the Kore
Academy Secretariat under the Board of Examiners and ratified by the
Sovereign Council through the GOVERNANCE_PIPELINE.

| Dimension | Statement |
|---|---|
| Owned surface | Role-family taxonomy, role claim issuance, role × track × level composition, separation-of-duties enforcement, recusal registry |
| Primary flow | Persona → Role Claim → Track Credential → Composed Entitlement → Runtime Decision |
| Upstream dependencies (authoritative sources) | Kore Academy (KN-WP-022), KoreChain-DLT (KN-WP-023), KoreID, LICK, KoreNation |
| Downstream consumers (authoritative sinks) | KoreNet.API EntitlementResolver, Sentinel, GBCC onboarding, KORS.GoLive arming, Sovereign Auditor corpus |

**KoreNet Certification — Role Families is not:**

- It is not a replacement for the Academy or the DLT certification. It
  is a third axis co-composed with the existing track and level axes.
- It is not an identity issuer. KoreID remains the sovereign identity
  authority; the Academy stamps the role claim onto a persona that
  KoreID has already attested.
- It is not a permission store. Runtime permissions are resolved by
  the EntitlementResolver inside KoreNet.API; the role family is one
  of its inputs, not the decision itself.

## 4. Role Families — Overview

The four role families are constitutionally distinct. A single human
may, over a career, move between families — but at any given moment a
production act is bound to exactly one family, and the governance
separation-of-duties rules in § 10 strictly limit concurrent
multi-family holdings.

| Role Family | Code | Mode of Authority | Primary Entitlement Prefix | Illustrative Titles |
|---|---|---|---|---|
| Technical | `TEC` | *Build · Change · Recover* | `engineering.*`, `ledger.*`, `observability.*` | Module Engineer, Validator Engineer, Bridge Custodian, SRE, Proof-Service Developer, Data Engineer |
| Administrative | `ADM` | *Register · Schedule · File* | `admin.*`, `registry.*`, `filings.*` | Academy Registrar, Examinations Clerk, Credential Secretariat, Accreditation Officer, Regulatory Filings Officer |
| Governance | `GOV` | *Approve · Attest · Adjudicate* | `governance.*`, `board.*`, `attest.*`, `council.*` | Board of Examiners Member, Sovereign Auditor, Sovereign Council Member, KoreNation Jurisdiction Officer, Adjudication Panel Member |
| Operative | `OPS` | *Operate · Dispatch · Respond* | `ops.*`, `corridor.*`, `dispatch.*`, `card.*`, `watch.*` | Corridor Operator, Bank-Liaison Desk Officer, Card-Ops Specialist, Incident Commander, Sovereign Duty Officer, Settlement Dispatcher |

Each family is defined in the following sections along five dimensions:
**Mandate**, **Typical Duties**, **Entitlement Scopes**, **KoreID Role
Claim Schema**, and **Doctrinal Boundaries** (what the family *must
not* do).

## 5. Technical Family (TEC)

### 5.1 Mandate

The Technical family builds and maintains the running substrate of the
Kore Nation. It is the only family with *change* authority in
production; no Administrative, Governance, or Operative role-holder may
alter code, configuration, infrastructure, or ledger state directly.

### 5.2 Typical Duties

- Author and review service code in `KoreNet.API`, `Common.Fabric`,
  `Fabric.Data`, `KoreChain.Validators`, `Sentinel.Module`,
  `KORS.GoLive.Module`, and the Python `korenet_infrastructure` tree.
- Author and review Helm values, pipeline definitions, Fabric.Data
  migrations, double-anchor contracts, Sentinel enforcement matrices,
  and KoreMesh transport configuration.
- Operate the validator mesh, proof services, external anchor
  watchers (BTC, ETH, TRON), KoreBridge atomic swap controller, and
  KoreMesh quantum-resistant channels.
- Author and operate the observability plane (OmniView, KorePulse,
  Hummingbird), including drift-score thresholds and sniff-trace
  patterns.
- Carry Mean-Time-To-Recovery accountability for all module incidents.

### 5.3 Entitlement Scopes

Under the EntitlementResolver, a TEC-family credential may compose any
of the following scope tokens (subject to track and level bounds):

```
engineering.module.{koreid|korevault|korechain|korepulse|sentinel|koremesh|korebridge|korecard|koreledger}.{read|propose|change|merge}
engineering.helm.{read|propose|change|merge}
engineering.migration.{propose|apply}
engineering.pipeline.{read|trigger|approve-canary}
ledger.validator.{observe|operate|propose-charter-change}
ledger.anchor.{submit|verify}
ledger.proof.{build|verify}
observability.omniview.{read|configure-thresholds}
observability.korepulse.{read|publish}
observability.hummingbird.{read|tune}
ops-technical.incident.{declare|commander|post-mortem-author}
```

### 5.4 KoreID Role Claim Schema (TEC)

```
{
  "family": "TEC",
  "module_tracks": ["CP", "LCB", "OO"],
  "dlt_tracks": ["VO", "DAP"],
  "can_change": true,
  "can_approve": false,
  "can_attest": false,
  "can_operate_corridor": false,
  "incident_commander_authorised": true,
  "msr_accountable_modules": ["KoreChain", "KoreBridge"]
}
```

### 5.5 Doctrinal Boundaries

- A TEC role-holder **must not** hold a concurrent GOV claim in any
  module they have change authority over (hard separation of duties).
- A TEC role-holder **must not** operate a sovereign corridor (that is
  the OPS family's capacity).
- A TEC role-holder **must not** sign a credential or attest to an
  accreditation (that is the GOV family's capacity).
- A TEC role-holder **must not** alter an examination envelope (that
  is the ADM family's capacity, under GOV quorum).

## 6. Administrative Family (ADM)

### 6.1 Mandate

The Administrative family runs the instrumented operation of the
programme itself and the regulatory, filings, and registry surface of
the Kore Nation. It is the only family with authority to mutate the
non-runtime records that the Board, the Council, and the external
regulators rely on — candidate files, examination envelopes,
credential registry, accreditation registry, GBCC records,
jurisdiction treaty filings.

### 6.2 Typical Duties

- Maintain the Kore Academy candidate register (enrolments, cohorts,
  sittings, lab allocations).
- Prepare and seal examination envelopes (written papers, lab
  corridor briefs, viva case studies) for Board review.
- Maintain the credential registry and its KoreChain-anchored
  history; produce revocation notices under Board instruction.
- Maintain the institutional accreditation registry and the GBCC
  record set for correspondent institutions.
- File regulatory packs with SARB, FSCA, FICFSAC, and partner
  sovereign regulators under the KoreNation jurisdiction matrix.
- Maintain the Sentinel Regulatory Pack index and the Sovereign
  Readiness Attestation (SRA) submission pipeline.

### 6.3 Entitlement Scopes

```
admin.candidate.{read|register|schedule|revoke-enrolment}
admin.exam.envelope.{prepare|seal|deliver|archive}
admin.credential.registry.{read|write|anchor-ready}
admin.accreditation.{read|draft|file-for-board}
registry.institution.{read|write|annotate}
registry.treaty.{read|draft|prepare-for-ratification}
filings.regulator.{read|prepare|submit-under-gov-quorum}
filings.sra.{prepare|submit-under-gov-quorum}
```

Every ADM scope is **fail-closed relative to GOV**: an ADM role-holder
may *prepare* an envelope, *draft* an accreditation, or *assemble* a
filing, but the binding act (seal, ratify, submit) always requires a
GOV-family signature. This is a constitutional guarantee that no
regulatory artefact leaves the Kore Nation on Administrative authority
alone.

### 6.4 KoreID Role Claim Schema (ADM)

```
{
  "family": "ADM",
  "tracks_supported": ["CP", "IAS", "CT", "LCB", "CE", "OO", "SCR"],
  "can_prepare": true,
  "can_seal": false,
  "can_file": true,
  "can_approve_filing": false,
  "registry_scopes": ["candidate", "credential", "institution", "treaty"],
  "regulator_filings_authorised": ["SARB", "FSCA", "FICFSAC"]
}
```

### 6.5 Doctrinal Boundaries

- An ADM role-holder **must not** seal an examination envelope (that
  is the GOV family's capacity, under Board quorum).
- An ADM role-holder **must not** change production code or
  configuration (that is the TEC family's capacity).
- An ADM role-holder **must not** operate a corridor (that is the OPS
  family's capacity).
- An ADM role-holder **must not** issue a credential unilaterally;
  issuance requires a GOV quorum counter-signature.

## 7. Governance Family (GOV)

### 7.1 Mandate

The Governance family is the attesting, approving, and adjudicating
authority of the Kore Nation. It is the family in whose name every
sovereign act ultimately issues: every credential issuance, every
KORS.GoLive section arming, every GBCC correspondent accreditation,
every Bond of Honour adjudication, every quarterly SRA publication,
every jurisdiction treaty ratification.

Governance is the only family with `attest` authority, and therefore
the only family whose signatures can close a sovereign decision.

### 7.2 Typical Duties

- Sit on the Board of Examiners for candidate decisions (issuance,
  graceful downgrade, revocation, appeal).
- Sit on the Sovereign Council for doctrinal, constitutional, and
  jurisdictional decisions.
- Author and sign the quarterly Sovereign Readiness Attestation (SRA)
  and the annual Sovereign State of the Nation report.
- Sign KORS.GoLive ignition envelopes (Architect + Sovereign Auditor
  quorum).
- Arbitrate Bond-of-Honour breaches and recusal disputes.
- Ratify jurisdiction treaty credentials under the KoreNation module.

### 7.3 Entitlement Scopes

```
governance.credential.{issue|downgrade|revoke}
governance.accreditation.{issue|revoke}
governance.treaty.{ratify|suspend|terminate}
board.minute.{write|sign}
board.quorum.{join|sign}
attest.kors-golive.{arm|ignite}
attest.sra.{author|sign|publish}
attest.state-of-nation.{author|sign}
council.doctrine.{propose|deliberate|sign}
council.jurisdiction.{propose|deliberate|sign}
adjudication.bond.{open|deliberate|close}
adjudication.recusal.{open|decide}
```

### 7.4 KoreID Role Claim Schema (GOV)

```
{
  "family": "GOV",
  "organs": ["board_of_examiners", "sovereign_council", "adjudication_panel"],
  "can_attest": true,
  "can_approve": true,
  "can_ratify_treaty": true,
  "recusal_register_entries": [],
  "bond_signatures_on_file": 3
}
```

### 7.5 Doctrinal Boundaries

- A GOV role-holder **must not** change production code or
  configuration (absolute separation from TEC).
- A GOV role-holder **must not** operate a corridor in production
  (absolute separation from OPS).
- A GOV role-holder **must** recuse from every matter in which they
  have a declared or inferred interest; recusals are logged to the
  recusal registry and anchored to KoreChain.
- Board and Council quorums must be constituted from role-holders
  whose recusal registers are clean for the matter at hand; a quorum
  formed in breach of recusal is void.

## 8. Operative Family (OPS)

### 8.1 Mandate

The Operative family runs the rails day-to-day in production: SWIFT
message dispatch, RTGS corridor operation, card-scheme transactions,
sovereign duty-watch, first-responder incident handling, bank-liaison
for correspondent institutions, and the tactical operation of
KoreOrchestrator, Sentinel playbooks, and GBCC corridors.

### 8.2 Typical Duties

- Book payments on approved corridors (SWIFT MT103, pacs.008 ISO
  20022, RTGS ZA/EU/US/GB, Tron/BTC settlement where sovereign).
- Dispatch messages through KoreOrchestrator under
  RailDispatcher/CorridorRouter policy.
- Operate the card-scheme flows through KoreCard and the
  CardManagementPortal.
- Execute Sentinel playbooks under incident conditions; act as the
  first-responder tier for KorePulse red-events.
- Act as the 24×7 Sovereign Duty Officer rotation, owning the
  runtime posture of the Kore Nation between Board sittings.
- Maintain the bank-liaison desks with correspondent institutions
  and act as the human escalation path on GBCC corridor issues.

### 8.3 Entitlement Scopes

```
ops.corridor.{operate|suspend|restore}
ops.payment.{book|cancel|reverse-under-policy}
ops.dispatch.{send|retry|hold}
ops.cardscheme.{read|authorise-under-policy}
ops.sentinel.playbook.{execute|pause|escalate}
ops.incident.{declare|firstresponder|handover-to-commander}
ops.watch.{stand|handover}
corridor.{kn-zar-za|kn-usd-us|kn-eur-eu|kn-gbp-gb|kn-jpy-jp|kn-aed-ae|kn-sgd-sg}.{read|operate}
dispatch.{swift|iso20022|rtgs|card|sovereign}.{send|hold}
card.{issuance|authorisation|settlement|chargeback}.{operate}
watch.duty.{stand|relieve}
```

### 8.4 KoreID Role Claim Schema (OPS)

```
{
  "family": "OPS",
  "corridors_approved": ["KN-ZAR-ZA", "KN-USD-US"],
  "value_band": "≤ USD 10M",
  "duty_watch_authorised": true,
  "cardscheme_tiers": ["T2", "T3"],
  "can_operate": true,
  "can_change": false,
  "can_attest": false,
  "incident_firstresponder_authorised": true
}
```

### 8.5 Doctrinal Boundaries

- An OPS role-holder **must not** change production code or
  configuration. Operative remediation is strictly runtime-scope:
  hold, retry, reverse-under-policy, escalate to TEC.
- An OPS role-holder **must not** issue or sign a credential (GOV
  only).
- An OPS role-holder **must not** seal an examination envelope or
  mutate the registry (ADM/GOV only).
- An OPS role-holder **must not** cross a corridor, value band, or
  card-scheme tier they are not bound to; the EntitlementResolver
  fails-closed on any such attempt with `policy.denied.scope_breach`.

## 9. Role × Level Matrix

Every role family is issued across the same five Academy levels
defined in KN-WP-022 § 4. Not every combination is meaningful: the
table below names the **attestable cells** of the matrix — the ones
that the Academy actually issues.

| Family | Associate | Practitioner | Engineer | Architect | Sovereign Auditor |
|---|---|---|---|---|---|
| TEC | ✅ (observe repo, read-only merge reviewer) | ✅ (trusted merger, policy-gated) | ✅ (module engineer of record) | ✅ (cross-module architect) | ✅ (auditor of engineering posture) |
| ADM | ✅ (candidate handler, read-only registry) | ✅ (registry mutator, envelope preparer) | ✅ (registry architect, filings lead) | ✅ (regulatory-filings architect) | ✅ (auditor of registry & filings) |
| GOV | — *(Governance is never issued at Associate level)* | — *(no Practitioner GOV)* | — *(no Engineer GOV)* | ✅ (Board member, Architect-level organ) | ✅ (Sovereign Auditor, full organ authority) |
| OPS | ✅ (corridor observer, read-only) | ✅ (corridor operator, policy-gated) | ✅ (lead operator / SCR Engineer) | ✅ (corridor architect, cross-corridor authority) | ✅ (auditor of operating posture) |

The absence of Associate / Practitioner / Engineer GOV credentials is
constitutional: Governance is an **approving** family, and the
Academy's doctrinal position is that approval authority must never be
held at operational level. GOV credentials are issued exclusively at
Architect and Sovereign Auditor levels, and always following a named
sponsoring institution or sovereign body.

## 10. Separation of Duties & Concurrent Holdings

The following concurrent-holding rules are enforced by the
EntitlementResolver at runtime. Violations fail the request with
`policy.denied.separation_of_duties`.

| Concurrent Holdings | Permitted? | Doctrine |
|---|---|---|
| TEC + ADM on the same track | ✅ | Allowed; ADM role supplies the registry/filings capacity a TEC lead frequently needs. |
| TEC + OPS on the same corridor | ❌ | Forbidden; prevents a TEC from quietly operating the corridor they engineered. |
| TEC + GOV on a module the TEC has change authority over | ❌ | Forbidden at the matter-level; the GOV role-holder must recuse from any decision touching that module. |
| ADM + GOV | ✅ with recusal | Allowed; the ADM prepares, the GOV signs, but the GOV-signer may never sign a matter where they authored the ADM submission. |
| OPS + GOV | ❌ | Forbidden; an operator may not sit in judgement on the corridor they operate. |
| ADM + OPS | ✅ | Allowed; ADM back-office + OPS front-office is a routine combined role in smaller correspondent institutions. |
| Four-family simultaneous | ❌ | Forbidden absolutely; no human may hold active TEC, ADM, GOV, and OPS claims at once under any circumstances. |

Every concurrent holding is annotated on the KoreID persona and
evaluated by the EntitlementResolver on every request.

## 11. Persona Binding & KoreID Role Claims

A role family is not a tag — it is a first-class claim on a KoreID
persona, signed by the Academy Board and co-signed by the persona's
holder. The claim carries:

- **Family code** (`TEC` | `ADM` | `GOV` | `OPS`).
- **Organ references** (for GOV: board / council / adjudication
  panel; for OPS: duty-watch desk; for ADM: secretariat desk).
- **Track and level applicability** (which KN-WP-022 tracks and
  levels this family claim composes with).
- **Corridor / value-band applicability** (for OPS; absent for GOV).
- **Recusal register pointer** (for GOV; absent for others).
- **Concurrent-holding register** (list of other active family
  claims on the same persona, with compatibility attestation).

Claim issuance is a **two-envelope** operation: the Academy issues a
*track credential envelope* (already defined in KN-WP-022 § 12) and a
*role claim envelope* bound to it by content-hash. The persona is
entitled only when both envelopes are valid.

## 12. Entitlement Composition at Runtime

When a request lands on KoreNet.API, the EntitlementResolver composes
— in this order — six inputs to produce an EntitlementDecision:

1. **KoreID persona** — is the LICK signature valid and the persona in
   good standing?
2. **KoreNation jurisdiction** — is the persona permitted to act in
   this jurisdiction today? (sanctions, treaty, licence)
3. **Sentinel enforcement** — is the persona under any active hold,
   warning, or escalation?
4. **Hummingbird behavioural score** — is the persona within
   behavioural tolerances?
5. **Academy track credential** — does the persona hold a live
   credential on the track and at the level required by the operation?
6. **Role-family claim** — is the operation within the capacity
   asserted by the persona's role family claim, and is any required
   concurrent-holding compatibility satisfied?

The decision is fail-closed on any of the six; the response carries
the specific denial reason (`policy.denied.jurisdiction`,
`policy.denied.no_credential`, `policy.denied.role_family`,
`policy.denied.separation_of_duties`, etc.) for audit, but never a
verbose leakage of the internal state.

## 13. Examination & Laboratory Corridors

The Academy does not issue a role-family claim on the strength of a
track credential alone. Each family has its own examination and
laboratory corridor:

| Family | Written Paper | Laboratory Corridor | Viva |
|---|---|---|---|
| TEC | Code-level questions on production source, contract design, migration safety, incident post-mortem analysis | `akskoreneet-lab` corridor: write a real patch, pass the GOVERNANCE_PIPELINE through canary, demonstrate MTTR on a synthetic incident | Engineering-of-record defence in front of Architect + Sovereign Auditor |
| ADM | Registry hygiene, envelope sealing protocol, regulator-filing doctrine, SRA submission mechanics, KoreChain anchoring of registry events | `akskoreneet-admin-lab` corridor: prepare a sealed examination envelope end-to-end; prepare a regulator filing with synthetic evidence | Registry-of-record defence in front of GOV quorum |
| GOV | Sovereign doctrine, constitutional law of the Kore Nation, jurisdiction treaty law, Bond-of-Honour case law, recusal doctrine | `akskoreneet-gov-chamber`: sit as a shadow Board member on three live cases with full recusal discipline; author one SRA section under review | Sovereign defence in front of the full Council |
| OPS | Corridor doctrine, Sentinel playbook execution, incident first-response, card-scheme dispute mechanics, duty-watch protocol | `akskoreneet-ops-corridor`: operate a live corridor under simulated load with fault-injection; execute a Sentinel playbook against an injected incident; stand a four-hour duty watch | Operating-of-record defence in front of TEC Architect + GOV Auditor |

Every laboratory corridor run is KoreChain-anchored with inputs,
intermediate state, and outputs; the examination envelope binds the
run hash into the credential.

## 14. Bond of Honour (Role-Specific)

Every role-holder at Engineer-equivalent and above signs a family-
specific Bond of Honour. The Bond is LICK-signed, KoreID-bound, and
KoreChain-anchored. Its text is family-specific:

- **TEC Bond** — commits the holder to the Safety Doctrine
  (fail-closed, evidence-driven, KoreChain-anchored change), to
  dual-review discipline, to MTTR accountability, and to honest
  post-mortem authorship.
- **ADM Bond** — commits the holder to registry hygiene, seal
  integrity, filings honesty, and absolute neutrality on the merits
  of any candidate whose file they handle.
- **GOV Bond** — commits the holder to recusal discipline, to the
  sovereign doctrine of the Kore Nation, to the primacy of evidence
  over opinion, and to the constitutional boundary between
  governance and operation.
- **OPS Bond** — commits the holder to corridor discipline, to
  policy-obedient operation, to first-responder candour, and to
  the absolute separation between operating and approving.

Breach of a Bond is grounds for immediate revocation and referral to
the Sovereign Adjudication Panel.

## 15. Evidence Envelope Extension

Every role-claim envelope carries the following canonical shape. It
is signed by the Academy Board, co-signed by the persona holder, and
KoreChain-anchored.

```
{
  "role_claim_id": "kn-role-2026-000812",
  "holder_kore_id": "kid_7F2A4C9E3B1D8F5A",
  "family": "OPS",
  "bound_credentials": [
    {
      "credential_id": "kn-acad-cred-2026-000137",
      "track": "SCR",
      "level": "Practitioner"
    }
  ],
  "scope": {
    "corridors": ["KN-ZAR-ZA", "KN-USD-US"],
    "value_band": "≤ USD 10M",
    "cardscheme_tiers": ["T2", "T3"],
    "duty_watch_authorised": true
  },
  "concurrent_holdings": [
    { "role_claim_id": "kn-role-2026-000810", "family": "ADM", "compatibility": "OK" }
  ],
  "bond_of_honour": {
    "family_bond": "OPS",
    "signature": "bond-hs256:k3nRoleBond2026_c9a7f2e4b8d3a5c8b3e7d2f9b7e4a9c3d8f2e1f2a3b4c5d6",
    "signed_at": "2026-04-19T13:14:00Z"
  },
  "issued_at": "2026-04-19T13:14:00Z",
  "valid_until": "2027-10-19T13:14:00Z",
  "reattest_at": "2027-01-19T13:14:00Z",
  "board_quorum": {
    "signatures": [
      "kid_SA1:MEQCIG8fP3nL2vQ7tYx9jK4mR1sWeDhB5cZy0uA3pN6qH8bC",
      "kid_SA2:MEUCIQDj7kR2mX9vP8wT1nB4cY5sAe0hF3zK6pL9qR2uW5dN",
      "kid_SA3:MEUCIE1pK9oX4mQ3nB7vP2wR8sT5uC6yH0zA9jL4kN1eF7gD"
    ],
    "minute_ref": "kn-acad-min-2026-000051"
  },
  "lick_signature": "lick-hs256:k3nRoleClaim2026_d8b5e2a9c7f4a7f3c8e2b1d9f4a6c5e8b2d7f1a9c4e6b8d3",
  "kore_chain_anchor": {
    "tx_id": "0x7f2a4c9e3b1d8f5ab5c2e8d1f4a7b9c3e6d5f8a1b4c7e2d9f3a6b8c1e4f7d5a2",
    "merkle_proof": "a8437843cad2d7f1a9c4e6b8d3f5a2c9e7b1d4a7f3c8e2b1d9f4a6c5e8b2d7f1",
    "block_height": 7_438_902
  }
}
```

The envelope is immutable once signed. Re-attestation produces a new
envelope chained by hash to the prior one. Revocation produces a
terminal revocation envelope that closes the chain.

## 16. Continuous Re-Attestation (Role-Aware)

Re-attestation cadence composes with the track-credential cadence in
KN-WP-022 § 9. The role-claim envelope re-attests on whichever is
sooner of: (a) the underlying track credential's re-attestation
deadline, or (b) the family-specific cadence below.

| Family | Re-attestation cadence |
|---|---|
| TEC | 6 months for Engineer/Architect; 9 months for Practitioner |
| ADM | 9 months |
| GOV | 3 months |
| OPS | 6 months; 3 months for duty-watch-authorised |

Re-attestation is a targeted re-examination drawn from (i) production
deltas affecting the family's capacity, (ii) Sentinel incidents
attributable to the holder's cohort, (iii) recusal-register
additions for GOV holders, (iv) corridor changes for OPS holders,
and (v) a random sample from the family's versioned question bank.

## 17. Audit & Regulatory Posture

The role-family doctrine is structurally aligned with the following
external reference frameworks. Alignment is architectural, not a
certification claim; the Academy maintains the mapping in the SRA
evidence pack and refreshes it each quarter.

- **ISO/IEC 17024** — Personnel certification bodies (role
  definitions, impartiality, separation of duties).
- **ISO/IEC 27001 A.6.1.2 & A.6.1.4** — Segregation of duties; contact
  with authorities.
- **NIST SP 800-181 (NICE Framework)** — Work role taxonomy
  cross-walk.
- **COBIT 2019 APO07** — Managed human resources (role, skill, role-
  conflict).
- **Basel Committee, Principles for the Sound Management of
  Operational Risk** — Role and accountability doctrine.
- **SWIFT Customer Security Programme (CSP) Principle 5.1** —
  Segregation of duties for SWIFT-touching operators.
- **FATF Recommendation 18** — Internal controls and separation for
  correspondent banking operations.

Every quarterly Sovereign Readiness Attestation (SRA) carries the
role-family inventory snapshot, the active concurrent-holdings
register, the recusal register, and the Bond-of-Honour roster.

## 18. Governance & Sovereign Accountability

KoreNet Certification — Role Families reports into the Kore Society
Sovereign DAO Cooperative through the GOVERNANCE_PIPELINE at
`docs/GOVERNANCE_PIPELINE.md`. It has no independent authority to
issue role claims outside the quorum-signed Board pathway.

Governance touchpoints:

- **Board of Examiners.** The Board is the quorum that issues,
  downgrades, and revokes role claims. Board sittings carry a
  minute that is LICK-signed and KoreChain-anchored.
- **Sovereign Council.** The Council approves any change to the
  role-family taxonomy itself — the four families, the
  concurrent-holding rules, and the separation-of-duties matrix
  in § 10. Taxonomy changes require a unanimous Council vote.
- **KoreNation Jurisdiction Officers.** GOV role-holders inside
  KoreNation curate the jurisdiction matrix and the treaty
  credential catalogue; they are the Academy's counterpart on the
  sovereign-jurisdiction axis.
- **Sovereign Adjudication Panel.** Bond breaches, recusal disputes,
  and separation-of-duties breaches are adjudicated here; every
  outcome is anchored on KoreChain and referenced in the next SRA.

## 19. Rollout & Operating Cadence

KoreNet Certification — Role Families is live. The table below names
the current production cadence.

| Cycle | Cadence | Output |
|---|---|---|
| Role-claim intake | Monthly | Persona → role-claim enrolments |
| Family examination papers | Weekly | Sealed family-specific papers |
| Laboratory corridor runs | Continuous | Per-candidate family-lab runs |
| Board sittings for role claims | Fortnightly | Role-claim issuance minutes |
| Re-attestation | Rolling | Per-claim delta papers |
| Taxonomy review (Council) | Annually | Ratified taxonomy & SoD matrix |
| Recusal-register audit | Quarterly | Registrar-certified recusal census |
| Bond-of-Honour roster publication | Annually | Published roster (Engineer+ holders) |
| Sovereign Readiness Attestation | Quarterly | Role-family contribution to SRA |

## 20. Closing Statement

The Kore Nation's authority to act is not a property of an
organisation chart and not a property of a seniority ladder. It is a
property of the four role families, the credentials that bind them
to named personas, and the cryptographic envelopes that make every
act of state verifiable, auditable, and — if necessary — revocable.

This paper completes the certification corpus of the Kore Nation:
the Academy (KN-WP-022) along the seniority axis, the KoreChain-DLT
Certification (KN-WP-023) along the substrate axis, and KoreNet
Certification — Role Families (this paper, KN-WP-024) along the role
axis. The three axes compose at runtime through the
EntitlementResolver, and their composition is the sovereign act of
the Kore Nation expressed in code.

Where this paper and the running platform diverge, the platform is
the authority. The role-family doctrine is a mirror of the platform
it attests against, and its highest duty is to remain faithful to
that mirror.

---

*End of paper.*
