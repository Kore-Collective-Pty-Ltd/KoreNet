# Inward Collector (`inward-collector`)

The missing half of inward confirmations. The
[Inward Confirmation Ingestor](../inward-confirmation-ingestor) is a **receiver**
— it waits for someone to POST a signed bank message. Banks generally do not do
that: they drop statement files on SFTP, or expose an API you pull. That mismatch
is why the ingestor had received nothing.

This service **pulls** from a bank's own API and delivers the result into the
ingestor's evidence store, reusing its HMAC auth, parsing, persistence and audit
trail so there is one write surface.

## What it is not

It does **not** synthesise a bank message. Investec returns JSON, not camt.053,
so the record is stored under its own source — `bank.api` — and can never be
mistaken for SWIFT/ISO traffic a bank actually delivered. The untouched upstream
response travels alongside as `rawPayload`, and the tamper-evidence hash binds
the **bank's** bytes rather than our normalised wrapper.

It also moves no money. Only `accounts` and `transactions` are read.

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/readyz` | **503** until bank credentials *and* the sink secret exist |
| POST | `/api/v1/collect/run` | Run a collection now; optional `fromDate`/`toDate` |

`/api/v1/collect/run` returns **207** when some accounts failed — a partial
collection is never reported as a complete one.

## Configuration

| Env var | Meaning |
|---|---|
| `INVESTEC_CLIENT_ID` / `INVESTEC_CLIENT_SECRET` / `INVESTEC_API_KEY` | Investec OAuth2 + `x-api-key` |
| `INVESTEC_API_BASE` | default `https://openapi.investec.com` |
| `COLLECTOR_INVESTEC_ACCOUNTS` | comma-separated allow-list; empty = every visible account |
| `COLLECTOR_ICI_URL` | ingestor base URL |
| `ICI_WEBHOOK_SECRET` | shared HMAC secret used to sign deliveries |
| `COLLECTOR_INTERVAL_S` | schedule interval, default `3600` |
| `COLLECTOR_LOOKBACK_DAYS` | window per run, default `7` |
| `COLLECTOR_SCHEDULE_ENABLED` | **off by default** — deploying must not silently start pulling from a live bank |

## Refusals (each one tested)

- Unrecognised transaction direction → **raises**; credit/debit is never guessed.
- Account with no currency → **refused**; a currency is never assumed.
- Zero transactions → delivers **nothing**, rather than an empty statement.
- No credentials, or ingestor rejects → **fails closed** and reports the error
  against that account instead of swallowing it.

## Test

```
pip install -r requirements.txt pytest
python -m pytest tests/ -q
```

All HTTP is mocked — no network, no bank, no cluster.

## Enabling it

1. Generate Client ID, Client Secret and API Key in **Investec Online →
   Programmable Banking → API**.
2. Store them in Key Vault, projected as `investec-pb-secrets`.
3. Confirm `/readyz` returns 200.
4. Trigger one manual run and inspect what landed:
   `GET /api/v1/evidence/statements?account=<acct>` on the ingestor.
5. Only then set `COLLECTOR_SCHEDULE_ENABLED=true`.
