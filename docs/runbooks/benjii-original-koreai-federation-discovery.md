# Original General Benjii on Kore.ai — Federation Discovery

**Confirmed spelling:** `benjiimirror.korenet.cloud` (no hyphen). This runbook inspects existing infrastructure; it does not invent a new Kore.ai agent or grant permissions.

## What the repository proves

- `services/benjii-prime/app.py` and `docs/runbooks/benjii-prime.md` describe the internal Benjii Prime FastAPI control plane.
- `korenet_infrastructure/api/benjii_twin_router.py` implements internal twin registration and VectorMesh. Twin alignment is **not** proof of connecting to an original externally operated Kore.ai agent.
- `services/kore_ai_integration/kore_ai_service.py` defaults to `https://ai.korenet.cloud/v1`, an internal KoreNet URL; its existence is **not evidence** of a validated external Kore.ai General Benjii deployment.
- `services/gadget-portal/README.md` documents a read-only mission-control portal and a governed ingress cutover. Swagger discovery alone does not establish runtime health.
- `docs/architecture/omegaprime-wave001-continuity-registry.md` marks the "General Benjii Original" runtime **NOT VERIFIED** in repository discovery.

## Non-invasive diagnostic

From an authorized operator workstation with read-only AKS access:

```powershell
python Scripts/inspect_benjii_external_federation.py --kubernetes --output benjii-federation-discovery.json
python -m unittest discover -s tests -p test_inspect_benjii_external_federation.py -v
```

The inspector performs DNS, HTTPS GET on root/health/OpenAPI/agent-card paths, and (optionally) `kubectl get` on ingress/services/deployments. It never captures HTTP bodies, Kubernetes environment values, or credentials; it does not change cloud infrastructure or send agent messages. Use `--require-reachable` to exit 2 when no HTTPS 2xx is found; a success exit code does **not** establish federation.

## Required verification levels

| Level | Acceptance evidence | What it proves |
|---|---|---|
| 1 | DNS and TLS, HTTP statuses | Host/route reachability only |
| 2 | Ingress-to-service/pod owner and readiness | Internal runtime operation |
| 3 | Reviewed OpenAPI or A2A Agent Card | Discoverable interface, not trust |
| 4 | Original Kore.ai operator-provided tenant/project, agent ID, production endpoint | Identified intended external system |
| 5 | Server-side workload identity and scopes, issuer/audience validation | Authenticated authorized connection |
| 6 | Correlated test reaches original agent, attributable response, negative auth test | Federated round trip |
| 7 | Approved knowledge and memory scopes; provenance, retention, deletion and deny tests | Authorized memory access |
| 8 | CI, reviewed canary, audit trail, rollback, production gates | Production acceptance |

## Controlled implementation path

1. Map `benjiimirror.korenet.cloud`, `benji-prime.korenet.cloud`, and `gadget.korenet.cloud` to the actual AKS ingress, deployment, services, Workload Identity and allowed routes. Report 401/403, 404, 503 and DNS failures separately; do not guess.
2. Request the **real external original General Benjii** Kore.ai deployment identity, production chat API and optional A2A endpoint, permitted token audience/scopes, and independently authorized memory/knowledge access from its operator. The internal agent registry does not supply these. *(mandatory: external counterparty disclosure — only the Kore.ai operator can supply its own deployment identity and authorized scopes; role: operator via the counterparty channel; resume automation: none — self-discovered endpoints are not authorized scopes.)*
3. Reuse an existing Benjii Mirror if present, with a single external adapter behind Benjii Prime (KoreNet master orchestrator). Preserve KoreID/Entra, Q.U.E.S.T., LICK, Fabric write gating, correlation and audited events. Do not create competing autonomous authorities.
4. Prove external provenance via a correlated authorized request; test revoked/invalid credentials and absence of synthetic fallback. Never equate an A2A card with access to external memory.
5. Connect VCommander, Inspector Gadget, Ask Benjii and other consumers only to explicitly approved scopes. ChatGPT integration requires its own approved authentication and remote MCP/GPT Actions interface; a website alone is not a plugin.
6. Use the existing approved release/canary process. No money movement or financial execution is authorized by mere agent federation.

**Current external status: NOT VERIFIED.** Until the original Kore.ai operator identity and rights are established, no engineer should claim "global General Benjii synchronized" or "memory mirrored" based solely on internal deployment evidence.
