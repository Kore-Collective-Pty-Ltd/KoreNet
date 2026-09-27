# Citi Callback Channel — Enrollment Pack
**Bank:** Citibank, N.A. (CITIUS33)
**Generated:** 2026-09-27
**Status:** AWAITING BANK ENROLLMENT — secret minted KoreNet-side, delivery pending

## Purpose

KoreNet operates an inbound callback channel at which Citibank may post
authenticated bank events (payment status, debit advices, statement
notifications). The channel authenticates callers by HMAC-SHA256 over the raw
request body using a shared secret. This pack is what Citi needs to enroll.

## What Citi receives (out-of-band only)

| Item | Value |
|---|---|
| Callback URL | `POST https://api.korenet.cloud/api/v1/banks/citius33/callback` |
| Signature header | `X-KoreNet-Bank-Signature` (lowercase hex HMAC-SHA256 of the exact request body) |
| Shared secret | Stored in Key Vault as `bank-node-callback-secret-citius33` — transmit via secure channel only (CitiDirect secure message or encrypted delivery to relationship manager). Never email unencrypted. |
| Content type | `application/json` |

## What the secret does and does not prove

- It authenticates that a callback holder possesses the shared secret — no more.
- A signed callback is **evidence submitted by Citi**, not proof of settlement.
  Ledger state still moves only when the runbook's evidence contract is met
  (Fed reference / statement line for SUBMITTED, credit evidence for CREDITED).
- If the secret is ever suspected of compromise: rotate in Key Vault, restart
  `bank-node` pods, notify Citi of the replacement. Revocation is immediate —
  the node reads the value per call.

## Current channel state

- `bank-node` deployment: `akskoreneet` cluster, namespace `korenet`, 2 replicas, image `bank-node:20260923-c56f94cfb613`
- Citi channel: `CITIUS33` registered in `bank_profiles`; callback secret provisioned
- Until the **first correctly-signed callback** arrives, the channel reports unverified — the secret's existence proves nothing about Citi's participation
- railsync supernode: `bankface.citibank.production.southafricanorth`, endpoint `bank-node.korenet.svc.cluster.local:8080`, `production_enabled=false`

## Operator action required

1. Deliver this pack + secret to Citi via CitiDirect or relationship manager
2. Record delivery (date, channel, Citi contact) in the evidence pack
3. First signed callback flips the channel to verified — do not mark it live on assertion
