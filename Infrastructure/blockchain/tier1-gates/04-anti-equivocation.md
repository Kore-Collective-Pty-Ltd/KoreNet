# Gate 4 — antiEquivocation

> Requirement: Durable anti-equivocation and slashing-protection database with restore test.

**Status: EVIDENCE_DRAFTED** (specification written; no component built)

## Why this gate exists

A double-sign (equivocation) event on a live validator is slashable and in some
protocols unrecoverable. The protection DB records every signed
(height, round, type, block-hash) tuple and refuses a second differing
signature. It must survive pod restarts, node loss, and restore — a validator
that restarts with amnesia is worse than one that never starts.

## Specification

### Per-chain requirements (Tier-1)

| Chain family | Equivocation domain | Protection store |
|---|---|---|
| Tendermint-family / korechain Clique | vote + proposal (H/R/T) | signer-side history DB (e.g. Horcrux/THICC or web3signer slashing-protection schema) |
| ethereum (future PoS role) | attestation + proposal (EIP-3076 interchange) | web3signer slashing DB (Postgres HA) or Lighthouse/Dirk interchange file on durable PVC |
| BSC/polygon/tron/etc. | chain-specific consensus evidence | chain client's own keystore/history + external signer where supported |

### Required properties

- **Durable**: writes fsync'd to PVC-backed storage before signature release (not tmpfs, not emptyDir)
- **Migration-safe**: EIP-3076-style interchange export/import for moving a validator between signers without amnesia
- **Restore-tested**: a scheduled restore drill proves the DB reloads and blocks a replayed signature
- **Fenced**: on restore, signer starts in a "verify-only" epoch — no signature emitted until the DB's max signed H/R/T is confirmed ≥ chain head history

## Evidence produced so far

- This specification
- `native-chain-node` chart mounts PVC-backed `data` volume (fsync-capable substrate exists for node state; no signer DB yet since signing is disabled)
- Fail-closed posture: T1 manifests render `CONSUS_SIGNING=disabled` — there is currently **no signing surface to equivocate on**, which is the safe state but does not satisfy the gate

## Acceptance criteria

- [ ] Chosen signer architecture per T1 chain documented (remote signer vs in-pod)
- [ ] Slashing-protection schema deployed on durable HA storage
- [ ] Restore drill evidence: backup taken → wiped → restored → replayed-sign request refused (test log attached)
- [ ] Interchange import/export demonstrated for ≥1 chain
- [ ] Negative test: pod deleted mid-sign, restarted → no double-sign possible (evidence of refusal)

## Blocking note

Gate depends on Gate 3 (key custody) — the protection DB binds to the signer's
identity, which doesn't exist until HSM integration lands.
