# Production API Acceptance Checklist

**Date (UTC):** 2026-05-31  
**System:** `api.korenet.cloud`  
**Purpose:** concise sign-off checklist for production API documentation and published route exposure.

---

## Acceptance criteria

### Core documentation endpoints

- [x] `GET /openapi.json` returns `200 OK`
- [x] `GET /api/docs` returns `200 OK`
- [x] `GET /api/redoc` returns `200 OK`
- [ ] `GET /swagger/v1/swagger.json` returns `200 OK`
- [ ] `GET /swagger/openbanking/swagger.json` returns `200 OK`

### Published route inventory

- [x] Live upstream OpenAPI document is reachable and parseable
- [x] Live upstream OpenAPI path count captured
  - Current verified count: **7312**
- [x] FastAPI passthrough route coverage confirmed in gateway code
  - `/api/{**catch-all}`
  - `/openapi.json`

### API family visibility

- [x] Sentinel API family present in live upstream OpenAPI
- [x] GBCC API family present in live upstream OpenAPI
- [x] Ops API family present in live upstream OpenAPI
- [x] OpenBanking .NET controller routes confirmed in repository source
- [x] OpenBanking absence from upstream FastAPI schema documented as expected architectural split

### No-stub / no-mock exposure

- [x] Live OpenAPI path scan found no published routes containing:
  - `stub`
  - `mock`
  - `fake`
  - `simulate`
  - `placeholder`
  - `demo`
- [x] `sandbox`-named routes documented as environment lanes, not stubs/mocks

---

## Current sign-off status

### Partial pass / deployment follow-up required

Reason:

- Public OpenAPI + FastAPI docs are healthy.
- Swagger JSON endpoints still fail on currently deployed runtime and require patched API rollout to complete sign-off.

---

## Blocking items before full acceptance

- [ ] Deploy patched `KoreNet.API` runtime containing Swagger fallback hardening
- [ ] Re-test `/swagger/v1/swagger.json`
- [ ] Re-test `/swagger/openbanking/swagger.json`
- [ ] Confirm `/swagger/index.html` loads both documents successfully

---

## Sign-off notes

- FastAPI passthrough coverage is verified.
- No stub/mock endpoints are exposed in published OpenAPI path inventory.
- Sentinel, GBCC, and Ops API families are represented in live upstream documentation.
- OpenBanking routes exist in .NET controllers and are not fully represented by upstream FastAPI-only schema.
