# Quantum Handshake — Hybrid PQ Deployment Evidence

**Date:** 2026-12-20 UTC
**Image:** `korenetsacr.azurecr.io/quantumhandshake:20261219-pq4`
**Deployments:** `default/korenet-quantumhandshake`, `default/quantum-handshake`, `default/quantumhandshake` — all rolled out, consolidated onto one lineage (previously three divergent image names).

## What was implemented

1. **API surface** — the service previously had no transport at all (`override attestations only`); added `POST /handshake/initiate`, `POST /handshake/{id}/validate`, `POST /handshake/{id}/exchange`, `GET /handshake/{id}`.
2. **Hybrid post-quantum crypto** — real ML-DSA-87 (FIPS 204) peer signatures + ML-KEM-1024 (FIPS 203) key establishment alongside ECDSA/ECDH-P521. Hybrid secret = `SHA512(ECDH || ML-KEM)` — a break of either primitive alone recovers nothing. .NET 10 PQC APIs on OpenSSL 3.5 (alpine3.22 runtime; glibc SDK retained for protoc codegen).
3. **Fail-closed peer attestation** — Production rejects handshakes without peer keys; loopback requires explicit `AllowLoopback` on the request plus `QH_ALLOW_LOOPBACK=true` env. Nothing ambient re-enables self-attestation.
4. **Durable sessions** — JSONL journal on RWX PVC `quantum-handshake-state` (azurefile-csi), shared across replicas, restart-surviving.

## Live verification (2026-12-20 ~05:34 UTC, port-forward to running pod)

| Step | Result |
|---|---|
| Initiate with real peer keys | `attested=True`, algorithm `ECDSA-P521+ML-DSA-87` |
| Validate — challenge signed with peer ML-DSA-87 + ECDSA keys | `validated=True` |
| Exchange — peer ECDH-P521 pubkey + ML-KEM-1024 ciphertext | `ECDH-P521+ML-KEM-1024-SHA512-KDF`, strength 512, `hybrid=True` |
| Negative: no peer key | rejected: "peer attestation required" |
| Negative: loopback flag without env allowance | rejected |
| Session journal | `/var/lib/qh/qh-sessions.jsonl` on PVC, records present |

## Honest notes

- Hybrid means *both* legs must be broken; classical-only fallback (`Hybrid=false`) is reported honestly in responses when a peer omits KEM.
- The shared secret returned by `/exchange` is the raw KDF output — key lifecycle (rotation, HKDF expansion into traffic keys) is a consumer responsibility.
- Pre-existing upstream debt unrelated to this change: conflict markers committed in `tests/runbooks/test_ingress_nginx_atomic_rollout.py`, `RB-INGRESS-NGINX-ATOMIC-ROLLOUT-001.yaml` (+3 more files) — semantic content needing owner review, not blocking.
