# Kore Academy — Identity, Signing and Access — Engineer (KN-E-IAS) — Case Defence Scenarios

## 1. Abstract

These case scenarios test the engineer's ability to defend redesign decisions in
the IAS track when operational evidence shows control weakness or ambiguity.

## 2. Sovereign Pillars

1. Engineers must justify both the control and the recovery path.
2. Incidents are opportunities for sharper boundaries, not looser ones.
3. Evidence continuity cannot be traded for implementation speed.
4. Chain anchoring and retention are architectural concerns.
5. Bond of Honour implications must be stated when operator conduct contributed.

## 3. Case Defence Format

Candidates receive a complex failure narrative, then defend diagnosis,
containment, redesign, and evidence consequences before a panel.

The panel should require a complete engineering defence: decisive defect,
hardening principle, proving test, residual risk, and rollback path. A
candidate who only describes the failure has not completed the Engineer task.

## 4. Cases

### 4.1 IAS-E-01 — Revocation Cache Split-Brain

Scenario: two corridor regions disagree about revocation freshness and one
region continues admitting requests already denied in the other.

Model defence path: contain the admitting region, freeze affected authorities if
needed, reconcile authoritative revocation state, preserve evidence, and redesign
propagation observability.

Failure modes & pitfalls: candidate treats split-brain as a temporary cache bug,
widens restoration before revocation truth is re-established, or fails to say
what proving test would confirm the redesign.

### 4.2 IAS-E-02 — Overbroad Restoration Workflow

Scenario: an automated restoration path reinstates historical corridor scopes
after successful device re-attestation without checking later policy changes.

Model defence path: suspend the workflow, narrow restoration, re-evaluate all
restored scopes, and redesign the approval boundary.

Failure modes & pitfalls: candidate accepts historical scope replay as harmless,
forgets policy drift since the earlier grant, or omits a rollback plan for scopes
already widened illegitimately.

### 4.3 IAS-E-03 — Proof Anchor Present, Dossier Incomplete

Scenario: a material denial was anchored on KoreChain, but the archive dossier
lacks the behavioural telemetry that justified the denial.

Model defence path: classify the evidence gap, prevent similar incomplete packs,
and explain why immutable anchoring does not cure incomplete collection.

Failure modes & pitfalls: candidate treats the chain anchor as complete defence,
understates the missing behavioural telemetry, or fails to specify the retention
and collection redesign that would prevent recurrence.

### 4.4 IAS-E-04 — Policy-Hash Rollover Accepts Stale Envelopes

Scenario: a policy-hash change deploys cleanly, but stale LICK envelopes remain
admissible long enough to create bounded-authority ambiguity.

Model defence path: harden rollover rules, define the validity boundary, and
prove the redesign under staggered deployment conditions.

Failure modes & pitfalls: candidate proposes a clean cutover that ignores mixed
deployment reality, fails to define stale-envelope rejection clearly, or omits
the proving test for staggered rollout safety.

### 4.5 IAS-E-05 — Auth-Plane Telemetry Suppression Hides Silent Denials

Scenario: denials still occur, but telemetry loss weakens later explanation and
reviewability enough to create constitutional visibility failure.

Model defence path: restore telemetry as a protected evidence surface and prove
that suppression cannot silently erase reviewable denial context.

Failure modes & pitfalls: candidate treats telemetry as an operational nicety,
focuses on uptime instead of reviewability loss, or forgets to specify the
protected evidence path that survives later challenge.

### 4.6 IAS-E-06 — Directory Reconciliation Expands Sovereign Scope Illegitimately

Scenario: an external directory reconciliation job resolves conflict by granting
the broader combined scope rather than the narrower sovereignly justified one.

Model defence path: subordinate external data properly, narrow the authority
decision, and provide a safe rollback for already-expanded scopes.

Failure modes & pitfalls: candidate treats broader combined scope as pragmatic,
fails to preserve a bounded rollback for already-expanded entitlements, or does
not say what authoritative source outranks the external directory.

## 5. Panel Challenge Prompts

Panels should press candidates on:

1. The single disqualifying design defect.
2. The hardening principle rather than the patch alone.
3. The proving test that confirms the redesign.
4. The evidentiary or authority harm if the defect persists.
5. The rollback path if the hardening fails in production.

Panels should also force candidates to state the narrowest redesign that closes
the defect, the exact proving test that would falsify their proposal, and the
retention or anchoring consequence if the current design remains in service.

## 6. Composite Defence Drill

Combine split-brain revocation with overbroad restoration so the candidate must
sequence containment before redesign.

The panel should also require the candidate to say which authority surface must
be frozen first, which redesign can safely wait, and what packet would be needed
before already-restored scopes could be reviewed or reversed lawfully.

## 7. Evidentiary Recording and Retention

All defended cases must cite expected artefacts, retention impact, and whether
KoreChain anchoring is mandatory, recommended, or already complete.

The record should also preserve the decisive defect named, the proving test the
candidate proposed, the rollback threshold, and the exact prompt that exposed
overbroad redesign if the candidate drifted into it.

## 8. Panel Notes

Reward coherent design remediation and penalise fixes that preserve uptime while
weakening reviewability, denial strength, or authority bounds.

Top marks go to candidates who defend why their design survives hostile review,
not only why it appears plausible in friendly workflow playback.

## 9. Closing Statement

Engineer viva success depends on showing that redesign strengthens sovereign
control rather than masking failure.