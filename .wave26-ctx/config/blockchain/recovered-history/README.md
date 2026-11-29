# Recovered Allocation History

This directory preserves deleted source records for inspection, not as current
allocation inputs or verified financial statements. Recovery does not attest
balances, credit, settlement, owner authorization or execution of the actions
described inside a record. The original assertions and seal are preserved, not
reissued or endorsed.

## v1.29 Provenance

- Recovered on 2026-10-21 from the parent of deletion commit
  `9d3d6fe4ccce7df62be1626468bcf54f206075fb`.
- Original Git path:
  `config/blockchain/csrb-allocation-register.v1.29-amendments.json`.
- Recovered record: [csrb-allocation-register.v1.29-amendments.json](csrb-allocation-register.v1.29-amendments.json).
- Original Git blob SHA-256:
  `17b8952e8309be2df8eca6e76a5d341d2b12419f30f7930cc29e8e6391ec8052`.
- Recovered file SHA-256:
  `a34e213b23d9441c1f8ae72687d6e94c83417f6cd1f384d6f2d93d058b9f6b62`.
- Formatting difference: the Windows workspace copy uses CRLF line endings; the
  original Git blob uses LF. Neither has a final newline. Parsed JSON values and
  the original canonical content seal are unchanged.
- The deletion commit's automatic session-checkpoint message does not establish
  why the record was deleted.

The active amendment path remains absent. Existing certificate generators and
the disbursement reader use a non-recursive root amendment glob; placing this
copy here avoids automatically selecting it as an active allocation layer.
Recovery changes no database, vault, payment or ledger state.

The v1.29 record references an earlier amendment hash; this recovery alone does
not establish the complete amendment chain. Its SHA-256 seal checks content
integrity only, not the truth or authorization of the underlying assertions.