# Azure Cache for Redis ù credential repair (WRONGPASS)

**correlationId:** `SOV-MS-FULL-SOVEREIGN-20260521`  
**Symptom:** `orchestrate-all` returns 502; API logs show `WRONGPASS invalid username-password pair` against `korenet-redis.redis.cache.windows.net:6380` from `korenet-korenet-api-*` pods.

---

## What this is (and is not)

| Credential class | Examples | This runbook? |
|------------------|----------|---------------|
| **Azure Cache for Redis** | Access key / connection string for `korenet-redis.redis.cache.windows.net` | **YES** |
| Morgan Stanley banking / portal | `SOVEREIGN-SOV-MSNYUS33-*`, `MSNYUS33-PORTAL-LOGIN-*`, treasury API secrets | **NO** |
| LICK HMAC | `KORE-LICK-HMAC-KEY` | **NO** (separate blocker: tenant provision 401) |
| JWT superadmin | `KORENET-JWT-SECRET`, generated bearer | **NO** |

ùRepair the credentialsù in the Morgan Stanley full sovereign context means **sync the Redis cache access key** into Key Vault and Kubernetes, then restart **`korenet-api`** so `ConnectionStrings__Redis` matches the live Azure key.

---

## Architecture (secret flow)

```mermaid
flowchart LR
  ACR[Azure Redis korenet-redis] -->|primaryKey| KV[koreconfigsa / Redis-ConnectionString]
  KV -->|CSI or manual sync| K8S1[k8s Secret koreconfigsa]
  KV --> K8S2[k8s Secret korenet-secrets]
  KV --> K8S3[k8s Secret korenet-api-secrets]
  K8S1 --> POD[korenet-api pod env]
  K8S2 --> POD
  HELM[Helm inline env override] --> POD
```

**Runtime precedence (`KoreNet.API/Program.cs`):**

1. `ConnectionStrings__Redis` (highest ù .NET `GetConnectionString("Redis")`)
2. `Redis__ConnectionString`
3. `REDIS_CONNECTION_STRING`

Production `korenet-api` (namespace `default`) has been observed with **inline** `ConnectionStrings__Redis` / `Redis__ConnectionString` on the Deployment, while `REDIS_CONNECTION_STRING` uses `secretKeyRef` ? `korenet-secrets`. After a key rotation, inline values stay stale until patched or replaced with `secretKeyRef`.

---

## Canonical names

| Layer | Name | Notes |
|-------|------|--------|
| Azure resource | `korenet-redis` | RG `korenetprod`, host `korenet-redis.redis.cache.windows.net:6380` SSL |
| Key Vault | `koreconfigsa` | Secret **`Redis-ConnectionString`** |
| K8s Secret (synced) | `koreconfigsa` | Key **`REDIS_CONNECTION_STRING`** |
| K8s Secret (legacy chart) | `korenet-secrets` | Key **`REDIS_CONNECTION_STRING`** (also `redis-connection-string` in some charts) |
| K8s Secret (CSI doc) | `korenet-api-secrets` | Key **`REDIS_CONNECTION_STRING`** (namespace `korenet` in manifest) |
| Pod env vars | `ConnectionStrings__Redis`, `Redis__ConnectionString`, `REDIS_CONNECTION_STRING` | All must agree after repair |
| Helm reference | `Infrastructure/helm/KoreNet-umbrella/charts/korenet-api/values.yaml` | Intended: `secretKeyRef` ? `koreconfigsa` / `REDIS_CONNECTION_STRING` |
| Manifest doc | `k8s/korenet-api-secrets.yaml` | AKV object `Redis-ConnectionString` ? alias `REDIS_CONNECTION_STRING` |

**Connection string format (no secrets in tickets):**

```text
korenet-redis.redis.cache.windows.net:6380,password=<PRIMARY_KEY>,ssl=True,abortConnect=False,connectTimeout=15000,syncTimeout=15000,asyncTimeout=15000,connectRetry=5,keepAlive=30
```

---

## Repair procedure (PowerShell)

Operator session: `az login`, `kubectl` context **`akskoreneet`**, namespace **`default`** for production API.

```powershell
$CorrelationId = 'SOV-MS-FULL-SOVEREIGN-20260521'
$ResourceGroup   = 'korenetprod'
$RedisName       = 'korenet-redis'
$VaultName       = 'koreconfigsa'
$KvSecretName    = 'Redis-ConnectionString'
$Namespace       = 'default'
$Deployment      = 'korenet-api'

# 1) Current Azure primary key (do not echo)
$primaryKey = az redis list-keys --name $RedisName --resource-group $ResourceGroup --query primaryKey -o tsv
if (-not $primaryKey) { throw 'Failed to read Redis primary key' }

$redisConn = "korenet-redis.redis.cache.windows.net:6380,password=$primaryKey,ssl=True,abortConnect=False,connectTimeout=15000,syncTimeout=15000,asyncTimeout=15000,connectRetry=5,keepAlive=30"

# 2) Key Vault (source of truth for CSI)
az keyvault secret set --vault-name $VaultName --name $KvSecretName --value $redisConn | Out-Null
Write-Host "KV $VaultName/$KvSecretName updated (correlationId=$CorrelationId)"

# 3) Kubernetes secrets ù patch REDIS_CONNECTION_STRING without printing value
kubectl create secret generic koreconfigsa `
  --from-literal=REDIS_CONNECTION_STRING=$redisConn `
  -n $Namespace --dry-run=client -o yaml |
  kubectl apply -f -

# If korenet-secrets exists and is used by the deployment:
$hasNet = kubectl get secret korenet-secrets -n $Namespace -o name 2>$null
if ($hasNet) {
  kubectl create secret generic korenet-secrets `
    --from-literal=REDIS_CONNECTION_STRING=$redisConn `
    -n $Namespace --dry-run=client -o yaml |
    kubectl apply -f -
}

# 4) Deployment env ù prefer secret refs over inline plaintext
kubectl set env deployment/$Deployment -n $Namespace `
  --from=secret/koreconfigsa `
  ConnectionStrings__Redis=REDIS_CONNECTION_STRING `
  Redis__ConnectionString=REDIS_CONNECTION_STRING `
  REDIS_CONNECTION_STRING=REDIS_CONNECTION_STRING

# Duplicate API deployment if present
$dup = kubectl get deploy korenet-korenet-api -n $Namespace -o name 2>$null
if ($dup) {
  kubectl set env deployment/korenet-korenet-api -n $Namespace `
    --from=secret/koreconfigsa `
    ConnectionStrings__Redis=REDIS_CONNECTION_STRING `
    Redis__ConnectionString=REDIS_CONNECTION_STRING `
    REDIS_CONNECTION_STRING=REDIS_CONNECTION_STRING
}

# 5) Rollout
kubectl rollout restart deployment/$Deployment -n $Namespace
kubectl rollout status deployment/$Deployment -n $Namespace --timeout=600s
if ($dup) {
  kubectl rollout restart deployment/korenet-korenet-api -n $Namespace
  kubectl rollout status deployment/korenet-korenet-api -n $Namespace --timeout=600s
}

Write-Host 'Redis credential sync complete. Verify pod env without logging secrets (see below).'
```

### Verify (no secret output)

```powershell
$primaryKey = az redis list-keys --name korenet-redis --resource-group korenetprod --query primaryKey -o tsv
$pod = kubectl get pods -n default -l app=korenet-api -o jsonpath='{.items[0].metadata.name}'
$envCs = kubectl exec -n default $pod -- printenv ConnectionStrings__Redis
$podPwd = if ($envCs -match 'password=([^,]+)') { $Matches[1] } else { $null }
@{ podPasswordMatchesAzure = ($podPwd -eq $primaryKey); podName = $pod } | ConvertTo-Json
```

Expect `podPasswordMatchesAzure: true`. Then re-run sovereign automation.

---

## Re-run after fix

```powershell
cd c:\Code\KoreNetFinal\KoreNet
$env:KORE_LICK_HMAC_KEY = (az keyvault secret show --vault-name koreconfigsa --name KORE-LICK-HMAC-KEY --query value -o tsv)
$env:KORENET_VERIFY_SSL = '0'
$env:KORENET_API_BASE = 'https://api.korenet.cloud'
python Scripts/run_morgan_stanley_full_sovereign.py --correlation-id SOV-MS-FULL-SOVEREIGN-20260521
```

Evidence paths: `deployments/sovereign_evidence/morgan_stanley_full_sovereign_SOV-MS-FULL-SOVEREIGN-20260521/`, onboarding JSON under `deployments/sovereign_evidence/morgan_stanley_onboarding/`.

---

## Diagnostic snapshot (2026-05-25 agent check)

| Check | Result |
|-------|--------|
| `koreconfigsa` KV `Redis-ConnectionString` vs Azure primary | **Match** |
| `korenet-secrets` K8s vs Azure primary | **Match** |
| `koreconfigsa` K8s secret vs Azure primary | **Drift** (stale ù update in step 3) |
| Running `korenet-api` pod `ConnectionStrings__Redis` vs Azure | **Match** (operator may have already patched deployment) |

If orchestrate still fails after Redis is green, next blockers are documented in `FULL_SOVEREIGN_PHASE_TABLE.md` (LICK on `/api/tenants/provision`, vault pairing SSL/KIP).

### Post-repair status (2026-05-25T12:50Z)

- KV + K8s `REDIS_CONNECTION_STRING` synced; `orchestrate-all` HTTP **200**, **10/10** phases, **no WRONGPASS**.
- Deployment env must use `valueFrom.secretKeyRef` (not literal `REDIS_CONNECTION_STRING` from `kubectl set env --from=secret`).
- Evidence: `redis_repair_evidence_20260525.json`.

---

## Related repo files

- `k8s/korenet-api-secrets.yaml` ù AKV ? `korenet-api-secrets` mapping
- `Infrastructure/helm/KoreNet-umbrella/charts/korenet-api/values.yaml` ù intended `secretKeyRef`
- `deployments/sovereign_evidence/morgan_stanley_full_sovereign_SOV-MS-FULL-SOVEREIGN-20260521/FULL_SOVEREIGN_PHASE_TABLE.md`
- `docs/guides/morgan_stanley_full_activation_and_online_banking.md` ù ù Redis WRONGPASS
