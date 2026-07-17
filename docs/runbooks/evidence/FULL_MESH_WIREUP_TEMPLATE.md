# Full Mesh Wire-Up — RB-MASTER-SOVEREIGN-FULL-STACK-V1

> Template. Outputs: topology, liveness, MTLS attestation. correlationId required.

| correlationId | `RB-MSF-V1-{uuid}` | mode | `shadowMode` |
|---|---|---|---|

## Components
| Component | State | Output artifact |
|---|---|---|
| PeerGraph | | topology graph (nodes/edges) |
| GossipProtocol | | convergence + round count |
| MTLSHandshake | | MTLS attestation record |
| MeshTelemetry | | per-edge latency/loss |
| RouteTable | | corridor → next-hop dump |
| IngressThrottle | | throttle posture / backpressure |

## Topology
```
{ "nodes": [], "edges": [], "capturedAt": "ISO8601" }
```

## Liveness matrix
| Peer A | Peer B | RTT ms | Loss % | Up |
|---|---|---|---|---|

## MTLS attestation
| Peer | Cert thumbprint | Issuer | Valid from/to | Verified |
|---|---|---|---|---|

**Mesh posture:** `{CONVERGED | PARTITIONED | FAIL-CLOSED}`
