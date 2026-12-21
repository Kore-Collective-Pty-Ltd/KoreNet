# KoreNet Bank Edge Gateway

Real edge pod replacing the `nginx:1.27-alpine` stubs under `edge-*`.

## What it does

1. **Corridor proxy** — identical external contract to the nginx stub:
   `/health` (identity), `/readyz` (upstream health — 503 when the regional
   upstream is unreachable), and a catch-all proxy to
   `KORENET_EDGE_UPSTREAM` with the corridor headers
   (`X-KoreNet-Edge-Node`, `-Region`, `-Corridor-BIC`, `-Bank-Slug`) and TLS
   verification.

2. **Inbound evidence collection** — when the bank's transport credentials
   are provisioned, the pod polls the bank inbound directory over a
   **pinned-host-key SFTP** session and forwards each captured file to the
   `inward-confirmation-ingestor` under the webhook HMAC contract
   (`X-Kore-Signature: sha256=<hmac of raw body>`). Files that cannot be
   classified into a message route are **not** posted — a wrongly routed
   capture is worse than a skipped file.

## Doctrine

A conduit, never a simulator. Missing bank configuration reports
`degraded` on `/readyz` and `collectionConfigured=false` on
`/api/v1/edge/status` — the pod serves as a corridor proxy and names the gap
instead of faking connectivity. A `*.korenet.cloud` host in
`<BANK_KEY>_SFTP_HOST` is refused at startup (collecting from our own ingress
would manufacture a rail that carries nothing).

## Configuration

Identity (set by the deployment):

| Env | Purpose |
|---|---|
| `KORENET_EDGE_NODE_ID` | edge node id |
| `KORENET_EDGE_REGION` | AKS region label |
| `KORENET_EDGE_UPSTREAM` | regional API upstream URL |
| `KORENET_BANK_SLUG` / `KORENET_BANK_KEY` / `KORENET_BANK_BIC` / `KORENET_BANK_NAME` | bank identity |
| `KORENET_EDGE_UPSTREAM_CA_BUNDLE` | upstream CA path |
| `KORENET_EDGE_PROXY_VERIFY_TLS` | default `true` |

Ingestor forwarding:

| Env | Purpose |
|---|---|
| `ICI_WEBHOOK_URL` | ingestor base URL |
| `ICI_WEBHOOK_SECRET` | HMAC secret shared with the ingestor (Key Vault) |
| `EDGE_POLL_SECONDS` | collection interval, default 300 |

Bank collection (per-bank, prefix is `<BANK_KEY>_`, e.g. `STANDARD_BANK_`):

| Env | Purpose |
|---|---|
| `<KEY>_COLLECTION_ENABLED` | `true` to activate the poll loop |
| `<KEY>_SFTP_HOST` / `_PORT` | bank file server |
| `<KEY>_SFTP_USERNAME` | SFTP account |
| `<KEY>_SFTP_PRIVATE_KEY` or `_PASSWORD` | credential (private key preferred) |
| `<KEY>_SFTP_HOST_KEY_SHA256` | pinned `SHA256:` host key fingerprint |
| `<KEY>_SFTP_INBOUND_DIR` / `_ACK_DIR` | bank inbound / status directories |
| `<KEY>_ACCOUNT_NUMBER` | account identifier for captured statements |

Every bank value is bank-issued and projected from Key Vault. Until a bank's
credentials land, that edge runs as a corridor proxy and reports
`collectionConfigured=false` — honestly.

## Status surface

`GET /api/v1/edge/status` returns the redacted collector config, poll cycle
counters (`filesPosted` / `filesDuplicate` / `filesUnclassified`), last run and
last error. `/readyz` returns `degraded:true` with `unmetRequirements` naming
the absent settings.

## Deploy

```
python Scripts/edge_gateway_rollout.py --image korenetsacr.azurecr.io/edge-gateway:TAG
```
