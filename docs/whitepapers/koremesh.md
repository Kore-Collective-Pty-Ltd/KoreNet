# KoreMesh — Quantum-Resistant Satellite Mesh Transport

**Module:** `KoreMesh.Module/` (with `GlobalMesh.Module/`, `SatelliteMesh.Module/`, `MessagingRail.Adapters.Module/`)
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

KoreMesh is the out-of-band, quantum-resistant transport layer of KoreNet.
It provides a mesh overlay — including satellite nodes — over which
KoreNet modules can exchange messages when the public internet is
unavailable, untrusted, or insufficient for a sovereign operation. KoreMesh
is the fallback path for settlement correspondence, the primary path for
critical governance traffic, and the carrier for the QuantumSatelliteMesh
service used by KoreGuard and Sentinel during high-stakes operations.

## 2. Scope & Positioning

KoreMesh **is**:

- A message transport with quantum-resistant framing.
- A mesh topology manager (peers, links, routes, health).
- The QuantumSatelliteMesh service — uplink/downlink over partner
  satellite constellations.
- A rail-agnostic adapter surface (`MessagingRail.Adapters.Module`).

KoreMesh **is not**:

- An internet replacement. It complements the AKS internal network; it
  does not attempt to replace it.
- A content layer. Message semantics are owned by the modules that send
  them (GBCC, Sentinel, LICK, etc.).

## 3. Architecture

```
   modules ─▶ gRPC ─▶ ┌──────────────────────────┐
                      │       KoreMesh.Module    │
                      │                          │
                      │  KoreMeshService          │
                      │  KoreMeshGrpcService      │
                      │  QuantumSatelliteService  │
                      └───────────┬──────────────┘
                                  │
              ┌───────────────────┼──────────────────┐
              ▼                   ▼                  ▼
        terrestrial mesh     satellite uplink   messaging-rail
        (peer-to-peer)       (partner constel)  adapters
```

## 4. Key Concepts

**Mesh Node.** A KoreNet peer (service, edge appliance, or satellite
ground segment) that participates in routing.

**Quantum Framing.** Framing that uses ML-KEM (Kyber) for key agreement
and AES-GCM for payload encryption; all control messages also carry a
Dilithium signature.

**QuantumSatelliteMesh.** The subset of KoreMesh that traverses a partner
satellite constellation. Used when terrestrial rails are degraded or when
jurisdictional routing requires out-of-band transport.

**Messaging Rail Adapter.** A pluggable transport (e.g., HTTPS over
terrestrial, QKD-backed L2, partner satellite) exposed as a uniform
adapter to upstream callers.

**Route Score.** Per-peer metric combining latency, jitter, loss, and
jurisdictional cost; used by the router to select paths.

## 5. Public Interfaces

### 5.1 gRPC (`koremesh.proto`, `quantum_satellite.proto`, `common_messages.proto`)

- `SendMessage`, `Subscribe`, `ListPeers`, `HealthOf`, `SubmitUplink`,
  `AckDownlink`.

### 5.2 REST

- `POST /api/mesh/send`
- `GET /api/mesh/peers`
- `GET /api/mesh/health`

## 6. Security & Compliance

- Every link is mutually authenticated with KoreID-issued certificates.
- Payloads are LICK-signed before transmission.
- Satellite uplinks carry a jurisdictional tag; routes that violate the
  tag are rejected.

## 7. Data & Persistence

Routing state and peer health in Redis (ephemeral) with PostgreSQL
archival of peer catalogues. Messages themselves are not persisted by
KoreMesh; persistence is the sender's responsibility.

## 8. Operations

- **Deployment.** AKS workload listening on port 8080 (see `Program.cs`
  `ConfigureKestrel`). Satellite gateways deployed as separate edge
  workloads.
- **Observability.** Per-peer RTT, loss, route score; uplink/downlink
  success rates.

## 9. Integration Points

- **Upstream.** GBCC.Module, Sentinel.Module, LICK.Module,
  KoreOrchestrator.Module, KoreGuard.Module.
- **Downstream.** Terrestrial peers, satellite partner APIs,
  `MessagingRail.Adapters.Module`.

## 10. References

- `KoreMesh.Module/Services/`
- `KoreMesh.Module/Protos/`
- `GlobalMesh.Module/`, `GlobalMesh.Dashboard/`
- `SatelliteMesh.Module/`
- `MessagingRail.Adapters.Module/`
