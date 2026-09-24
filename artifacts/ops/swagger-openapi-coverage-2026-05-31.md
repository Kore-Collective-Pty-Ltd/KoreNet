# Swagger / OpenAPI Coverage Note

**Date (UTC):** 2026-05-31  
**Scope:** `api.korenet.cloud` documentation and passthrough coverage for FastAPI + related API families.

---

## 1) Live Documentation Endpoint Status

Validated from external gateway:

- `GET https://api.korenet.cloud/openapi.json` -> **200 OK**
- `GET https://api.korenet.cloud/api/docs` -> **200 OK**
- `GET https://api.korenet.cloud/api/redoc` -> **200 OK**
- `GET https://api.korenet.cloud/swagger/v1/swagger.json` -> **500 Internal Server Error** (current deployed runtime path)
- `GET https://api.korenet.cloud/swagger/openbanking/swagger.json` -> **500 Internal Server Error** (current deployed runtime path)

---

## 2) Live OpenAPI Path Inventory (Upstream)

Parsed from live `openapi.json`:

- **TOTAL_PATHS:** `7312`

### Family counts from the live upstream schema

- **OpenBanking:** `0` (in upstream FastAPI schema)
- **Sentinel:** `4`
- **GBCC:** `4`
- **Ops:** `1`

### Sentinel sample paths

- `/api/v1/sentinel/dashboard`
- `/api/v1/sentinel/detect-threat`
- `/api/v1/sentinel/full-scan`
- `/api/v1/sentinel/threats`

### GBCC sample paths

- `/api/v1/gbcc/assert-sovereignty`
- `/api/v1/gbcc/dashboard`
- `/api/v1/gbcc/events`
- `/api/v1/gbcc/fire-trigger`

### Ops sample paths

- `/api/v1/vault/operations`

---

## 3) Gateway Passthrough Coverage (Code)

`KoreNet.API/Program.cs` defines YARP passthrough routes for FastAPI:

- `/api/{**catch-all}` -> FastAPI upstream
- `/openapi.json` -> FastAPI upstream

This confirms FastAPI endpoint families are exposed through the API gateway without explicit per-prefix mapping.

---

## 4) .NET Controller Coverage (Important)

Repository inspection confirms .NET controllers include additional domains that are not represented by upstream FastAPI schema-only counts.

Examples found in `KoreNet.API/Controllers`:

### OpenBanking (.NET)

- `[Route("api/open-banking")]` (`OpenBankingController`)
- `[Route("api/v1/openbanking")]` (`OpenBankingTransferController`, `OpenBankingAccountDocController`)
- `[Route("api/open-banking/statement")]` (`BankStatementController`)

### GBCC (.NET)

- `[Route("api/v1/gbcc")]` (`GbccAuthorityController`)
- `[Route("api/v1/gbcc/compliance")]` (`GBCCComplianceEnforcementController`)
- `[Route("api/v1/gbcc/teams")]` (`GbccTeamsCommandsController`)
- `[Route("api/v1/gbcc/automation")]` (`GBCCPerBankAutomationController`)
- `[Route("api/v1/gbcc/handover")]` (`GBCCFinalHandoverController`)

> Interpretation: Upstream `openapi.json` is FastAPI-centric. It is not the complete source for .NET OpenBanking/GBCC surface area.

---

## 5) Conclusion (Current State)

- **No missing FastAPI passthrough endpoints detected** in gateway routing model.
- **Sentinel, GBCC, and Ops APIs are present** in live upstream OpenAPI (counts above).
- **OpenBanking appears absent in the upstream FastAPI schema count** because major OpenBanking surface is implemented in .NET controllers.
- Current external Swagger JSON endpoints (`/swagger/v1/swagger.json`, `/swagger/openbanking/swagger.json`) still return 500 on deployed runtime; separate runtime fix/rollout required for full Swagger JSON availability.

---

## 6) No-Stub Verification

A keyword scan was executed against live `openapi.json` path keys for:

- `stub`
- `mock`
- `fake`
- `simulate`
- `placeholder`
- `demo`

### Result

- **No published path keys contained `stub/mock/fake/simulate/placeholder/demo`.**

### Note on `sandbox` routes

The scan did find `sandbox`-named routes (13 path keys), for example:

- `/api/payment_regulatory_sandbox_r53/*`
- `/api/v1/api-sandbox-gateway/*`
- `/api/v1/tenant-sandbox-manager/*`

These are environment/tenant sandbox lanes by naming convention and are **not** equivalent to stub/mock endpoints.

---

## 7) Recommended next validation after API rollout

After deploying the patched `KoreNet.API` runtime:

1. Re-test:
   - `/swagger/v1/swagger.json`
   - `/swagger/openbanking/swagger.json`
2. Confirm Swagger UI loads both documents at `/swagger/index.html`.
3. Re-run path-family counts and compare with expected .NET + FastAPI combined surface.
