---
name: testing-portals
description: Test KoreNet portal services, Apex Elite control plane endpoints, and fleet registry configs. Use when verifying portal wiring, control plane API responses, toggle mutations, and fleet registry YAML parsing.
---

# Testing KoreNet Portals & Apex Elite Control Plane

## Overview
KoreNet has 37+ Python Flask portal services, all wired with the Apex Elite Master Control Plane via `register_apex_elite(app, portal_key)`.

The shared module at `services/shared/apex_elite_control_plane.py` exposes 56 REST endpoints under `/api/apex-elite/*` covering 30 control planes and 6 channels.

## Quick Local Test Server

```bash
cd ~/repos/KoreNet
cat > /tmp/apex_elite_test_server.py << 'EOF'
import sys
sys.path.insert(0, "services/shared")
from flask import Flask
from apex_elite_control_plane import register_apex_elite
app = Flask("apex-elite-test")
cp = register_apex_elite(app, "admin")
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=9091, debug=False)
EOF
python /tmp/apex_elite_test_server.py
```

If port 9091 is already in use: `fuser -k 9091/tcp` then retry.

## Key Endpoints

| Endpoint | Method | What it tests |
|----------|--------|--------------|
| `/api/apex-elite/master-dashboard` | GET | Full dashboard: 30 control planes, 6 channels, grade, version |
| `/api/apex-elite/control-planes` | GET | All 30 CPs + generated_at (31 keys total) |
| `/api/apex-elite/channels` | GET | 6 channels: teams_graph_2way, signalr, eventbus, event_grid, event_hub, fabric |
| `/api/apex-elite/payments` | GET | 13 payment types |
| `/api/apex-elite/payments/types/<type>` | POST | Toggle mutation (body: `{"enabled": false}`) |
| `/api/apex-elite/bonds` | GET | 7 bond types |
| `/api/apex-elite/cards` | GET | 8 card types + 3DS/contactless/fraud flags |
| `/api/apex-elite/teams-cards/request` | POST | Create 2-way Adaptive Card approval request |
| `/api/apex-elite/teams-cards/respond` | POST | Process approval response (YES/NO) |
| `/api/apex-elite/autonomy` | GET | 10 arming systems, kill-switch, PNR |
| `/api/apex-elite/autonomy/kill-switch` | POST | Toggle kill-switch (body: `{"armed": true}`) |
| `/api/apex-elite/autonomy/arm-all` | POST | Arm all 10 systems |
| `/api/apex-elite/operators` | GET | Operator registry (The Operator = OPERATOR) |
| `/api/apex-elite/orchestrators` | GET | 47+ orchestrators |
| `/api/apex-elite/orchestrators/arm-all` | POST | Arm all orchestrators |
| `/api/apex-elite/accounts` | GET | 19 account types (NOSTRO/VOSTRO/CORRESPONDENT/etc.) |
| `/api/apex-elite/tracking/uetr/<uetr>` | GET | UETR lookup — distinguishes local registry, canonical KoreNet API `found=false`, upstream error, and unavailable |
| `/api/apex-elite/tracking/uetr` | POST | Register UETR in the local control-plane registry (service-key gated) |
| `/api/apex-elite/toggles/<key>` | POST | General toggle — rejects unknown keys with structured error |

## Testing Approach

All testing is **shell-based** (curl + Python JSON validation). No GUI recording needed.

### Adversarial Test Pattern
Every test should verify:
1. **Correct counts** — exact number of items (13 payment types, not "some")
2. **State mutation** — toggle something, verify `previous` value + new state
3. **Unknown-key rejection** — POST with fake key, expect `{"toggled": false, "reason": "unknown_*"}` not HTTP 500
4. **Named items present** — check specific items exist (e.g. `NOSTRO` in account_types, `bryan@korenet.cloud` in operators)

### Response Field Gotchas
- Channels endpoint wraps data in `{"channels": {...}, "total": N, "configured": N}`
- Autonomy arming systems are in `arm_states` dict (not `arming_systems`), with `total_systems` count field
- `arm-all` / `hydrate-all` / orchestrators `arm-all` return `{"armed_all": true, "systems|targets|orchestrators": {...}}` (not `armed_count`)
- Cards fraud flag is `fraud_engine_enabled` (not `fraud_detection_enabled`)
- SignalR channel key might be `signalr` (not `signalr_realtime`) in channel summary

### Fleet Registry Validation
```bash
python3 -c "
import yaml
with open('config/fleet/portal-ecosystem-registry.yaml') as f:
    d = yaml.safe_load(f)
print('Version:', d['version'])  # Should be 3.0.0
print('Control planes:', len(d['apexEliteControlPlanes']))  # Should be 31
print('Endpoints:', len(d['apexEliteEndpoints']))  # Should be 41
print('Channels:', len(d['apexEliteChannels']))  # Should be 6
"
```

### Portal Wiring Check
```bash
grep -rl 'register_apex_elite\|apex_elite_control_plane' services/ | grep app.py | wc -l
# Should be >= 37
```

## Devin Secrets Needed
- None for local testing — Flask server runs without auth
- For AKS deployment testing: `az login --use-device-code`

## Frontend Portals (Card Pairing & Cards Portal)

### Deployed Portals
- **card-pairing-portal** at `cardpairing.korenet.cloud` — standalone vault creation + card pairing
- **cards-portal** at `cards.korenet.cloud` — full portal with Card Pairing, Issue Card, Virtual Cards, Management tabs

Both are React/Vite apps served by nginx with an API proxy to `api.korenet.cloud`.

### Build & Deploy Workflow
1. Portal source: `portals/card-pairing-portal/` and `portals/cards-portal/`
2. Build: `npx vite build` in each portal directory
3. Docker build: `docker build -t korenetsacr.azurecr.io/<portal-name>:<version> .`
4. Push: `docker push korenetsacr.azurecr.io/<portal-name>:<version>`
5. Deploy: `kubectl set image deployment/<portal-name> <portal-name>=korenetsacr.azurecr.io/<portal-name>:<version> -n korenet`

### Azure Authentication
- Preferred: `az login --use-device-code`
- ACR: `az acr login --name korenetsacr`
- AKS: `az aks get-credentials --resource-group korenetprod --name akskoreneet`

## Cluster Details
- AKS cluster: `akskoreneet` in `korenetprod` resource group (East US)
- Namespace: `korenet`
- ACR: `korenetsacr.azurecr.io`
- TLS: `wildcardcloudcert` (*.korenet.cloud) from Azure Key Vault
