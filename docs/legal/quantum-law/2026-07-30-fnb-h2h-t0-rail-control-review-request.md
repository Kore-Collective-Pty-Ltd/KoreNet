# KORE COLLECTIVE - QUANTUM LEGAL REVIEW REQUEST
## FNB H2H T+0 Rail Test and Board-Resolution Control Posture

**Date:** 30 July 2026  
**Reference:** `LEGAL-FNB-H2H-T0-20260730`  
**Correlation ID:** `8aaaf098-92aa-4e33-bf43-d6dc27ff23c8`  
**To:** The Jurist and Lex (`QUANTUM_LEGAL`)  
**From:** Bryan Maiden, lodged through Bob The Builder  
**Status:** `PENDING_QUANTUM_LAW_ACKNOWLEDGEMENT`

---

### Matter

Request an advisory legal and governance review of a proposed FNB host-to-host
same-day rail test using an ISO 20022 `pacs.008.001.08` customer credit transfer.

The operator states that:

- a board resolution was submitted;
- the intended control posture removes all controls except identity controls;
- the operator, not an AI agent, will click send or invoke an authorized runbook;
- the test is intended for T+0 settlement.

The supplied payment message identifies an EUR 10,000 transfer while the funding
instruction refers to an RMB treasury account. Beneficiary account details are
withheld from this review record.

### Questions for The Jurist

1. Can the submitted board resolution lawfully and contractually remove controls
   other than identity for this FNB H2H rail test?
2. Which board, bank mandate, treasury authority, H2H agreement, payment-scheme,
   segregation-of-duties, and settlement-finality requirements remain mandatory?
3. Does the EUR payment amount funded from an RMB treasury account require an FX
   instruction, additional mandate, disclosure, or separate settlement leg?
4. What evidence must exist before the operator may submit the instruction for T+0
   processing?

### Questions for Lex

1. Which AML, sanctions, beneficiary screening, transaction monitoring, audit,
   privacy, and ISO 20022 controls remain mandatory despite the board resolution?
2. Is the supplied `pacs.008.001.08` message sufficient for an FNB H2H submission,
   and which mandatory data or validation evidence is absent?
3. What test-environment, synthetic-data, production-separation, logging, and
   retention conditions should apply to the new-rail test?
4. What conditions would require rejection, escalation, or suspension of the test?

### Requested disposition

Return a reconciled **KORENET SOVEREIGN LEGAL OPINION** containing:

- Matter
- Parties and instruments
- Facts and assumptions
- Governing law and contractual framework
- Quantum-Law gate assessment
- Analysis
- Opinion
- Conditions and reservations
- Disposition

### Routing status

The Azure project resource `KoreHubServices/korehubservices-project` was resolved
successfully. Read-only Foundry lookups returned `404 agent doesn't exist` for both
`the-jurist` and the repository-registered The Jurist Assistants API identifier. The
registered The Jurist and Lex identities are legacy Assistants API objects used by the
Teams conversational service, not prompt-agent objects exposed by the current Foundry
`agent_invoke` route.

Live counsel review therefore remains `NOT_DELIVERED_FROM_THIS_SESSION`. The exact
missing handoff is an authorized message to The Jurist and Lex through the existing
Teams persona route, or registration of those counsel identities as prompt agents in
the resolved Foundry project. No credential should be copied from Key Vault or the
running Teams workload to perform that handoff.

### Authority boundary

This record lodges an advisory review request only. It does not transmit, approve,
release, execute, or settle a payment. Bryan Maiden states that he will perform any
send action or use an authorized runbook. No AI agent is requested or authorized to
send the payment.

The review remains advisory and confers no execution authority. Until an authorized
Quantum Legal reviewer countersigns the opinion, the disposition is:

`WITHHELD-PENDING-QUANTUM-LAW-COUNTERSIGNATURE`

### Quantum Legal acknowledgement

- Reviewer: ______________________________
- Role: The Jurist / Lex / authorized counsel
- Decision: ACKNOWLEDGED / ACKNOWLEDGED WITH CONDITIONS / REJECTED
- Conditions: _________________________________________________________________
- Effective date: _________________________
- Signature: ______________________________

---

This repository record proves only that the request was lodged. It does not prove
receipt, review, acceptance, countersignature, bank approval, or payment execution.