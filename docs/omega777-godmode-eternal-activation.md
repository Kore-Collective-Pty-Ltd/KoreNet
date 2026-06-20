# Omega777 + GODMODE + Eternal — activation guide

Canonical registry: `config/fleet/omega777-godmode-eternal-stack.yaml`

## 1. Environment (all tiers)

Copy from:
- Repo root `.env.example` (full stack)
- `korenet-omega777/.env.example` (Omega777 service only)

**Minimum production keys:**

| Variable | Purpose |
|---|---|
| `SOVEREIGN_STACK_MODE` | `ETERNAL_GODMODE` |
| `OMEGA777_ENABLED` | Enable Omega777 layer |
| `OMEGA_ULTRA_ENABLED` | PNR-armed ultra gate |
| `SUPREME_SATOSHI_ENABLED` | BTC treasury anchor tier |
| `ETERNAL_LIFE_ENABLED` | Immutable LIFE chain tier |
| `KORE_LICK_HMAC_KEY` | LICK sealing (Key Vault / `korenet-secrets`) |
| `PNR_PREFLIGHT_URL` | Runbook + bridge preflight |
| `LIFE_BRIDGE_INTEGRATION_MODE` | Set `live` for Omega777?LifeBridge HTTP |
| `LIFE_BRIDGE_URL` | `https://api.korenet.cloud/api/v1/LifeBridge` |
| `KORENET_GODMODE_TOGGLE` | `ON` for GODMODE supervisor |
| `KORENET_SOVEREIGN_AUTHORITY` | `ASSERTED` for supervisor gate |

Enable live HTTP probes on stack health:

```bash
export SOVEREIGN_STACK_LIVE_PROBES=true
```

Strict config validation on LifeBridge `/sovereign/validate`:

```bash
export SOVEREIGN_VALIDATE_CONFIG=true
```

## 2. Deploy

```powershell
# Omega777 + LifeBridge live env
kubectl apply -f korenet-omega777/deploy/k8s-omega777.yaml

# KoreNet.API sovereign flags + PNR + LifeBridge
kubectl apply -f k8s/korenet-api-configmap.yaml

# Helm (includes matching env block in values.yaml)
helm upgrade korenet-api Infrastructure/helm/KoreNet-umbrella/charts/korenet-api
```

## 3. Validate (operator script)

```powershell
.\Scripts\configure-omega777-godmode-eternal-stack.ps1 -StrictConfig
.\Scripts\configure-omega777-godmode-eternal-stack.ps1 -RunOrchestration -Repeat 5
```

## 4. HTTP activation

After deploy of sovereign routes on KoreNet.API:

```powershell
$login = Invoke-RestMethod -Method POST `
  -Uri "https://api.korenet.cloud/api/v1/auth/login" `
  -ContentType "application/json" `
  -Body '{"username":"admin","password":"<password>"}'

Invoke-RestMethod -Method POST `
  -Uri "https://api.korenet.cloud/api/v1/LifeBridge/sovereign/orchestrate" `
  -Headers @{ Authorization = "Bearer $($login.access_token)" } `
  -ContentType "application/json" `
  -Body '{"correlationId":"OMEGA-GODMODE-ETERNAL-001","repeat":5}'
```

Probe endpoints (from registry):

| Layer | URL |
|---|---|
| Omega777 | `https://omega777.korenet.cloud/health` |
| GODMODE | `https://api.korenet.cloud/api/v1/godmode/health` |
| LifeBridge | `https://api.korenet.cloud/api/v1/LifeBridge/health` |
| Sovereign stack | `https://api.korenet.cloud/api/v1/sovereign/stack/health` |

## 5. GODMODE supervisor (batch / Job)

Required env for `godmode_supervisor.py` (see `.env.example`):

- `LICK_HMAC_KEY`
- `KORENET_SOVEREIGN_AUTHORITY=ASSERTED`
- `KORENET_GODMODE_TOGGLE=ON`
- `KORENET_MTLS_CLIENT_FINGERPRINT` + allow-list
- `KORENET_JWT_SUPERADMIN_SUBJECT` + allow-list
- `KORENET_QUANTUM_HANDSHAKE_NONCE` (?32 chars, rotate per deploy)

Run via existing scripts: `Scripts/execute_godmode_autonomous_orchestrator.py`

## 6. LifeBridge corridor secrets (production)

Still required for live transfers (see `docs/life-bridge.md`):

- `LIFE_BRIDGE_ORACLE_SIGNERS`
- Ethereum RPC / relayer keys
- `EXCHANGE_LIQUIDITY_URL` + Kraken creds (VALE_EXCHANGE lane)
