# ABN AMRO Business Account Insight Connector

## Purpose

KoreNet uses ABN AMRO's read-only **Business Account Insight** product to
retrieve bank-originated account details, balances, booked activities and batch
transaction details for validation. This connector never initiates a payment.

The bank API returns JSON. The connector does not label locally transformed
data as a bank-issued MT940, camt.052 or camt.053 file.

Official product references:

- https://developer.abnamro.com/api-products/business-account-insight/overview
- https://developer.abnamro.com/api-products/business-account-insight/reference-documentation
- https://developer.abnamro.com/api-products/business-account-insight-batch-transaction-details/reference-documentation

## KoreNet API

All data endpoints require authenticated KoreNet API access. Every request must
specify `rail=sandbox` or `rail=production`; an omitted or unknown value fails
closed.

| Operation | KoreNet path |
| --- | --- |
| Details | `GET /api/v1/abnamro/account-information/accounts/{iban}/details` |
| Balances | `GET /api/v1/abnamro/account-information/accounts/{iban}/balances` |
| Activities | `GET /api/v1/abnamro/account-information/accounts/{iban}/activities` |
| Batch details | `GET /api/v1/abnamro/account-information/accounts/{iban}/batch-transactions/{batchTransactionId}` |
| Payment evidence match | `POST /api/v1/abnamro/account-information/validation/payment-activity` |
| Readiness | `GET /api/v1/abnamro/account-information/health` |
| Credential status | `GET /api/v1/abnamro/account-information/credentials/status` |

The payment-evidence matcher scans every bounded activity page and accepts
either a bank transaction ID or an exact amount/currency/book-date/reference
tuple. Multiple matches, malformed schemas, repeated page keys and truncated
pagination are rejected. A single match is classified as bank-originated
account activity and includes a SHA-256 evidence hash. It does not by itself
prove settlement finality, unrestricted funds availability or beneficial
ownership.

## Dedicated Credentials

Business Account Insight credentials are isolated from Business Account
Payment credentials. Production names use the prefix
`ABN-AMRO-ACCOUNT-INFORMATION-`; sandbox names use
`ABN-AMRO-SANDBOX-ACCOUNT-INFORMATION-`.

Required values:

- Client ID
- API key
- Official API and mTLS token endpoints
- Access mode: `direct` or `bankconnection`
- Exact read-only scopes for that mode
- OV/EV client-authentication certificate and optional PKCS#12 password

Credential upload is guarded by the existing ABN AMRO portal authorization
filter and requires the exact phrase:

`CONFIRM ABN AMRO ACCOUNT INFORMATION CREDENTIALS`

Values are stored in Azure Key Vault through Workload Identity. Status output
contains only booleans and secret names, never credential values.

## Rollout Manifest Contract

`RB-ABNAMRO-ACCOUNT-INFORMATION-ROLLOUT-001` version 2 requires separate
`manifestSha256` and `ingressManifestSha256` approval parameters, computed from
the exact reviewed bytes of
`Infrastructure/k8s/abnamro-credentials-page.yaml` and
`Infrastructure/k8s/abnamro-ingress.yaml`, respectively. Older parameter sets
without the ingress hash are rejected before Kubernetes access. New approval
envelopes must bind both hashes; previous approvals must not be reused.

The page manifest owns only its ConfigMap, Deployment and Service. The ingress
manifest is the sole definition of `korenet/abnamro-tenant`, with ISO 20022,
Account Information and credential UI paths on both `abn-amro.korenet.cloud`
and `abnamro.korenet.cloud`. Both rollout consumers preserve this route contract.
Apply the page and canonical ingress together through the governed runbook,
not the page manifest alone. Both inputs receive server-side dry-run validation;
any apply failure, including a partial apply, triggers restoration of captured
resources. The existing confirmation, PNR, signed-envelope and kill-switch
controls remain unchanged. Source tests do not establish live deployment health.

## Current Live Limitation

The production deployment observed on 12 August 2026 reported both existing
ABN AMRO payment rails as unconfigured. No bank pull is possible until the
dedicated Business Account Insight credentials are provisioned and this
connector version is deployed through the governed rollout path.