# OMEGA777 Workstream E: General Benjii external federation

**Date:** 2026-11-22 (SAST). **Method:** read-only. Repository inspection and public HTTPS GET probes from the Devin VM with `Scripts/inspect_benjii_external_federation.py` (raw output: `docs/omegafinal/evidence/general-benjii-federation-probe-2026-11-22.json`). AKS was **not** read this time: the password sign-in for `bryan@korenet.cloud` now requires MFA (AADSTS50076), so the 2026-11-03 AKS findings in `SUPERNODE-DISCOVERY-2026-11-03.md` §9 are the latest cluster evidence. Nothing was changed in Azure, and no agent messages or payments were sent.

## Verdict

**The original external General Benjii is NOT VERIFIED (level 0 of 8).** No existing node, SuperNode, gateway, agent or bridge has a connection to it. Every route found ends inside KoreNet's own estate. The external adapter's enrollment record and activation gate are now in place and refuse activation.

## Routes examined (§5.2)

| Route | Host | Observed 2026-11-22 | Classification |
|---|---|---|---|
| Benjii Prime | `benjii-prime.korenet.cloud`, `benjiiprime.korenet.cloud` | `/health` 200, service `benjii-prime`; no OpenAPI or agent card (404) | Internal orchestrator |
| Benjii Mirror | `benjiimirror.korenet.cloud` | `/health` 200 with the **same service and authority ID** as Benjii Prime | Ingress alias of Benjii Prime (#8216); mirrors nothing external |
| Directive name | `benji-prime.korenet.cloud` | 400 everywhere, matches the wildcard control | Unclaimed |
| Inspector Gadget | `gadget.korenet.cloud` | `/health` 200; `/openapi.json` and agent card return the portal's `text/html` SPA fallback | Internal; no real discovery document |
| KoreAI integration module | `koreai-integration.korenet.cloud` | `/health` 200 (`KoreAIIntegration` 7.7.7); in-cluster `KOREAI_ENDPOINT` is `http://koreai-integration.korenet.svc:80` (2026-11-03 AKS read) | Internal |
| Python kore.ai service default | `ai.korenet.cloud` | 400 everywhere, matches the wildcard control | Unclaimed KoreNet name |
| Twin router | `korenet_infrastructure/api/benjii_twin_router.py` | repository only | Internal twin/VectorMesh |
| Other Benjii names | `generalbenjii`, `general-benjii`, `askbenjii`, `vcommander` | 400 everywhere, matches the wildcard control | Unclaimed |

No repository artifact names an external Kore.ai tenant, agent ID or endpoint.

## What this workstream adds

- `config/federation/general-benjii-external-enrollment.v1.yaml`: the single enrollment record for the external system (all §5.4 fields, levels 1–8, routes examined, blockers).
- `Scripts/general_benjii_federation_adapter.py`: fail-closed validator and activation gate (rules in the runbook).
- Inspector: wildcard control host, SPA-fallback detection, and the real Benjii Prime / KoreAI hosts.
- Registry: Benjii Mirror corrected from UNCLAIMED to LIVE_HTTP (alias); the external node links the enrollment record.

## Blocked, and on whom

| Owner | Needed |
|---|---|
| Bryan (owner) / original General Benjii operator | Operator identity, Kore.ai tenant/project, agent ID, production endpoint (level 4) |
| Original operator | Protocol, OAuth issuer/audience/scopes for a KoreNet workload identity (level 5) |
| Original operator | Memory/knowledge grant with retention and deletion terms (level 7) |
| Bryan (owner) | Approval reference to activate once level 6 is evidenced |
| Bryan (owner) | Fresh AKS read needs an interactive (MFA / device-code) sign-in |

## Follow-ups outside this workstream

- `services/kore_ai_integration/kore_ai_service.py` defaults `KORE_AI_API_URL` to the unclaimed `ai.korenet.cloud/v1`, so it always falls back to its degraded response unless the env var is set.
- Inspector Gadget answers `/openapi.json` and `/.well-known/agent-card.json` with HTML 200; returning 404 would stop scanners treating it as a discovery document.
