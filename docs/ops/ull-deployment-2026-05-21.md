# ULL deployment recovery (2026-05-21)

## Symptom

- `GET /api/v1/universal-ledger/blockchain-bridge/health` ? 200 (`ull.korenet.svc:80` configured)
- `GET /api/v1/universal-ledger/blockchain-bridge/readiness` ? 503 (`connection refused` to ULL)

## Root cause

1. **`default/ull` and `default/korenet-ull` at `replicas: 0`** — ClusterIP `ull` existed but no endpoints.
2. **Bad image** — Live deployment used `korenetsacr.azurecr.io/korenet/ull:latest` (not in ACR).
3. **Missing runtime config** — Stripped env/volume mounts (Service Bus, Sentinel config at `/app/config`).

Health probe path `/health/ready` in `appsettings` and `UniversalLedger:HealthPath` was already correct.

## Fix applied

```powershell
./scripts/ops/ensure-ull-deployment.ps1
```

- Scale `ull` to 1
- Image: `korenetsacr.azurecr.io/korenet-api:sovereign-global-20260521-v6`
- Env + volumes copied from `korenet-api`
- Probes: `/health/ready`, `/health/live` on port 8080

## Helm (idempotent)

Chart: `Infrastructure/helm/korenet-umbrella/charts/ull`

- `fullnameOverride: ull`
- Image `korenet-api:sovereign-global-20260521-v6`
- Readiness/liveness probes on `/health/ready` and `/health/live`
- ConfigMap mounts: `sentinel-escalation-files`, `krpt-config-files` at `/app/config/*`

Umbrella: `ull.enabled: true` in `Infrastructure/helm/KoreNet-umbrella/values.yaml`.

## Smoke (in-cluster)

```bash
curl -sf http://ull/health/ready          # expect 200
curl -sf http://korenet-api/api/v1/universal-ledger/blockchain-bridge/readiness  # expect 200
```

## Note on "dok"

If the operator meant **docker**: the fix reuses the **korenet-api** image (no separate `korenet/ull` container build). A dedicated ULL image can be added later; until then ULL is the API binary behind `ull.korenet.svc`.
