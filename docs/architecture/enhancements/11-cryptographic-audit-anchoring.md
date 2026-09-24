# Rank 10 · #70 — Cryptographic Audit Anchoring

**TITLE:** Cryptographic Audit Anchoring (LICK hash-chain + ledger)
**PRIORITY:** P0.
**TIER:** T0 · **Composite:** 4.20

## A. Business Value
Makes the entire audit trail tamper-evident and independently verifiable — a regulator or
auditor can prove no record was altered or back-dated. This is the trust anchor for every
other governance/compliance capability.

## B. Technical Purpose
Hash-chain audit/evidence/decision records and periodically anchor the chain head to the
LICK sovereign ledger (and optionally KoreChain), using HSM-backed keys.

## C. Architecture Design
- **Control plane:** anchoring service.
- **Data plane:** append-only anchor table + ledger reference.
- **Security:** dominant — HSM signing, key never leaves KV Managed HSM.
- **Compliance:** provides the cryptographic proof backing #41/#43/#45.

```mermaid
sequenceDiagram
  participant Src as Audit/Evidence source
  participant Anc as Anchoring Service
  participant HSM as KV Managed HSM
  participant ULL as LICK / ULL ledger
  Src->>Anc: submit(recordHash, correlationId)
  Anc-->>Anc: chainHead = H(prevAnchor || recordHash)
  Anc->>HSM: sign(chainHead)
  Anc->>ULL: anchor(signedHead) -> ledgerRef
  Anc-->>Src: {anchorId, ledgerRef}
```

## D. Components
Anchoring service, HSM signer (KV Managed HSM), ledger client (ULL), Merkle-batch
aggregator (batches records per interval), verification API.

## E. APIs
```
POST /api/v1/anchor              # {recordHash, correlationId} -> {anchorId, ledgerRef}
POST /api/v1/anchor/verify       # {anchorId} -> chain + ledger proof
GET  /api/v1/anchor/head         # current chain head + last ledger anchor
```

## F. Event Contracts
`korenet.audit.anchored.v1`; `korenet.audit.anchor.failed.v1` (CRITICAL →
`korenet-vault-errors`, since signing/KV failure is a vault-category error).

## G. Data Models
Uses the canonical LICK anchor record (substrate §4):
```sql
CREATE TABLE governance.audit_anchor (
  anchor_id UUID PRIMARY KEY, correlation_id UUID, record_hash BYTEA NOT NULL,
  chain_head BYTEA NOT NULL, prev_anchor_id UUID, signature BYTEA NOT NULL,
  ledger_ref TEXT, anchored_at TIMESTAMPTZ NOT NULL);
-- append-only; no UPDATE/DELETE grants
```

## H. Security Controls
HSM-backed signing key (never exported); Workload Identity to KV; Merkle batching limits
ledger cost without weakening per-record proofs.

## I. Governance Controls
Anchoring cannot be disabled without a gated runbook + alert; chain-head published for
external witnesses.

## J. Audit Controls
This *is* the audit control — verification recomputes the chain and validates the ledger
anchor + HSM signature.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** hash-chain in `governance.audit_anchor`; software signing (dev only).
**Phase 2 — Production:** KV Managed HSM signing; ULL ledger anchoring; verify API.
**Phase 3 — Scale:** Merkle batching; anchor audit + evidence + policy-decision sources.
**Phase 4 — Enterprise:** dual-anchor to KoreChain; external witness / public chain-head publication.

## L. Test Strategy
Tamper a record → verification fails; broken chain link detected; HSM-unavailable →
fail-closed (records queued, never silently unanchored past threshold).

## M. Rollout Strategy
Software-anchor shadow → HSM enforce → multi-anchor.

## N. Risk Analysis
HSM/ledger outage stalls anchoring → unproven records accumulate — **HIGH**.

## O. Safer Alternative
Durable local hash-chain continues during ledger outage; anchor backlog flushed on recovery;
alert if backlog age exceeds threshold; money-path actions requiring an anchor fail-closed.
