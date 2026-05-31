# GFO-36 Production UETR / UV / Rail Verification

- **correlationId**: `SOV-GFO36-KORE-COLLECTIVE-20260521`
- **queriedAtUtc**: 2026-05-26T17:19:48.808576+00:00
- **apiBase**: https://api.korenet.cloud
- **jwtSource**: `generated:kubectl:korenet-secrets/JWT__SecretKey` (no token material logged)

## Fleet verdict (per payment)

| Payment | UETR search | Tracker | UV spendable | Verdict |
|---------|-------------|---------|--------------|---------|
| pappas_1b_ms | HTTP 200 | GPI_QUERY_ERROR | True | **PLATFORM_ONLY** |
| mlg_wf_10m | HTTP 200 | GPI_QUERY_ERROR | True | **PLATFORM_ONLY** |
| mlg_bofa_10m | HTTP 200 | GPI_QUERY_ERROR | True | **PLATFORM_ONLY** |
| groth_600m | HTTP 200 | GPI_QUERY_ERROR | True | **PLATFORM_ONLY** |

## GPI tracker (RailSync)

RailSync `QueryExternalTrackerAsync` uses `SwiftGpiExternalTracker`: live GPI when `SwiftGpi:ApiKey` is set, else **NOT_CONFIGURED** with `isSimulated=false` (no fake ACSC settlement).

See `RailSync.Module/Services/SwiftGpiExternalTracker.cs`.

## Auth note

UETR search (`/api/v1/uetr/search/*`) is served by the **FastAPI** upstream (YARP ? `korenet-infrastructure-fastapi`). It re-validates JWT using `KORENET_JWT_SECRET` / `JWT__SecretKey`. The FastAPI deployment must mount `korenet-secrets/jwt-secret-key` - without it each pod generates a random secret and returns **401 Invalid token signature** while C# railsync routes still work.

- **jwtSource**: `generated:kubectl:korenet-secrets/JWT__SecretKey`
- **uetrSearchAuthorized (any payment)**: True
