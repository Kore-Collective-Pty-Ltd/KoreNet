# Hyperledger Fabric + Post-Quantum Crypto + Entangled KoreID — Readiness Assessment

Status: **documented readiness**, not deployed evidence. This document records
the honest state per capability element; nothing below claims deployment that
does not exist.

## 1. Hyperledger Fabric network

| Element | State | Evidence |
|---|---|---|
| Peer/orderer/channel deployment | **No deployment evidence found** | No live Fabric peers, orderers or channels are provisioned in this estate; no helm chart or pipeline deploys a Fabric network |
| Chaincode | None deployed | — |
| Endorsement-policy enforcement | **Unverified** | No Fabric network exists against which an endorsement policy could be evaluated; `Common.Fabric` namespaces implement KoreNet-side financial-truth enforcement interfaces, not Hyperledger Fabric chaincode |
| Entra ID delegated-authority integration | **Unverified** | No delegated-authority path between Entra ID and a Fabric membership service has been exercised |

### What exists that is commonly mistaken for Fabric

- `Common.Fabric` / `KoreNet.Fabric` namespaces — KoreNet's own financial-truth
  enforcement and event-fabric code. **Not Hyperledger Fabric.** Naming overlap
  only; do not cite these as Fabric deployment evidence.

### Path to verified readiness (owner action required)

1. Provision a Fabric test network (peers, orderers, one channel) in the
   non-prod cluster — infrastructure task, not code.
2. Deploy the KoreNet chaincode shim and record the channel/peer inventory
   as evidence refs.
3. Exercise an endorsement-policy evaluation and record the policy + result.
4. Wire Entra ID → Fabric CA enrollment for delegated authority; record the
   enrollment artifact.

## 2. Post-quantum cryptography readiness

| Element | State | Evidence |
|---|---|---|
| PQ algorithm inventory | **Documented** | Estate uses classical primitives: HMAC-SHA256 (LICK, harmonic seals), ECDSA P-256 (seal signing, JWT RS256 fleet identity), SHA-256 commitments |
| PQ readiness gate | Partial | `EcdsaP256SealSigner` and `ISealSigner` abstract the signing primitive — a PQ signer (e.g. ML-DSA/Dilithium or SLH-DSA/SPHINCS+ when .NET lands support) can be introduced behind the same contract without touching seal consumers |
| Harvest-now-decrypt-later exposure | **Open** | Long-lived sealed evidence verified by ECDSA is vulnerable to retrospective forgery after cryptographically-relevant quantum computers exist; mitigation = hybrid sealing (classical + PQ signature over the same commitment) once a vetted PQ library is available |
| PQ library in dependency tree | **None** | No BouncyCastle-PQC / liboqs / System.Security.Cryptography PQ types are referenced; do not claim PQ protection exists |

### Migration posture (recommended, not enacted)

- Introduce `HybridSealSigner` (classical ECDSA + PQ) behind `ISealSigner` when
  a vetted FIPS-204/205 implementation ships in a supported dependency.
- Seal format already carries `Algorithm` and `Signatures` lists — the wire
  format does not need to change.

## 3. Entangled KoreID

| Element | State | Evidence |
|---|---|---|
| Entangled KoreID integration with Fabric | **Unverified** | KoreID exists as the estate's identity plane; no binding between KoreID credentials and a Fabric identity/MSP has been exercised — no Fabric network exists to bind to |

## 4. What may be claimed today

- Classical signing infrastructure is real and tested (HMAC-SHA256, ECDSA P-256).
- The signing contract is PQ-migration-ready by abstraction.
- KoreID exists and gates ingestion paths.

## 5. What must NOT be claimed

- Any live Hyperledger Fabric deployment, endorsement enforcement, or
  Fabric-MSP/Entra integration.
- Any post-quantum protection currently in force.
- Any exercised Entangled-KoreID ↔ Fabric binding.
