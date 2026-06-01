# Tenant provision LICK — status (no secrets)

**correlationId:** `SOV-MS-FULL-SOVEREIGN-20260521`  
**Updated:** 2026-05-25

## Root cause (fixed in repo)

| Issue | Fix |
|-------|-----|
| POST with no body (e.g. `/api/tenants/{id}/activate`) signed canonical `{}` in Python | `lick_headers_for_method` now signs `""` when `body is None` (matches `LickHmac.Canonicalize` on empty wire body) |
| `LICK authentication error` (middleware exception) when KV/key missing | `LickKeyService.ValidateLickSignatureAsync` no longer throws; returns invalid signature |
| ZeroTrust blocked sovereign tenant paths | `SovereignStackOverridePolicy.AllowsFailGateOperations` includes `/api/tenants` POST/GET under override headers |
| Empty/whitespace body canonical | `LickHmac.Canonicalize` returns `""` for null/whitespace |

Sovereign bypass for `/api/tenants` under `X-*-Override` headers remains in `KoreNet.API/Program.cs` (deploy required on prod).

## Resolved (client + prior API)

| Item | Status |
|------|--------|
| GET `/api/DeploymentConfig/sov-morgan-stanley` | **200** on prod when signing canonical `""` |
| POST `/api/vault/store-deployment-config` | **200** with `post_json_headers_and_data` |
| POST `/api/v1/sovereign/stack/provision/global` | **200** (LICK-bypassed stack path) |
| POST `/api/v1/sovereign/stack/orchestrate-all` | **200** |

## After korenet-api rollout (2026-05-25)

| Endpoint | Status |
|----------|--------|
| POST `/api/tenants/provision` | **200** — `ITenantProvisioningService` DI + idempotent `ApplicationId` (`sov-ms-tenant-provision-fix-20260525-v2`) |
| POST `/api/tenants/{id}/activate` | **200** with empty-body LICK or bypass |

Roll **both** `korenet-api` and `korenet-korenet-api` to the same image tag.

## Client signing contract

- **GET / DELETE:** `lick_headers_for_method(..., method, None)` ? canonical `""`
- **POST JSON:** `post_json_headers_and_data` ? compact JSON on wire = HMAC input
- **POST no body:** `lick_headers_for_method(..., "POST", None)` ? canonical `""` (not `{}`)
- **Server:** `LickHmac.Canonicalize(rawBody)` then `canonical + "\n" + ts` (`Common.Fabric.Security.LickHmac`)

## Pod key alignment (operator)

Ensure `LICK__HmacKey` in korenet-api deployment references secret `UNIVERSAL_LICK_HMAC_KEY` (KV `KORE-LICK-HMAC-KEY` via CSI). Verify length only:

```powershell
kubectl exec -n default deploy/korenet-api -- sh -c 'echo LICK__HmacKey_len=${#LICK__HmacKey}'
az keyvault secret show --vault-name koreconfigsa --name KORE-LICK-HMAC-KEY --query id -o tsv
```

Do not log secret values.

## Tests

```powershell
dotnet test Common.Fabric.Tests --filter FullyQualifiedName~LickHmac
python tests/scripts/test_korenet_lick_client.py
```

## Re-run sovereign script

```powershell
python Scripts/run_morgan_stanley_full_sovereign.py --correlation-id SOV-MS-FULL-SOVEREIGN-20260521
```

## Deploy (prod)

Roll `korenet-api` image/chart so `Program.cs` tenant bypass + `LickKeyService` + `LickHmac` changes are live. Local `127.0.0.1:18080` must be rebuilt/restarted to pick up the same bits.
