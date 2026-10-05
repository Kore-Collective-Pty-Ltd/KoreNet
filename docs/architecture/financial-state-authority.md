# Financial State Authority

> Who may say what, and how strongly.

## The rule

Financial state is claimed by **evidence**, not by software. Every state
assertion carries an authority level (§8) and a source. KoreNet's internal
rows are *intent and observation*, never external proof.

## Hierarchy (summary — see ledger-live-bridge.md §8)

```
0  KoreNet internal intent        (we wrote it down)
1  KoreNet instruction submitted  (we sent it)
2  Connector acknowledgement      (the pipe acked it)
3  Bank agent acknowledgement     (bank-side agent acked it)
4  Bank posting-adapter ack       (bank posting path acked it)
5  Bank ledger observation        (we saw it on the bank ledger)
6  Bank authoritative ledger event(bank-originated authoritative event)
7  External clearing confirmation (the rail cleared it)
8  Destination credit evidence    (beneficiary account credited)
9  Reconciled final               (all evidence agrees)
```

## Masquerade prevention

- `ClaimedAuthorityLevel` is capped at the source registration's
  `MaxAuthorityLevel`; unregistered sources cap at level 1.
- `SourceAuthorityLevel` is what the evidence *proves*; the claimed level
  is stored separately so inflation is visible.
- Arena display floors at the proven level (`twins.display_state`).

## Consequences

- `SETTLED` needs level ≥ 7 — a bank/agent ack is not settlement.
- `CREDITED` needs level ≥ 8 — clearing is not destination credit.
- `FINAL` needs level ≥ 9 — evidence must be reconciled.
- Missing evidence → `AWAITING AUTHORITATIVE EVIDENCE` / `PENDING_EXTERNAL_CONFIRMATION`.
- Conflicting evidence → conflict recorded, state stays non-terminal.
