# Data Corruption Playbook

## Corrupted / Divergent Data Response

### Overview

Response to detected data corruption, ledger divergence, or replication inconsistency.
Priority is stopping propagation — a corrupted record that keeps flowing is worse than
a paused pipeline.

### Activation Criteria

- `reconciliation-*` break with integrity-pattern (hash, count, checksum) mismatch
- `evidence-verify` EVIDENCE_MISMATCH on a sealed record
- Downstream consumers reporting impossible state transitions

### Procedure

1. Quarantine the corrupted slice: pause producers/consumers on the affected range
2. Bound the corruption: first good record → first bad record → extent
3. Identify the source: write-path bug vs storage fault vs replay error
4. Choose repair: re-derive from source of truth vs manual correction
   - Ledger/financial records: re-derive only; manual correction is forbidden
     *(mandatory: repair-path selection is investigator judgement, and financial
     records may ONLY be re-derived — never hand-edited; role: incident
     investigator; resume automation: none for the choice; the re-derive itself
     is already scripted per source system.)*
5. Re-verify the repaired range end-to-end before unquarantine
6. `audit-write` the full evidence chain: detection signal, bound, repair method, verification

### Hard Rules

- Never delete corrupt records to make a report clean
- Never repair a financial ledger by hand-editing balances
- Unquarantine requires verification evidence, not just elapsed time
