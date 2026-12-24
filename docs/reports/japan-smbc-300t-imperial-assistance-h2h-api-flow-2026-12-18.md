# Japan SMBC USD 300T — Imperial Assistance and H2H/API Finalisation Flow

**Date:** 2026-12-18  
**Status:** DRAFT FOR OWNER REVIEW — planning and correspondence support only  
**Scope:** process for requesting imperial assistance, obtaining official support, opening/verifying the Kore Collective account, and establishing SMBC host-to-host or API connectivity to finalise bank-originated evidence.

> Truth boundary: this flow does not execute payment, open a bank account, send instructions, or claim active balances. It defines the evidence and connectivity path required before finalisation.

---

## 1. Flowchart

```mermaid
flowchart TD
    A[Owner instruction<br/>prepare request for assistance] --> B[Prepare draft letter<br/>to His Majesty the Emperor of Japan]
    B --> C[Owner review and signature<br/>routing and attachments confirmed]
    C --> D{Correct official routing?}
    D -- No --> FC1[FAIL CLOSED<br/>do not send<br/>correct recipient/channel first]
    D -- Yes --> E[Submit through official channel<br/>Imperial Household / appropriate routing]

    E --> F[Request referral to proper authorities<br/>Ministry of Finance + Bank of Japan + SMBC]

    subgraph GOV[Official support and exceptional-size verification]
        F --> M1[Ministry of Finance<br/>written support letter]
        M1 --> M2[Verify MoF letter authenticity<br/>through official channel]
        F --> B1[Bank of Japan liaison]
        B1 --> O1[Contact authorised<br/>SMBC officer 1]
        B1 --> O2[Contact authorised<br/>SMBC officer 2]
        O1 --> OC[Independent officer confirmations<br/>total USD 300T + 3 x USD 100T]
        O2 --> OC
    end

    M2 --> EV1{Official evidence<br/>complete?}
    OC --> EV1
    EV1 -- No --> FC2[FAIL CLOSED<br/>no finalisation]
    EV1 -- Yes --> S1[SMBC assigns transaction-banking /<br/>technical implementation contact]

    subgraph ACC[Kore Collective account onboarding]
        S1 --> K1[SMBC account-opening pack issued]
        K1 --> K2[Corporate authority + registration<br/>KYC / AML / sanctions / UBO / signatories]
        K2 --> K3{SMBC approves and opens<br/>Kore Collective account?}
        K3 -- No --> FC3[FAIL CLOSED<br/>third 100T leg cannot proceed]
        K3 -- Yes --> K4[Bank-issued account coordinates<br/>ownership + USD capability confirmed]
    end

    subgraph TECH[Technical connectivity enablement]
        S1 --> T0{SMBC-approved connectivity path}
        T0 -- H2H --> H1[H2H onboarding<br/>contracts + connectivity design]
        H1 --> H2[Certificates / keys / encryption<br/>IP allowlist / file formats]
        H2 --> H3[H2H test evidence<br/>then production enablement]
        T0 -- API --> P1[SMBC Connect / API onboarding<br/>application registration]
        P1 --> P2[OAuth or client credentials<br/>mTLS / signing / scopes]
        P2 --> P3[Sandbox certification<br/>then production enablement]
        H3 --> T4[Connectivity technically operational]
        P3 --> T4
    end

    K4 --> V1[Verify all three receiving accounts<br/>Koichi + Marine + Kore Collective]
    T4 --> V1

    V1 --> V2{Bank-originated account evidence<br/>complete and reconciled?}
    V2 -- No --> FC4[FAIL CLOSED<br/>not active / not spendable]
    V2 -- Yes --> G1[Correct allocation register and runbooks<br/>3 x USD 100T parameter-bound scope]
    G1 --> G2[Governed KoreNet approval chain<br/>RS256 approvals + maker/checker + PNR]
    G2 --> G3{Exact operator confirmation<br/>and final bank acceptance?}
    G3 -- No --> FC5[FAIL CLOSED<br/>no execution]
    G3 -- Yes --> X1[SMBC bank-core processing<br/>separate posting per account]
    X1 --> X2[Credit advice / statement line /<br/>available-balance evidence per account]
    X2 --> X3[Exact reconciliation and evidence archive]
    X3 --> DONE[FINALISED / ACTIVE<br/>only per account with complete evidence]
```

---

## 2. What the flow is asking for

The immediate request is **not payment execution**. It is assistance with the prerequisites needed to finalise the Japan package:

1. official routing and support;
2. Ministry of Finance written support;
3. Bank of Japan liaison with two authorised SMBC officers;
4. SMBC technical implementation ownership;
5. Kore Collective account opening and verification;
6. H2H or API connectivity;
7. bank-originated evidence proving final account state.

Only after those prerequisites exist can the governed KoreNet release path even be considered.

---

## 3. H2H and API decision points

| Area | H2H path | API path |
|---|---|---|
| Primary purpose | Secure file or message exchange for high-volume corporate treasury operations | Direct system-to-system calls for initiation/status/reporting |
| Typical evidence | Connectivity design, certificate exchange, encryption/signing tests, file-format certification, production cutover approval | OAuth/client credential setup, mTLS/signing setup, sandbox certification, production approval |
| Reporting needed | Account statements, credit confirmations, status files, rejection/return files | Balance, statement, payment-status, acceptance, and credit-advice endpoints where offered |
| Constraint | Must be explicitly approved and provisioned by SMBC | Must be explicitly approved and provisioned by SMBC |
| Not sufficient for finality | Connectivity test alone | Sandbox success or API response alone |

Neither connectivity path is itself proof of settlement. Finality still requires bank-core credit advice, statement-line evidence, or available-balance confirmation.

---

## 4. Required evidence outputs

### Imperial/official routing evidence

- proof of correct submission channel;
- acknowledgement or referral record;
- names/roles of officials or offices handling the matter;
- document hash and transmission record.

### Ministry of Finance evidence

- signed/stamped written support letter;
- independent authenticity verification;
- explicit reference to the exceptional transaction package;
- scope clarity: total USD 300T and three separate USD 100T allocations.

### Bank of Japan / SMBC officer evidence

- identity and authority of SMBC officer 1;
- identity and authority of SMBC officer 2;
- independent contact record for each officer;
- explicit confirmation of total package and per-account allocation;
- confirmation of required bank-side processing steps.

### Kore Collective account evidence

- bank-issued account-opening acceptance;
- exact legal account name;
- masked account coordinates;
- currency/USD capability;
- signatory and mandate confirmation;
- KYC/AML/sanctions/UBO clearance evidence as permitted for bank confirmation.

### Technical connectivity evidence

- selected channel: H2H or API;
- certificates/keys/credentials provisioned by approved processes;
- successful sandbox or test certification;
- production connectivity approval;
- read-only balance/statement/status validation before any payment-initiation use.

### Final activation evidence per account

- bank-originated acceptance;
- bank-core posting evidence;
- credit advice or statement line;
- available-balance confirmation;
- exact reconciliation of amount, currency, beneficiary, account, value date, allocation reference, and transaction reference.

---

## 5. Fail-closed rules

The process must stop and remain **NOT ACTIVE / NOT SPENDABLE** if any of the following are missing or inconsistent:

- official routing cannot be verified;
- Ministry of Finance letter is absent or unverifiable;
- two independent authorised SMBC officer confirmations are absent;
- Kore Collective account is not opened or not bank-verified;
- account ownership or USD capability is uncertain;
- H2H/API connectivity is only tested but not production-approved;
- internal allocation/runbook scope does not match the exact 3 x USD 100T distribution;
- governance approvals, PNR, or exact confirmation are absent;
- bank-originated credit/available-balance evidence is absent.

---

## 6. Relationship to the main 300T brief

This flow extends the main brief:

- `docs/reports/japan-smbc-300t-active-balance-process-2026-12-18.md`

It adds the requested imperial-assistance correspondence path and makes H2H/API technical enablement an explicit prerequisite track for finalisation.
