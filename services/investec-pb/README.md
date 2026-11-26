# Investec Programmable Banking integration (`investec-pb`)

Read-only observability over a real, **Investec-issued** Programmable Banking
account. Investec is the licensed issuer and card network sponsor; this service
**never** issues cards, moves money, or fabricates a balance/funding state. It
simply reads what Investec's Open API reports.

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness (always 200 if the process is up). |
| GET | `/readyz` | Readiness — **503 (fail-closed)** until Investec credentials are present. |
| GET | `/api/v1/accounts` | List accounts (`/za/pb/v1/accounts`). |
| GET | `/api/v1/accounts/{id}/balance` | Account balance. |
| GET | `/api/v1/accounts/{id}/transactions?fromDate=&toDate=` | Transaction feed. |
| GET | `/api/v1/profiles/{profileId}/accounts/{accountId}/beneficiary-readiness?accountLast4=&bank=` | Verify one saved beneficiary through Investec's profile beneficiaries endpoint. Returns masked readiness only; never returns names, full account numbers, or `beneficiaryId`. |

Money-movement endpoints (transfers/pay) are **deliberately not implemented** —
any value-moving action must go through the gated runbook executor.

Transaction responses preserve decimal JSON numbers as exact strings before
FastAPI serialization. Integer and existing string values remain unchanged;
non-finite numbers fail explicitly. This prevents float conversion in the
gateway from changing amounts consumed by the KoreBank nostro allocation reader.
The read-only HTTP surface does not expose the client's write helpers.

## Configuration (no secrets inline)

All credentials come from the environment, projected from **Azure Key Vault** via
the CSI driver in-cluster (secret `investec-pb-secrets`):

| Env var | Meaning |
|---|---|
| `INVESTEC_CLIENT_ID` | OAuth2 client id |
| `INVESTEC_CLIENT_SECRET` | OAuth2 client secret |
| `INVESTEC_API_KEY` | `x-api-key` header |
| `INVESTEC_API_BASE` | default `https://openapi.investec.com` |
| `INVESTEC_TIMEOUT_S` | HTTP timeout, default `30` |

Generate the client id / secret / API key in **Investec Online → Programmable
Banking → API**, then store them in Key Vault. Until they are present the service
runs but reports `not-ready` and API calls return `503` — it never invents data.

`/readyz` checks credential presence only and explicitly returns
`bankAccessChecked: false`. A ready response is not proof that Investec accepts
the credentials. Use an authorized read to validate bank access.

For rejected reads, structured logs, EventBus error context and HTTP error detail
include `diagnostics.stage` (`oauth-token` or `read-resource`), an allowlisted
OAuth `providerCode` when present, a UUID-shaped provider request reference when
available, and `providerResponseFormat`. Unknown codes remain null; raw response
bodies, descriptions, request headers and credentials are never included.
Token rejection stops before any account read and is not automatically retried.
A token-stage `403` alone does not distinguish a bad client/key from provider
policy; do not rotate credentials or change Azure permissions by guesswork.
Check metadata-only Key Vault version/expiry and CSI projection evidence first,
then obtain the provider rejection reason through an authorized deployment of
these diagnostics or Investec support. Credential replacement, if actually
required, remains out-of-band in Key Vault through the approved operational path.

## Auth flow

OAuth2 client-credentials: `POST /identity/v2/oauth2/token` with
`Authorization: Basic base64(clientId:clientSecret)` + `x-api-key`, then Bearer
token on resource calls. Tokens are cached until ~60s before expiry.

## Local test

```
pip install -r requirements.txt pytest
PYTHONPATH=. pytest tests/ -q
```

All tests mock HTTP (no network). `black`/`isort` clean.

## Deploy

CI/CD: `.github/workflows/investec-pb-cicd.yml` (OIDC-only, self-hosted,
`production` environment) builds the image via `az acr build`, applies
`k8s.yaml`, rolls the new tag with a health gate, and rolls back on failure.
