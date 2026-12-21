**# Bryan Fury — KoreNet OMEGAFINAL Architecture Review**

**\*\*Date:\*\*** 2026-09-19

**\*\*Reviewed:\*\*** \`architecture/KORENET-OMEGAFINAL-ARCHITECTURE-PROMPT.md\`

**\*\*Basis:\*\*** Section 0 verified ground truth treated as established fact.

**---**

**## Verdict**

The specification is unusually honest about its own platform and contains several controls

most payment architectures omit. It is also **\*\*sequenced backwards\*\***, \*\*not implementable as

one work item\*\*, and **\*\*missing the accounting foundation\*\*** that the rest of it assumes.

\> The core problem: this is a spec for a platform operating at scale, written for a platform

\> that has never correctly executed and reconciled a single payment. \*\*109 externally-corroborated

\> settlement transactions is the entire factual basis of the estate.\*\* Everything else is

\> unproven or demonstrably synthetic. The document plans for N banks, \~20 planes and 18 gateway

\> classes; the immediate need is one bank, one payment, one reconciliation, provably.

**---**

**## 1. Sequencing is inverted**

An agent working top-down reaches the instruction "do this first" **\*\*last\*\***. Six specific errors:

\| # | error | why it matters |

\|---|---|---|

\| 1 | **\*\*Plane 08 (Database) at position 8\*\*** | Registry, attestation, certification and evidence all need durable persistence. §0.6 is the empirical demonstration — 53 services building over absent persistence today. |

\| 2 | **\*\*Plane 01 (Sovereign Control) at position 1\*\*** | The control plane's product is trustworthy verdicts. Building attestation before fixing evidence semantics doesn't fix the problem — **\*\*it signs it\*\***. A cryptographically attested false PASS is strictly worse than an unsigned one. |

\| 3 | **\*\*Plane 11 (Scheme Access) last\*\*** | Direct vs sponsored participation determines BIC addressing, settlement account, on-behalf-of fields and safeguarding structure. These are **\*\*schema-shaping inputs\*\***. Build the persistence model first and you build it twice. |

\| 4 | **\*\*Planes 04/05 before one bank works\*\*** | Generalising bank deployment before one real onboarding is exactly the pattern that produced \`bank_deployments\` at 30.6M rows. Do not repeat it at a higher level of formality. |

\| 5 | **\*\*Plane 07 (OneLake) before a transactional source\*\*** | Ingesting the current estate propagates 360 GB of synthetic data into analytics and makes real vs fabricated harder to separate. |

\| 6 | **\*\*Fleet reconciliation buried in remediations\*\*** | You cannot attest deployment state while the same service runs twice with different configuration. Prerequisite to every attestation claim. |

**### Correct dependency order**

\`\`\`

LAYER 0 — PRECONDITIONS

  ├─ Readiness checks fail on empty

  ├─ Duplicate fleet reconciliation — one canonical namespace

  ├─ Data tiering + quarantine of synthetic estate

  ├─ Security remediation — koresql0001 firewall, bitcoin-core credential

  ├─ Build restoration — .NET 10 SDK        ← NOT in the original remediation list

  └─ Scheme/licence/participation discovery — non-code, schema-shaping

LAYER 1 — PERSISTENCE FOUNDATION

  ├─ Database Fabric: KoreNetProd schema, collation discipline, private endpoint

  ├─ Double-entry journal                    ← MISSING FROM SPEC

  ├─ AccountPurpose discriminator + segregation constraints

  ├─ One-DDL-author rule + migration CI gate — before the first table

  └─ Fail-closed persistence contract

LAYER 2 — PAYMENTS CORRECTNESS

  ├─ ISO 20022 canonical model, MX-native

  ├─ Bank feed ingestion → camt.053 → bank_feed_cursor        ← KEYSTONE

  ├─ Settlement gated on ingested acknowledgement

  ├─ Sanctions screening, in-path, blocking, fail-closed

  ├─ Payment correctness primitives

  └─ Entanglement Registry

LAYER 3 — EVENT + INTEGRATION

  ├─ Event Fabric with real payment topics

  ├─ Transactional outbox                    ← MISSING FROM SPEC

  └─ Gateway Fabric — only classes with a real consumer

LAYER 4 — CONTROL + ATTESTATION (now has real evidence to compute from)

LAYER 5 — SCALE-OUT (only after one bank works end to end)

LAYER 6 — ANALYTICS

\`\`\`

\*\*Plane 01 moves from first to fourth. Plane 08 moves from eighth to first.

Plane 11 moves to zeroth as discovery and stays last as a gate.\*\*

**---**

**## 2. Scope — must be decomposed**

Not a single work item. Several DoD items are \*\*not implementable by an engineering agent at

all\*\*: PI/EMI licensing, SEPA adherence, sponsor agreements, TLPT, witnessed key ceremony,

SWIFT CSCF attestation, DORA Register of Information.

\> Its escape hatch — "or explicitly blocked by a verified external dependency" — is the right

\> mechanism, but it depends entirely on the agent being honest, and §0.12 documents that this

\> platform's established behaviour is to report PASS.

\*\*Move non-implementable items out of the DoD into an external-dependency register with named

owners, evidence requirements and expiry dates. A DoD that cannot be met will be declared met.\*\*

**---**

**## 3. Contradictions**

**### 3.1 Local backup redundancy vs tested DR — sharpest conflict**

\`KoreNetProd\` uses **\*\*Local\*\*** redundancy for residency. Region loss destroys data *\*and\** backups.

No recovery path ⇒ no RTO ⇒ nothing to test — and **\*\*DORA requires the test, not the number\*\***.

Requires an explicit owner decision: cross-region backup to a residency-compliant location, or

a signed acceptance that region loss is unrecoverable.

**### 3.2 §16 grants authority to a system that does not exist**

**\*\*Hyperledger is listed as a source-of-truth layer. It is not deployed and never was.\*\***

Separately: Besu at **\*\*889,903 blocks / 477 transactions\*\*** is producing empty blocks on a timer.

That is a heartbeat, not a ledger. Granting it source-of-truth authority overstates it by

roughly three orders of magnitude.

**### 3.3 Bank isolation vs sponsored participation**

If reach and settlement derive from one sponsor's BIC, certification state **\*\*is\*\*** shared across

every bank routed through that sponsor. The spec asserts isolation then introduces the

dependency that breaks it.

**### 3.4 §13 defers to a repository standard that does not exist**

Both Terraform and Bicep are in use (\`infra/terraform/\`, \`infra/bicep/\`, \`infra/modules/\`,

\`ESSL/infra/terraform/\`). The spec prescribes a *\*domain\** split over an existing *\*tool\** split

and says preserve both. Likely outcome: a third overlapping layout.

**### 3.5 §5's best rule is already violated by live artifacts**

\- **\*\*\`bankserv_settlement_confirmations\`\*\*** — name asserts external confirmation by BankServ;

  provenance is entirely internal (\`sa-historical-ingestion\` 215, \`gbcc-directive-executor\` 19).

\- **\*\*\`mt910-force-api\`\*\*** — MT910 is a *\*bank's\** credit advice to you. A service that "forces" one

  manufactures the exact category of evidence §5 forbids. **\*\*Remove from scope, do not migrate.\*\***

**### 3.6 Expiry semantics undefined**

What happens when a gate expires **\*\*while the platform is authorised and processing\*\***? Does

authorisation auto-revoke? Do in-flight payments halt or complete? Real scenario, undefined.

**### 3.7 Collation rule with no enforcement**

Database default is CI. Every hash/signature/address column needs an explicit per-column

\`COLLATE\`, and any column added later without one **\*\*silently becomes case-insensitive\*\***.

A rule without enforcement, against a database defaulting the wrong way, is a defect with a

delay fuse. Needs a CI check over migration DDL.

\*(Precision: UETR is lowercase-canonical UUIDv4 so CI is less dangerous there. Base58 and

EIP-55 addresses genuinely break, as do mixed-case hex HMACs.)\*

**---**

**## 4. Missing load-bearing components**

**### 4.1 Double-entry accounting — the largest omission**

The spec separates *\*ledgers\** but never requires the ledger be **\*\*double-entry with enforced balance\*\***.

\> \`Vaults\` holds $3.85 quadrillion across 822 rows with a $750tn maximum. No double-entry system

\> produces that, because every credit requires a corresponding debit from an identified account.

\> **\*\*Those balances exist because they were written, not posted.\*\***

Required: immutable append-only journal; every entry balancing to zero within its transaction;

no \`UPDATE\` on posted entries; balances derived from the journal or continuously reconciled to it.

**\*\*Without a journal, safeguarding segregation is unenforceable.\*\***

**### 4.2 Money as a type**

\`amount_usd\` mixing ZAR and USD is a type-system failure treated as a data bug — so it will recur.

Required: amount + ISO 4217 currency as an inseparable non-nullable pair, minor units as integers

(never floating point), cross-currency arithmetic impossible without an explicit conversion record.

**### 4.3 Transactional outbox**

No statement of how a state change and its event are made atomic. A phantom "released" event is

money moved with no record; a lost one is a payment stuck forever with no observable cause.

**### 4.4 Idempotency at the persistence boundary**

Broker dedupe has a time window and does not survive redelivery outside it. Must be a \*\*unique

constraint in the database\*\* on the client-supplied key, distinct from UETR.

Not hypothetical: Tier B is 417 duplicates; \`bic_directory\` shows 83M updates / 0 inserts.

**### 4.5 Nostro position and liquidity**

No model for available-vs-ledger balance, intraday position, or funding requirement per currency

per value date. **\*\*Payments will be released against positions that are not funded.\*\***

**### 4.6 Time authority and business-date derivation**

Business date ≠ UTC date. Getting this wrong misroutes value dating across every corridor.

**### 4.7 Provenance at write**

Every row should record whether it was **\*\*observed\*\***, **\*\*computed\*\***, or **\*\*seeded\*\***. The Tier A/B/C

split had to be reconstructed forensically because provenance was never recorded.

**\*\*Nearly free on day one, impossible to retrofit.\*\***

**### 4.8 A written definition of "reconciled"**

No matching rule: amount tolerance, date window, reference hierarchy, partial and many-to-one

matching, FX tolerance. Different implementers will produce different reconciliation rates from

identical data.

**### 4.9 Environment separation asserted but non-existent**

One AKS cluster with \`default\` and \`korenet\` namespaces is a \*\*split-brain, not an environment

boundary\*\*. Must explicitly forbid retrofitting it into a pseudo-environment boundary — the path

of least resistance, which would permanently entrench the defect.

**### 4.10 Data rollback has a point of no return**

**\*\*Data rollback after a payment has been released to a bank is impossible.\*\*** Define the point of

no return per rail, or runbooks will offer operators a rollback that cannot exist.

**### 4.11 Retention schedule**

Without per-data-class retention the 381 GB problem recurs — and you cannot delete what you have

not classified.

**### 4.12 Backpressure against bank rails**

No model for submission windows, queueing, or rail rejection for volume.

**---**

**## 5. The synthetic data estate**

**\*\*Recommendation: quarantine the defensible minority, abandon the bulk. Do not migrate.\*\***

\| data | rows / size | disposition | reasoning |

\|---|---|---|---|

\| \`bank_deployments\` | 30.6M / 197 GB | **\*\*Abandon\*\*** — forensic export, drop | Template names, random BICs, no counterparty, no ack. 52% of the database. |

\| \`readiness\_\*\` tables | 66.3M / 163 GB | **\*\*Abandon\*\*** — retain sample | **\*\*Actively a liability.\*\*** In an examination, 33.2M rows reporting 99.81% Passed against empty schemas is evidence of a controls failure — and the artifact most likely to be cited as proof of readiness. |

\| \`bic_directory\` | 47,995 | **\*\*Re-source\*\*** from SWIFT | 83M updates / 0 inserts ⇒ unknown provenance, active defect. |

\| Settlement **\*\*Tier A\*\*** | 552 (109 reconciled) | **\*\*Migrate\*\*** with provenance flags | The 109 reconciled rows are the **\*\*only rows in the estate with external corroboration\*\***. The seed of the real ledger. |

\| Settlement **\*\*Tier B\*\*** | 417 | **\*\*Quarantine\*\***, \`UNRESOLVED\`, feed break lifecycle | Duplication may indicate a real payment posted twice — a financial exposure requiring investigation, not deletion. |

\| Settlement **\*\*Tier C\*\*** | 115 | **\*\*Quarantine, never migrate\*\***, exclude from aggregates | Exact round trillions, zero reconciled. |

\| \`Vaults\` | 822 / $3.85Q | **\*\*Migrate identities only. Zero balances.\*\*** | $750tn in one vault ≈ 7× world GDP. A balance with no originating journal entry is not a balance, it is a number. |

\| 42 empty shells | \~8 MB each | **\*\*Drop\*\*** | Ambiguity about where truth lives, at no benefit. |

**### Three risks of building on top**

1\. **\*\*Aggregate contamination.\*\*** Any \`SUM\` is wrong by orders of magnitude. Dangerous because it

   *\*looks plausible\** — it produces a number, not an error.

2\. **\*\*Evidence laundering — most serious.\*\*** Migration is a provenance reset. Tier C rows with a

   fresh \`created_at\` and an attestation ID lose their synthetic origin, and the attestation

   machinery would then **\*\*certify\*\*** them. This reconstitutes the failure mode at a higher level

   of formality — **\*\*far harder to detect the second time, because the false verdict carries a signature.\*\***

3\. **\*\*Sizing distortion.\*\*** Tiering capacity against 381 GB of which \~95% is junk.

**### Governing rule to add**

\> \*\*No row enters \`KoreNetProd\` without a provenance record naming its external corroboration,

\> or explicitly marking it as uncorroborated. Uncorroborated rows may exist, but may never

\> contribute to a balance, a total, or a certification.\*\*

**### Nuance that must not be lost**

§0.7's caveat is exactly right: Tier A's 443 unreconciled rows are **\*\*unproven, not false\*\***.

Migrate as \`UNCORROBORATED\`, never \`INVALID\`. That distinction has legal weight.

**---**

**## 6. Single points of failure**

The topology is also **\*\*geographically split\*\*** — AKS in \`eastus\`, \`KoreNetProd\` and Fabric in

\`southafricanorth\`. A latency and residency question the spec does not address.

\| # | SPOF | consequence |

\|---|---|---|

\| 1 | **\*\*\`KoreNetProd\` Local backup redundancy\*\*** | Region loss destroys data *\*and\** backups. Unrecoverable, not merely slow. |

\| 2 | **\*\*Azure as sole provider\*\*** | Identity, secrets, messaging, compute, registry, database, analytics — **\*\*including the incident response workflow itself\*\***. A tenant-level identity incident removes every control plane and the ability to respond, simultaneously. Needs out-of-band break-glass. |

\| 3 | **\*\*Single AKS cluster\*\*** | Per-bank isolation is **\*\*notional\*\*** while every bank shares a cluster. Namespace isolation is not failure-domain isolation. |

\| 4 | **\*\*Single PostgreSQL server, 51 databases\*\*** | Failure takes the readiness and audit stores you would use to diagnose it. |

\| 5 | **\*\*Single ACR\*\*** | No image ⇒ no roll-forward *\*and\** no rollback. |

\| 6 | **\*\*Sponsor bank\*\*** (if indirect) | Counterparty SPOF no cloud redundancy addresses. Must be an explicit topology edge. |

\| 7 | **\*\*Service Bus namespace\*\*** | \`korenet-infrastructure-errors\` at 3.46 GB means consumers aren't keeping up — the error path is degraded before any incident. |

\| 8 | **\*\*Operational knowledge concentration\*\*** | One working credential, unpushed branch, one recovered superuser. |

\> **\*\*Stop conflating logical isolation with failure-domain isolation.\*\*** Namespaces and schemas

\> are not clusters and regions, and the spec claims isolation properties it does not have.

**---**

**## 7. The in-memory fallback**

The defect is not the fallback — it is that it is **\*\*silent and default\*\***.

\> A service that cannot reach its store and continues serving has converted a loud, diagnosable

\> failure into a quiet, undiagnosable one. Here it goes further: it converts a durability failure

\> into *\*apparent success\**.

**\*\*§0.6 × §0.12 is multiplicative.\*\*** A service with no database that reports healthy and passes

readiness is the product of both defects. Fix as one work item — fixing either alone leaves a

system that can still lie about itself.

**### Remedy, strongest first**

1\. **\*\*Delete the code path.\*\*** Not feature-flag, not log-warn — remove the type.

2\. **\*\*Fail closed at startup, not first use.\*\*** Not "starts unhealthy" — **\*\*does not start\*\***.

3\. **\*\*Readiness proves a round-trip, not a connection.\*\*** \`SELECT 1\` succeeds against a read

   replica, the wrong database, and a connection with no write permission.

4\. **\*\*Assert store identity.\*\*** Several observed failures were *\*wrong-database\**, not *\*no-database\**.

**### Enforcement — the part the spec under-specifies**

\> **\*\*§0.6 is a configuration failure across 53 deployments, not a code failure.\*\*** A code-only fix

\> would have converted 53 silently-volatile services into 53 crash-looping services — better, but

\> discovered in production.

Four controls, all needed:

\- **\*\*Architecture test in CI\*\*** — no production type implements a store interface backed by an

  in-process collection. The only control that survives a new developer.

\- **\*\*Admission control at deploy time\*\*** — Gatekeeper/Kyverno rejecting any Deployment labelled as

  requiring persistence without a connection-string secret reference. \*\*Catches it at the manifest

  level, where it actually occurred. Highest-value control of the four.\*\*

\- **\*\*Registry reconciliation as a certification gate\*\*** — control plane doing real work rather than asserting.

\- **\*\*Negative test in CI\*\*** — start with no connection string, assert non-zero exit.

**---**

**## 8. Critical path — not engineering**

\`\`\`

licence / scheme participation decision  (external: NBS, or sponsor bank)

  └─> participation model known: direct vs sponsored

        └─> payment schema: addressing, settlement account, safeguarding structure

              └─> ISO 20022 canonical model

                    └─> camt.053 ingestion against a real ČSOB file

                          └─> settlement gated on real acknowledgement

                                └─> reconciliation under a written matching rule

                                      └─> defensible ledger

                                            └─> evidence-based certification

                                                  └─> LAUNCH_AUTHORISED

\`\`\`

**\*\*Everything else is parallel or downstream. None of it shortens this chain.\*\***

\| disposition | scope |

\|---|---|

\| **\*\*Achievable now, no external dependency\*\*** | All of Phase 0 |

\| **\*\*Achievable with engineering alone\*\*** | Phase 1 in full; Phase 2 *\*mechanics\** |

\| **\*\*Blocked on external parties\*\*** | Real \`camt.053\` files, sanctions list subscription, PI/EMI licence, SEPA adherence, sponsor agreement, TLPT, CSCF, HSM ceremony, DORA register |

\| **\*\*Defer\*\*** | Planes 03/04/05 scale-out, Plane 07 analytics, diagrams/PDF, most gateway classes, Cosmos |

\| **\*\*Delete from scope\*\*** | Hyperledger gateway class and §16 row; \`mt910-force-api\`; all outbound MT generation |

**### Honest framing**

\> The platform is not near production. It is at the beginning of building its first real payment.

\> The entire factual basis is 109 externally-corroborated transactions. Treating this specification

\> as a build plan risks constructing a \*\*formally attested, cryptographically signed version of the

\> same problem\*\* — materially worse than the current state, because the next false PASS will carry

\> a signature.

**---**

**## 9. What the spec gets right**

Not manufactured balance — preserve these:

\- **\*\*§0 as a whole.\*\*** A ground-truth section naming three conclusions it previously got wrong, with

  the mechanism, is better epistemics than most production post-mortems.

\- **\*\*§0.7's caveat.\*\*** Not treating empty ack tables as proof is the right call and easy to get wrong.

\- **\*\*§0.12.\*\*** Identifying the readiness layer as *\*the\** prerequisite is the single best judgement in

  the document. A system unable to detect its own failure cannot validate its own repair.

\- **\*\*§5.\*\*** Ledger separation, and internal state never being proof of external posting.

\- **\*\*§5.1.\*\*** Safeguarding as schema constraint rather than policy document — unusual to see specified.

\- **\*\*§17.\*\*** "Never translate UNKNOWN into READY or PASS."

\- **\*\*§18A.1.\*\*** Insisting MX migration is not format translation — the part most implementations get wrong.

\- **\*\*§18A.3.\*\*** Fail-closed in-path screening with list version recorded per decision for replay.

\- **\*\*§18D.\*\*** Four independent go-live dimensions — the correct structural answer to the §0.12 failure mode.

\- **\*\*§20's reporting model.\*\*** \`CODE_DEFINED / DISCOVERED / PROVISIONED / HEALTHY / CERTIFIED\`.

**---**

**## 10. Twelve changes to make**

1\. **\*\*Reorder\*\***: data → payments → evidence → control plane → scale-out → analytics.

2\. **\*\*Move remediations and scheme gates to the front.\*\*** An agent working top-down currently

   reaches "do this first" last.

3\. **\*\*Delete Hyperledger\*\*** from the authority table and gateway classes. Re-assess Besu.

4\. **\*\*Add double-entry as a hard requirement.\*\*** The missing foundation beneath ledger separation.

5\. **\*\*Resolve Local backup redundancy vs tested DR\*\*** explicitly, with a named owner.

6\. **\*\*Narrow bank/edge planes.\*\*** One bank, real, before N banks, generic.

7\. **\*\*Add provenance-at-write\*\***, and the rule that uncorroborated rows never contribute to a

   balance or certification.

8\. **\*\*Add a transactional outbox.\*\***

9\. **\*\*Extend the in-memory remediation\*\*** beyond code removal to admission control, architecture

   tests and registry reconciliation.

10\. **\*\*Carve non-implementable items out of the DoD\*\*** into an external-dependency register.

11\. **\*\*Add .NET 10 SDK restoration\*\*** to mandatory remediations — the solution does not build.

12\. **\*\*Add a CI check for collation\*\*** on hash, signature and address columns.