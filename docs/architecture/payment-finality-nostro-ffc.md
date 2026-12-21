# Payment Finality Through a Nostro Account With Further Credit

> Architecture and evidence contract for KoreNet payments that settle first to
> a correspondent/nostro account and are then posted onward under a
> for-further-credit (FFC) instruction.
>
> This document is an evidence architecture, not a claim that any individual
> production payment is final. A payment is final only when the evidence chain
> for its immutable KoreNet payment ID, correlation ID or UETR satisfies the
> route rules end to end.

## 1. Finality model

The architecture tracks two separate bank bookings:

- **Booking A — correspondent/nostro credit.** The correspondent credits the
  account it services for the receiving institution. The receiving institution
  calls that account **our nostro**; the correspondent records the same account
  as **their vostro**. These are two views of one correspondent account.
- **Booking B — beneficiary credit.** The institution holding the beneficiary
  account posts the onward credit to the ultimate beneficiary named in the FFC
  instruction. For a customer payment, Booking B is the decisive posting.
- **Availability.** A claim that funds are spendable requires separate
  account-bank evidence that the credited amount is available, including any
  hold, partial release, charges or FX treatment.

A booked nostro credit can coexist with an unmatched FFC instruction in repair
or suspense. Therefore Booking A alone proves only the correspondent leg. It
must never be represented as beneficiary posting or end-to-end finality.

## 2. End-to-end architecture

```mermaid
flowchart LR
  subgraph ORIGIN["1 · Instruction, mandate and route selection"]
    ND["KoreNet Node Desk<br/>membership + desk crossing"]
    VAULT["Omega777 vault<br/>payment mandate"]
    PAIR["Account-pairing record<br/>owner · servicer · currency<br/>FFC posting institution"]
    VERIFY["Signer, limits, funding<br/>and account-pair verification"]
    UPL["UPL — payment-instruction layer<br/>payment instruction + FFC details<br/>design label pending canonical-spec confirmation"]
    CL["CoreLedger<br/>instruction ID + durable outbox"]
    MESH["Supernode mesh<br/>authorised route selection"]
    ND --> VAULT
    VAULT --> VERIFY
    PAIR --> VERIFY
    VERIFY --> UPL
    UPL --> CL
    CL --> MESH
  end

  subgraph OUTBOUND["2 · Outbound transport and bank authorisation"]
    TRN["TRN<br/>outbound instruction transport"]
    PROXY["Destination bank proxy<br/>authenticates sender + route"]
    EBANK["Executing bank<br/>authorises instruction"]
    RAIL["Payment rail<br/>settlement agent"]
    MESH --> TRN
    TRN --> PROXY
    PROXY --> EBANK
    EBANK --> RAIL
  end

  subgraph BOOKINGS["3 · Nostro/vostro booking and further credit"]
    CORR["Correspondent bank<br/>services nostro/vostro account"]
    BA["Booking A<br/>correspondent credits vostro<br/>bank booking ref A"]
    ADV["Credit advice / statement<br/>amount · currency · value date<br/>FFC reference"]
    NMIRROR["Receiving institution<br/>nostro mirror reconciliation"]
    RBANK["Receiving / beneficiary bank<br/>matches FFC beneficiary + amount"]
    BB["Booking B<br/>beneficiary core-ledger credit<br/>bank booking ref B"]
    AVAIL["Account bank<br/>availability, hold or return evidence"]
    REPAIR["Repair / suspense queue<br/>missing or ambiguous FFC"]
    RAIL --> CORR
    CORR --> BA
    BA --> ADV
    ADV --> NMIRROR
    NMIRROR --> RBANK
    RBANK --> BB
    RBANK -. unmatched / ambiguous .-> REPAIR
    BB --> AVAIL
    REPAIR -. authenticated repair evidence .-> RBANK
  end

  subgraph RETURN["4 · Return evidence and canonicalisation"]
    TRE["TRN evidence<br/>dispatch record · timestamp<br/>destination proxy · correlation ID"]
    RTN["RTN<br/>authenticated institutional returns"]
    FABRIC["Integration fabric<br/>durable event transport"]
    INGEST["Ingestion<br/>preserve originals · authenticate source<br/>deduplicate · scope feed"]
    ORACLE["Oracle<br/>verify issuer, integrity,<br/>references, amount + currency"]
    PCF["Payment Confirmation Fabric<br/>classify each confirmation<br/>transport / rail / destination / beneficiary"]
    TRN -. dispatch evidence .-> TRE
    PROXY -. capture receipt .-> RTN
    EBANK -. institutional status .-> RTN
    CORR -. Booking A evidence .-> RTN
    RBANK -. Booking B / hold / return evidence .-> RTN
    TRE --> FABRIC
    RTN --> FABRIC
    FABRIC --> INGEST
    INGEST --> ORACLE
    ORACLE --> PCF
  end

  subgraph FINALITY["5 · Correlation, decision and publication"]
    LTM["Ledger Truth Mesh<br/>correlate + reconcile<br/>record contradictions"]
    DLT["KoreChain / required DLT<br/>commit proof, tx hash,<br/>network ID, finalized block"]
    LFM["Ledger Finality Mesh<br/>route-rule evaluation<br/>explicit finality decision"]
    ULL["ULL — Universal Liquidity Ledger<br/>record reconciled outcome<br/>and evidence references"]
    SENT["Sentinel<br/>exceptions and operations cases"]
    FR["Flight Recorder<br/>evidence and decision history"]
    UV["Universal Visibility / OmniView<br/>publish only proven state"]
    PCF --> LTM
    CL -. original instruction .-> LTM
    NMIRROR -. nostro mirror .-> LTM
    BA -. Booking A reference .-> LTM
    BB -. Booking B reference .-> LTM
    AVAIL -. availability evidence .-> LTM
    DLT -. commit proof when route requires it .-> LTM
    LTM --> LFM
    LFM --> ULL
    LFM --> FR
    LTM -. missing or conflicting evidence .-> SENT
    SENT -. exception state .-> UV
    ULL --> UV
    FR --> UV
  end

  ID["Immutable KoreNet payment ID<br/>correlation ID / UETR<br/>carried through every row"]
  ID -. binds .-> CL
  ID -. binds .-> TRN
  ID -. binds .-> RTN
  ID -. binds .-> BA
  ID -. binds .-> BB
  ID -. binds .-> LFM

  classDef proved fill:#16324f,stroke:#7dd3fc,color:#fff;
  classDef evidence fill:#143d2b,stroke:#34d399,color:#fff;
  classDef exception fill:#4a1f1f,stroke:#f87171,color:#fff;
  class BA,BB,ORACLE,PCF,LTM,LFM,ULL proved;
  class TRE,RTN,FABRIC,INGEST,DLT,ADV,AVAIL evidence;
  class REPAIR,SENT exception;
```

## 3. Evidence chain that closes the finality gaps

The decisive implementation requirement is a single trace key: the immutable
KoreNet payment ID plus its correlation ID or UETR. Bank-assigned references
are mapped back to that key; they do not replace it.

| Stage | Evidence required to close the gap | Architecture control |
|---|---|---|
| CoreLedger instruction | Instruction ID, durable outbox sequence, immutable instruction hash, original amount, currency, FFC beneficiary, account-pairing reference and correlation ID/UETR. | CoreLedger is the originating fact system; UPL preserves the instruction and FFC details; Flight Recorder keeps the emission history. |
| DLT commit, when route requires one | Transaction hash, network identifier, finalized block/commit receipt, and the exact committed payload or settlement-event digest linked to the CoreLedger instruction. | Oracle verifies reference integrity; Ledger Truth Mesh treats missing commit proof as a gap; Ledger Finality Mesh cannot mark final when the route requires a commit. |
| TRN outbound transport | Dispatch record identifying instruction, destination bank proxy, timestamp and correlation ID, then authenticated capture by the receiving institution or proxy. | TRN emits dispatch facts; bank proxy emits institutional capture; both travel through integration fabric without overwriting originals. |
| RTN institutional return | Original bank response, authenticated origin, status meaning, bank reference, ingestion record and correlation to the outbound instruction. | RTN preserves authenticated institutional returns; ingestion deduplicates and scopes them; Oracle verifies issuer, integrity, references, amount and currency. |
| Booking A — nostro/vostro credit | Correspondent-issued booking reference, booked credit status, serviced account identifier, amount, currency, value date, and FFC reference. | Booking A reconciles to the receiving institution nostro mirror and vostro statement. It supports `Nostro funded · FFC pending`, never beneficiary finality by itself.
| Booking B — beneficiary credit | Beneficiary-account bank booking reference, booked credit status, credited amount, currency, value date, beneficiary account identifier and traceable link to FFC plus Booking A. | Receiving/beneficiary bank matching is explicit; PCF classifies beneficiary evidence separately from rail settlement and nostro credit. |
| Funds availability | Account-bank evidence that funds are available, including hold, partial release, charges or FX. | Availability remains a distinct evidence class; a total balance or booked credit alone is insufficient. |
| Ledger Truth and reconciliation | Reconciliation record tying bank bookings to CoreLedger, ULL, Oracle result, PCF classifications, contradictions and their disposition. | Ledger Truth Mesh records conflicts, highest proved state, outstanding evidence and recommended action. Contradictions block or downgrade finality. |
| Ledger Finality decision | Explicit decision under route rules, linked evidence references, both bookings, reconciliation outcome, DLT proof where required, decider, rule version and timestamp. | Ledger Finality Mesh emits FINAL, PARTIAL, UNKNOWN or EXCEPTION; ULL records the reconciled outcome and evidence references. |
| Operations and visibility | Open exceptions, repair state, underlying events, provenance and decision history. | Sentinel opens cases for missing/conflicting evidence; Flight Recorder preserves evidence/decision history; Universal Visibility/OmniView publish only proven state. |

## 4. Operator statuses and what they may claim

| Operator status | Minimum proof | Explicitly not proven |
|---|---|---|
| `Dispatched` | CoreLedger instruction ID, FFC details, selected route and TRN dispatch receipt. | Institutional capture, settlement, posting or finality. |
| `Received by bank` | Authenticated bank-proxy or institutional acknowledgement correlated to the instruction, with issuer and status meaning preserved. | Rail settlement, either booking, availability or finality. |
| `Nostro funded · FFC pending` | Correspondent-issued booked credit for the serviced account: amount, currency, value date and Booking A reference, reconciled to the nostro mirror. | Beneficiary posting, availability or end-to-end finality. |
| `Beneficiary posted` | Beneficiary-account bank booked credit with amount, currency, value date, account identifier and Booking B reference linked to FFC and Booking A. | Spendability/availability or final reconciliation. |
| `Funds available` | Account-bank availability evidence for the credited amount, including hold or partial-release disposition. | Final reconciliation or route-level finality decision. |
| `Payment finality verified` | Explicit Ledger Finality decision under route rules linked to required evidence: dispatch/return chain, Booking A, Booking B, reconciliation, contradiction disposition, and DLT proof when required. | Nothing may be inferred beyond the decision's evidence scope. |

## 5. Failure and repair posture

- If evidence ends at TRN delivery, the strongest supported finding is
  **transport acknowledged**.
- If Booking A is confirmed and Booking B is missing, the state is
  **Nostro funded · FFC pending**. Sentinel opens a case and operations query
  the existing instruction by immutable reference before any retry is
  considered.
- Missing, ambiguous or mismatched FFC details go to repair/suspense. Only
  authenticated repair evidence may re-enter the finality chain.
- Amount, currency, beneficiary-account, value-date, charge or FX contradictions
  are Ledger Truth conflicts. They must be recorded and dispositioned, not
  silently overwritten.
- A DLT commit is mandatory only for routes whose rules require it. When
  required, a missing tx hash/network/finality receipt is a hard gap.
- Retries are duplicate-payment risks. No new payment instruction is generated
  merely because beneficiary evidence is missing.

## 6. Production verification requirements

The architecture exposes or requires the following evidence surfaces. Their
presence in this document does not prove that the current production deployment
exposes them as callable operations or that they contain live data:

- `finality.overview` — per-payment evidence matrix and current highest proved state.
- `finality.requirements` — route-specific evidence requirements and missing items.
- PCF evidence queries by payment ID/UETR/correlation ID.
- Oracle issuer/integrity verification records.
- Ledger Truth decision and contradiction records.
- Ledger Finality decision records with rule ID/version and evidence references.
- ULL reconciled outcome records with evidence references.
- Flight Recorder event/decision history.
- Sentinel exception state and repair linkage.
- DLT transaction/finality proof where route rules require it.

Until one real CoreLedger reference is traced through these surfaces with live
records, end-to-end production finality remains **unverified**. The correct
verification method is to select one immutable CoreLedger reference and carry
its correlation ID or UETR through every row in the evidence matrix above.

## 7. Invariants

1. One immutable KoreNet payment ID threads through the full lifecycle.
2. Bank references are mapped, never substituted for the KoreNet trace key.
3. Original bank evidence is preserved before normalization.
4. Transport acknowledgement never implies settlement.
5. Rail settlement never implies destination posting.
6. Booking A never implies Booking B.
7. Booking B never implies availability.
8. Internal ledger state never implies bank finality.
9. Conflicting evidence blocks or downgrades finality.
10. Operator-visible state is the highest **proved** state, not the highest
    claimed state.
