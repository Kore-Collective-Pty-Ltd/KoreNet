# ADR-0001 — Sovereign Crypto & Settlement Core (Phase-1 foundation)

- Status: Accepted
- Date: 2026-07-14
- Scope: Foundational primitives for the Top-50 blockchain / crypto / monetary roadmap

## Context

KoreNet needs 50 enhancements across custody, settlement, bridges,
interoperability, compliance and the monetary layer. Most of them share the
same low-level needs: a canonical signed operation envelope, crypto-agile
signing, hybrid (classical + PQC) verification, a uniform notion of finality,
and a machine-readable custody policy. Building these once, correctly and
fail-closed, unblocks the rest with minimal diff.

## Decision

Introduce `korenet_infrastructure/sovereign_crypto_core/` — pure-stdlib,
offline-testable, following the proven `treasury_clearing` conventions
(integer minor units, UETR via the single choke-point, no floats for money,
no mocks in production paths).

| Module | Enhancement | Responsibility |
|---|---|---|
| `envelope.py` | #46 | Canonical `OperationEnvelope` (UETR, idempotency key, correlationId, proof references, status enum, signature envelope); deterministic `signing_bytes()` |
| `crypto_agility.py` | #34 | `SigningProvider` abstraction; real `HmacSha256Provider`; `UnwiredProvider` fail-closed slots for HSM/PQC; `CryptoAgilityRegistry` single resolution point |
| `hybrid_signature.py` | #35 | Dual classical + post-quantum verification with per-tier `HybridPolicy` |
| `finality.py` | #39 | `FinalityRule`/`FinalityRegistry` — confirmation thresholds per rail/asset/corridor, fail-closed on unknown |
| `custody_policy.py` | #16 | Machine-readable custody rules → `CustodyDecision`; fail-closed default DENY; emergency halt |
| `errors.py` | — | Error taxonomy with `code` + routing `category` for Service Bus topics |

## Non-negotiables enforced

- **Fail-closed everywhere**: unwired crypto providers refuse to sign (never
  fabricate); unknown finality rules refuse to assume finality; unmatched
  custody rules deny.
- **No mocks in production runtime**: `HmacSha256Provider` is real stdlib
  cryptography; PQC/HSM slots are explicit placeholders that raise until wired.
- **UETR invariant** (36 uppercase alphanumeric, no hyphens) reused from the
  single `treasury_clearing.uetr` choke-point.
- **Deterministic signing bytes** so any language SDK (#45) reproduces the
  same digest — signatures/proofs are excluded from the signed payload.

## Consequences

- Downstream items build on these primitives instead of re-implementing:
  #2/#15 (signer/MPC), #9/#10 (bridge framework + message bus), #25 (DvP/PvP),
  #30 (compliance proofs), #8 (ZK gateway), #40 (reorg monitor), #42 (treasury
  movement hardening), #45 (SDKs).
- PQC rollout is phased: register hybrid policies per corridor, wire PQC
  providers, flip `require_post_quantum=True`, then retire classical — with no
  call-site changes.

## Tests

`tests/test_sovereign_crypto_core.py` — 22 tests, all passing
(`python -m pytest tests/test_sovereign_crypto_core.py -q`). black + isort clean.
