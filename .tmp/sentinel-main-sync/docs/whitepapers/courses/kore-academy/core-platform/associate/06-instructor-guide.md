# Kore Academy — Core Platform — Associate (KN-A-CP) — Instructor Guide

## 1. Abstract

This instructor guide is the sovereign institutional operating
manual for the faculty who deliver the Kore Academy Core Platform
Associate credential (`KN-CM-KA-CP-A-001`). It is authored from the
production codebase and sovereign operating doctrine of the Kore
Nation and is the authoritative reference for delivery cadence,
pedagogical posture, rubric calibration, escalation, and the
Bond of Honour re-affirmation script.

Instructors read this document end-to-end before the cohort's
opening session. The guide complements the syllabus, handbook,
lab runbook, mock examination, and casebook; it does not
substitute for them. Faculty are expected to know the handbook
§4 (module deep-dive) and §5 (cross-module flows) to the standard
of a Practitioner-tier operator and the rubric discipline to the
standard of an Architect-tier examiner.

## 2. Sovereign Pillars

1. **Faculty fidelity.** Instructors teach from the handbook and
   the codebase; improvisation in doctrine is not permitted.
2. **Bond of Honour.** Faculty are bound by Bond of Honour as
   candidates are.
3. **Pedagogical precision.** Sovereign language is used at all
   times; imprecise phrasing is corrected in the moment.
4. **Orthogonality discipline.** The three state axes
   (`TransactionState`, `SentinelState`, `ApoState`) are taught
   as strictly orthogonal.
5. **Evidence centrality.** Every lesson returns to evidence.
6. **Honour-ledger transparency.** Faculty misconduct is
   reviewable.
7. **Continuous improvement.** Faculty review cohorts in session
   and in retrospective; lessons are logged to the Academy
   reading room.

## 3. Faculty Roster

The Associate cohort is delivered by a faculty team of six roles.
Roles are filled by Practitioner-tier or higher credential
holders except where otherwise noted.

| Role | Credential tier required | Entitlements |
|------|--------------------------|--------------|
| Cohort lead | Practitioner | Full faculty access, cohort decisions |
| Handbook tutor | Practitioner | Read the handbook, lead handbook sessions |
| Lab invigilator | Practitioner | Full lab access, incident response |
| Viva examiner | Engineer | Panel seat on viva |
| Sovereign observer | Architect | Panel chair; Bond officer seat |
| Registrar | Architect | Cohort evidence seal |

### 3.1 Entitlement handles

Faculty entitlements are issued under the sovereign persona
`persona:kn:academy:faculty:<role>:<ref>`. They carry read-only
access to the production observability dashboard for the
corresponding region and read-write access to the sandbox. They
do not carry any entitlement to admit envelopes against
production rails.

### 3.2 Faculty Bond of Honour

Every faculty member re-affirms the Bond of Honour at the
start of every cohort. The affirmation is recorded on the
Honour Ledger under `faculty:affirmation:<cohort>:<role>:<ref>`.

## 4. Delivery Cadence

The Associate credential is a 6-week intensive (the standard
pathway) or 12-week extended evening schedule. The indicative
cadence is laid out below; faculty adjust week-by-week pace to
cohort need but not the gate exercises.

### 4.1 Week 1 — Orientation and gateway

- Day 1: Opening address, Bond of Honour affirmation, runbook
  pre-flight, L-01 onboarding exercise, handbook §3.
- Day 2–3: Handbook §4.1 (KoreNet.API) deep-dive;
  instructor-led walkthrough of the gateway middleware chain.
- Day 4: Handbook §4.5 (LICK) introduction.
- Day 5: L-02 LICK signing; in-session tutoring.

### 4.2 Week 2 — LICK and entitlements

- Day 1: Handbook §4.5 deep-dive (signing, rotation,
  registry).
- Day 2: L-03 SovereignHeader.
- Day 3: Handbook §4.1.4 (REST / gRPC / events).
- Day 4: L-04 entitlement scope resolution.
- Day 5: Revision tutorial on §4.1 and §4.5.

### 4.3 Week 3 — Orchestrator and APO

- Day 1: Handbook §4.2 (KoreOrchestrator) deep-dive.
- Day 2: Handbook §4.3 (KoreVault) deep-dive.
- Day 3: L-05 APO promotion.
- Day 4: Handbook §5.1 (cross-module flow — clean SWIFT).
- Day 5: Revision tutorial on §4.2, §4.3.

### 4.4 Week 4 — RailSync and evidence

- Day 1: Handbook §4.4 (RailSync) deep-dive.
- Day 2: L-06 RailDispatcher determinism.
- Day 3: L-07 PACS.008 hand-inspection.
- Day 4: Handbook §5.2 (escrow arming/funding/release).
- Day 5: Revision tutorial on §4.4.

### 4.5 Week 5 — Idempotency, fail-closed, Sentinel

- Day 1: L-08 idempotency and replay.
- Day 2: Handbook §9 (common pitfalls) tutorial.
- Day 3: L-09 fail-closed and Sentinel interlock.
- Day 4: Handbook §8 (worked exemplars).
- Day 5: Revision tutorial on §9, §8.

### 4.6 Week 6 — Integration and assessment

- Day 1: L-10 end-to-end drill.
- Day 2: Mock examination sitting (Section A, B).
- Day 3: Mock examination sitting (Section C, D).
- Day 4: Viva preparation and casebook walk.
- Day 5: Viva sitting; Bond of Honour closing.

### 4.7 12-week extended evening variant

The 12-week extended evening variant doubles the pace with
two evening sessions per week. The gate exercises remain
unchanged; the revision tutorials are doubled to absorb the
additional pace.

## 5. Contact-Hour Agenda — Week 1 (canonical)

This agenda is worked in detail as a template for faculty. All
subsequent weeks follow the same structure with the appropriate
module substituted.

### 5.1 Monday — Orientation and gateway ingress

| Time | Duration | Activity |
|------|---------:|----------|
| 09:00 | 30 min | Faculty arrival, cohort roll-call, Bond affirmation |
| 09:30 | 60 min | Opening address — Kore Nation doctrine (lead) |
| 10:30 | 30 min | Break; credential issue |
| 11:00 | 90 min | Handbook §3 read-through and Q&A (tutor) |
| 12:30 | 60 min | Lunch |
| 13:30 | 120 min | Runbook pre-flight walk-through (invigilator) |
| 15:30 | 30 min | Break |
| 16:00 | 90 min | L-01 onboarding and envelope hand-inspection |
| 17:30 | 30 min | Day closeout; Honour affirmation |

### 5.2 Tuesday — Handbook §4.1 part I

| Time | Duration | Activity |
|------|---------:|----------|
| 09:00 | 120 min | Handbook §4.1.1–§4.1.3 (charter, subsystems, data model) |
| 11:00 | 30 min | Break |
| 11:30 | 90 min | Tutor-led case discussion — admission denials |
| 13:00 | 60 min | Lunch |
| 14:00 | 120 min | Handbook §4.1.4 (REST/gRPC/events) |
| 16:00 | 30 min | Break |
| 16:30 | 90 min | Lab open hours — candidates re-run L-01 |

### 5.3 Wednesday — Handbook §4.1 part II

| Time | Duration | Activity |
|------|---------:|----------|
| 09:00 | 120 min | Handbook §4.1.5 (state machines) |
| 11:00 | 30 min | Break |
| 11:30 | 90 min | Handbook §4.1.6 (security / STRIDE) |
| 13:00 | 60 min | Lunch |
| 14:00 | 120 min | Handbook §4.1.7 (ops / SLA / observability) |
| 16:00 | 30 min | Break |
| 16:30 | 90 min | Tutor-led walkthrough of observability dashboard |

### 5.4 Thursday — Handbook §4.5 (LICK) introduction

| Time | Duration | Activity |
|------|---------:|----------|
| 09:00 | 120 min | Handbook §4.5 read-through |
| 11:00 | 30 min | Break |
| 11:30 | 90 min | Instructor-led LICK canonicalisation |
| 13:00 | 60 min | Lunch |
| 14:00 | 120 min | Instructor-led LICK signature verification |
| 16:00 | 30 min | Break |
| 16:30 | 90 min | Tutor-led Q&A; candidate self-study |

### 5.5 Friday — L-02 LICK signing lab

| Time | Duration | Activity |
|------|---------:|----------|
| 09:00 | 180 min | L-02 lab — hands-on signing |
| 12:00 | 60 min | Lunch |
| 13:00 | 90 min | Lab debrief — typical errors, corrective doctrine |
| 14:30 | 30 min | Break |
| 15:00 | 120 min | Handbook §4.1 revision; cohort Q&A |
| 17:00 | 30 min | Day closeout; Honour affirmation |

## 6. Pedagogical Notes

The following anti-patterns and corrections are drawn from ten
years of Kore Academy sovereign teaching. Faculty should watch
for each and correct in the moment.

### 6.1 Anti-pattern: treating LICK as a password

Candidates sometimes treat the LICK signature as a password.
Correction: the LICK signature is a cryptographic envelope over
a canonical body; it changes per envelope; it is bound to an
HSM key family.

### 6.2 Anti-pattern: conflating APO with TransactionState

Candidates sometimes map APO states to TransactionState values.
Correction: APO is custody (one envelope may be `ACKNOWLEDGED (6)`
while the compartment is `ApoState.DEPENDABLE (1)`).

### 6.3 Anti-pattern: treating `CANCELLED (8)` as success

Correction: `CANCELLED (8)` is a terminal adverse state.

### 6.4 Anti-pattern: memorising commands without doctrine

Candidates memorise `sovctl` invocations without understanding
the doctrine. Correction: teach the doctrine first; the
command is a tool.

### 6.5 Anti-pattern: trusting CORS for security

Candidates from web backgrounds sometimes assume CORS is a
substitute for LICK. Correction: CORS is browser-side; LICK is
sovereign.

### 6.6 Anti-pattern: bypassing the corridor manifest

Candidates sometimes propose to bypass the manifest for
convenience. Correction: the manifest is the sovereign
authority on admissible corridors.

### 6.7 Anti-pattern: fabricating enum states

Candidates sometimes invent states (such as `LEGAL_HOLD`)
from their prior experience. Correction: the enums are
canonical. Faculty refuse any answer that names a fabricated
state.

### 6.8 Anti-pattern: premature APO promotion

Candidates sometimes narrate the APO promotion to
`AVAILABLE (2)` before the PASA rail node desk has crossed.
Correction: `AVAILABLE (2)` requires hub node connectivity and
PASA crossing; the platform enforces this through
`HubNodeConnector` evidence.

### 6.9 Anti-pattern: treating Sentinel as an alerting tool

Candidates from operations backgrounds sometimes treat Sentinel
as an alerting tool. Correction: Sentinel is a sovereign
monitoring chamber; cases are adjudicated, not merely
dispatched.

### 6.10 Anti-pattern: seeking shortcuts under time pressure

Candidates under mock-exam pressure sometimes seek shortcuts
(for example, copying UETRs across envelopes). Correction:
under pressure the sovereign discipline is slower, not
faster.

### 6.11 Anti-pattern: confusing reference and operational UETR

Candidates sometimes confuse the reference form (36-char, with
hyphens) and the operational form (32-char, without hyphens)
of the UETR. Correction: both forms are correct; the reference
form is used in conversation and in JSON, the operational form
is used in rail framings.

### 6.12 Anti-pattern: confusing `ACKNOWLEDGED (6)` with `SETTLED (7)`

Correction: acknowledgement is rail counterparty receipt;
settlement is final confirmation. They are distinct states.

## 7. Rubric Calibration

Faculty calibrate rubrics to preserve consistency across
examiners and cohorts.

### 7.1 Calibration sessions

The Academy runs a two-hour rubric calibration session at the
start of every cohort. All examiners mark a shared worked
example (a previous cohort's anonymised viva transcript) and
the marks are compared.

### 7.2 Calibration tolerance

An examiner's mark that differs from the median by more than
10 percentage points triggers a calibration conversation
chaired by the Registrar.

### 7.3 Worked rubric example — Case C-01 (stale timestamp)

A candidate's defence of C-01:

> "The envelope is denied by the gateway because the
> `X-LICK-Timestamp` is 7 minutes in the future, outside the
> 5-minute replay window enforced by `ReplayDefence`. No UETR
> is assigned; no `TransactionState` transition occurs; the
> sovereign posture is fail-closed per the doctrine in
> handbook §4.5.3. The regulatory anchor is PSD2 SCA dynamic
> linking; the candidate NTP-syncs the workstation and
> re-signs. Sentinel does not open a case by default; the
> Bond of Honour is not engaged."

Rubric:

| Dimension | Mark | Comment |
|-----------|-----:|---------|
| Named subsystem | 20/20 | `ReplayDefence` named |
| Enum transitions | 15/15 | Correct: no transition |
| Evidence | 13/15 | Did not name the KorePulse back-pressure emission |
| Regulatory anchor | 15/15 | PSD2 SCA cited |
| Corrective action | 15/15 | NTP-sync named |
| Doctrinal alignment | 10/10 | Sovereign pillar cited |
| Prose discipline | 10/10 | Third-person sovereign |
| **Total** | **98/100** | **Distinction** |

### 7.4 Worked rubric example — Case C-02 (stalled hub node)

A candidate's defence:

> "The envelope is dispatched at 09:15:03; the hub node does
> not respond. Sentinel opens `CASE_OPEN` at 09:15:35 per
> the receipt-timeout policy; the envelope remains at
> `IN_PROGRESS (4)`. At 09:16:03 the escalation threshold is
> crossed and Sentinel elevates to `CASE_ELEVATED`. The
> APO compartment remains at `ApoState.DEPENDABLE (1)`
> throughout. On recovery at 09:18:00, the receipt arrives;
> the envelope transitions to `ACKNOWLEDGED (6)` and then
> `SETTLED (7)`; APO promotes to `AVAILABLE (2)` and then
> `SPENDABLE (3)`."

Rubric:

| Dimension | Mark | Comment |
|-----------|-----:|---------|
| Named subsystem | 18/20 | `HubNodeConnector` implied but not named |
| Enum transitions | 15/15 | All correct |
| Evidence | 12/15 | Did not name the KoreChain anchor |
| Regulatory anchor | 12/15 | BIS PFMI P17 not cited |
| Corrective action | 15/15 | Recovery narrative correct |
| Doctrinal alignment | 10/10 | Rail-aware orchestration pillar cited |
| Prose discipline | 10/10 | Third-person sovereign |
| **Total** | **92/100** | **Distinction** |

## 8. Escalation Paths

Faculty manage five categories of escalation.

### 8.1 Broken link in the sandbox

If a sandbox endpoint is unreachable, the invigilator pauses
the affected lab, captures telemetry, and notifies the
Reliability chamber via the sandbox Sentinel. Labs resume when
the endpoint is confirmed reachable.

### 8.2 Candidate welfare

If a candidate is unwell or distressed, the invigilator pauses
the sitting, notifies the Registrar, and arranges
reasonable adjustments. Welfare incidents are not marked
against the candidate.

### 8.3 Regulator observer request

If a regulator observer requests to attend a session under
sovereign warrant, the Registrar admits them with a read-only
observer seat. Observer attendance is recorded on the cohort
evidence seal.

### 8.4 Sovereign crisis

In the event of a sovereign crisis (for example, a KoreChain
validator outage during a viva), the Registrar pauses the
sitting, notifies the Board of Reliability, and resumes when
the Reliability chamber confirms recovery.

### 8.5 Bond of Honour breach

A suspected Bond breach by a candidate or faculty member is
referred to the Bond Court via the Registrar. The Bond Court
adjudicates; the sitting is paused pending the ruling.

## 9. Bond of Honour Re-affirmation Script

The Bond of Honour affirmation is recited by every candidate
at the opening of every cohort and at the opening of every
sitting. Faculty lead the affirmation.

### 9.1 Verbatim script

> "I, candidate of the Kore Academy, on this day and in
> these premises, affirm my Bond of Honour to the Kore
> Nation, its sovereign chambers, its Board of Reliability,
> its Compliance and Sentinel councils, and its Bond Court.
> I affirm that I shall act in the sovereign interest of
> the Kore Nation, that I shall refuse unlawful orders, that
> I shall not bypass the corridor manifest, that I shall not
> misuse credentials, and that I shall honour the evidence
> chain. I recognise that my conduct is recorded on the
> Honour Ledger and that my Bond is enforceable by the Bond
> Court. I submit to this Bond freely, and I hold it
> binding."

### 9.2 Annotated commentary

- "candidate of the Kore Academy": anchors the affirmation to
  the sovereign institution.
- "on this day and in these premises": anchors the
  affirmation in time and place.
- "its sovereign chambers, its Board of Reliability, its
  Compliance and Sentinel councils, and its Bond Court": the
  sovereign order of chambers.
- "refuse unlawful orders": reiterates the doctrinal refusal
  of the sovereign.
- "not bypass the corridor manifest": a specific discipline
  tied to handbook §4.1 and §7.5.
- "not misuse credentials": a specific Bond breach.
- "honour the evidence chain": the sovereign memory
  commitment.
- "Honour Ledger / Bond Court": the sovereign accountability
  mechanism.
- "freely / binding": the sovereign contract of consent.

The affirmation is recorded on audio and anchored to the
cohort evidence seal. Candidates who refuse to affirm are not
admitted to the cohort.

## 10. Resource Pack

The resource pack maps each delivery section to the artefacts
it draws from.

| Delivery | Handbook | Runbook | Mock Exam | Casebook |
|----------|----------|---------|-----------|----------|
| Week 1, Mon | §3 | Pre-flight | — | — |
| Week 1, Tue–Wed | §4.1 | — | — | — |
| Week 1, Thu | §4.5 | — | — | — |
| Week 1, Fri | §4.5 | L-02 | — | — |
| Week 2, Mon | §4.5 | — | — | — |
| Week 2, Tue | §4.5 | L-03 | — | — |
| Week 2, Wed | §4.1 | — | — | — |
| Week 2, Thu | §4.1 | L-04 | — | — |
| Week 2, Fri | §4.1, §4.5 | — | — | — |
| Week 3, Mon | §4.2 | — | — | — |
| Week 3, Tue | §4.3 | — | — | — |
| Week 3, Wed | §4.3 | L-05 | — | — |
| Week 3, Thu | §5.1 | — | — | — |
| Week 3, Fri | §4.2, §4.3 | — | — | — |
| Week 4, Mon | §4.4 | — | — | — |
| Week 4, Tue | §4.4 | L-06 | — | — |
| Week 4, Wed | — | L-07 | — | — |
| Week 4, Thu | §5.2 | — | — | — |
| Week 4, Fri | §4.4 | — | — | — |
| Week 5, Mon | — | L-08 | — | — |
| Week 5, Tue | §9 | — | — | — |
| Week 5, Wed | — | L-09 | — | — |
| Week 5, Thu | §8 | — | — | — |
| Week 5, Fri | §9 | — | — | — |
| Week 6, Mon | — | L-10 | — | — |
| Week 6, Tue | — | — | Sec A, B | — |
| Week 6, Wed | — | — | Sec C, D | — |
| Week 6, Thu | — | — | — | Walk |
| Week 6, Fri | — | — | — | Sitting |

## 11. Audit & Regulatory Observer Protocol

Kore Academy sittings are periodically observed by regulators
under sovereign warrant. The observer protocol is:

1. Regulator observer is admitted by the Registrar on
   sovereign warrant.
2. Observer sits in a read-only chair; they do not question
   candidates or examiners.
3. Observer receives the cohort evidence seal after the
   cohort closes.
4. Faculty pay no differential attention to the observer's
   presence; the sitting proceeds as if unobserved.

Observer records are retained for seven years under sovereign
data-governance policy.

## 12. Closing Statement

The instructor guide is the sovereign operating manual of the
faculty. It is written under the premise that the faculty are
themselves sovereign operators and that the Associate
credential is a sovereign instrument. The Academy's aspiration
is that every candidate who passes the Associate carries the
discipline forward into every subsequent sovereign role.

Faculty are reminded that they are observed by the Board of
Examiners, the Registrar, the Bond Court, and — in the limit —
by the sovereign chain itself. No sovereign posture endures
without sovereign observation; the sovereign observer of the
faculty is the Kore Nation.

## 13. Appendix A — Canonical classroom rubric terms

Faculty use the following terms precisely in rubric
discussions:

- **Named subsystem.** A concrete production component
  (class, service, table, middleware).
- **Enum transition.** A named transition between two real
  enum values.
- **Evidence artefact.** A named object in the evidence
  package (envelope, receipt, case file, anchor).
- **Regulatory anchor.** A cited regulatory standard.
- **Doctrinal pillar.** One of the sovereign pillars from the
  handbook.
- **Prose discipline.** Use of third-person, present-tense,
  British English.

## 14. Appendix B — Faculty retrospectives

At the close of every cohort the faculty convene a 90-minute
retrospective. The retrospective agenda is:

1. Cohort outcomes (pass / distinction / fail counts).
2. Pedagogical anti-patterns observed.
3. Rubric calibration drift.
4. Candidate welfare incidents.
5. Sovereign crises and recoveries.
6. Recommendations to the Board of Examiners.

Retrospective minutes are anchored to the cohort evidence seal.

## 15. Appendix C — Faculty reading list

Faculty are expected to be current on:

- The handbook and its revision history.
- The Sentinel whitepaper.
- The KoreChain whitepaper.
- The Kore Nation reliability reviews (Board reading room).
- The current editions of ISO 20022 CBPR+, SWIFT CSCF, FATF
  Recommendations, PSD2/3, BIS PFMI, NIST SP 800-63-3, and
  FIPS 140-3.

Faculty who are not current on these references may not teach.

## 16. Appendix D — Sovereign language style sheet

A short style sheet used by faculty in classroom delivery:

- "Admits" / "denies" the envelope (never "accepts" /
  "rejects").
- "Dispatched onto the rail".
- "Promoted along the APO pipeline".
- "Sealed by the `EvidenceBroker`".
- "Anchored on KoreChain".
- "Case opened at `CASE_OPEN`".
- "Sovereign posture is deny".
- "Under Bond of Honour".

Faculty correct candidates who use other phrasings in the
moment and note the correction in the session record.

## 17. Appendix E — Disciplinary pathway

Faculty misconduct is adjudicated under the sovereign
discipline pathway:

1. Observation by a fellow faculty member or Registrar.
2. Immediate conversation chaired by the Registrar.
3. Honour Ledger review row opened.
4. If the conduct persists or is egregious, referral to the
   Bond Court.
5. Ruling by the Bond Court: correction, suspension, or
   revocation of faculty status.

Faculty who accept correction and demonstrate recovery
continue in good standing; faculty who do not are retired from
Academy service.

## 18. Appendix F — Candidate pastoral support

Faculty are expected to recognise the sovereign weight of the
credential on candidates and to offer pastoral support when
appropriate.

- Welfare incidents are referred to the Registrar without
  affecting the candidate's mark.
- Candidates under exceptional personal circumstance may
  receive a deferral to the next cohort without penalty.
- The faculty Honour officer (the sovereign observer role)
  is available to candidates on request.

## 19. Appendix G — Sovereign observer seat

The sovereign observer sits on every viva panel as chair.
The observer's duties are:

- Affirm the Bond of Honour at the opening of the sitting.
- Observe panel conduct under Bond.
- Rule on procedural questions.
- Convey the Registrar's closing decision.

The observer is Architect-tier or higher and is rotated
across cohorts to preserve sovereign breadth.

## 20. Closing Statement (repeated for the record)

This instructor guide is the faculty's manual. It is the
sovereign commitment of the Academy to the candidates who
come before it and to the sovereign chambers that ratify its
work. The guide is a living document and is revised under the
Board of Examiners' discipline.

The sovereign aspiration is that every Associate credential
awarded by this Academy is a sovereign instrument that can be
relied upon by the Kore Nation, by its corridor counterparties,
and by the regulators who observe its work.

## 21. Appendix H — Faculty onboarding checklist

New faculty complete the following checklist before taking a
cohort seat:

1. Review handbook end-to-end.
2. Review runbook end-to-end.
3. Review mock examination and sit it closed-book, comparing
   marks with the reference model.
4. Review casebook and work each case under a senior faculty
   mentor.
5. Observe a full cohort as a silent shadow.
6. Co-lead at least one handbook session with a senior faculty
   mentor.
7. Co-invigilate at least one lab session with a senior
   invigilator.
8. Sit on at least one viva panel as an apprentice examiner.
9. Complete the rubric calibration exercise at the next
   Academy calibration session.
10. Affirm the faculty Bond of Honour in the presence of the
    Registrar.

Only after the checklist is complete does a new faculty member
take an independent cohort seat.

## 22. Appendix I — Common questions from new faculty

The following questions arise frequently from new faculty and
are addressed here for convenience.

- *"May I paraphrase the handbook?"* Paraphrase is permitted in
  delivery; paraphrase in rubric scoring is not. Scoring cites
  the canonical terms.
- *"May I use my own diagrams?"* Faculty may use their own
  diagrams in classroom delivery; the handbook text remains the
  canonical reference. Diagrams must not contradict the
  handbook.
- *"May I give candidates extra time if they ask?"* Extensions
  are granted only by the Registrar and only for documented
  welfare reasons.
- *"May I mark outside the rubric?"* No. The rubric is the
  sovereign mark; faculty may comment in free text but not
  score outside the rubric.
- *"May I share past cohort marks with a candidate?"* No. Past
  cohort evidence is anonymised; faculty must not disclose.
- *"What if I disagree with the handbook?"* Raise the
  disagreement formally through the Board of Examiners. Until
  the Board rules, teach from the handbook as written.

## 23. Appendix J — Faculty closure session

At the end of the cohort, the faculty hold a closure session
with the Registrar. The session covers:

1. Final mark ratification.
2. Cohort evidence seal ceremony.
3. Honour Ledger entries.
4. Recommendations to the next cohort.
5. Bond of Honour closing affirmation.

The closure session is itself anchored on the cohort evidence
seal and is retained for seven years.

## 24. Appendix K — Final note to faculty

The Associate credential is the first sovereign instrument a
candidate holds. Faculty are, in that sense, custodians of the
Academy's sovereign standard at the very moment of entry.
Faculty carry this charge gravely and honourably.

A candidate remembers their faculty for the rest of their
sovereign career. Faculty are reminded of that sovereign
memory, and act accordingly.

## 25. Appendix L — Faculty reference card (at-a-glance)

- Handbook pillars: fail-closed, APO, rail-aware, evidence,
  active-active, Sentinel, Bond of Honour, codebase fidelity.
- APO states: `VISIBLE (0) → DEPENDABLE (1) → AVAILABLE (2) →
  SPENDABLE (3)`.
- `TransactionState` (0..12): `CREATED, PENDING, VALIDATED,
  AUTHORISED, IN_PROGRESS, DISPATCHED, ACKNOWLEDGED, SETTLED,
  CANCELLED, REVERSED, STALLED, REJECTED, FROZEN`.
- `SentinelState`: `CASE_OPEN, CASE_ELEVATED, CASE_SEALED,
  CASE_CLOSED, ERROR_REQUIRES_HUMAN` (tier-escalation).
- Anchor modules: `KoreNet.API, KoreOrchestrator, KoreVault,
  RailSync, LICK`.
- Regulatory anchors: ISO 20022 CBPR+, SWIFT CSCF, FATF Rec 16,
  PSD2/3, BIS PFMI, NIST SP 800-63-3, FIPS 140-3.
- Lab gate exercises: L-02, L-05, L-09, L-10.
- Mandatory outcomes: LO-CP-A-01, 02, 03, 06, 07, 16.
- Pass / Distinction: 60% / 80%.
- Weighting: 60% written / 30% lab / 10% viva.

This reference card may be printed and carried by faculty in
the cohort pocket folder.
