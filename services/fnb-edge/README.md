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
| Client certificate | KoreNet-issued key+CSR, **FNB-countersigned** — bundled as PKCS#12 base64 (`FNB_TRANSPORT_CERT_PFX_BASE64` + `FNB_TRANSPORT_CERT_PASSWORD`) |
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

**Live via trusted topology (verified 2026-10-10).** `fnb-edge-secrets` in the
`korenet` namespace carries `clientId`, `clientSecret` and `trustedTopology` —
the FNB-allowlisted egress-IP path confirmed by the bank 2026-10-08 (live
OAuth exchange succeeded; see RB-INVESTEC-FNB-BW-MAIDEN spec `currentState:
PRODUCTION_READY`).

Cert path staged as a secondary option 2026-10-10: RSA-4096 key generated
(private key vaulted as `koreconfigsa/fnb-transport-key-pem`, never exported)
and CSR issued for `CN=fnb.edge.korenet.cloud, OU=KoreNet Sovereign Edge,
O=Kore Collective Pty Ltd`
(`deployments/sovereign_evidence/fnb-transport-csr/fnb-transport-csr.pem`).
If FNB countersigns it, `Scripts/fnb_transport_cert_bundle.py --apply`
builds the PKCS#12 and writes `transportCertPfxBase64` +
`transportCertPassword` into `fnb-edge-secrets` and KV.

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
