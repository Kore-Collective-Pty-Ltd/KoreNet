# LIFE Wave-2 Execution Brief (2026-12-13)

## State at handoff
Wave-1 live and stable: benjii-prime, korenet-prime, omegaprime, kalef (+workers)
self-report dual-plane. Planes: communication GREEN, registry GREEN, agents RED
(4/64 ~= 6%, threshold 80%). Commits 2403b39867 + 7d359062a1 on
devin/fix-umbrella-image-tags. Rollback artifact: docs/fleet/rollback-20261210/.

## Per-service playbook (proven in wave-1)
1. In service app.py: `import sys; sys.path.insert(0, ...) shared` then
   `from shared.agent_self_heartbeat import start_agent_self_heartbeat` and call
   `start_agent_self_heartbeat("<service>")` at startup (copy exact wiring from
   services/benjii-prime/app.py).
2. Dockerfile must COPY shared/ (see services/benjii-prime/Dockerfile); ensure
   azure-servicebus + azure-identity in requirements.txt.
3. k8s: KORE_LICK_HMAC_KEY secretKeyRef korenet-secrets + SERVICE_BUS_NAMESPACE_FQDN
   = korenet-servicebus.servicebus.windows.net. Live-patch deployment AND update
   manifest (do NOT blind kubectl apply - manifests drift).
4. RBAC: pod SA workload identity needs Azure Service Bus Data Sender on
   korenet-servicebus. CLI role assignment is broken - use az rest PUT (see
   session history) with roleDefinitionId .../roleDefinitions/69a216fc-b8fb-44d8-bc22-1f3c2cd27a39.
5. Build: az acr build --registry korenetsacr -t <svc>:life-wave2 -f services/<svc>/Dockerfile services
6. Digest-pin rollout: kubectl set image deployment/<svc> <container>=korenetsacr.azurecr.io/<svc>@sha256:...
   Record pre-image in rollback file FIRST.
7. Verify: snapshot livenessClass agent-reported + log line http ok bus ok.

## Candidate order
- arena (already has KORE_LICK_HMAC_KEY env in manifest)
- Python services already deployed in default ns; skip .NET (korenet-msteams is
  .NET/Helm - separate integration path, also carries roster sweep SPOF).
- Fleet inventory waveAssignments: config/fleet/service-adapter-profiles.option3.yaml

## Gotchas
- az/msal hangs: kill stale python/kubectl processes locking ~/.azure/msal_token_cache.bin
- kubectl context drifts: confirm akskoreneet before anything (NOT southafricanorth)
- fastapi container listens on 8000 internally, svc port 8080
- az acr manifest show needs fully-qualified name; use show-manifests for digests
