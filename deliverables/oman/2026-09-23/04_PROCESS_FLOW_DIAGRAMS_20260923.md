<!-- KoreNation · Kore Collective (Pty) Ltd -->

# Annex 04 — Process Flow Diagrams

**KoreNation** — a Kore Collective (Pty) Ltd platform
**Reference:** KRN-OM-FLOW-20260923-001
**Operating mode:** OMEGA_FULL · OmegaFinal

---

## 1. Master release sequence

The single most important feature of this flow is **Gate 0**. Nothing downstream can
begin until the Bank answers the threshold question, and a negative answer ends the
process cleanly.

```mermaid
flowchart TD
    A[Letter + Annexes issued to MoF, CBO, Sohar] --> B[F-9 Acknowledgement returned]
    B --> C{GATE 0<br/>F-6: does an account or<br/>entitlement exist?}
    C -->|No| STOP([Process ends.<br/>Accepted without further<br/>correspondence.])
    C -->|Yes| D[Account opening application + KYC pack<br/>F-1 F-2 F-3 F-4]
    D --> E{Bank CDD / EDD /<br/>sanctions screening}
    E -->|Refused| STOP2([Relationship refused])
    E -->|Cleared| F[Account opened · IBAN issued]
    F --> G[Payment mandate executed<br/>F-3 signatories registered]
    G --> H{CBO no-objection<br/>for USD 500m envelope}
    H -->|Refused| STOP3([No outward transfer])
    H -->|Granted| I[Beneficiary registered F-5<br/>cooling-off observed]
    I --> J[Connectivity + statement feed<br/>UAT certified]
    J --> K[Nominal test transfer]
    K --> L{Reconciled against an<br/>authenticated statement?}
    L -->|No| J
    L -->|Yes| M[Tranche T-1 released<br/>USD 250m - 500m]
    M --> N[F-10 SETTLEMENT ACK received]
    N --> O[Post to KoreNet ledger<br/>from bank evidence only]
```

---

## 2. Gate 0 in detail — the threshold question

```mermaid
flowchart LR
    Q[F-6 issued to Sohar] --> R{Bank ticks A or B}
    R -->|A: no account exists| A1[Record the answer.<br/>Correct any internal record<br/>that implied otherwise.]
    A1 --> A2([END - no further action])
    R -->|B: account exists| B1[Complete F-6 §2-§5]
    B1 --> B2{Is KCPL the holder,<br/>beneficiary or mandate holder?}
    B2 -->|None of these| C1([KCPL has no standing.<br/>END.])
    B2 -->|Yes| C2{Any restriction in §4?<br/>hold / lien / freeze / dispute}
    C2 -->|Yes| C3[Resolve the restriction first.<br/>No transfer possible until cleared.]
    C2 -->|No| C4[Proceed to account opening<br/>or mandate]
```

---

## 3. Source of funds and origin of wealth

```mermaid
flowchart TD
    S[F-4 opened] --> P1[Part A: Source of Funds<br/>where did THIS money come from]
    S --> P2[Part B: Origin of Wealth<br/>how was the wealth built over time]
    P1 --> D1{Primary documents<br/>exist for each component?}
    P2 --> D1
    D1 -->|Yes| E1[Attach documents<br/>per the category table]
    D1 -->|No| E2[Record in Part C<br/>'Unable to evidence']
    E2 --> E3{Is the unevidenced<br/>portion material?}
    E3 -->|Yes| PAUSE([PAUSE.<br/>Do not submit.<br/>Do not construct a narrative.])
    E3 -->|No| E1
    E1 --> F1[Part D: prohibited-source attestation]
    F1 --> F2[Part E: sanctions + screening consent]
    F2 --> F3[Part F: signature +<br/>INDEPENDENT compliance countersignature]
    F3 --> G1([Submit to Bank])
```

---

## 4. ACK classification — why an early ACK is not money

```mermaid
flowchart LR
    I[Instruction sent] --> R1[RECEIPT<br/>HTTP 202 / control file]
    R1 --> V[VALIDATION<br/>pain.002 ACTC]
    V --> A[ACCEPTANCE<br/>pain.002 ACSP]
    A --> S{Settled?}
    S -->|Yes| SET[SETTLEMENT<br/>MT103 + camt.053 entry]
    S -->|No| REJ[REJECTION<br/>pain.002 RJCT]
    SET --> POST[[POST TO LEDGER<br/>permitted]]
    R1 -.->|cannot post| NO[[No balance created]]
    V -.->|cannot post| NO
    A -.->|cannot post| NO
    REJ -.-> NO
    SET --> RET{Returned later?}
    RET -->|Yes| REV[RETURN<br/>reverse the entry]
```

---

## 5. Vault ↔ common account — direction of travel

This diagram exists to make one point unmissable: attribution runs one way.

```mermaid
flowchart LR
    subgraph BANK["Bank core ledger — AUTHORITATIVE"]
        CA[Common account<br/>bank-confirmed balance]
    end
    subgraph KORE["KoreNet — memorandum records"]
        V[Vault subledger<br/>attribution record]
    end
    CA ==>|"PERMITTED<br/>attribute confirmed entries<br/>for reporting"| V
    V x--x|"NEVER<br/>a vault row cannot become<br/>money in the account"| CA
```

| | |
|---|---|
| **Permitted** | Bank-confirmed money is *attributed* to a vault for reporting, reconciliation, custody administration and audit. |
| **Never** | A vault record becoming an account balance, available funds, proof of funds, or anything spendable. |

Source: `SAMPLE_BANK_PERMISSION_VAULT_COMMON_ACCOUNT_SUBLEDGER_20260826.md` §3, §4,
§5, §8, §9.

---

## 6. Parties and what each controls

```mermaid
flowchart TD
    KCPL["Kore Collective Pty Ltd<br/>reg 2020/118214/07<br/>applicant"]
    MOF["Ministry of Finance<br/>Sultanate of Oman"]
    CBO["Central Bank of Oman"]
    SIB["Sohar International Bank<br/>BIC BSHROMRU"]
    CORR["USD correspondent bank"]
    DEST["Destination<br/>Option 1 corporate account<br/>Option 2 attorney trust<br/>Option 3 VASP"]

    KCPL -->|"letter + KYC pack"| MOF
    KCPL -->|"F-1..F-5 application"| SIB
    MOF -->|"proposal status<br/>tax clearance"| KCPL
    SIB -->|"F-6 threshold answer"| KCPL
    SIB -->|"no-objection application"| CBO
    CBO -->|"approval or refusal"| SIB
    SIB -->|"payment instruction"| CORR
    CORR -->|"settlement"| DEST
    SIB -->|"F-10 SETTLEMENT ACK<br/>+ authenticated statement"| KCPL
```

---

## 7. Tranche structure

```mermaid
flowchart LR
    ENV["Approval envelope requested<br/>USD 500,000,000"]
    ENV --> T1["T-1 · Bank wire<br/>USD 250m - 500m<br/>tranching acceptable"]
    ENV --> T2["T-2 · Digital asset<br/>not less than USD 20m equiv."]
    T1 --> O1["Option 1<br/>KCPL corporate account<br/>PREFERRED"]
    T1 --> O2["Option 2<br/>Attorney trust / IOLTA<br/>heightened scrutiny"]
    T2 --> O3["Option 3<br/>Regulated VASP<br/>LIKELY REFUSED"]
    O3 -.->|"if CBO refuses"| T1
```

> T-2 is flagged by us, in our own letter, as the leg most likely to be refused. If it
> is refused it folds back into T-1 rather than being pursued.
