# Hyperledger Fabric + Post-Quantum Crypto + Entangled KoreID — Readiness Assessment

Status: **partially verified**. This document records the honest state per
capability element. As of 2026-12-26 a real Hyperledger Fabric test network is
deployed and exercised; production scope, PQ protection and Entra/KoreID
bindings remain open as marked.

## 1. Hyperledger Fabric network

| Element | State | Evidence |
|---|---|---|
| Peer/orderer/channel deployment | **Deployed + verified (test network)** | Namespace `fabric-test`, deployment `fabric-net`: raft orderer (channel-participation API) + Org1 peer + cli, TLS end-to-end, channel `omegachannel` — manifests in `Infrastructure/fabric-network/` |
| Chaincode | **Deployed + exercised** | Go KV chaincode (`put`/`get`) as chaincode-as-a-service; lifecycle approve+commit VALID; endorsed `put omega=live-7777` committed in block 4 and `get omega` returned `live-7777` from the ledger (2026-12-26) |
| Endorsement-policy enforcement | **Exercised** | LifecycleEndorsement (`MAJORITY Endorsement` / OU=peer) enforced — verified negatively during bring-up (admin-identity endorsement correctly rejected with ENDORSEMENT_POLICY_FAILURE) and positively (peer-identity endorsement committed VALID) |
| Entra ID delegated-authority integration | **Unverified** | No delegated-authority path between Entra ID and a Fabric membership service has been exercised |

### Scope honesty for the test network

This is a single-pod reference/test network, not a production Fabric deployment.
State is PVC-backed (Azure Disk) and verified restart-proof — crypto, both
ledgers, etcdraft WAL and chaincode survive pod deletion, raft re-elects and
writes commit post-restart (2026-12-26) — but it remains one orderer, one peer,
one org. Production claims would require multi-org, HA ordering, and dedicated
node placement. A `docanchor` chaincode (KoreNet document anchoring, KoreChain
`DocumentSetAnchored` semantics) is deployed and exercised: immutable records,
idempotency enforced, events emitted. A REST gateway (`fabgw`, peer gateway
API) exposes `POST /anchor` / `GET /verify/{docId}` returning real commit
receipts (txId + blockNumber) — verified at block 10. Omega-side
`FabricAnchorSubmitter` implements `IChainAnchorSubmitter` against this rail
(fail-closed null on any transport/endorsement failure).

**ACTIVATED 2026-12-26** — `Omega:AnchorRail=fabric` is set on the
`korenet-omegaengine` deployment. End-to-end verified: a Treasury cascade
loop completed cascade → seal → anchor with outcome `COMPLETE_ANCHORED`;
the seal commitment `f0687a92…` is byte-identical to the sha256 anchored on
the Fabric ledger under `omega-fabric-rail-activation-003`, and the Fabric
txId `82209099…` matches the loop-reported anchorTxHash (block 11). A
counterfactual check confirmed fail-closed honesty: an event whose anchor
submission failed (`…-002`, gateway down at the time) has NO anchor record
on the ledger — matching its UNANCHORED report exactly. Note: in-cluster
pod-to-pod traffic to the gateway passed without treaty registration; the
`NO_ACTIVE_TREATY`/`SOVEREIGN_HEADERS_REQUIRED` responses observed earlier
appeared only on the kubectl port-forward path, not on pod-to-pod traffic.

### What exists that is commonly mistaken for Fabric

- `Common.Fabric` / `KoreNet.Fabric` namespaces — KoreNet's own financial-truth
  enforcement and event-fabric code. **Not Hyperledger Fabric.** Naming overlap
  only; do not cite these as Fabric deployment evidence.

### Path to verified readiness (owner action required)

1. ~~Provision a Fabric test network~~ **DONE** — see table above and
   `Infrastructure/fabric-network/`.
2. ~~Deploy chaincode~~ **DONE** — KV reference chaincode plus the KoreNet
   `docanchor` chaincode (document anchoring) committed and exercised.
3. ~~Exercise an endorsement-policy evaluation~~ **DONE** — enforced and
   evidenced during bring-up.
4. Wire Entra ID → Fabric CA enrollment for delegated authority; record the
   enrollment artifact. **OPEN** — owner action.
5. Harden toward production: ~~PVC-backed ledgers~~ **DONE** (restart-verified);
   multi-org and HA ordering **OPEN**.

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

- Any *production-grade* Hyperledger Fabric deployment (the verified network
  is a single-pod test network). Entra/Fabric-MSP integration remains unverified.
- Any post-quantum protection currently in force.
- Any exercised Entangled-KoreID ↔ Fabric binding.
