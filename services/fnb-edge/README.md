# FNB sovereign edge

Egress point for FNB traffic. When KoreNet.API runs with
`FnbApi:UseSovereignStack=true`, its FNB calls resolve to `FnbApi:EdgeBaseUrl`
(default `https://fnb.edge.korenet.cloud`) instead of `api.fnb.co.za`, and land
here.

The edge exists so the FNB transport credential lives in exactly one place with
a controlled egress identity, rather than being spread across every caller.

## Doctrine

The edge is a **conduit, never a simulator**:

- It **fails closed.** Without transport auth *and* OAuth credentials, `/readyz`
  returns 503 and every proxied call returns 503 naming the unmet requirements.
- It **never fabricates** a transfer id, status, or balance. A refusal is always
  distinguishable from a bank response (`"forwarded": false`).
- It **decides nothing.** Money-movement authorisation stays with the gated
  runbook executor; the edge only carries an already-authorised call.

## Transport paths

FNB admits an origin one of two ways. The gate mirrors
`FnbApiCredentialResolver.EnsureTransportSecurityConfigured` in KoreNet.API:

| Path | Requirement |
|---|---|
| Client certificate | FNB-issued PKCS#12 as base64 (`FNB_TRANSPORT_CERT_PFX_BASE64` + `FNB_TRANSPORT_CERT_PASSWORD`) |
| Trusted topology | `FNB_TRUSTED_TOPOLOGY=true` **and** a `KORENET_AP_NUMBER` FNB has allowlisted |

OAuth (`FNB_CLIENT_ID` / `FNB_CLIENT_SECRET`) is mandatory for both.

A PKCS#12 bundle that is present but unloadable raises rather than falling back
to plain TLS — a corrupt bundle must never silently downgrade the connection.

## Endpoints

| Method | Path | Behaviour |
|---|---|---|
| GET | `/health` | Liveness. 200 whenever the process is up. |
| GET | `/readyz` | 200 only when transport **and** OAuth are provisioned; otherwise 503 with `unmetRequirements`. |
| * | `/api/v1/fnb/{path}` | Forwards to FNB, or refuses with 503 / reports upstream failure with 502. |

## Current status

**Dormant — not yet usable.** As of 2026-09-03 no FNB transport credential is
provisioned anywhere: `FNB-TRANSPORT-CERT-PFX`, `FNB-TRANSPORT-CERT-PASSWORD`
and `KORENET-AP-NUMBER` are absent from Key Vault `koreconfigsa`, and the
per-bank vault `kv-edge-fnb` is in access-policy mode with zero access policies,
so nothing can read or write it.

Deploying this service does **not** by itself enable FNB connectivity. It makes
the platform ready to use a credential the moment FNB issues one. Until then the
edge will run and report `not-ready`, which is the intended state.

## Operator preconditions

Before this service can reach ready:

1. Obtain the FNB-issued client certificate (or an FNB-allowlisted AP/ASN).
2. Write the material into Key Vault — never into a manifest, never into chat.
3. Create the `fnb-edge-secrets` Secret from those Key Vault objects.
4. Confirm `/readyz` returns 200.

Enabling `FnbApi:UseSovereignStack=true` on KoreNet.API changes the route that
real money instructions travel over. That is a gated change: it requires the
confirmation phrase plus a passing PNR preflight, and must not be flipped as a
workaround for a failing direct connection.

## Build

Context is the service directory, not `services/` — the parent holds ~47k files
and stalls the ACR client while packing.

```bash
az acr build --registry korenetsacr --image fnb-edge:1.0.0 \
  --file Dockerfile services/fnb-edge
```

## Test

```bash
cd services/fnb-edge && python -m pytest tests -q
```
