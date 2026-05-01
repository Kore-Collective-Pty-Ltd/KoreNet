# KoreChain-DLT — External Anchors — Sovereign Auditor (KN-SA-DLT-EA) — Laboratory Runbook

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory component of the KoreChain-DLT
External Anchors Sovereign Auditor credential (`KN-SA-DLT-EA`). It covers the sandbox corridor
topology, the fifteen-item pre-flight checklist, ten numbered audit exercises (L-01 through L-10),
three advanced exercises for Board-progression preparation, laboratory invariants, incident
doctrine, and the submission and evaluation rubric.

Candidates arrive at the laboratory already holding the Architect tier credential. They have
operational familiarity with the corridor. In the laboratory they exercise the auditor role —
reviewing evidence, assembling AuditBundles, issuing findings, and drafting audit opinions — not
the operator role. The invigilator does not assist with evidence interpretation; candidates must
demonstrate independent judgement throughout.

The runbook is part of the six-artefact credential pack for `KN-CM-DLT-EA-SA-001`. Candidates
must read the handbook (`02-handbook.md`) in full before attending their first laboratory session.
No exercise commences until the pre-flight attestation is accepted by the invigilator.

---

## 2. Sovereign Pillars

1. External chain adapter topology and custody.
2. Anchor transaction lifecycle — submit, confirm, prove.
3. Fee market posture and sovereign budget envelope.
4. Re-org tolerance and confirmation depth discipline.
5. Chain-specific forensics and evidence retrieval.
6. Recovery under external network stress.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

Pillar seven is the governing meta-pillar for every exercise in this runbook. Every pass criterion
is stated as an evidentiary outcome, not a process outcome. A candidate who completes all procedure
steps but cannot produce a sovereign-signed AuditBundle artefact does not pass the exercise.
Faculty may not award partial marks for incomplete evidence packages.

---

## 3. Corridor Topology

### 3.1 Sandbox corridor

Candidates work on the sovereign sandbox corridor `corridor:sandbox:external-anchors-sa`. This
corridor is isolated from production. Its external chain connections are test-network connections
— Bitcoin testnet4, Ethereum Sepolia, TRON Nile. Anchor transactions submitted on this corridor
are not published to production public chains and carry no financial consequence.

### 3.2 Sandbox credentials

Each candidate receives the following at cohort opening:

- KoreID persona: `persona:kn:sandbox:external-anchors:sa:candidate-<NNN>`
- Corridor scope: `corridor:sandbox:external-anchors-sa`
- Auditor LICK key family: `lick-family:sandbox:external-anchors:sa:candidate-<NNN>`
- Read API token: provided on engagement-open communication
- Gateway URL: `https://sandbox.korenet.kn/external-anchors/api/v1`

Credentials are rotated at cohort close. Candidates do not share credentials. A candidate whose
credentials are compromised must notify the invigilator immediately; session time is not paused
during a credential rotation, so candidates must protect their keys diligently.

### 3.3 Pre-provisioned evidence population

The sandbox corridor is pre-provisioned with a synthetic evidence population covering 30 days of
anchor operations across all three external chains. The population includes:

- Approximately 2,880 `ExternalAnchorPayload` records (one per 15-minute anchor cadence).
- Corresponding Bitcoin adapter, Ethereum adapter, and TRON adapter confirmation records.
- A pre-computed `ForensicLedger` index covering all anchor transactions in the population.
- A pre-populated `SovereignBudgetBook` with fee expenditure records across the 30-day window.
- `ExternalChainObserver` co-signatures for all but a small intentional subset used in exercises
  L-05 and L-08.
- A current `CrossChainBridgePosture` document and an expired one used in exercise L-07.
- A `SovereignInterventionLog` with three triggered and resolved events and one open event used
  in exercise L-10.
- A set of intentional evidence anomalies distributed across the population for discovery in
  exercises L-03 and L-10.

The invigilator holds the anomaly manifest. Candidates are not informed of the anomaly count or
distribution in advance. Discovery completeness forms part of the exercise mark.

### 3.4 Prohibited actions in the sandbox

The following actions are prohibited and constitute a laboratory invariant breach:

1. Attempting to modify any evidence record in the pre-provisioned population.
2. Submitting a live anchor transaction to any external test network outside an exercise that
   explicitly requires it.
3. Sharing credentials with any other candidate.
4. Accessing the invigilator console or the anomaly manifest by any means.
5. Accessing any external resource not listed in the approved reference materials (the six
   artefact files of this credential pack).

A laboratory invariant breach is treated as a Bond of Honour breach and is escalated immediately
to the Board of Examiners. The invigilator has authority to remove the candidate from the session.

---

## 4. Pre-Flight Checklist

Before commencing any exercise, each candidate must complete and attest to the following
fifteen-item pre-flight checklist. The checklist is submitted as a signed text artefact via the
gateway before the first exercise commences. The pre-flight attestation must bear the candidate
LICK signature at HMAC-SHA256 floor minimum.

| Item | Check | Required evidence |
|---|---|---|
| PF-01 | Candidate credentials are loaded in `korecli` configuration | `korecli auth status` output |
| PF-02 | Gateway URL resolves and returns HTTP 200 on health endpoint | `curl -s <gateway>/health` response |
| PF-03 | Auditor LICK key family is active and not expired | `korecli lick status --family <family>` output |
| PF-04 | Read API token carries the `audit:read` scope | Token decode showing scope claim |
| PF-05 | Sandbox corridor is reachable on the anchor API namespace | `korecli corridor status` output |
| PF-06 | Pre-provisioned evidence population is indexed (count > 2800) | `korecli audit population-count` output |
| PF-07 | `ForensicLedger` index is current (last index < 5 minutes ago) | `korecli forensic-ledger status` output |
| PF-08 | `SovereignBudgetBook` is accessible and contains 30-day data | `korecli budget-book query --window 30d` output |
| PF-09 | `ExternalChainObserver` endpoint is reachable on all three chains | Observer health check for BTC, ETH, TRON |
| PF-10 | `CrossChainBridgePosture` document is readable by the audit role | `korecli bridge-posture get` output |
| PF-11 | `SovereignInterventionLog` is accessible and lists at least one event | `korecli intervention-log list` output |
| PF-12 | Candidate workspace is clean (no artefacts from a prior session) | Directory listing of workspace |
| PF-13 | Bond of Honour is affirmed for this laboratory session | Signed affirmation timestamp |
| PF-14 | Time synchronisation with the gateway NTP source is within 2 seconds | `korecli ntp-status` output |
| PF-15 | Candidate can locate handbook §5.3 (AuditBundle completeness criteria) | Declaration in attestation text |

A candidate who cannot complete all fifteen items does not commence exercises. A partial pre-flight
is not acceptable. If any item fails, the candidate reports to the invigilator before proceeding.

---

## 5. Exercises

### L-01 — Review an External Anchor Attestation Bundle

**Outcome mapping.** LO-EA-SA-01, LO-EA-SA-05.

**Objective.** The candidate retrieves a complete `ExternalAnchorPayload` attestation bundle from
the sandbox registry, validates its structural integrity, verifies the LICK co-signatures, and
produces a signed audit finding confirming the bundle is Board-ready or identifying specific
deficiencies with sufficient precision for regulatory submission.

**Pre-conditions.**

- Pre-flight checklist PF-01 through PF-15 completed and attested.
- Candidate has identified at least one attestation bundle with `bundle_state=PENDING_AUDIT`.
- Candidate auditor LICK key family is active.
- Candidate has read handbook §4.1 (ExternalAnchorPayload) and §5.3 (AuditBundle criteria).

**Sovereign commands.**

```
korecli audit attestation-bundle list --state PENDING_AUDIT --chain all
korecli audit attestation-bundle retrieve --bundle-id <BUNDLE_ID>
korecli audit attestation-bundle verify-structure --bundle-id <BUNDLE_ID>
korecli audit attestation-bundle verify-signatures --bundle-id <BUNDLE_ID> \
  --lick-floor HMAC-SHA256 --lick-ceiling RSA-4096
korecli audit attestation-bundle sign-finding --bundle-id <BUNDLE_ID> \
  --outcome <PASS|DEFICIENT> --notes "<narrative>"
```

**Expected output.** The `retrieve` command returns a JSON object containing: `bundle_id` (UUIDv4),
`external_chain` (one of `bitcoin`, `ethereum`, `tron`), `anchor_tx_id`, `korenet_root_hash`,
`co_signatures` (array of at least two external observer signatures), `created_at`, and
`retention_policy=7y`. The `verify-signatures` command returns `lick_valid=true` for each
co-signature when the floor is met. The `sign-finding` command returns `finding_id` (UUIDv4) and
`signed_at` timestamp.

**Completion standard.** The candidate has produced a signed `finding_id` with a narrative that:
(a) identifies the external chain, (b) states whether the bundle is Board-ready, (c) cites pillar
seven, and (d) records the LICK verification outcome. The finding must be retrievable via
`korecli audit finding get --finding-id <ID>`. Narrative must be a minimum of 150 words.

**Evidence artefacts.**

- `attestation-bundle retrieve` output saved as `L-01-bundle-retrieve.json`
- `attestation-bundle verify-signatures` output saved as `L-01-sig-verify.json`
- `audit finding get` output saved as `L-01-finding.json`
- Candidate-authored narrative saved as `L-01-narrative.md` (minimum 150 words)

**Common errors.**

- Selecting a bundle with `bundle_state=ARCHIVED` and attempting to audit it — archived bundles
  are read-only and cannot receive new findings.
- Omitting the `--lick-floor` flag — without the floor specifier the verify command defaults to
  SHA-256 only and will not validate RSA-4096 co-signatures correctly.
- Writing a finding narrative that describes verification steps rather than audit outcome — the
  finding must state a conclusion, not a procedure.

---

### L-02 — Verify Cross-Chain Evidence Chain-of-Custody

**Outcome mapping.** LO-EA-SA-02, LO-EA-SA-09.

**Objective.** The candidate selects a KoreChain root hash from the pre-provisioned population and
traces the complete chain-of-custody from the KoreChain root through the external anchor
transaction to the confirmation record on the external chain. The candidate identifies any break
in the chain, quantifies the evidentiary risk of each break, and certifies the custody record.

**Pre-conditions.**

- Pre-flight completed and attested.
- Candidate has identified a root hash whose anchor transaction is in `state=CONFIRMED`.
- `ForensicLedger` index is current (verified in PF-07).
- Candidate has read handbook §6.2 (Chain-of-Custody doctrine).

**Sovereign commands.**

```
korecli forensic-ledger query --root-hash <HASH> --output full
korecli audit chain-of-custody trace --root-hash <HASH> --chain all
korecli audit chain-of-custody verify-links --trace-id <TRACE_ID>
korecli audit chain-of-custody certify --trace-id <TRACE_ID> \
  --outcome <INTACT|BROKEN> --break-point "<description>"
```

**Expected output.** The `trace` command returns a `trace_id` (UUIDv4) and a `links` array. Each
link contains: `link_type` (one of `korenet_root`, `anchor_submission`, `mempool_acceptance`,
`confirmation`, `compaction_record`), `timestamp`, `chain`, `hash`, and `lick_signature`. A
missing link returns `link_present=false`. The `verify-links` command returns
`chain_intact=true` or `chain_intact=false` with a `first_break` field identifying the first
broken link.

**Completion standard.** The candidate has run all four commands and produced a chain-of-custody
certification record citing: (a) the root hash, (b) the external chain(s) involved, (c) whether
the chain is intact, (d) the break point if broken with a quantified evidentiary risk statement,
and (e) the pillar satisfied — pillar five for chain-specific forensics, pillar seven for Board
readiness. The certification must be signed at HMAC-SHA256 floor.

**Evidence artefacts.**

- `forensic-ledger query` output saved as `L-02-forensic-query.json`
- `chain-of-custody trace` output saved as `L-02-custody-trace.json`
- `chain-of-custody verify-links` output saved as `L-02-link-verify.json`
- `chain-of-custody certify` output saved as `L-02-certification.json`
- Candidate-authored custody narrative saved as `L-02-narrative.md` (minimum 150 words)

**Common errors.**

- Tracing only the Bitcoin anchor and omitting Ethereum and TRON links where the same root was
  anchored to multiple chains — the trace must cover all chains in the population for that root.
- Treating `link_present=false` as a pass if the anchor SLO window has not yet expired — the
  candidate must check the SLO window against the `created_at` timestamp before certifying.
- Certifying a broken chain as Board-ready — pillar seven requires explicit acknowledgement of
  each break and a risk quantification before any Board-ready certification is issued.

---

### L-03 — Audit External Anchor Registry Completeness

**Outcome mapping.** LO-EA-SA-01, LO-EA-SA-10.

**Objective.** The candidate audits the completeness of the external anchor registry for a
specified 24-hour window from the pre-provisioned population. The candidate verifies that the
expected number of anchor records is present (96 records at the 15-minute cadence per chain per
day), identifies any missing records, determines the gap type for each, and records a completeness
finding for each chain separately and in aggregate.

**Pre-conditions.**

- Pre-flight completed.
- Candidate selects a 24-hour window by date from the population (any day in the 30-day set).
- Candidate understands the 15-minute anchor cadence (96 records per 24 hours per chain).
- Candidate has read handbook §4.3 (AnchorRateLimit) and §7.1 (Completeness criteria).

**Sovereign commands.**

```
korecli audit registry completeness-check --window 24h --date <YYYY-MM-DD> --chain all
korecli audit registry gap-analysis --window 24h --date <YYYY-MM-DD> --chain all
korecli audit registry classify-gaps --analysis-id <ANALYSIS_ID>
korecli audit registry finding --analysis-id <ANALYSIS_ID> \
  --completeness-pct <N> --notes "<narrative>"
```

**Expected output.** The `completeness-check` command returns: `expected_count`, `actual_count`,
`completeness_pct`, and a `missing_slots` array per chain. The `gap-analysis` command returns
each gap with: `gap_id`, `chain`, `slot_time`, `gap_type` (one of `no_submission`,
`pending_confirmation`, `rejected_fee`, `reorg_rollback`). The `classify-gaps` command returns a
`gap_classification_summary` with counts per `gap_type` and per chain.

**Completion standard.** The candidate has produced a completeness finding with: (a) exact
completeness percentage per chain, (b) gap classification breakdown, (c) identification of which
gap types require SovereignIntervention review, and (d) recommendation for escalation or no
further action. The finding must cite the applicable regulatory anchor (EU MiCAR or FATF Rec 15
as appropriate to the gap type).

**Evidence artefacts.**

- `completeness-check` output saved as `L-03-completeness.json`
- `gap-analysis` output saved as `L-03-gap-analysis.json`
- `classify-gaps` output saved as `L-03-gap-classification.json`
- `registry finding` output saved as `L-03-finding.json`
- Candidate completeness narrative saved as `L-03-narrative.md` (minimum 200 words)

**Common errors.**

- Counting only the KoreChain records and not the external chain confirmation records — a complete
  audit requires both the submission record and the confirmation record.
- Classifying a `pending_confirmation` gap as a regulatory breach when the SLO window has not yet
  expired — the gap type carries a time dimension that must be evaluated against the SLO.
- Failing to cite a regulatory anchor in the finding narrative — every completeness finding must
  be anchored to a specific regulatory instrument with the exact instrument name.

---

### L-04 — Check SLO Compliance for External Anchors

**Outcome mapping.** LO-EA-SA-02, LO-EA-SA-08.

**Objective.** The candidate reviews SLO compliance for the `AnchorWallet`-funded external anchor
operations across a 7-day window. The sovereign SLO requires anchor submission within 90 seconds
of the cadence tick and on-chain confirmation within 300 seconds. The candidate identifies all SLO
breaches, classifies them by severity using the handbook matrix, and produces a Board-format SLO
compliance report suitable for immediate submission.

**Pre-conditions.**

- Pre-flight completed.
- Candidate selects a 7-day window from the population.
- Candidate has reviewed the SLO table in the handbook (§7.2) before commencing.
- Candidate understands the severity tiers: minor (submission 90–180s or confirmation 300–600s),
  major (submission 180–360s or confirmation 600–900s), critical (submission >360s or
  confirmation >900s or missing entirely).

**Sovereign commands.**

```
korecli audit slo check --window 7d --start-date <YYYY-MM-DD> --chain all
korecli audit slo breach-list --slo-check-id <CHECK_ID>
korecli audit slo classify-breaches --slo-check-id <CHECK_ID>
korecli audit slo board-report generate --slo-check-id <CHECK_ID> --format markdown
```

**Expected output.** The `slo check` command returns: `check_id`, `window_start`, `window_end`,
`total_anchors`, `submission_breach_count`, `confirmation_breach_count`, `slo_compliance_pct`.
The `breach-list` command returns each breach with: `breach_id`, `chain`, `slot_time`,
`breach_type` (one of `submission_late`, `confirmation_late`, `both`), `latency_seconds`. The
`classify-breaches` command groups breaches by `severity` (one of `minor`, `major`, `critical`).
The `board-report generate` command produces a structured markdown document with SLO compliance
summary, breach table, trend analysis, and recommended actions.

**Completion standard.** The candidate has produced a Board-format SLO compliance report that:
(a) states the compliance percentage per chain, (b) classifies all breaches by severity using the
handbook thresholds, (c) identifies the chain with the worst performance, (d) cites the SLO values
(90s submission, 300s confirmation) by name, and (e) includes at least one recommended corrective
action per critical breach. The report must be submitted as `L-04-board-slo-report.md`.

**Evidence artefacts.**

- `slo check` output saved as `L-04-slo-check.json`
- `breach-list` output saved as `L-04-breach-list.json`
- `classify-breaches` output saved as `L-04-breach-classification.json`
- `board-report generate` output saved as `L-04-board-slo-report.md`

**Common errors.**

- Applying a single SLO threshold across all chains — Bitcoin confirmation latency is governed by
  different block-time expectations than Ethereum or TRON; severity classification must respect
  chain-specific handbook thresholds.
- Omitting the trend analysis from the Board report — a Board report without trend context is not
  sovereign-format and will not be accepted by the Board of Examiners.
- Treating a 91-second submission latency as a critical breach — the severity classification uses
  the handbook's tiered thresholds; a 91-second submission is minor, not critical.

---

### L-05 — Review Connector Log for Gap Evidence

**Outcome mapping.** LO-EA-SA-05, LO-EA-SA-06.

**Objective.** The candidate reviews the connector log for a specified chain over a 48-hour period,
identifies gap evidence (records where the `ExternalChainObserver` co-signature is absent),
determines the root cause for each gap using available corroborating evidence, and produces a gap
evidence dossier suitable for Board presentation.

**Pre-conditions.**

- Pre-flight completed.
- Candidate selects the Bitcoin adapter connector log for the 48-hour window that contains
  intentional co-signature gaps (invigilator announces the window at exercise start).
- Candidate has reviewed the `ExternalChainObserver` co-signature model in the handbook (§6.3).
- Candidate has read handbook §8.2 (Gap evidence doctrine).

**Sovereign commands.**

```
korecli audit connector-log query --chain bitcoin --window 48h --start <DATETIME>
korecli audit connector-log filter-gaps --log-id <LOG_ID> --gap-type missing_cosignature
korecli audit connector-log root-cause --log-id <LOG_ID> --gap-type missing_cosignature
korecli audit connector-log dossier --log-id <LOG_ID> --output gap-evidence-dossier
korecli audit dossier sign --dossier-id <DOSSIER_ID> --lick-key <KEY_ID>
```

**Expected output.** The `connector-log query` command returns a log record with `log_id`,
`chain=bitcoin`, `record_count`, `gap_count`, and `time_range`. The `filter-gaps` command returns
each gap with: `gap_id`, `slot_time`, `anchor_tx_id`, `co_signature_expected=true`,
`co_signature_present=false`, `lick_validation=null`. The `root-cause` command returns
`root_cause_hypothesis` (one of `observer_offline`, `network_partition`, `key_rotation_lag`,
`intentional_exclusion`, `unknown`). The `dossier` command produces a structured document
containing the gap summary, root-cause analysis, evidentiary risk assessment, and recommended
remediation. The `sign` command returns `signed_at` and `lick_signature`.

**Completion standard.** The candidate has produced a signed gap evidence dossier that: (a) lists
all gaps by `gap_id` and `slot_time`, (b) states the root-cause hypothesis for each gap,
(c) quantifies the evidentiary risk using the handbook risk matrix, (d) identifies whether any
gap exceeds the SLO threshold, and (e) recommends escalation to SovereignIntervention for any
gap where the root cause is `unknown` or `intentional_exclusion`. The dossier must bear the
candidate's LICK signature.

**Evidence artefacts.**

- `connector-log query` output saved as `L-05-log-query.json`
- `filter-gaps` output saved as `L-05-gaps.json`
- `root-cause` output saved as `L-05-root-cause.json`
- Signed gap evidence dossier saved as `L-05-dossier-signed.json`
- Human-readable dossier saved as `L-05-dossier.md`

**Common errors.**

- Accepting an `observer_offline` root cause without verifying the observer health log — the root
  cause must be corroborated by at least one independent evidence source before being stated.
- Treating all missing co-signature gaps as equivalent — an `intentional_exclusion` hypothesis
  carries materially higher evidentiary risk than a `network_partition` hypothesis and requires
  immediate escalation recommendation.
- Submitting an unsigned dossier — Bond of Honour requires all audit dossiers to bear the
  candidate's LICK signature before submission.

---

### L-06 — Produce Board Finding on External Anchor Gap

**Outcome mapping.** LO-EA-SA-05, LO-EA-SA-07.

**Objective.** The candidate reviews a pre-assigned anchor gap case in the sandbox (a 3-hour window
where no Bitcoin anchor records are present), constructs the complete evidentiary record for the
Board of Examiners, and produces a formal Board finding compliant with sovereign audit doctrine.
The Board finding is the primary accountability document for an anchor gap event.

**Pre-conditions.**

- Pre-flight completed.
- Invigilator assigns a specific gap case identifier (`gap-case-id`) from the intentional anomaly
  set at exercise start.
- Candidate has reviewed the Board finding format in the handbook (§9.3).
- Candidate has read handbook §8.4 (Severity classification) before commencing.

**Sovereign commands.**

```
korecli audit gap-case retrieve --gap-case-id <GAP_CASE_ID>
korecli audit gap-case evidence-summary --gap-case-id <GAP_CASE_ID>
korecli audit gap-case regulatory-impact --gap-case-id <GAP_CASE_ID> \
  --anchors FATF,MICAR,FCA
korecli audit board-finding draft --gap-case-id <GAP_CASE_ID> --format sovereign
korecli audit board-finding sign --finding-draft-id <DRAFT_ID> --lick-key <KEY_ID>
```

**Expected output.** The `gap-case retrieve` command returns the full gap record including
`gap_start`, `gap_end`, `chain`, `expected_anchors`, `actual_anchors=0`, `gap_duration_hours=3`.
The `evidence-summary` command produces a structured evidence index with all available records from
the surrounding context. The `regulatory-impact` command returns an impact statement per regulatory
anchor identifying which specific obligations are potentially unmet. The `board-finding draft`
command produces a structured draft in sovereign format: case reference, summary, regulatory
impact, evidentiary record, audit conclusion, and recommended action. The `sign` command returns
the signed finding with `lick_signature` and `signed_at`.

**Completion standard.** The candidate has produced and signed a Board finding that: (a) states the
exact gap window (start and end timestamps), (b) quantifies the missing anchor records per chain,
(c) maps the gap to at least two regulatory anchors with specific obligations identified,
(d) provides an audit conclusion (one of `no material breach`, `minor breach`, `reportable breach`,
`critical breach`), and (e) recommends a specific corrective action with a named responsible party
and a timeline. The finding must not contain placeholder text.

**Evidence artefacts.**

- `gap-case retrieve` output saved as `L-06-gap-case.json`
- `evidence-summary` output saved as `L-06-evidence-summary.json`
- `regulatory-impact` output saved as `L-06-regulatory-impact.json`
- Board finding draft saved as `L-06-finding-draft.md`
- Signed Board finding saved as `L-06-finding-signed.json`

**Common errors.**

- Using a `minor breach` conclusion for a 3-hour total gap — a complete absence of anchor records
  for 3 hours is a `reportable breach` at minimum under the handbook severity matrix.
- Mapping the gap only to FATF Rec 15 and omitting EU MiCAR — a 3-hour gap triggers both
  instruments for any corridor touching EU-domiciled counterparties.
- Leaving the corrective action as "investigate further" — Board findings require a specific named
  corrective action with a responsible party and a timeline expressed in hours or days.

---

### L-07 — Verify Regulatory Compliance of External Attestation

**Outcome mapping.** LO-EA-SA-06, LO-EA-SA-08.

**Objective.** The candidate retrieves the `CrossChainBridgePosture` document for the sandbox
corridor — both the current and the expired version — and verifies that the external attestation
records in the population are compliant with all five regulatory anchors documented in the
handbook. The candidate produces a regulatory compliance matrix and a structured auditor opinion.

**Pre-conditions.**

- Pre-flight completed.
- Candidate retrieves both the current and expired `CrossChainBridgePosture` document from the
  sandbox (both are pre-provisioned as separate version records).
- Candidate has reviewed all five regulatory anchors in the handbook (§3.4).
- Candidate has read handbook §10.2 (Regulatory compliance opinion doctrine).

**Sovereign commands.**

```
korecli bridge-posture get --version current
korecli bridge-posture get --version expired
korecli audit regulatory-compliance matrix --posture-id <POSTURE_ID> --attestations all
korecli audit regulatory-compliance verify --posture-id <POSTURE_ID> \
  --anchors FATF,MICAR,FCA,MAS,FINCEN
korecli audit regulatory-compliance opinion --compliance-id <COMPLIANCE_ID> \
  --format sovereign
```

**Expected output.** The `bridge-posture get` command returns the posture document with
`posture_id`, `effective_date`, `expiry_date`, `attestation_scope`, and `regulatory_mappings` for
each of the five anchors. The current document has `status=active`; the expired document has
`status=expired` and a `gap_created_at` timestamp. The `compliance matrix` command produces a
table mapping attestation records against each regulatory anchor with a `compliant` flag per cell.
The `regulatory-compliance verify` command returns a per-anchor result of `met`, `partial`, or
`unmet`. The `opinion` command produces a structured auditor opinion document.

**Completion standard.** The candidate has produced a regulatory compliance opinion that: (a) covers
all five regulatory anchors, (b) identifies the period where the posture document was expired,
(c) states whether each anchor obligation was met, partial, or unmet during the expired window,
(d) quantifies the duration of the compliance gap using the `gap_created_at` field, and (e)
recommends specific remediation for each unmet anchor. The opinion must cite the exact regulatory
instrument name in full for each unmet or partial finding.

**Evidence artefacts.**

- Current posture `get` output saved as `L-07-posture-current.json`
- Expired posture `get` output saved as `L-07-posture-expired.json`
- `compliance matrix` output saved as `L-07-compliance-matrix.json`
- `regulatory-compliance verify` output saved as `L-07-verify.json`
- `opinion` output saved as `L-07-opinion.md`

**Common errors.**

- Treating the expired posture as irrelevant to the audit — the expired posture creates a gap
  period that must be assessed against all five regulatory anchors independently.
- Using abbreviated instrument names without the full instrument name on first use — sovereign
  audit doctrine requires the full regulatory reference on first use in every formal document.
- Concluding "no breach" for an anchor where the posture was expired for more than 48 hours — an
  expired posture for more than 48 hours creates a `partial` or `unmet` result for anchors
  requiring continuous attestation coverage.

---

### L-08 — Audit External Witness Co-Signatures

**Outcome mapping.** LO-EA-SA-08, LO-EA-SA-03.

**Objective.** The candidate performs a systematic audit of `ExternalChainObserver` co-signatures
across the full 30-day population. The candidate verifies that each co-signature meets the LICK
minimum floor (HMAC-SHA256) and identifies any co-signatures that fall below the floor. The
candidate also identifies any records that should carry the RSA-4096 ceiling but do not, and
produces an audit opinion on the integrity of the witness co-signature programme.

**Pre-conditions.**

- Pre-flight completed.
- Candidate has reviewed the LICK co-signature model in the handbook (§6.3) — specifically the
  distinction between the floor (HMAC-SHA256, mandatory for all records) and the ceiling (RSA-4096,
  required for records in settlement-finalisation state or above).
- The pre-provisioned population contains a subset of records with intentionally weakened
  co-signatures for discovery.

**Sovereign commands.**

```
korecli audit witness-signatures list --window 30d --chain all
korecli audit witness-signatures verify-lick --window 30d \
  --floor HMAC-SHA256 --ceiling RSA-4096
korecli audit witness-signatures anomaly-report --verification-id <VERIF_ID>
korecli audit witness-signatures opinion --verification-id <VERIF_ID> --format sovereign
korecli audit opinion sign --opinion-id <OPINION_ID> --lick-key <KEY_ID>
```

**Expected output.** The `verify-lick` command returns `verification_id`, `total_verified`,
`floor_failures` (count below HMAC-SHA256), `ceiling_failures` (count not reaching RSA-4096 for
critical records), `lick_valid_pct`. The `anomaly-report` command lists each anomaly with:
`anomaly_id`, `record_id`, `chain`, `co_signature_algorithm`, `lick_floor_met`,
`lick_ceiling_met`, `severity`. The `opinion` command produces a structured document covering LICK
programme integrity, anomaly prevalence, risk assessment, and recommended action. The `sign`
command requires HMAC-SHA256 floor minimum.

**Completion standard.** The candidate has produced a signed co-signature audit opinion that:
(a) states the total co-signatures reviewed, (b) identifies the count and percentage of floor
failures, (c) identifies the count and percentage of ceiling failures, (d) classifies the LICK
programme status (one of `compliant`, `partially_compliant`, `non_compliant`), and (e) recommends
a specific remediation for each class of anomaly. The opinion must name HMAC-SHA256 and RSA-4096
explicitly, not merely reference them as "floor" and "ceiling".

**Evidence artefacts.**

- `verify-lick` output saved as `L-08-lick-verify.json`
- `anomaly-report` output saved as `L-08-anomaly-report.json`
- Signed opinion saved as `L-08-opinion-signed.json`
- Human-readable opinion saved as `L-08-opinion.md`
- Candidate-authored LICK programme summary saved as `L-08-lick-summary.md` (minimum 150 words)

**Common errors.**

- Treating a floor failure (below HMAC-SHA256) and a ceiling failure (below RSA-4096) as
  equivalent in severity — the floor failure is a definitive LICK breach; the ceiling failure is a
  risk concentration issue that depends on record type and state.
- Failing to state the exact percentage of anomalies — an opinion that describes anomalies
  qualitatively without a quantified figure is not sovereign-format.
- Omitting the remediation recommendation — an audit opinion without a named remediation
  recommendation does not satisfy pillar seven.

---

### L-09 — Produce Qualified Opinion on External Anchor Infrastructure

**Outcome mapping.** LO-EA-SA-09, LO-EA-SA-04.

**Objective.** The candidate performs a holistic review of the external anchor infrastructure across
the full 30-day population and produces a qualified audit opinion covering anchor completeness,
SLO compliance, LICK co-signature integrity, chain-of-custody integrity, and regulatory compliance.
The qualified opinion is the most senior audit product the Sovereign Auditor produces; it is
signed at RSA-4096 LICK ceiling and is the primary deliverable for Board and regulator submission.

**Pre-conditions.**

- Pre-flight completed.
- Candidate has completed exercises L-01 through L-08 and has access to all produced evidence
  artefacts from those exercises.
- Candidate has reviewed the qualified opinion format in the handbook (§10.1).
- Candidate understands the four opinion types: `unqualified`, `qualified`, `adverse`, and
  `disclaimer of opinion`.

**Sovereign commands.**

```
korecli audit qualified-opinion prepare --scope infrastructure --window 30d
korecli audit qualified-opinion populate --opinion-id <OPINION_ID> \
  --artefacts L-01,L-02,L-03,L-04,L-05,L-06,L-07,L-08
korecli audit qualified-opinion review --opinion-id <OPINION_ID>
korecli audit qualified-opinion sign --opinion-id <OPINION_ID> \
  --lick-key <KEY_ID> --level RSA-4096
```

**Expected output.** The `prepare` command returns `opinion_id` and an empty qualified opinion
template with sections: Executive Summary, Scope, Methodology, Findings by Domain (Completeness,
SLO, LICK, Chain-of-Custody, Regulatory), Overall Opinion, Qualifications, Recommendations. The
`populate` command injects evidence summaries from the referenced artefacts into corresponding
sections. The `review` command returns `sections_complete`, `sections_incomplete`, and
`blocking_issues`. The `sign` command requires RSA-4096 LICK level and returns the signed opinion
with `lick_signature` and `signing_timestamp`.

**Completion standard.** The candidate has produced and signed a qualified opinion that: (a) covers
all five domains in the Findings section, (b) states an overall opinion type from the four valid
types, (c) includes at least one qualification for each finding with severity `reportable` or
higher, (d) provides numbered recommendations linked to each finding, (e) is signed at RSA-4096
LICK level. The opinion must reference at least three regulatory anchors with full instrument
names. No placeholder text is permitted anywhere in the opinion.

**Evidence artefacts.**

- `qualified-opinion prepare` output saved as `L-09-opinion-template.json`
- `qualified-opinion populate` output saved as `L-09-opinion-draft.json`
- `qualified-opinion review` output saved as `L-09-opinion-review.json`
- Signed opinion saved as `L-09-qualified-opinion-signed.json`
- Human-readable version saved as `L-09-qualified-opinion.md`

**Common errors.**

- Producing an unqualified opinion when one or more findings are `reportable` or higher — a
  sovereign auditor who issues an unqualified opinion in the presence of reportable findings is in
  breach of audit doctrine and the Bond of Honour.
- Signing the opinion at HMAC-SHA256 rather than RSA-4096 — the qualified opinion requires the
  sovereign ceiling LICK level; a floor-level signature is rejected.
- Writing qualifications that are conditional on future investigations rather than grounded in the
  evidence at hand — qualifications must be based on existing evidence, not anticipated findings.

---

### L-10 — Investigate SovereignIntervention Trigger

**Outcome mapping.** LO-EA-SA-07, LO-EA-SA-10.

**Objective.** The candidate investigates the unresolved `SovereignIntervention` event in the
pre-provisioned `SovereignInterventionLog`. The candidate identifies the trigger conditions,
reviews the associated evidence, determines whether the trigger was correctly raised, and produces
a sovereign investigation report with a recommended disposition: `resolve`, `escalate`, or
`reject`.

**Pre-conditions.**

- Pre-flight completed.
- Candidate identifies the unresolved event in the `SovereignInterventionLog` (event with
  `status=OPEN`).
- Candidate has reviewed the `SovereignIntervention` trigger conditions in the handbook (§8.2).
- Candidate has read handbook §8.3 (Investigation report doctrine) before commencing.

**Sovereign commands.**

```
korecli intervention-log list --status OPEN
korecli intervention-log retrieve --event-id <EVENT_ID>
korecli audit sovereign-intervention evidence-review --event-id <EVENT_ID>
korecli audit sovereign-intervention trigger-assessment --event-id <EVENT_ID>
korecli audit sovereign-intervention investigation-report --event-id <EVENT_ID> \
  --disposition <resolve|escalate|reject>
korecli audit sovereign-intervention sign-report --report-id <REPORT_ID> \
  --lick-key <KEY_ID>
```

**Expected output.** The `retrieve` command returns the full event record with `event_id`,
`trigger_type` (one of `confirmation_depth_breach`, `reorg_window_violation`,
`slo_critical_breach`, `anchor_gap_prolonged`, `lick_floor_failure_cluster`), `triggered_at`,
`chain`, `status=OPEN`, and `evidence_refs`. The `trigger-assessment` command returns
`trigger_justified=true/false` with supporting rationale. The `investigation-report` command
produces a structured report with trigger assessment, evidence review, regulatory impact, and
disposition recommendation. The `sign-report` command returns the signed report with
`lick_signature`.

**Completion standard.** The candidate has produced a signed investigation report that: (a) names
the trigger type and its handbook condition reference, (b) states whether the trigger was correctly
raised with evidence-backed justification, (c) maps the trigger event to at least one regulatory
anchor, (d) provides a specific disposition recommendation with rationale, and (e) is signed at
HMAC-SHA256 LICK floor minimum. The report must reference the `event_id` and `trigger_type`
explicitly; generic descriptions are not acceptable.

**Evidence artefacts.**

- `intervention-log retrieve` output saved as `L-10-event.json`
- `evidence-review` output saved as `L-10-evidence-review.json`
- `trigger-assessment` output saved as `L-10-trigger-assessment.json`
- Signed investigation report saved as `L-10-report-signed.json`
- Human-readable report saved as `L-10-report.md`

**Common errors.**

- Recommending `reject` for a trigger that the `trigger-assessment` command classifies as
  `trigger_justified=true` without providing specific contrary evidence — personal judgement
  alone is insufficient to override an automated trigger justification.
- Omitting the regulatory anchor mapping from the report — every SovereignIntervention event
  has at least one regulatory implication that must be documented and cited.
- Producing an unsigned investigation report — a SovereignIntervention investigation report that
  is unsigned is not admissible as sovereign evidence and will not be accepted by the Board.

---

## 6. Advanced Exercises

The following three advanced exercises are for candidates preparing for Board progression. They
are not compulsory for the `KN-SA-DLT-EA` credential but are strongly recommended for any
candidate who intends to sit the Board of Examiners tier. Advanced exercises are not assessed;
they are self-directed with invigilator observation. Evidence artefacts produced in advanced
exercises are retained in the candidate record but do not contribute to the final laboratory mark.

---

### L-11 — Cross-Chain Evidence Synthesis Under Concurrent Anchor Gaps

**Objective.** The candidate identifies a period in the population where anchor gaps occurred
concurrently on two or more external chains. The candidate synthesises the available cross-chain
evidence into a single coherent gap narrative, produces a comparative chain-health assessment, and
drafts a multi-chain Board finding. This exercise requires simultaneous application of the
chain-of-custody technique (L-02) and the Board finding technique (L-06) across multiple chains.

**Sovereign commands.**

```
korecli audit multi-chain gap-analysis --window 72h --chains bitcoin,ethereum,tron
korecli audit multi-chain cross-evidence-synthesis --analysis-id <ID>
korecli audit multi-chain board-finding --synthesis-id <ID>
```

**Expected outcome.** A signed multi-chain Board finding that: (a) differentiates the gap narrative
for each chain, (b) identifies whether a common cause hypothesis is supported by the evidence,
(c) quantifies the combined evidentiary risk with a consolidated regulatory impact statement, and
(d) recommends chain-specific corrective actions where root causes differ.

**Key doctrine.** A concurrent gap on multiple chains does not automatically imply a single root
cause. The sovereign auditor must treat each chain's evidence independently before assessing
convergence. Premature common-cause attribution is an audit error.

---

### L-12 — Multi-Regulator Compliance Mapping for an Anchor Portfolio

**Objective.** The candidate selects a 14-day sub-period from the population and constructs a full
compliance map against all five regulatory anchors for each of the three external chains. The
candidate identifies any anchor-regulator combination that requires special treatment and produces
a jurisdiction-aware compliance opinion noting where legal counsel review is required before any
regulatory submission.

**Sovereign commands.**

```
korecli audit regulatory-portfolio build --window 14d --chains all --anchors all
korecli audit regulatory-portfolio map --portfolio-id <ID>
korecli audit regulatory-portfolio opinion --portfolio-id <ID> --jurisdiction-aware
```

**Expected outcome.** A jurisdiction-aware compliance opinion that: (a) maps each chain's anchor
operations against each regulatory anchor, (b) identifies jurisdiction-specific obligations where
MAS PS-N02 (Singapore) requirements differ from US FinCEN 31 CFR 1010 obligations, (c) states the
consolidated compliance status, and (d) explicitly notes any jurisdiction combination that requires
Kore Nation legal counsel review before a regulatory submission is made.

**Key doctrine.** The sovereign auditor does not provide legal advice. Where legal counsel review
is required, the opinion states this explicitly and does not attempt to resolve the ambiguity
independently. Attempting to substitute auditor judgement for legal counsel is a Bond of Honour
risk.

---

### L-13 — Board-Level Qualified Opinion Under Ambiguous Chain Evidence

**Objective.** The candidate is presented with a scenario where the `ForensicLedger` index for
Ethereum contains a discrepancy: two records claim the same `korenet_root_hash` but carry
different `anchor_tx_id` values. The candidate must determine which record (if either) is
authentic, document the investigation methodology, and produce a qualified opinion that accurately
represents the ambiguity to the Board without exceeding the evidence.

**Sovereign commands.**

```
korecli forensic-ledger conflict-query --root-hash <HASH>
korecli audit forensic-conflict investigate --conflict-id <ID>
korecli audit forensic-conflict opinion --conflict-id <ID> --ambiguity-level explicit
```

**Expected outcome.** A qualified opinion that: (a) describes the nature of the conflict with exact
record references, (b) states what the evidence does and does not permit the auditor to conclude,
(c) issues a `disclaimer of opinion` if the conflict cannot be resolved from available evidence,
and (d) recommends a specific escalation path to the production forensic team and, where regulatory
reporting is implicated, to Kore Nation legal counsel.

**Key doctrine.** A sovereign auditor does not speculate beyond the evidence available at the time
of signing. A disclaimer of opinion is a valid and responsible audit conclusion; it is not a
failure of the audit. An auditor who issues a positive opinion in the presence of an unresolved
conflict has committed a more serious error than one who issues a disclaimer.

---

## 7. Laboratory Invariants

The following invariants apply at all times during the laboratory session. Breach of any invariant
is treated as a Bond of Honour breach and results in immediate removal from the session and
escalation to the Board of Examiners.

1. No candidate may write to any pre-provisioned evidence record in the sandbox.
2. No candidate may share credentials, evidence, or findings with another candidate.
3. All signed artefacts must bear the candidate's own LICK key signature; proxy signing is
   prohibited.
4. No candidate may access tooling outside the approved `korecli` command set and the six
   credential-pack artefacts.
5. Audit opinions and findings must reflect the candidate's independent judgement; use of
   AI-generated text to compose findings is prohibited under the Bond of Honour.
6. Retention discipline: all produced artefacts must be submitted to the gateway before session
   close; no artefacts may be retained locally after the session closes.

---

## 8. Submission and Evaluation Rubric

All artefacts are submitted via `korecli audit submit --session-id <SESSION_ID> --artefact <FILE>`
before the session close timestamp. Late submissions are not accepted. The invigilator confirms
receipt of each artefact via a gateway acknowledgement token; candidates retain this token.

### 8.1 Exercise rubric

| Exercise | Pillar(s) | Max marks | Passing threshold |
|---|---|---:|---:|
| L-01 | 1, 7 | 15 | 9 |
| L-02 | 5, 7 | 15 | 9 |
| L-03 | 1, 3, 7 | 15 | 9 |
| L-04 | 2, 3, 7 | 20 | 12 |
| L-05 | 5, 6, 7 | 20 | 12 |
| L-06 | 5, 7 | 20 | 12 |
| L-07 | 6, 7 | 20 | 12 |
| L-08 | 7 | 15 | 9 |
| L-09 | 1–7 | 30 | 20 |
| L-10 | 2, 3, 7 | 20 | 12 |
| **Total** | | **190** | **116** |

### 8.2 Marking criteria per exercise

For each exercise, marks are awarded in five dimensions: (a) command execution correctness (20%),
(b) evidence artefact completeness (20%), (c) audit narrative quality (25%), (d) regulatory anchor
citation accuracy (20%), and (e) LICK signature and retention compliance (15%). An exercise where
the LICK signature dimension scores zero cannot receive a passing mark regardless of aggregate,
because an unsigned audit product is not sovereign evidence.
