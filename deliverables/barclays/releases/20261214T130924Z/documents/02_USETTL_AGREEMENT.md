# USETTL Membership Agreement — Barclays Bank UK PLC

Consortium: **USETTL** (Universal Settlement) · Registrar: USettle Node Desk,
KoreNet / Kore Collective (Pty) Ltd.

## Parties
- **Member bank:** Barclays Bank UK PLC — node `barclays`, SWIFT `BUKBGB22`,
  jurisdiction GB (United Kingdom).
- **Consortium operator:** Kore Collective (Pty) Ltd, USETTL Node Desk.

## Terms
1. **Membership class:** FOUNDING · pairing `BAP-BUKBGB22-KORE-ESC-USD-001` · seat: Founding member — UK/European corridor.
2. **Crossings are members-only.** Both counterparties to a desk crossing must
   be USETTL members in good standing. Transitions: OPEN → MATCHED → SETTLED /
   REJECTED. **SETTLED is final.** Every state change writes to the append-only
   audit trail.
3. **Settlement modes:** `unified` (net member ledger), `slt` (shared-ledger),
   `dlt-broadcast` (broadcast ledger + member ledgers).
4. **Ledger capability flags:** autonomous posting on settle requires
   `postToLedger`; ledger reads require `readLedger`; peer sync requires
   `syncLedger` on both members. Defaults are **off** until the member opts in.
5. **Bank-side posting** targets the member's `postingEndpoint`
   (core-banking-posting contract, LICK-signed PostingExecutionRequest); no
   endpoint ⇒ UNAVAILABLE. The desk never claims a bank post without an upstream
   success response.
6. **Evidence & provenance.** Every artefact carries a provenance envelope
   (INTERNAL_AUTHORITATIVE / AUTHORIZED_DELEGATE / LOCAL_IMPLEMENTATION /
   SYNCHRONIZED_MEMORY_REPLICA / GLOBAL_ORIGINAL_UNVERIFIED / UNAVAILABLE).
   `fabricated` is always false; failures are reported honestly.
7. **Gates.** State-changing desk operations require the exact confirmation
   phrases (`CONFIRM USETTL ADMISSION`, `CONFIRM NODE DESK CROSSING|MATCH|
   SETTLE|REJECT`, `CONFIRM LEDGER POST|SYNC`, `CONFIRM BANK POST`, `CONFIRM
   MEMBER FLAGS`, `CONFIRM SETTLEMENT PROPOSE`, `CONFIRM FLEET AGENT DISPATCH`).
   They are never paraphrased.
8. **Revocation.** Membership may be revoked via `CONFIRM USETTL REVOCATION:
   barclays`; the manifest is retained as evidence and revoked members cannot
   open or settle crossings.
9. **Scope.** This agreement enrols membership and describes rails and evidence
   obligations. It is not a funds commitment, prefunding instruction, account
   opening or payment authorisation.
