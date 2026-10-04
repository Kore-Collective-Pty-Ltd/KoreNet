# INFINITY SECURITY MODEL

**Spec §5, §15, §23, §27–§30, §68–§71, §76, §83.**

## Trust substrate — reused, never bypassed (§68)

QGM consumes the existing KSSCP substrate: `KsscpRegistries` (mandates, delegations,
country/kingdom boundaries, nodes, institutions), `KoreTrustAnchor` interrogation,
and fleet identity posture (mTLS/JWT/LICK per `AGENTS.md` uniform posture). No QGM
capability widens authority — credentials remain Key Vault / Workload Identity
references.

## Fail-closed surface

| Control | Behaviour |
|---|---|
| Passport access | no mandate / ineffective mandate / scope miss / jurisdiction miss / no trust relationship → DENY |
| Facet binding | duplicate facet value across KoreIDs → rejected (identity fork impossible) |
| Genesis | unknown genesisId on transformation → throw |
| Topology | edge endpoints must exist; cross-plane edge → rejected |
| Presence | heartbeat for unknown presence → REGISTERED, never ACTIVE |
| Observation | recorded append-only; cannot mutate history |
| Cognitive | classification clamped to PREDICTED/INFERRED; promotion requires evidence |
| Self-healing | bounded to re-observe / re-attest / refresh / route among authorised — no ledger writes, no authority invention |

## Sovereignty (§70–71)

KoreNation remains Fundamental Trust Anchor and Trusted Neutral Delegate. QGM
preserves national sovereignty, kingdom authority, institutional autonomy and
people's rights via explicit delegation, purpose limitation and data minimisation.
Jurisdiction mismatch on a mandate is a hard deny (tested).

## Privacy stack (§27–§30, §83)

`PIIFirewall` export gate + scoped HMAC aliases + proof-tuple-only edge projections.
ZK / confidential computing evaluated and deferred — documented decision, not a gap.

## Observation is not surveillance (§15, §71)

Policy-projected disclosure per observer class; evidence of every access recorded;
history immutable. The graph CAN connect data — that never grants permission.
