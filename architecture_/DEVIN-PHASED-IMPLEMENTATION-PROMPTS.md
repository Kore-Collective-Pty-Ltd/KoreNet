# KORENET — DEVIN PHASED IMPLEMENTATION PROMPTS

> Six sequential prompts. **Run one phase per Devin session.** Do not combine.
>
> Each phase has exit criteria that are **demonstrable** — a passing test, a query result,
> a non-zero exit code. Not an assertion that work was done.
>
> **Every phase prompt must be prefixed with the PREAMBLE below.** Devin does not carry
> context between sessions, and without the preamble it will repeat the `pg_stat` error
> that invalidated three conclusions during the 2026-09-19 investigation.
>
> Canonical architecture: `architecture/KORENET-OMEGAFINAL-ARCHITECTURE-PROMPT.md`
> **Binding amendment (authoritative on sequencing and completion):**
> `architecture/OMEGAFINAL-AMENDMENT-20260920.md`
> Review informing this decomposition: `architecture/reviews/BRYAN-FURY-ARCHITECTURE-REVIEW-20260919.md`
>
> The six phases below are the six execution steps of the amendment §1, in order.

---

# PREAMBLE — PREPEND TO EVERY PHASE

```
You are implementing part of the KoreNet cross-border payments platform.

READ FIRST, IN FULL:
  architecture/KORENET-OMEGAFINAL-ARCHITECTURE-PROMPT.md
  architecture/OMEGAFINAL-AMENDMENT-20260920.md

Section 0 of the first document is VERIFIED MEASURED GROUND TRUTH from 2026-09-19.
Treat it as established fact. Do not re-derive it.

The amendment is AUTHORITATIVE wherever it conflicts with sequencing or
completion language in the canonical prompt.

## NON-NEGOTIABLE RULES

1. pg_stat_user_tables IS UNRELIABLE in this estate. n_live_tup, n_tup_ins and
   n_tup_del are NOT populated — the July 2026 migration was a physical restore,
   which carries data files but not statistics. stats_reset is NULL, which makes
   the counters look trustworthy. THEY ARE NOT.
   Only SELECT count(*) is authoritative. This error previously produced three
   wrong conclusions: "instrument_registry is empty" (1,077 rows), "Vaults has
   1 row" (822 rows), "no payments were ever written" (~3,300 exist).

2. NEVER convert UNKNOWN into PASS, READY or CERTIFIED.

3. NEVER claim a resource is provisioned because IaC exists for it.

4. NEVER claim an external bank ledger has posted without external bank evidence.
   Internal ledger, shadow ledger, Universal Settlement, blockchain/DLT state,
   generated messages and generated certificates DO NOT prove external posting.
   Besu block production is not settlement evidence.

4a. UNCORROBORATED RECORDS RETAIN THEIR PROVENANCE. A record without external
   corroboration may exist, but may not contribute to a balance, a total, a
   settlement proof or a certification.

5. NEVER fabricate bank connectivity, balances, settlements, certificates or
   approvals. If something cannot be verified, report it as BLOCKED with the
   specific external dependency named. A synthetic input that lets a pipeline
   appear to complete is worse than a blocked pipeline.

6. The repository is a SHARED WORKTREE with concurrent agents.
   Never `git add -A`. Never reset, stash or force-push. Stage explicit paths only.

7. Do not create stubs where real implementation is possible. Do not create a
   second implementation of something that already exists — reconcile instead.

## THREE SYSTEMS NAMED "FABRIC" — DO NOT CONFLATE

  Fabric.Data         .NET Entity Framework project — transactional OLTP
  Microsoft Fabric    SaaS analytics — OneLake, Lakehouse (korenetfabric01, F2 SKU)
  Hyperledger Fabric  permissioned DLT — NOT CURRENTLY DEPLOYED

The platform runs Hyperledger BESU (889,903 blocks carrying only 477 transactions
— empty blocks on a timer). There are no Fabric peers, orderers, CA or chaincode.

## ENVIRONMENT

  PostgreSQL 18.6      korenetprog.postgres.database.azure.com, 51 databases
  Working credential   k8s secret bitcoin-core/korenet-secrets:postgresConnectionString
                       (mcp-postgres-db and mcp-postgres-crm-db are STALE)
  AKS context          akskoreneet
  ACR                  korenetsacr.azurecr.io
  .NET SDK             INSTALLED at C:\Program Files\dotnet (10.0.112/204/303).
                       DO NOT trust PATH: the Azure Logic Apps VS Code extension
                       injects its own 6.0/8.0 SDK into every terminal it spawns,
                       which is why this was previously recorded as "not installed".
                       ALWAYS build via ./build.ps1 — it resolves the SDK from
                       global.json, sets DOTNET_ROOT for child processes, and
                       fails non-zero. Verified 2026-09-20: 125 projects, 0 errors.
  Python               C:/Python313/python.exe
  Branch               feat/platform-ubi-integration-20260918 (not pushed)
  New Azure SQL        korenet-sql-san-prod / KoreNetProd, southafricanorth,
                       CI collation, Local backup redundancy, Entra-only auth,
                       no firewall rules, NO SCHEMA YET

## REPORTING

Report every item in exactly one state. Do not collapse these:

  CODE_DEFINED · RESOURCE_DISCOVERED · RESOURCE_PROVISIONED
  RESOURCE_HEALTHY · RESOURCE_CERTIFIED · BLOCKED_BY_EXTERNAL_DEPENDENCY

End every session with: what was demonstrated (with the command and its output),
what was not, and what is blocked and on whom.
```

---

# PHASE 0 — MAKE THE PLATFORM MEASURABLE AND SAFE

**No new architecture. Nothing downstream is verifiable until this completes.**

```
Implement Layer 0 of architecture/KORENET-OMEGAFINAL-ARCHITECTURE-PROMPT.md §3A.

## 0.1 READINESS CHECKS MUST FAIL ON EMPTY   ← HIGHEST PRIORITY

ROOT CAUSE, MEASURED 2026-09-20: the checks do not query anything. 22 of 22
validators had NO database, repository or HTTP dependency; 21 of 22 ended in
`await Task.CompletedTask`; only GoLiveControlValidator could ever assign a
failure, and NOTHING in the layer ever assigned a Warning. Every other result
was a hardcoded CheckStatus.Passed. The readiness layer was a constant function
returning PASS, run 33.2 million times. See §0.12.1.

FIXED CENTRALLY (§0.12.2). CheckResult now downgrades any Passed carrying no
EvidenceJson to Skipped ON CONSTRUCTION, so no validator can assert a pass it
cannot evidence, and a new validator inherits the rule automatically.

  IReadinessFactProbe + NpgsqlReadinessFactProbe   count(*), never pg_stat
  DataBackedCheck                                  missing/empty => Failed,
                                                   probe error => Error
  ReadinessClassifier                              unevaluated blocker => NotReady;
                                                   Skipped excluded from denominator

Measured effect: the 20 constant-pass validators now emit ZERO passes.
GoLiveControlValidator keeps its genuine governance passes, which already
serialise their state as evidence, and loses its 12 structural ones.
LedgerIntegrityValidator is fully data-backed (settlement.payment = 0 rows now
FAILS; public.TreasuryTransfers = 129 passes with the count recorded).

62 tests. Mutation-verified twice: removing the coercion fails 46; relaxing the
ledger row minimum fails 4.

EXPECT the platform to report NotReady with a low score. That is correct. The
previous 99.81% was the absence of a measurement, not a good result.

STILL TO DO: only LedgerIntegrityValidator has real probes. The other 21 report
Skipped — honest but uninformative. Give each its own probe. Do NOT quote an
aggregate readiness figure until then.

## 0.2 RESOLVE DUPLICATE FLEETS

Measured 2026-09-20 against context `akskoreneet`. Re-measure before acting; the
earlier two-namespace description of this problem is no longer accurate.

There are now THREE overlapping namespaces, not two: `default` (562 deployments),
`korenet` (531) and `korenetprod` (248). Of 1,073 distinct service names across
them, 229 appear in two or more:

  default+korenet              130
  default+korenetprod           52
  all three                     39
  korenet+korenetprod            8

The seven settlement services previously named are NOT a simple duplication, and
treating them as one will cause an outage:

  koresettle, koresettlement, korenet-settlement-clearing, korevault-ledger,
  ledger-truth, korepaymentmirror   -> exist ONLY in `default`, running,
                                       and carry NO database configuration.
                                       There is no configured counterpart to
                                       promote. Scaling `default` down removes
                                       the only instance.

  korenet-settlement-authority      -> `default` 1/1 without DB config;
                                       `korenetprod` WITH DB config but scaled
                                       to 0/0. The configured instance is not
                                       serving.

So for six of the seven the task is to CONFIGURE them, not to deduplicate them.
This is the same defect as 0.1 and the in-memory fallback: services serving
traffic with no durable store. Do not scale anything down to "resolve" it.

Attestation is meaningless while a service exists twice with different config —
the control plane attests whichever instance it happens to query. It is equally
meaningless when the serving instance has no store at all.

Produce a written inventory of the 229 overlapping names classified as: genuine
split-brain, intentional per-tenant deployment, or dead. Note that a repeated
name is not automatically a duplicate — korepulse appears in bitcoin-core,
bitcoin-supersonic and koresafe-wallets, which are distinct purposes.

For each genuine split-brain pair, determine which namespace is canonical,
record the decision and its evidence, then scale down the non-canonical one.
Where only an unconfigured instance exists, configure it; do not delete it.

DEMONSTRATE: the classified inventory, and `kubectl get deploy -A` showing one
serving instance per genuinely duplicated service. State explicitly how many
services were configured rather than deduplicated.

## 0.3 TIER AND QUARANTINE THE SYNTHETIC ESTATE

Apply §3B.7 disposition. Do NOT delete anything yet — set read-only and tag.
Produce a written inventory with row counts obtained via count(*), never pg_stat.

## 0.4 SECURITY REMEDIATION

a) Azure SQL server `koresql0001` firewall rule `development` (0.0.0.0/0)
   — CLOSED 2026-09-20. Rule deleted after proving 0 connections in 30 days,
   0 failed connections, and 0 of 1,491 cluster secrets referencing it (control
   search returned 506 hits, so the negative is meaningful). See §0.11.1.
   Public network access ALSO disabled 2026-09-20; no private endpoints or VNet
   rules exist, so the server is unreachable. Proven by login probe returning
   "Deny Public Network Access is set to Yes" (refused before auth), with a
   control probe against another server returning a login-layer error instead.
   RESIDUAL, still open: SQL admin with no Entra admin, four unused Online
   databases still billable. Decommissioning is an owner decision.

b) DO NOT "relocate the bitcoin-core credential". MEASURED 2026-09-20: that
   secret exists in 16 NAMESPACES, 7 of them holding the identical value, and
   955 workloads consume it (394 bulk envFrom + 10,796 secretKeyRef). Moving
   the bitcoin-core copy reduces exposure by ZERO and risks 955 workloads.
   Argo owns the ns/korenet copy, so a kubectl patch is reverted on next sync.

   The real remediation is ROTATE → CONSOLIDATE → REPOINT REFERENCES via the
   chart, references removed BEFORE keys. See §0.11.2. This is a governed
   runbook and an owner decision, not an agent action. Report it BLOCKED.

## 0.5 RESTORE THE BUILD   — CLOSED 2026-09-20, DO NOT REDO

This item previously read "global.json pins .NET SDK 10.0.100; only 6.0 and 8.0
are installed. The solution does not build." THAT WAS WRONG — it was measured
against the SDK shim the Azure Logic Apps extension injects into the terminal
PATH. The real SDK was installed the whole time.

Verified 2026-09-20: KoreNet.Solution.sln, 125 projects, 0 warnings, 0 errors.

Build via ./build.ps1. Do not call bare `dotnet`. Do not re-pin global.json.
If you see only 6.0/8.0 SDKs, you are looking at the shim — check
(Get-Command dotnet).Source before concluding anything.

## 0.6 PUSH THE BRANCH

feat/platform-ubi-integration-20260918 has 16 unpushed commits. Push it.
Do not merge. Do not force-push.

## EXIT CRITERIA — ALL MUST BE DEMONSTRATED

[~] An empty table causes a readiness check to return FAIL (shown, not claimed)
    — DONE for LedgerIntegrity 2026-09-20; 20 validators still constant-pass
[x] Overlapping names classified: split-brain, per-tenant, or dead
    — DONE 2026-09-20. 229 overlapping names: 124 split-brain DIVERGENT (serving
      different images), 16 split-brain, 79 already resolved, 10 dead, and
      ZERO per-tenant — no namespace or deployment carries a tenant label, so
      the per-tenant hypothesis is refuted. See PHASE-0.2-FLEET-CLASSIFICATION.
[ ] One serving instance per genuinely duplicated service
    — 140 to resolve; prioritise the 57 running entirely different repositories
[ ] Services that had no store are configured, not deleted
    — 6 settlement services in default still unconfigured
[ ] 54 deployments run an UNTAGGED image (:latest) — cannot be attested, must be pinned
[!] Bank edge fleet must stop asserting LIVE connectivity that does not exist
    — 55 edge-<bank>-<region> deployments; all 56 configs hardcode
      "status":"LIVE" for 53 named banks, and all 56 proxy_pass back into
      KoreNet. Zero reach an external bank. §17 must not attest these.
[x] Synthetic estate tiered, read-only, inventoried with count(*)
    — DONE 2026-09-20. Inventory in PHASE-0.3-ESTATE-INVENTORY. Writes refused by
      quarantine.reject_write triggers on bank_deployments and both readiness
      tables; readiness frozen at 254,082,510 rows. Vaults and
      settlement_transactions tagged only — they stay behind the runbook gate.
[x] koresql0001 firewall no longer permits 0.0.0.0/0  — DONE 2026-09-20
[ ] Credential consolidation: BLOCKED, owner decision (§0.11.2) — not agent-actionable
    — compounded: every workload connects as bryanadmin, which OWNS all six
      estate tables and holds CREATEROLE/CREATEDB/BYPASSRLS. No application
      role exists, so REVOKE cannot restrict anything.
[x] ./build.ps1 succeeds  — DONE 2026-09-20, 125 projects, 0 errors
[ ] Branch pushed
```

---

# PHASE 1 — DATA FOUNDATION

**Primary plane. Everything else depends on it.**

```
Implement Layer 1 — §3B separations and §5.0 double-entry journal.
Phase 0 must be complete. Verify it before starting.

## 1.1 DOUBLE-ENTRY JOURNAL   ← THE FOUNDATION

Implement §5.0 in KoreNetProd exactly as specified: journal_entry and
journal_line, append-only, with these invariants enforced IN THE DATABASE —
constraints and triggers, not application code:

  · every entry balances per currency: SUM(DR) = SUM(CR)
  · minimum two lines, at least two distinct accounts
  · no UPDATE, no DELETE on posted entries — REVOKE the privileges
  · amount_minor is bigint, minor units, ALWAYS POSITIVE (direction carries sign)
  · corrections only by reversal entry, never by mutation

This is why public."Vaults" holds $3.85 quadrillion across 822 rows: those
balances were written, not posted. No double-entry system can produce that.

## 1.2 CHART OF ACCOUNTS

Per §5.0.3, with `account_purpose` NON-NULLABLE and `book` NON-NULLABLE.

## 1.3 FOUR-COLUMN LEDGER

Per §5.0.4 — Date, Reference, Particulars, Debit, Credit, Balance DR, Balance CR.
Running balance on the account's normal side. Derived from journal_line, never
stored as source of truth.

## 1.4 SAFEGUARDING SEGREGATION

Per §5.0.5. A DR on SAFEGUARDING with a CR on OPERATIONAL (or reverse) must be
REJECTED BY CONSTRAINT unless carrying an authorised entry type.

DEMONSTRATE: attempt the transfer, show the database rejects it.

## 1.5 MONEY AS A TYPE

Amount and ISO 4217 currency inseparable. Minor units as integers. Never float.
Cross-currency arithmetic impossible without an explicit conversion record
carrying rate, source and timestamp.

Note: crm_card_loads.amount_usd currently mixes ZAR and USD. Fix the general
case, not just that column.

## 1.6 PROVENANCE AT WRITE

Per §5.0.6 — OBSERVED / COMPUTED / SEEDED, mandatory.
Enforce in the balance projection that SEEDED never contributes to a reported
balance or total.

## 1.7 ONE DDL AUTHOR + CI GATE

Per §3B.5. Add CI checks that FAIL the build on:
  · a hand-stamped __EFMigrationsHistory row (no 14-digit timestamp prefix)
    — 10 currently exist
  · raw-SQL DDL against an EF-owned object
  · a hash, signature or address column without an explicit CS or binary COLLATE
    — the database default is CI, so omission silently produces the wrong type

## 1.8 FAIL-CLOSED PERSISTENCE

53 of 208 core services run with NO connection string; the documented fallback
is a volatile in-memory store.

Four controls, all required — code removal alone would have converted 53 silent
failures into 53 crash-loops discovered in production:

  a) DELETE the in-memory code path. Not a flag — remove the type.
     Start with Common.Fabric/Services/OmegaUltraKrptService.cs:56
  b) Fail at STARTUP: missing or unreachable connection string ⇒ process does
     not start. Not "starts unhealthy" — does not start.
  c) Readiness proves a WRITE round-trip against a probe row, not SELECT 1.
     SELECT 1 succeeds against a read replica and against the wrong database.
  d) Admission control (Gatekeeper/Kyverno) rejecting any Deployment labelled
     as requiring persistence without a connection-string secret reference.
     This catches it at the manifest level, where the failure actually occurred.

## 1.9 MIGRATE THE ESTATE

Per §5.0.7. Vaults: identities only, balances ZEROED. Tier A: 109 corroborated
as OBSERVED, 443 as SEEDED. Tier B and C: quarantine, never post.

## EXIT CRITERIA

[ ] Unbalanced entry rejected by the database (demonstrated)
[ ] UPDATE on a posted entry fails on privilege (demonstrated)
[ ] SAFEGUARDING→OPERATIONAL transfer rejected by constraint (demonstrated)
[ ] Two signatures differing only in case do not collide, on a CI-collation database
[ ] Service with no connection string exits non-zero (demonstrated)
[ ] CI rejects a hand-stamped migration history row (demonstrated)
[ ] Trial balance holds: SUM(DR) = SUM(CR) per currency across the book
[ ] Vault balances derived from journal entries, not written
```

---

# PHASE 2 — ONE BANK, END TO END, REAL

**This is where the platform becomes real. One bank working beats N banks generic.**

```
Implement Layer 2. Phases 0 and 1 must be complete.

Build for ČSOB Slovakia only — the one real rail. Do NOT generalise to N banks.
Generalising bank onboarding before one bank onboarding exists is what produced
bank_deployments at 30.6M rows and 197 GB.

## 2.1 ISO 20022 CANONICAL MODEL

CBPR+ MT/MX coexistence ended November 2025. Per §18A.1:

  pacs.008 ← MT103     pacs.009 ← MT202     camt.053 ← MT940/950
  camt.054 ← MT900/910 pacs.002 (status)    pain.001 / pain.002
  camt.056 / camt.029 (recall, resolution)

The canonical internal model is MX-NATIVE. MT exists only in a quarantined
legacy-inbound adapter, never outbound.

This is NOT format translation. The schema must hold structured party data,
Purp purpose codes, structured RmtInf and LEI. Truncating MX into MT-shaped
columns defeats the migration and fails scheme validation. Truncation is a
HARD FAILURE, never silent.

DELETE FROM SCOPE: mt910-force-api. MT910 is a bank's credit advice TO you.
A service that "forces" one manufactures the exact evidence §5 forbids.

## 2.2 BANK FEED INGESTION   ← THE KEYSTONE

ops.bank_feed_cursor = 0. No bank statement has EVER been ingested. The platform
has no external truth to reconcile against, which is why 90% of settlement
transactions are unreconciled and why 772 records reached SETTLED unchallenged.

Build camt.053 / camt.054 ingestion into bank_feed_cursor over the existing
ČSOB MultiCash rail.

If no real ČSOB file is available, report BLOCKED_BY_EXTERNAL_DEPENDENCY and
name who must provide it. Do not synthesise one. Do not proceed to 2.3 with
fabricated input.

## 2.3 SETTLEMENT GATED ON ACKNOWLEDGEMENT   ← THE FIRST-REAL-PAYMENT GATE

State machine, per §18D.1:

  INITIATED → SCREENED → RELEASED → ACK_RECEIVED → RECONCILED → SETTLED

SETTLED must be UNREACHABLE without an ingested bank acknowledgement AND
reconciliation evidence, under the rail's ACTUAL finality rules.

A SYNTHETIC BANK ACKNOWLEDGEMENT CANNOT SATISFY THIS GATE.

DEMONSTRATE with a negative test: attempt to reach SETTLED with no acknowledgement
present, show it is refused.

This gate blocks Phase 4 entirely. Do not generalise bank deployment until it passes.

## 2.4 SANCTIONS SCREENING — IN PATH, BLOCKING

Per §18A.3. Synchronous, before release, fail-closed. All parties including
free-text fields. List version recorded against every decision for replay.

DEMONSTRATE: screening unavailable ⇒ payment does not release.

## 2.5 PAYMENT CORRECTNESS PRIMITIVES

Per §18A.2: settlement finality definition, cut-off times, value dating,
business calendars, charge bearer (OUR/SHA/BEN), limits framework,
maker-checker IN THE PAYMENT PATH (not just runbooks), FX rate sourcing with
timestamp and tolerance, returns and recalls.

Business date is DERIVED from instant per calendar rules — it is NOT the UTC date.

## 2.6 RECONCILIATION

Write the MATCHING SPECIFICATION first: amount tolerance, date window,
reference-matching hierarchy, partial and many-to-one matching, FX tolerance.
Reconciliation without a written matching rule is a per-implementer judgement call.

Break lifecycle: OPEN → INVESTIGATING → RESOLVED → WRITTEN_OFF, with aging and
escalation. Load the 975 currently-unreconciled items into it.

## 2.7 IDEMPOTENCY AND OUTBOX

  · Idempotency as a UNIQUE DATABASE CONSTRAINT on the client key, distinct from
    UETR. Broker dedupe has a time window and does not survive redelivery outside
    it. Tier B is 417 realised duplicates — this is not hypothetical.
  · Transactional outbox so a state change and its event are atomic. Without it,
    a phantom "released" event is money moved with no record.

## 2.8 ENTANGLEMENT REGISTRY

Per §7. Bidirectional lookup. Belongs here, with real identifiers flowing through it.

## EXIT CRITERIA

[ ] A genuine ČSOB camt.053 ingested; ops.bank_feed_cursor non-zero
[ ] One payment traverses INITIATED → ... → RECONCILED end to end
[ ] SETTLED unreachable without acknowledgement (negative test demonstrated)
[ ] Screening unavailable blocks release (demonstrated)
[ ] Maker-checker enforced in the payment path
[ ] Duplicate idempotency key rejected by database constraint (demonstrated)
[ ] 975 unreconciled items loaded into the break lifecycle with aging
[ ] Zero outbound MT generation remains in the codebase
```

---

# PHASE 3 — EVENT FABRIC AND CONTROL PLANE OVER REAL EVIDENCE

```
Implement Layers 3 AND 4. Phases 0–2 must be complete.

These are ONE phase. Attestation computed over an evidence path that does not
emit events attests nothing — it signs a snapshot it cannot explain.

The control plane is built FOURTH, not first. Its product is trustworthy
verdicts. Building a larger attestation apparatus before evidence semantics are
fixed does not fix the problem — it SIGNS it. A cryptographically attested false
PASS is worse than an unsigned one, because it is harder to challenge.

## 3.0 EVENT FABRIC WITH REAL CONSUMERS          §8

All payment and settlement Service Bus topics are currently 0 bytes. An event
fabric with no producer is not integration; a topic with no consumer is a
silent drop.

  · Every Phase 2 state transition emits a domain event THROUGH the §2.7
    transactional outbox. No direct publish from application code.
  · Every topic has at least one identified consumer and a dead-letter path
    that is monitored, not merely configured.
  · Every event carries CorrelationId, and payment-path events carry UETR,
    BankReference and ProviderReference where assigned (§7.1).
  · Gateways (§10) route to real consumers. Do not stand up a gateway class
    whose downstream does not exist.

DEMONSTRATE: a state change and its event commit atomically; kill the publisher
between the two and show no phantom event and no lost event.

## 3.1 SOVEREIGN REGISTRY          §12 — resources, workloads, releases, evidence
## 3.2 TOPOLOGY CONTROLLER         drift detection → KRPT events
## 3.3 ATTESTATION                 §17, every field, evidence-referenced
## 3.4 CERTIFICATION               computed FROM evidence, never asserted
## 3.5 FOUR GO-LIVE DIMENSIONS     §18D

  TECHNICALLY_READY · OPERATIONALLY_READY · COMPLIANT · LAUNCH_AUTHORISED

A single unevidenced compliance gate blocks LAUNCH_AUTHORISED regardless of
technical state.

## 3.6 DEFINE EXPIRY SEMANTICS

Currently undefined: what happens when a gate expires WHILE the platform is
authorised and processing. Does authorisation auto-revoke? Do in-flight payments
halt or complete? A lapsed licence mid-flight is a real scenario. Define it.

## EXIT CRITERIA

[ ] State change and event commit atomically under publisher failure (demonstrated)
[ ] Every payment/settlement topic has an identified consumer and monitored DLQ
[ ] Certification computed from evidence; UNKNOWN never resolves upward (tested)
[ ] Four dimensions compute independently
[ ] LAUNCH_AUTHORISED returns false AND NAMES the specific unevidenced gate
[ ] Registry reconciliation fails certification when a deployment drifts
[ ] Expiry-during-operation behaviour defined and tested
```

---

# PHASE 4 — SCALE-OUT

```
Implement Layer 5. Phase 2 must have produced ONE working bank that passed the
first-real-payment gate (§18D.1) on genuine external evidence.

Only now generalise. Planes 03 (regional), 04 (bank workload), 05 (edge).

## 4.1 SECOND BANK BY CONFIGURATION ONLY — no code change
## 4.2 PER-BANK ISOLATION

Be honest about what isolation you have. Namespace isolation is NOT failure-domain
isolation. While every bank shares one AKS cluster, per-bank isolation is LOGICAL
ONLY. Either provision a separate cluster for the payment-critical path, or state
the limitation explicitly in the topology.

## 4.3 SPONSOR DEPENDENCY

If participation is indirect via a sponsoring bank, certification state IS SHARED
for every bank routed through that sponsor. Model the sponsor-dependency edge
explicitly; certification must INHERIT from sponsor state, not compute independently.

## 4.4 ADDRESS THE SPOFs

Per the Fury review §6. At minimum: KoreNetProd Local backup redundancy versus the
DORA testing obligation (region loss currently destroys data AND backups — this
needs an owner decision, not silence), ACR geo-replication, Service Bus geo-DR,
AZ spread and PodDisruptionBudgets.

## EXIT CRITERIA

[ ] Second bank onboarded by configuration and evidence only
[ ] Fault-injected bank failure does not contaminate the first (demonstrated)
[ ] Sponsor dependency modelled where participation is indirect
[ ] RTO/RPO stated numerically per service tier AND exercised
```

---

# PHASE 5 — ANALYTICS, DLT AND DOCUMENTATION

```
Implement Layer 6. All prior phases complete.

## 5.1 MICROSOFT FABRIC / ONELAKE

Fed ONLY from KoreNetProd. Never from the legacy estate — ingesting the synthetic
data propagates it into analytics and makes real and fabricated harder to separate.

korenetfabric01 is an F2 (2 capacity units). Either size against a measured
throughput number or document the constraint WITH that number.

## 5.2 HYPERLEDGER FABRIC — §18E

Decide the purpose first (§18E.0) and record it in the Sovereign Registry.

Build multi-org from the start. Endorsement policy is the entire point:

    AND('KoreNetMSP.peer', 'BankMSP.peer')

A single-org Fabric network is a slow database with a consensus layer doing
nothing. Until a counterparty runs a peer, this plane adds no assurance the
journal does not already provide.

Chaincode holds ATTESTATIONS, never balances. The journal is authoritative for
what balances are; the chain is authoritative for what was agreed, by whom, when.

Besu: keep for tokenisation if required, retire otherwise. Do not run two chains
out of inertia. Do not migrate Besu first — it carries 477 transactions.

## 5.3 TOPOLOGY, DIAGRAMS, PDF

architecture/topology/korenet-topology.yaml as the single source.

Diagrams and the PDF must be GENERATED FROM it and CI-verified to match.
Hand-drawn diagrams diverge and then lie.

## EXIT CRITERIA

[ ] OneLake fed only from the authoritative store
[ ] A counterparty org — not a second KoreNet org — endorses a transaction
[ ] Transaction REJECTED when the counterparty peer declines (demonstrated)
[ ] Every on-chain fact traces to a journal entry; orphan check runs continuously
[ ] Diagrams generated from topology; CI fails on divergence
```

---

# EXTERNAL DEPENDENCY REGISTER

**These cannot be implemented by any agent.** They are not Definition-of-Done items;
they are gates with named owners. A DoD that cannot be met will be declared met.

| dependency | blocks | owner |
|---|---|---|
| PI / EMI authorisation (NBS or passported) | all client-fund movement | — |
| SEPA scheme adherence (EPC SCT / SCT Inst) | all EUR SEPA traffic | — |
| Sponsor bank agreement, if indirect | addressing, settlement, safeguarding layout | — |
| Safeguarding accounts opened and designated | §5.1 | — |
| Real ČSOB camt.053 files | Phase 2.2 — **the keystone** | — |
| Sanctions list subscription | Phase 2.4 | — |
| Counterparty running a Fabric peer | Phase 5.2 — the entire value of Fabric | — |
| SWIFT CSP / CSCF attestation | if SWIFT-connected | — |
| TLPT (DORA, significant entities) | DORA compliance | — |
| HSM key ceremony with custodians | §20 | — |
| DORA Register of Information | DORA compliance | — |
| Decision: Local backup redundancy vs tested DR | RTO/RPO, DORA testing | — |

Assign an owner and a date to every row before Phase 2 completes.

---

# THE CRITICAL PATH

Engineering is not on it:

```
licence / participation decision  (NBS, or sponsor bank)
  └─> participation model: direct vs sponsored
        └─> payment schema: addressing, settlement account, safeguarding
              └─> ISO 20022 canonical model
                    └─> camt.053 ingestion against a REAL ČSOB file
                          └─> settlement gated on real acknowledgement
                                └─> reconciliation under a written matching rule
                                      └─> defensible ledger
                                            └─> evidence-based certification
                                                  └─> LAUNCH_AUTHORISED
```

Edge fabric, per-bank VNets, 18 gateway classes, Cosmos projections, OneLake,
the diagrams and the PDF are parallel or downstream. **None of them shortens this
chain.** Engineering that runs ahead of the participation decision will be rebuilt,
because that decision shapes the schema.

**The honest position:** the entire factual basis of the estate is **109
externally-corroborated settlement transactions**. Everything else is unproven or
synthetic. The platform is not near production — it is at the beginning of building
its first real payment.
