# BINDING OMEGAFINAL AMENDMENT — 2026-09-20

> **Authoritative.** Where this amendment conflicts with sequencing or completion language
> anywhere else in the architecture package, this amendment governs.
>
> It integrates the 2026-09-19 Bryan Fury architecture review
> (`architecture/reviews/BRYAN-FURY-ARCHITECTURE-REVIEW-20260919.md`) and the phased
> implementation plan (`architecture/DEVIN-PHASED-IMPLEMENTATION-PROMPTS.md`) into the
> canonical specification (`architecture/KORENET-OMEGAFINAL-ARCHITECTURE-PROMPT.md`).

---

## 1. EXECUTION ORDER

Six steps. Not concurrent. Each depends on the demonstrated completion of the one before it.

| # | step | content |
|---|---|---|
| **0** | **Preconditions** | trustworthy readiness checks, duplicate-fleet reconciliation, synthetic-data quarantine, security remediation, build restoration, participation/licence discovery |
| **1** | **Accounting and data foundation** | authoritative persistence, immutable double-entry journal, money-as-a-type, safeguarding segregation, provenance-at-write, one DDL author, fail-closed persistence |
| **2** | **One bank end-to-end** | MX-native ISO 20022, genuine bank-feed ingestion, sanctions screening, settlement gated on external acknowledgement, written reconciliation rules, persistence-boundary idempotency, transactional outbox, `KoreEntanglementRegistry` |
| **3** | **Event/integration and control over real evidence** | event fabric, Sovereign Registry, topology reconciliation, attestation, evidence-derived certification, four independent go-live dimensions |
| **4** | **Scale-out** | second bank by configuration/evidence, explicit sponsor dependencies, honest logical-vs-failure-domain isolation, resilience and tested RTO/RPO |
| **5** | **Analytics/DLT/documentation** | OneLake only from authoritative operational sources; DLT only for an approved purpose and genuine multi-party endorsement; topology-generated diagrams and docs |

Step 3 carries **both** the event/integration layer and the control/attestation layer. They
are one step because attestation computed over an evidence path that does not yet emit
events attests nothing.

---

## 2. TRUTH AND EVIDENCE RULES

1. `SELECT count(*)` is authoritative for table population in the measured estate.
   **Do not infer population from `pg_stat_*` counters** — they are not populated here
   (§0.1 of the canonical prompt).
2. **`UNKNOWN` never becomes `PASS`, `READY`, `CERTIFIED` or `LAUNCH_AUTHORISED`.**
3. IaC existence is **`CODE_DEFINED`**, not `RESOURCE_PROVISIONED`.
4. Internal ledger, shadow ledger, Universal Settlement, blockchain/DLT state, generated
   messages and generated certificates **do not prove external bank posting**.
5. **No external bank posting is asserted without external bank evidence.**
6. Uncorroborated records **retain their provenance** and cannot contribute to balances,
   totals, settlement proof or certification.
7. External dependencies remain **`BLOCKED_BY_EXTERNAL_DEPENDENCY`** until their evidence
   exists. A blocked item is never silently downgraded to an internal task.

---

## 3. ACCOUNTING FOUNDATION

The authoritative financial foundation is an **append-only double-entry journal**.

- Every posted transaction **balances per currency**.
- Posted entries are **never updated or deleted**; corrections are made by **reversal**.
- **Balances are derived from journal lines** — a stored balance is a cache, never a source.
- **Amount and ISO 4217 currency are inseparable** and carried as **integer minor units**.
- **Cross-currency arithmetic requires an explicit conversion record** carrying rate,
  source and timestamp.

Detail: §5.0 of the canonical prompt.

---

## 4. FIRST-REAL-PAYMENT GATE

**Do not generalise bank deployment** until one bank demonstrates a genuine path through:

```
INITIATED → SCREENED → RELEASED → ACK_RECEIVED → RECONCILED → SETTLED
```

under that rail's **actual finality rules**.

- `SETTLED` must be **unreachable** without the required external acknowledgement and
  reconciliation evidence. Demonstrate this with a negative test, not an assertion.
- **A synthetic bank acknowledgement cannot satisfy this gate.** If no genuine file is
  available, the correct state is `BLOCKED_BY_EXTERNAL_DEPENDENCY` with a named owner.

---

## 5. DLT AUTHORITY BOUNDARY

**Hyperledger Fabric is not an accounting balance authority.**

- If deployed, it records **agreed facts and attestations**, and requires a **genuine
  independent counterparty endorsement** to carry any assurance at all.
- The **journal** remains authoritative for internal accounting balances.
- The **external bank ledger** remains authoritative for external posting.
- **Existing Besu block production is not settlement evidence.** Empty blocks on a timer
  are a heartbeat, not a ledger.

---

## 6. REPORTING CONTRACT

Every material item is reported as **exactly one** of:

```
CODE_DEFINED · RESOURCE_DISCOVERED · RESOURCE_PROVISIONED
RESOURCE_HEALTHY · RESOURCE_CERTIFIED · BLOCKED_BY_EXTERNAL_DEPENDENCY
```

These states are **not collapsible**. Every implementation session records:

1. What was **demonstrated** — the command, its output, the evidence.
2. What was **not demonstrated**.
3. What is **blocked**, and **on whom**.

The External Dependency Register is a register of **gates with named owners**. It is
**not** a Definition-of-Done list — a DoD item that cannot be met by any agent will
eventually be declared met.

---

## 7. CRITICAL PATH

```
participation / licence decision
  └─> direct or sponsored model
        └─> addressing / settlement / safeguarding schema
              └─> ISO 20022 canonical model
                    └─> genuine bank feed
                          └─> external acknowledgement
                                └─> reconciliation
                                      └─> defensible journal
                                            └─> evidence-derived certification
                                                  └─> LAUNCH_AUTHORISED
```

All other topology, edge, agent, analytics, gateway, diagram and DLT work is **parallel or
downstream**, and **must not be used to imply completion of this critical path**.

---

# END AMENDMENT
