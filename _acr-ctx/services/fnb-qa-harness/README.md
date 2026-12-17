# FNB QA harness

Egress to the FNB API gateway at `https://api.p.fnb.co.za/apigateway`, built
against the OpenAPI contract FNB issued for KORE_COLLECTIVE.

`load_config()` raises on any other host. That is a blast-radius limit on this
service, and nothing more.

> **It does not separate this harness from the production rail.** `services/fnb-edge`
> defaults to the *same* host, and the `FNB-CLIENT-*` Key Vault entries it uses were
> measured on 2026-09-17/18 to be byte-identical to the `fnb-qa-*` pair. There is
> currently one gateway, one credential pair, and no hostname boundary between QA and
> production. Whether the profile behind them is a sandbox or an unentitled production
> profile is unconfirmed by FNB — see `services/fnb-edge/config.py`. Do not rely on
> this file's name, or on the host pin, as evidence that QA traffic cannot reach a
> production profile.

It is a conduit, never a simulator. Without credentials it refuses, and a refusal
is always distinguishable from a bank response.

## HTTP surface

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | liveness; 200 whenever the process is up |
| GET | `/readyz` | fail-closed: credentials **and** a QA plan covering today |
| GET | `/metrics` | Prometheus text, incl. plan days-remaining and expiry |
| GET | `/api/v1/qa/calendar` | plan coverage, offsets, anomalies |
| GET | `/api/v1/qa/dates?actual_date=` | resolve a QA business date |
| POST | `/api/v1/qa/token` | authenticate; the access token is never returned |
| POST | `/api/v1/qa/statement` | `{fromDate, toDate, days, accountId}` |
| POST | `/api/v1/qa/payment` | builds by default; submits only when gated on |
| GET | `/api/v1/qa/report/{instructionId}` | |
| POST | `/api/v1/qa/unpaids` | `{filters}` |

`X-Correlation-Id` is honoured on every call, forwarded to FNB, and echoed in
every response and error event. Errors are logged as structured JSON and routed
to Service Bus — payment failures to `korenet-payment-errors`, everything else to
`korenet-infrastructure-errors`.

## Payment submission needs two switches

1. `FNB_QA_ALLOW_SEND=true` on the deployment (off in `k8s.yaml`).
2. `"send": true` on the request.

Either one alone builds and returns the payload without touching the bank. This
is QA, so no real money moves — the double gate keeps an accidental submission
from looking like a deliberate one.

## Configuration

Environment only — never a file in this repo.

| Variable | Required | Notes |
|---|---|---|
| `FNB_QA_CLIENT_ID` | yes | FNB-issued QA client id |
| `FNB_QA_CLIENT_SECRET` | yes | from Key Vault; never inline |
| `FNB_QA_ACCOUNT_ID` | yes | QA account number |
| `FNB_QA_SCOPE` | unknown | the contract declares `scope` but gives no value — ask FNB |
| `FNB_QA_AUTH_CODE` | unknown | `Auth_Code` header, optional in the contract — ask FNB |
| `FNB_QA_BASE_URL` | no | defaults to the QA gateway; any non-QA host is refused |
| `FNB_QA_CALENDAR_PATH` | no | defaults to the repo copy; the image reads the ConfigMap |
| `FNB_QA_ALLOW_SEND` | no | default off |
| `FNB_QA_TIMEOUT_S` | no | default 30 |
| `SERVICE_BUS_NAMESPACE_FQDN` | no | absent means error routing degrades to log-only |

## QA dates

FNB's QA environment runs on its own calendar. A payment's `requestedExecutionDate`
must be a QA date, and **the offset is not constant** — the September 2026 plan
contains offsets of 17, 18, 22, 23 and 24 days. It can never be computed from the
system clock.

`config/fnb/qa-calendar.json` holds the map. Both it and the ConfigMap are
generated from the bank's workbook:

```powershell
python Scripts/generate_fnb_qa_calendar.py
kubectl -n korenet apply -f services/fnb-qa-harness/k8s-calendar-configmap.yaml
kubectl -n korenet rollout restart deploy/fnb-qa-harness
```

Never hand-edit either file. A date outside the plan — weekend, gap, or after the
plan ends — is a refusal, not an extrapolation, and an expired plan closes
`/readyz`.

The current plan covers actual dates **2026-08-17 to 2026-09-11 only**. Testing
past 2026-09-11 needs a new plan from FNB. `fnb_qa_plan_days_remaining` in
`/metrics` is the metric to alert on.

One source anomaly is recorded in `sourceAnomalies`: cell K56 states an actual date
of 2026-08-07 where the column sequence requires 2026-09-07. The sequence value is
used, corroborated by FNB stating in writing that today maps to QA 2026-09-29.

> The plan workbook is strict-conformance OOXML (`purl.oclc.org` namespace).
> openpyxl reports **zero sheets** for it — it silently looks empty. The generator
> parses the sheet XML directly.

## Build and deploy

```powershell
az acr build --registry korenetsacr --image fnb-qa-harness:1.0.0 `
  --file Dockerfile services/fnb-qa-harness
kubectl -n korenet apply -f services/fnb-qa-harness/k8s-calendar-configmap.yaml
kubectl -n korenet apply -f services/fnb-qa-harness/k8s.yaml
```

The `SecretProviderClass` in `k8s.yaml` is **dormant** and deliberately not
mounted: an Azure CSI mount fails hard when a referenced Key Vault object is
missing, which would stop the pod starting at all — a hard outage in place of the
intended soft fail-closed. Activation steps are in the manifest.

## CLI

```
python smoke.py dates | token | statement | payment [--send] | report <id>
```

## Tests

```powershell
python -m pytest services/fnb-qa-harness/tests -q
```

Covers host pinning, the credential gate on every endpoint, plan expiry and
absence, refusal shape and correlation-id propagation, upstream failure surfacing,
both payment switches, holiday flagging, and error-topic routing.

## Open questions for FNB

1. The `scope` value for `POST /oauth2/token/v2` — declared in the contract, no value given.
2. Whether `Auth_Code` is required for our client, and what our value is. The contract's
   example (`L297NM1130`) belongs to another party.
3. The `initiatingPartyBIC` to use for Kore Collective.
4. Whether QA requires a mutual-TLS client certificate. The QA endpoint completed a TLS
   handshake without requesting one, and the contract declares only bearer auth, but this
   should be confirmed rather than assumed.
5. A QA plan covering dates after 2026-09-11.
