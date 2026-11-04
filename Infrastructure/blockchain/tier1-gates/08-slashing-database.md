# Gate 8 — slashingDatabase

> Requirement: HA slashing database with fencing, consistency, and disaster recovery evidence.

**Status: EVIDENCE_DRAFTED** (design written; nothing deployed)

## Relationship to Gate 4

Gate 4 specifies *what* the protection data is (signed H/R/T history);
this gate specifies *where it lives*. A validator fleet of 70 signing
processes cannot keep slashing state on pod-local PVCs — a failed node with
a stale-restarted signer = equivocation. It must be a shared, HA,
**fenced** store.

## Design

### Architecture

```
validator pods ──► remote signer (web3signer / signer service)
                        │
                        ▼
              Postgres HA (slashing-protection schema)
              ├─ synchronous replica in 2nd zone
              ├─ connection fencing via STONITH-equivalent:
              │    signer's first write acquires a per-validator
              │    advisory lock; a second holder = fencing event = halt
              └─ PITR backups (continuous WAL archive)
```

- **Why Postgres**: web3signer's native slashing-protection schema; ACID
  uniqueness on (validator_id, signing_target) is the equivocation guarantee
- **Fencing is the load-bearing part**: without it, an HA failover creates two
  live signers = automatic double-sign. Implementation: advisory lock held for
  the session + `pg_terminate_backend` on take-over + startup H/R/T check
- **Consistency**: synchronous commit for protection rows; a signer may lag on
  block import but never on a protection write

### Deployment target

- Managed Postgres (Azure Database for PostgreSQL Flexible Server, zone-
  redundant HA) — preferred over in-cluster Postgres for the blast-radius and
  PITR properties; final choice recorded in this doc when implemented
- Network: private endpoint into the AKS VNet; no public exposure

## Evidence produced

- This design document
- Fail-closed state: no signing surface exists yet, so the absence of the DB
  currently cannot cause equivocation — but it blocks Gate 3/4/5 completion

## Acceptance criteria

- [ ] HA store deployed + connectivity verified from a signer pod
- [ ] Fencing test: two signer sessions contend → exactly one holds the lock; loser refuses to sign (log evidence)
- [ ] Consistency test: protection write confirmed before signature released (trace evidence)
- [ ] DR test: restore from WAL archive to a point-in-time → protection history intact → replayed signature refused
- [ ] Failure drill: DB unreachable → signer halts closed (does NOT bypass to sign without protection)
