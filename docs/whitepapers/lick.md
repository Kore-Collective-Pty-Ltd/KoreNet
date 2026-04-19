# LICK — Liquidity Instrument Control Kernel and Signing Layer

**Modules:** `LICK.Module/`, `LICKSovereign.Module/`, `KoreNet.Tools.LickSigner/`, `LICKCLI/`
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

LICK (Liquidity Instrument Control Kernel) is the production signing and
policy kernel of KoreNet. Every production action on the platform — every
vault movement, every orchestration dispatch, every outbound correspondence,
every state transition in Sentinel — is either signed directly by LICK or
anchored by a signature LICK authorised. LICK also owns the primary
liquidity engines used for instrument-level liquidity provisioning (ULL —
the Ultra Liquidity Layer — plus the gyro rebalancer and quantum compliance
engine).

## 2. Scope & Positioning

LICK **is**:

- The signer. HMAC-SHA256 for operational signatures; RSA-4096 /
  post-quantum hybrid for durable instrument signatures.
- The policy-to-signature binding. A LICK signature attests that the
  operation was evaluated against a specific policy version.
- The liquidity instrument engine. `ULLLiquidityEngine`, `GyroRebalancer`,
  `DynamicLiquidityPoolService`, `LiquidityService`.
- The UETR search authority. Production reconciliations route through
  LICK's UETR search to cross-check signature coverage.

LICK **is not**:

- A wallet. Assets are held by KoreVault.
- An identity provider. KoreID issues credentials; LICK consumes them.
- A compliance engine. LICK binds the output of the compliance engine to
  a signature; it does not itself decide compliance.

## 3. Architecture

```
  caller ─▶ ┌────────────────────────────────┐
            │          LICK.Module           │
            │                                │
            │  LICKService                    │
            │  LICKGrpcService (gRPC)         │
            │  LICKUetrSearchService          │
            │  EnhancedQuantumComplianceEngine│
            │  ULLLiquidityEngine             │
            │  DynamicLiquidityPoolService    │
            │  GyroRebalancer                 │
            │  LiquidityService               │
            │  ULLAggregationOperators        │
            └────────┬───────────┬────────────┘
                     │           │
                     ▼           ▼
                Azure Key     Fabric.Data
                Vault (HSM)  (PostgreSQL)
```

Related artefacts:

- `LICKCLI/` — operator CLI wrapping the API surface.
- `KoreNet.Tools.LickSigner/` — embeddable signer used by CI/CD for
  artefact signing.
- `LICKSovereign.Module/` — sovereign-grade variant with jurisdictional
  controls.

## 4. Key Concepts

**LICK Key.** A FIPS 140-3-backed RSA-4096 key held in Azure Key Vault
HSM, scoped by `(vault_id, key_name)`. Multiple LICK keys may be active
per vault; they rotate on schedule and on compromise.

**LICK Signature.** `{ key_id, policy_version, payload_hash, sig }` —
binds an operation to the exact policy that authorised it. Verifiable
without LICK itself.

**Policy Version.** An immutable, hash-identified snapshot of the
Common.Fabric.Compliance rules used at the moment of signing.

**ULL — Ultra Liquidity Layer.** The cross-rail, cross-asset liquidity
abstraction LICK exposes to upstream orchestration. Composed of the
liquidity engine, gyro rebalancer, and aggregation operators.

**Gyro Rebalancer.** Closed-loop rebalancer that keeps per-rail liquidity
within target bands.

**Quantum Compliance Engine.** The evaluator that, given an operation and
a policy version, returns a signed compliance verdict consumed by LICK's
signer.

## 5. Public Interfaces

### 5.1 gRPC (`lick.proto`)

- `Sign`, `Verify`, `RotateKey`, `PolicySnapshot`, `UetrSearch`.
- `ProvisionLiquidity`, `Rebalance`, `QueryPool`.

### 5.2 REST (via KoreNet.API)

- `POST /api/lick/sign`
- `POST /api/lick/verify`
- `GET /api/lick/policy/current`
- `GET /api/lick/uetr/{uetr}`

### 5.3 CLI (LICKCLI)

`lick sign`, `lick verify`, `lick rotate`, `lick liquidity query`,
`lick rebalance`.

## 6. Security & Compliance

- Private keys are generated, stored, and used exclusively inside Azure
  Key Vault HSM. The module never sees private key material.
- Every signing request is authorised by a KoreID JWT plus the signer
  certificate quorum configured for the target vault.
- Every signing request is audited to Fabric.Data and anchored on
  KoreChain.
- Post-quantum hybrid signatures (ECDSA + Dilithium3-SHA3) are available
  for durable instruments.

## 7. Data & Persistence

Key metadata (not material) in PostgreSQL. Signing events in an
append-only log with per-key merkle roots. Policy snapshots addressed by
hash and stored immutably.

## 8. Operations

- **Deployment.** AKS workload; HSM-backed pods require the appropriate
  Key Vault access policy assigned via Workload Identity.
- **Observability.** Sign rate, verify rate, key rotation lag, HSM error
  rate.
- **Disaster recovery.** Key material never leaves HSM; recovery uses
  HSM-native replication.

## 9. Integration Points

- **Upstream.** KoreNet.API, KoreOrchestrator.Module, PayLockX,
  KoreVault.Module, KoreSettlement.Module, KoreBridge.Module.
- **Downstream.** Azure Key Vault HSM, Fabric.Data, KoreChain.

## 10. References

- `LICK.Module/Services/`
- `LICK.Module/Protos/lick.proto`
- `LICKSovereign.Module/`
- `LICKCLI/`
- `KoreNet.Tools.LickSigner/`
