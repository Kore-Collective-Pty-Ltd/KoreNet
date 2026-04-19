# Escrow — Smart-Contract Escrow and Atomic Release

**Module:** `Escrow.Module/` (with `SovereignEscrow.Module/`, `ITT-Transmission-Settlement-Escrow/`)
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

Escrow is the escrow authority of KoreNet. It creates, monitors, and
releases multi-party escrow arrangements — on-chain smart contracts,
off-chain contractual escrows, or hybrid structures that span both. All
escrow releases are evidence-driven and LICK-signed; no release happens
without explicit, attested satisfaction of the agreed conditions.

## 2. Scope & Positioning

Escrow **is**:

- The escrow creation, custody-of-terms, and release engine.
- The sovereign-grade escrow service used by ITT (Inter-Trust Transit)
  settlement.
- The release authority consumed by KoreOrchestrator, PayLockX, and
  KoreBridge.

Escrow **is not**:

- A vault. KoreVault holds the underlying assets; Escrow just holds
  release authority.
- A signer. Releases are LICK-signed.
- An arbitration engine. Disputes escalate into the Sentinel escalation
  path.

## 3. Architecture

```
   caller ─▶ ┌────────────────────────────┐
             │        Escrow.Module       │
             │                            │
             │  EscrowController          │
             │  EscrowService             │
             │  ConditionEvaluator        │
             │  ReleaseAuthority          │
             │  OnChainAdapter            │
             └──────────┬─────────────────┘
                        │
          ┌─────────────┼────────────────┐
          ▼             ▼                ▼
     KoreVault       LICK           KoreBridge
     (encumber)     (sign)         (on-chain legs)
```

## 4. Key Concepts

**Escrow Contract.** Identified by id, tied to a UETR, with an explicit
terms object: parties, asset, amount, conditions, deadline, fallback.

**Condition.** A machine-checkable predicate. Can reference Sentinel
evidence (e.g., MT910 observed), Hummingbird clearance,
KoreNation entitlement, or on-chain events.

**Release Authority.** The LICK-gated decision to transfer authority
back to a party. Cannot be invoked without satisfied conditions or a
dual-control override path.

**Sovereign Escrow.** An escrow variant used for sovereign-to-sovereign
transfers; adds KoreNation jurisdictional gating and a dual-sovereign
quorum.

**ITT Escrow.** Inter-Trust Transit; a specialised escrow flow for
transmission-grade settlement (see `ITT-Transmission-Settlement-Escrow/`).

## 5. Public Interfaces

### 5.1 REST

- `POST /api/escrow/create`
- `GET /api/escrow/{id}`
- `POST /api/escrow/{id}/conditions/check`
- `POST /api/escrow/{id}/release`
- `POST /api/escrow/{id}/abort`

### 5.2 gRPC

- `Create`, `Get`, `CheckConditions`, `Release`, `Abort`.

## 6. Security & Compliance

- Terms hashes are LICK-signed at creation; any mutation requires a
  signed amendment.
- Releases require the evaluated condition set to match the exact
  terms-hash version that authorised the escrow.
- Disputes freeze the escrow and open a Sentinel escalation.
- Every lifecycle event is anchored on KoreChain.

## 7. Data & Persistence

- Escrow contracts and terms in PostgreSQL.
- On-chain deployments tracked with chain + address + txid; anchored on
  KoreChain for cross-verification.

## 8. Operations

- **Deployment.** AKS workload.
- **Observability.** Open escrow count, average time-to-release, dispute
  rate, on-chain gas spend.

## 9. Integration Points

- **Upstream.** KoreOrchestrator, PayLockX, KoreBridge, QU.E.S.T.
- **Downstream.** KoreVault, LICK, KoreChain, KoreBridge (on-chain legs),
  Sentinel (disputes).

## 10. References

- `Escrow.Module/Controllers/`
- `Escrow.Module/Services/`
- `Escrow.Module/Protos/`
- `SovereignEscrow.Module/`
- `ITT-Transmission-Settlement-Escrow/`
