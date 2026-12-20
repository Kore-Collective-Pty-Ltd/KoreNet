# KoreNet Azure API Management Gateway

Status: IMPLEMENTED AS IaC - NOT DEPLOYED

This template creates an Azure API Management front door for the existing
KoreNet unified API topology:

```text
Client -> APIM /korenet/v1/* -> KoreNet.API (.NET/YARP) unified gateway -> FastAPI fallback
Client -> APIM /v13/* -> v13api.korenet.cloud /api/v13/*
```

APIM owns public API versions, JWT validation, caller throttling, correlation
propagation, and API metadata. It does not install or upgrade language runtimes.

The v13 API is a separate APIM surface. APIM rewrites `/v13/*` to the existing
v13 service's `/api/v13/*` contract, validates the same KoreNet fleet JWT,
applies caller throttling, and emits Application Insights diagnostics. The v13
service may route and screen a transaction request, but it has no settlement
authority and never settles funds directly.
Runtime versions are pinned in `config/api/runtime-versions.json`, `global.json`,
and the two Dockerfiles.

## Routing

The API uses an APIM segment version set. Seven wildcard operations cover GET,
POST, PUT, PATCH, DELETE, OPTIONS, and HEAD. Requests first reach KoreNet.API;
its existing endpoint routing selects .NET controllers and sends unmatched
routes through YARP to FastAPI.

The policy allows unauthenticated GET requests only for paths ending in
`/health`, `/healthz`, or `/readyz`. Every other request requires a signed,
unexpired JWT from `https://auth.korenet.cloud` for audience `korenet-fleet`.

## Runtime Governance

- .NET SDK: `10.0.100`
- .NET runtime: `10.0`
- Python runtime: `3.11`

APIM returns these as informational response headers. CI verifies that the
headers and deployment parameters agree with the actual container bases and
`global.json`. Runtime upgrades still require new immutable images, compatibility
tests, shadow deployment, health-gated rollout, and a rollback digest.

## Deployment Boundary

This change does not deploy APIM, change DNS, issue certificates, or alter the
live ingress. Those are state-changing production operations and require a
registered runbook, fresh approval envelope, PNR preflight, kill-switch clear,
and the exact runbook confirmation phrase.

The managed-identity error relay is implemented on `mcp-eventbus`
(`POST /error-relay` publishes `apim.gateway.error` envelopes to
`korenet-infrastructure-errors`; `GET /error-relay/readyz` is the RB-DEPLOY-001
preflight). Live deployment still requires the runbook executor rollout, a fresh
approval envelope, PNR Armed, kill-switch clear, and the exact confirmation
phrase. The `on-error` policy forwards error context through APIM's
system-assigned managed identity (`authentication-managed-identity` against
`api://korenet-fleet`); caller restriction is available via the
`APIM_ERROR_RELAY_CLIENT_IDS` environment variable on the eventbus deployment.

The parameter file uses the approved `https://api-origin.korenet.cloud` backend.
That DNS record and its TLS certificate do not exist yet and must be provisioned
before deployment. APIM initially remains on its default `azure-api.net`
hostname. Moving `api.korenet.cloud` onto APIM before the origin is healthy would
either break routing or create a loop.

## Remaining Production Inputs

- Provision an origin-only DNS hostname and TLS certificate for the AKS ingress.
- Bind the public APIM custom domain and certificate through Key Vault.
- ~~Implement and verify the approved managed-identity error relay.~~ Done —
  `mcp-eventbus` `/error-relay` + `/error-relay/readyz`.
- Validate the OpenID metadata endpoint from APIM.
- Run smoke tests for one .NET controller route and one FastAPI fallback route.
