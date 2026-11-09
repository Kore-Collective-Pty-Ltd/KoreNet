# KORENOW — Sovereign Settlement Network

## White Paper — The KoreNow Delivery Network for Universal Settlement

**KoreNet Sovereign Stack — OmegaFinal**

| | |
|---|---|
| **Document** | KoreNow White Paper |
| **Classification** | Sovereign-grade platform documentation |
| **Audience** | Partner banks, central-bank observers, engineering & operations |
| **Status** | Architecture-of-record (verified against live deployment) |
| **Footer mark** | KoreNet Sovereign Stack — OmegaFinal |

---

## 1. Abstract

KoreNow is the delivery network of the KoreNet sovereign settlement stack. It exists to answer one question that every settlement platform eventually fails on: *how does a settlement instruction physically reach a bank's ledger, and how do we prove — honestly — how far it got?*

KoreNow's answer is a network of per-bank **agent nodes** (a proxy that speaks for the bank), **edge nodes** (a proxy that speaks for KoreNet), and a **Service Bus** fabric between them. Settlement instructions are written as **cheques** — durable records in `payments.payment_instructions` — which the bank-side proxy *cashes* into the bank ledger and for which it returns credit evidence. Above the network sits **Universal Settlement**, the booking-and-dispatch engine that mints instructions, sequences delivery, and tracks each instruction through four independently-evidenced stages: delivery, bank posting acceptance, beneficiary credit, and funds availability.

Around this core: **Postman** and the **NOMFC Key Vault postboxes** (`kv-nomfc-<bic>`) deliver instruction envelopes to banks not yet on Universal Settlement — claiming *delivery only, never bank acceptance*. **Vale** provides a liquidity bridge across all nodes and supernodes. **QSM** (Quantum Satellite Mesh) provides signed edge-to-edge envelope delivery. **RTN** (Rail Termination Node) verifies every claim against independent bridge evidence and fails closed. The **platform spine** — KoreRouter, KoreOrchestrator, KoreOracle, KoreID, KorePassport, KIP, GAPA/PCEL, Sentinel, and the PaymentFinalitySentinelWorker — routes, orchestrates, verifies, identities, finalises, and watches everything.

This paper describes the architecture as deployed, distinguishes *evidence* from *claim* at every stage, and lays out the Standard Bank canary corridor and the global rollout posture.

---

## 2. Design Doctrine: The Cheque Model

### 2.1 Instructions are cheques, not messages

KoreNow's fundamental abstraction is the **settlement cheque**. When Universal Settlement books a payment internally, it *mints* an instruction — a durable, addressable record in `payments.payment_instructions` — with an amount, currency, debtor, beneficiary bank (BIC), beneficiary account, and a correlation identity. This record is not a fire-and-forget message; it is a negotiable instrument inside the network:

- It has a **drawer** (KoreNet / Universal Settlement).
- It has a **payee bank** (the destination BIC).
- It must be **presented** (delivered to the bank's agent).
- It must be **cashed** (the bank-side proxy posts it into the bank ledger).
- It produces **evidence** at each act — presentation evidence, posting evidence, credit evidence.

The cheque metaphor matters because it enforces intellectual honesty. A cheque in the post is not money moved. A cheque presented is not a cheque honoured. KoreNow's state machine encodes exactly this separation.

### 2.2 Polling, not pushing

Banks do not accept inbound settlement writes from the network. Instead, **banks poll Universal Settlement** — the bank-side agent node queries for instructions addressed to its BIC, retrieves outstanding cheques, cashes them into the bank ledger through the bank's own posting surface, and returns the resulting evidence. This inversion is deliberate:

- The bank controls when and whether it picks up instructions — sovereignty preserved.
- No inbound network path into the bank is required — attack surface minimised.
- Evidence is generated *by the bank's side*, not asserted by KoreNet — provenance is credible.

### 2.3 The two proxies

Every KoreNow corridor is built from two proxies facing each other across the Service Bus:

| Proxy | Loyalty | Role |
|---|---|---|
| **Agent node** | The bank | Polls Universal Settlement, caches/presents cheques, posts into the bank ledger, emits posting/credit evidence. Speaks *for* the bank. |
| **Edge node** | KoreNet | Terminates KoreNet-side routing, exposes the polling surface, stamps outbound envelopes, ingests inbound evidence. Speaks *for* KoreNet. |

Between them sits the **Service Bus** — the durable, bank-scoped transport that decouples dispatch from collection. KoreNet can dispatch an instruction at any hour; the bank agent collects on its own cycle. Neither side blocks the other.

---

## 3. The Settlement Lifecycle

### 3.1 State model

An instruction in `payments.payment_instructions` moves through states that mirror the cheque's physical journey. The lifecycle is deliberately staged so that no single transition ever claims more than its evidence supports:

```mermaid
stateDiagram-v2
    [*] --> PENDING : instruction minted (US books internally)
    PENDING --> DELIVERY_PENDING : dispatch selected (rail-events / postbox)
    DELIVERY_PENDING --> DISPATCHED : envelope handed to bank-facing transport
    DISPATCHED --> DELIVERED : transport evidence (agent collected / postbox write)
    DELIVERED --> BANK_POSTED : bank posting acceptance evidence
    BANK_POSTED --> BENEFICIARY_CREDITED : beneficiary credit evidence
    BENEFICIARY_CREDITED --> FUNDS_AVAILABLE : availability confirmed
    FUNDS_AVAILABLE --> FINAL : KIP finality recorded
    DELIVERY_PENDING --> EXCEPTION : SLA breach / transport refusal
    DELIVERED --> EXCEPTION : posting rejected
    BANK_POSTED --> EXCEPTION : credit rejected
    EXCEPTION --> PENDING : governed retry (correlationId preserved)
```

### 3.2 The four evidence stages — kept separate on purpose

Universal Settlement maintains **separate stages** for:

1. **Delivery** — the instruction reached a bank-facing surface (agent pickup, postbox deposit, QSM receipt). *Transport evidence.*
2. **Bank posting acceptance** — the bank's ledger accepted the posting (the proxy's cashing act returned success). *Posting evidence.*
3. **Beneficiary credit** — the beneficiary account reflects the credit. *Credit evidence.*
4. **Funds availability** — the credited funds are available to the beneficiary. *Availability evidence.*

**Doctrine:** KoreNow never infers a later stage from an earlier one. `DELIVERED` never implies `BANK_POSTED`. Internal state is never used to claim beneficiary credit. Each stage transition requires evidence of its own class, and the RTN can be asked to verify claims against independent bridge evidence at any point.

### 3.3 Dispatch paths

When an instruction reaches `DELIVERY_PENDING`, Universal Settlement selects a dispatch path:

- **Primary: `rail-events`** — bankId-scoped events on the Service Bus fabric. The bank's agent node, polling for its scope, picks up the instruction.
- **Fallback: Postman postbox** — for banks not yet onboarded to Universal Settlement, the envelope is written to the bank's NOMFC postbox (`kv-nomfc-<bic>`).
- **Peer-to-peer: QSM** — signed edge-to-edge envelopes for direct agent-to-agent delivery corridors.

---

## 4. The KoreNow Network

### 4.1 Topology

```text
                    ┌──────────────────────────────────┐
                    │        KoreNet Core (korenet)     │
                    │  Router · Orchestrator · Oracle   │
                    │  KoreID · Passport · KIP · Sentinel│
                    └───────────────┬──────────────────┘
                                    │
                    ┌───────────────▼──────────────────┐
                    │      UNIVERSAL SETTLEMENT         │
                    │  books · mints cheques · dispatches│
                    └───────────────┬──────────────────┘
                                    │
              ┌─────────────────────┼─────────────────────┐
              │ rail-events (bankId-scoped)   Service Bus  │
              ▼                     ▼                     ▼
        ┌───────────┐        ┌───────────┐          ┌───────────┐
        │ Edge Node │        │ Edge Node │          │  Postman   │
        │ (KoreNet) │        │ (KoreNet) │          │ → kv-nomfc │
        └─────┬─────┘        └─────┬─────┘          │  -<bic>    │
              ▼                    ▼                └─────┬─────┘
        ┌───────────┐        ┌───────────┐                ▼
        │Agent Node │        │Agent Node │          Bank collects
        │  (Bank A) │        │  (Bank B) │          envelope out-of-band
        └─────┬─────┘        └─────┬─────┘
              ▼                    ▼
        Bank A ledger        Bank B ledger
```

### 4.2 Responsibilities

| Component | Side | Responsibilities |
|---|---|---|
| **Agent node** | Bank | Poll Universal Settlement for its bankId scope; present cheques to the bank ledger; return posting acceptance and beneficiary-credit evidence; honour the owner's kill-switch. |
| **Edge node** | KoreNet | Terminate KoreNet routing; stamp envelopes with correlationId + LICK signature; expose the polling surface; ingest inbound evidence and confirmations. |
| **Service Bus** | Between | Durable, scoped transport; decouples dispatch from collection; carries rail-events and evidence returns. |

### 4.3 Why proxy-per-bank

A single shared gateway would force every bank into one security and semantics envelope. The per-bank agent node lets each bank keep its own posting surface, its own polling cadence, its own evidence format — while KoreNet sees a uniform cheque-and-evidence contract. The agent is the bank's ambassador inside the network; the edge is KoreNet's ambassador to the bank.

---

## 5. Universal Settlement

Universal Settlement is the booking and dispatch engine at the centre of KoreNow.

1. **Books internally** — the obligation is recorded in KoreNet's own ledger first. Internal booking never, by itself, constitutes external settlement.
2. **Mints the instruction** — the cheque row is created in `payments.payment_instructions` (`PENDING`), carrying full party, amount, BIC and correlation data.
3. **Dispatches** — the instruction transitions to `DELIVERY_PENDING` and is dispatched via the `rail-events` fabric (bankId-scoped) or the Postman postbox fallback.
4. **Tracks staged evidence** — delivery, posting acceptance, beneficiary credit and funds availability are tracked as distinct, separately-evidenced stages.
5. **Drives finality** — the PaymentFinalitySentinelWorker drives finality sentinels over open instructions and manages escalation when stages stall.

Universal Settlement is also the funding surface for the KoreOne card program — card fund-source loading is expressed as Universal Settlement intents (see §10).

---

## 6. Postman & the NOMFC Postboxes

Not every bank is on Universal Settlement. For those banks, KoreNow runs the **Postman** service against **NOMFC Key Vault postboxes**: one postbox per bank, named `kv-nomfc-<bic>`.

- Postman composes a **settlement instruction envelope** — the cheque rendered as a deliverable document — and deposits it in the destination bank's postbox.
- The bank (or its onboarding team) collects the envelope out-of-band and executes against it.
- Postman emits exactly one evidence class: **`DELIVERED_TO_POSTBOX`**.

> **Honesty rule:** `DELIVERED_TO_POSTBOX` is transport evidence. It proves the envelope was deposited in the bank's postbox. It does **not** prove the bank read it, accepted it, posted it, or credited anyone. Postman **never claims bank acceptance**. Any later-stage claim for a postbox-delivered instruction must come from other evidence (bank-issued proof of payment, statement evidence, bridge evidence via RTN) — never from the postbox write itself.

---

## 7. Vale — The Liquidity Bridge

**Vale** is KoreNet's liquidity bridge. Where Universal Settlement moves *instructions*, Vale moves *funding position*:

- Operates under the **`VALE-LIQUIDITY` umbrella rail** spanning **15 South-African supernodes plus edge terminals**.
- Supplements the **Infinity** and **Omega** vaults — bridging liquidity across all nodes and supernodes so that a cheque can be cashed even when local vault position is thin.
- Bridge movements themselves are evidence-bearing operations, independently verifiable through RTN.

Vale is what makes the cheque model honest at scale: the network can always write a cheque, but Vale ensures the network can always *honour* one.

---

## 8. QSM — Quantum Satellite Mesh Edge-to-Edge Delivery

**QSM** is the direct agent-to-agent delivery fabric — used when two KoreNow nodes should exchange a settlement envelope without passing through a bank-facing poll cycle.

The corridor (`bank_agent → relay → receiver → ingestor`):

1. **`e2e.py` at the sending bank agent** builds the envelope and signs it — Ed25519-style envelope signing carried in `X-Kore-E2E-*` headers (sender, timestamp, nonce, signature).
2. **`qsm-relay`** resolves the destination peer — in-cluster peer resolution first, external fallback — and forwards the envelope.
3. **The receiver** verifies the signature and headers before accepting.
4. **`inward-confirmation-ingestor`** ingests the delivery confirmation as evidence.

**Verified live:** a signed envelope was delivered ABSA → Standard Bank over this corridor, while an unsigned envelope was refused with `401`. QSM is therefore a *signed-evidence transport*: acceptance of an envelope is cryptographic, not nominal.

---

## 9. RTN — Rail Termination Node: Evidence, Not Assertions

The **Rail Termination Node** is KoreNet's verification boundary. Its doctrine is fail-closed:

- A claim about any rail — delivered, posted, bridged — is **verified against independent bridge evidence** before it is accepted.
- `GetBridgeStatus` (gRPC) exposes the verified state of a bridge/corridor.
- If independent evidence is missing, stale, or contradictory, RTN reports the *absence* — it never upgrades a claim to fill a gap.

RTN is where the paper's central discipline is enforced mechanically: **transport evidence is not posting evidence is not credit evidence**. Every stage label in this document and in the platform's data model exists because RTN will refuse to honour a claim made in the wrong evidence class.

---

## 10. Platform Spine

The `korenet` namespace hosts the shared spine that every KoreNow component depends on:

| Service | Function |
|---|---|
| **KoreRouter** | Routing decisions — which rail, which node, which dispatch path for each instruction. |
| **KoreOrchestrator** | Multi-step workflow orchestration across services. |
| **KoreOracle** | Balance and fund verification — the internal source consulted before positions are claimed. |
| **KoreID + KorePassport** | Identity plane: who (or what) is acting, and under what credential. |
| **KIP** | Ledger finality — the record that a settled instruction is final. |
| **GAPA / PCEL** | SLA monitors hosted inside `korenow` — watch stage latency and escalate breaches. |
| **Sentinel** | ACK→POST monitor: 60-second cycles, 24-hour SLA — watches that dispatched instructions are acknowledged and posted within the window. |
| **PaymentFinalitySentinelWorker** | New worker driving finality sentinels over open instructions and managing escalation. |

Adjacent platform services deployed: **ITT**, **OneKore**, **KoreNext**; newly authored: **KoreUp** (consumer account + payment lifecycle) and **KoreInternal**.

---

## 11. KoreOne Card Program

KoreOne is the card program riding on the same spine:

| Surface | Component |
|---|---|
| Issuing | `korecard-issuing` |
| Acquiring | `korecardgateway` |
| Processing | `cardprocessor` |
| Activation | `korevirtualcardmanager` |
| Tokenization | `cardtokenvault` |
| Fund-source loading | `liquiditycard` + Universal Settlement intents |
| Payroll | salary pipelines + per-bank account opening |

Card funding is not a special-case ledger: fund-source loads are expressed as **Universal Settlement intents**, so card money moves through the same cheque-and-evidence discipline as any other settlement.

---

## 12. Governance — MACHINE LAW

KoreNow operates under MACHINE LAW, the platform's non-negotiable control fabric:

| Rule | Meaning |
|---|---|
| **Confirmation phrase + PNR preflight** | Every commit to financial state requires the owner's confirmation phrase and a PNR preflight pass. |
| **Arm ≠ launch** | Arming a capability never executes it. Launch is a separate, gated act. |
| **Owner kill-switch supreme** | The owner's halt overrides every other authority, everywhere, immediately. |
| **LICK-signed events** | Every action is a signed, auditable event (`X-Kore-LICK-Signature`, timestamp, nonce). |
| **correlationId everywhere** | Every instruction, envelope, and evidence item carries end-to-end correlation. |
| **Fail-closed** | Missing evidence, missing governance, or ambiguous authority halts the operation — never defaults to proceed. |

Governance travels with each agent — embedded in its manifest — and an agent that cannot resolve its governance fails closed and reports it.

---

## 13. Bank Footprint

### South Africa (12 BICs)

`ABSAZAJJ` · `BIDBZAJJ` · `CABLZAJJ` · `CITIUS33` · `FIRNZAJJ` · `IVESZAJJ` · `ITHLZAJJ` · `NEDSZAJJ` · `RMBSZAJJ` · `SARBZAJP` · `SBZAZAJJ` · `TYMEZAJJ`

### Eswatini (2 BICs)

`SDSBSZMB` · `SBSWSZMB`

Each bank maps to one agent node (or one NOMFC postbox pending onboarding), one bankId scope on rail-events, and — for South Africa — membership in the 15-supernode Vale liquidity ring.

---

## 14. The Standard Bank Canary Plan

Before any corridor carries production value, it carries the **three-leg canary** — each leg gated, none implied by the last:

| Leg | Amount | Purpose |
|---|---|---|
| 1 — Shadow | R0 (shadow posting) | Prove the corridor end-to-end with no real value: mint → dispatch → agent cashing path → evidence return. |
| 2 — Low value | Small live amount | Prove real posting acceptance and real beneficiary-credit evidence at trivial value. |
| 3 — Full canary | **R7,777,777.77** | Prove the corridor at meaningful size into Standard Bank account **10277185279** (`SBZAZAJJ`). |

Each leg gates the next: leg *n*+1 does not arm until leg *n*'s evidence chain is complete — delivery evidence, posting acceptance, beneficiary credit — verified, not assumed. The canary exists precisely because KoreNow refuses to claim settlement from internal state; the corridor must prove itself with bank-side evidence before it is trusted with value.

---

## 15. Global Rollout

The same pattern repeats per country and per bank:

1. **Edge + postbox first** — a NOMFC postbox (`kv-nomfc-<bic>`) gives immediate, honestly-labelled `DELIVERED_TO_POSTBOX` reach.
2. **Agent node onboarding** — the bank's proxy begins polling Universal Settlement; rail-events scope is opened.
3. **Canary** — shadow → low value → full-value gated legs before the corridor carries production traffic.
4. **Vale ring extension** — liquidity supernodes and edge terminals added so the corridor is honourable at size.
5. **Evidence maturity** — RTN verification, Sentinel SLA monitoring, and KIP finality close the loop.

South Africa is the reference implementation: twelve BICs, the SARB observer node (`SARBZAJP`), the Vale supernode ring, and the Standard Bank canary corridor. Eswatini follows with two BICs. Each subsequent market reuses the same network, the same cheque model, the same evidence discipline.

---

## 16. Evidence Discipline — A Summary Table

| Stage | Evidence class | Emitted by | May claim |
|---|---|---|---|
| Dispatch selected | internal | Universal Settlement | queued for delivery |
| Envelope transported | transport | rail-events ack / Postman `DELIVERED_TO_POSTBOX` / QSM signed receipt | delivered to a bank-facing surface |
| Bank posting accepted | posting | bank agent node | the bank ledger accepted the posting |
| Beneficiary credited | credit | bank agent node / bank-issued evidence | beneficiary account credited |
| Funds available | availability | bank-side confirmation | funds spendable by beneficiary |
| Finality | finality | KIP | settlement is final |

**Non-negotiable:** no row in this table may be inferred from the row above it. Internal state never generates external claims. Postman never claims bank acceptance. Delivered never implies credited.

---

## 17. Closing

KoreNow is not a messaging layer with settlement aspirations. It is a delivery network built around an instrument — the cheque — whose honesty is enforced by separation: separate proxies, separate transports, separate evidence stages, a fail-closed verification node, and a governance fabric in which arming never means launching and the owner's kill-switch is supreme.

The result is a network that can tell any observer — a partner bank, a regulator, an auditor — not just *where* a payment is, but *what is actually proven* about it. In sovereign settlement, that distinction is the whole product.

---

*KORENOW — Sovereign Settlement Network*
*KoreNet Sovereign Stack — OmegaFinal*
