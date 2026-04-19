# KoreChain — Ledger Anchoring and Validator Network

**Modules:** `KoreChain.Module/`, `KoreChain.Orchestration.Module/`, `KoreChain.Validators/`, `KoreNet.Blockchain/`
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

KoreChain is the cryptographic ledger layer of the KoreNet platform. It
double-anchors every audited event in the platform — transfer state
transitions, LICK signatures, vault movements, and Sentinel evidence — to
an immutable, chain-of-hashes ledger operated by the KoreChain validator
network. Its purpose is not to be a general-purpose blockchain but to give
every off-chain operation a cryptographic witness that survives any single
system failure, including the failure of the primary PostgreSQL store.

## 2. Scope & Positioning

KoreChain **is**:

- A purpose-built ledger for KoreNet audit anchoring.
- A validator network (21 BTC-anchored, 35 ETH-anchored, 48 TRON-anchored
  validators in the reference topology) that co-signs each new block.
- The second leg of the platform's double-anchoring invariant: every
  record in PostgreSQL has a matching record on KoreChain.

KoreChain **is not**:

- A stablecoin or payment token. Token economics live in
  `Stablecoin.Module` and `Tokenization.Module`.
- A general smart-contract platform. Contracts deployed via
  `ChainDeployment.Module` are auditable artefacts, not user-programmable.
- A custody layer. Assets under custody live in `KoreVault.Module`; KoreChain
  only anchors their state.

## 3. Architecture

```
  ┌──────────────┐        ┌──────────────────────────┐
  │  Fabric.Data │──────▶ │  KoreChain.Orchestration │
  │ (PostgreSQL) │  anchor│  Module (block builder)  │
  └──────────────┘ request└───────────┬──────────────┘
                                      │
                                      ▼
                         ┌──────────────────────────┐
                         │  KoreChain.Validators    │
                         │  (BTC/ETH/TRON anchors)  │
                         └───────────┬──────────────┘
                                     │
                                     ▼
                         ┌──────────────────────────┐
                         │  Anchor proofs back to   │
                         │  BTC, ETH, TRON mainnets │
                         └──────────────────────────┘
```

- **KoreChain.Module.** The client surface other modules use to enqueue
  anchor requests.
- **KoreChain.Orchestration.Module.** Builds KoreChain blocks, aggregates
  validator signatures, computes merkle roots.
- **KoreChain.Validators.** The validator binaries; they verify block
  payloads and sign the block header.
- **KoreNet.Blockchain.** Libraries and Nethereum wrappers for interacting
  with external chains (BTC, ETH, TRON) for anchor finalisation.

## 4. Key Concepts

**Double-Anchoring.** Every auditable event is written twice: once to
PostgreSQL under `Fabric.Data` and once to KoreChain. Readers that need
irrefutable proof read both and compare the merkle roots.

**Merkle Root.** Each KoreChain block computes a merkle tree over all
anchored records in that block. The root is embedded in the block header
and published externally (see "External Anchor" below).

**External Anchor.** At configurable intervals KoreChain commits its block
header hash to Bitcoin, Ethereum, and TRON mainnet via pre-funded anchor
transactions. This gives KoreChain public-chain finality without running
every user operation on a public chain.

**Record Hash / Previous Record Hash.** Within a KoreChain block, records
are linked by `RecordHash` and `PreviousRecordHash` (SHA-256). This forms
an intra-block chain in addition to the inter-block chain.

**Validator Quorum.** A block is considered committed when a configurable
supermajority (default 2/3) of the active validator set signs it.

## 5. Public Interfaces

### 5.1 gRPC (KoreChain.Module)

| RPC | Purpose |
|-----|---------|
| `AnchorEvent` | Submit an event for anchoring (returns anchor receipt). |
| `GetAnchorReceipt` | Look up an anchor receipt by event id or UETR. |
| `GetBlockHeader` | Read a block header by height or hash. |
| `ListAnchorsForUetr` | Return all anchored events tied to a UETR. |

### 5.2 KoreChain.Orchestration

| RPC | Purpose |
|-----|---------|
| `ProposeBlock` | Validator-only; propose a candidate block. |
| `SubmitSignature` | Validator-only; submit signature share. |
| `FinaliseBlock` | Commit block once quorum is met. |
| `SubmitExternalAnchor` | Record BTC/ETH/TRON anchor txid for a block. |

### 5.3 REST (KoreNet.API passthrough)

- `GET /api/chain/anchor/{uetr}` — public-facing read of anchor state.
- `GET /api/chain/block/{height}` — public block header.

## 6. Security & Compliance

- **Signing.** Validators sign with hardware-backed keys (HSM for
  top-tier validators, TPM for field validators).
- **Authentication.** Module-to-module gRPC runs on mTLS; validators
  additionally authenticate with LICK-signed identity proofs.
- **Immutability.** Anchored records cannot be mutated. Corrections are
  expressed as compensating records with explicit linkage to the record
  being superseded.
- **Regulatory posture.** KoreChain is designed as a private permissioned
  ledger; its public footprint is limited to the external anchor
  commitments, which are themselves non-identifying hash values.

## 7. Data & Persistence

Each validator stores its replica in PostgreSQL (`KoreNet.Persistence.Postgres`)
with separate schemas for blocks, signatures, and external anchor receipts.
Block payloads reference — but do not duplicate — the Fabric.Data records
they anchor; only hashes and metadata are stored on-chain.

## 8. Operations

- **Deployment.** Each validator runs as its own AKS workload under
  `Infrastructure/helm/korechain-validator/`. Anchor orchestration runs as
  a deployment under `korechain-orchestration/`.
- **Configuration.** Chain identifier, quorum threshold, block cadence, and
  external-anchor addresses are configured per environment via
  `appsettings.json` and Key Vault overrides.
- **Observability.** Validator lag (slots behind head), signature
  latency, and external-anchor confirmation depth are first-class metrics.
- **Disaster recovery.** New validators bootstrap by snapshot + chain
  replay; external anchors are used as a trust anchor for the snapshot.

## 9. Integration Points

- **Upstream.** Sentinel.Module (transition anchors), LICK.Module (signature
  anchors), KoreVault.Module (balance anchors), KoreNet.API (public anchor
  queries).
- **Downstream.** Bitcoin, Ethereum, TRON mainnets (external anchors).

## 10. References

- `KoreChain.Module/Services/`
- `KoreChain.Orchestration.Module/`
- `KoreChain.Validators/`
- `KoreNet.Blockchain/`
- `KoreConsensus.Rootmetric/`
- `Infrastructure/helm/korechain-*`
