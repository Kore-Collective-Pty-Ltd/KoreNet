# Inward Bank Message Webhook Handover

Status: source implementation and offline tests, not deployment certification.
Prepared for FNB Operations / Treasury Operations and KoreNet Operations.
"FMT940" is interpreted here as SWIFT MT940.

## Delivery Endpoints

Configured public origin: `https://inward-confirmations.korenet.cloud`.
Use HTTPS POST with the unmodified UTF-8 message in the request body.
These are implemented application routes and repository ingress targets. Current
production version, reachability and bank delivery have NOT been verified in this change.

| Message | POST path | Capture requirements |
|---|---|---|
| pacs.002 | `/api/v1/inward/pacs002` | One TxInfAndSts; TxSts; original UETR; account-servicer reference preferred |
| camt.052 | `/api/v1/inward/camt052` | One BkToCstmrAcctRpt/Rpt with Id and Acct/Id; new in this change |
| camt.053 | `/api/v1/inward/camt053` | One BkToCstmrStmt/Stmt with Id and Acct/Id; multiple entries supported |
| camt.054 | `/api/v1/inward/camt054` | One Ntry, at most one TxDtls; UETR and reference; CRDT or DBIT |
| MT940 | `/api/v1/inward/mt940` | Raw SWIFT statement; reference, account and statement entries |
| MT942 | `/api/v1/inward/mt942` | Raw interim transaction report |
| MT950 | `/api/v1/inward/mt950` | Raw bank-to-bank statement |
| MT900 / MT910 | `/api/v1/inward/mt900` / `/api/v1/inward/mt910` | Debit / credit confirmation with correlation UETR |
| pain.002 | `/api/v1/inward/pain002` | Customer payment status report |
| camt.029 / camt.056 | `/api/v1/inward/camt029` / `/api/v1/inward/camt056` | Investigation / cancellation message capture only |
| MT199 / MT299 | `/api/v1/inward/mt199` / `/api/v1/inward/mt299` | Free-format advice with correlation UETR |
| MT012 / MT019 | `/api/v1/inward/mt012` / `/api/v1/inward/mt019` | Network delivery / abort evidence correlated by MIR/MUR |

For example the full pacs.002 callback URL is
`https://inward-confirmations.korenet.cloud/api/v1/inward/pacs002`.
Do not POST callbacks to outbound `/settle` routes. Never wrap XML or SWIFT text
in JSON, base64 or multipart data for these endpoints.

CAMT report parsers extract supplied fields; they do not perform full ISO XSD
validation or establish certification. Agree the exact bank versions and sample
messages before onboarding. Submit one account report per request, not a combined
multi-account document. Preserve amounts, dates, timezone and references exactly.

## pacs.002 Reference Contract

FNB should supply `Document/FIToFIPmtStsRpt/TxInfAndSts/AcctSvcrRef` containing
FNB's actual account-servicer reference, together with `OrgnlUETR` matching the
outward instruction and the actual `TxSts`. The ingestor stores AcctSvcrRef as
`bankReference` and uses `pacs.002:<AcctSvcrRef>` as `evidenceRef`.

If AcctSvcrRef is absent, the existing capture parser can retain an original
transaction/instruction/end-to-end/status reference, in that order, for correlation.
That fallback is NOT proof of a bank-issued account-servicer reference or settlement.
The stricter outbound RTGS/PASA acknowledgement parser requires AcctSvcrRef;
capture acceptance and R1 certification acceptance are different checks.
No reference is minted to fill a missing field. Multiple transaction reports in
one callback are rejected rather than silently dropping all but the first.

camt.054 DBIT statuses are recorded with a `DBIT/` prefix (or `DBIT` when no
status exists), never as beneficiary credit. An absent credit status remains null,
not BOOK. A pending entry is not booked funds. A cancellation message is captured,
not executed. Ingestion does not change payment, ledger or settlement state.

## Headers and Parameters

| Header / parameter | Requirement |
|---|---|
| `Content-Type: application/xml; charset=utf-8` | Use for pacs/pain/CAMT XML; recommended sender contract |
| `Content-Type: text/plain; charset=utf-8` | Use for raw SWIFT MT; recommended sender contract |
| `X-Kore-Signature: sha256=<lowercase hex>` | Required HMAC-SHA256 of the exact raw request-body bytes |
| `X-Correlation-Id: <UUID>` | Recommended tracing identifier; server generates one if absent |
| `Accept: application/json` | Recommended; responses are JSON |
| `?uetr=<UUID>` | Optional compatibility parameter for confirmation routes only; prefer UETR in the signed body |

An explicit UETR conflicting with embedded pacs.002/CAMT UETR is rejected.
Do not send account IDs, amounts, beneficiaries or rail instructions as callback
query parameters. Statement routes do not require a message-level UETR; entries
retain UETRs where provided and valid.

The current HMAC does NOT include URL, query string, timestamp or correlation
header. There is no implemented timestamp/nonce/key-id header contract. Do not
claim replay protection or per-bank tenant isolation from those headers. Use
separate agreed delivery channels/credentials where required; such isolation must
be implemented and verified before independent counterparties share this channel.
The application does not enforce Content-Type; it parses according to the route.

## Webhook Secret

Receiver configuration: `ICI_WEBHOOK_SECRET`; `ICI_WEBHOOK_AUTH_ENFORCE=true`.
Deployment references Kubernetes Secret `inward-confirmation-ingestor-secrets`,
key `ICI_WEBHOOK_SECRET`. Operations must verify its current approved Key Vault
binding (historical name: `koreconfigsa/ICI-WebhookSecret`) without printing values.

The sender needs ONLY the agreed webhook HMAC secret, transferred through an
approved secret-sharing channel. Do not email it, paste it into tickets/chat, put
it in source control, or send it as a header. HMAC uses the literal secret's UTF-8
bytes: a base64-looking stored secret is NOT base64-decoded by this receiver.
Coordinate rotation with the receiver; only one active secret is supported by
the current implementation. No key provisioning or rotation was performed here.

`ICI_LICK_KEY` signs internal evidence; `ICI_SQL_CONNECTION_STRING` persists it
to SQL Server using ODBC Driver 18. `ICI_TENANT_ID` binds that service instance
to one tenant; neither tenant identity nor persistence credentials come from
unsigned caller headers. Legacy PostgreSQL environment variables are not read.
Neither is an FNB webhook credential. FNB must not receive either, Azure tokens,
Service Bus SAS keys, database credentials or the executor approval-signing key.

Signing example for FNB's sender implementation (not executed by this handover):

```python
import hashlib
import hmac
import os
from pathlib import Path

raw_body = Path("bank-message.xml").read_bytes()
secret_bytes = os.environ["ICI_WEBHOOK_SECRET"].encode("utf-8")
signature_header = "sha256=" + hmac.new(
    secret_bytes, raw_body, hashlib.sha256
).hexdigest()
# POST raw_body unchanged with X-Kore-Signature set to signature_header.
# Do not print either the secret or signature. Do not reserialize the body.
```

Preserve line endings and encoding between signing and transmission, including
CRLF in SWIFT messages. TLS verification must remain enabled. A client certificate
is not required by this application's HMAC code; any mTLS or source-IP requirement
must be agreed and verified at the actual gateway, not assumed from the hostname.

## Responses, Duplicates and Inquiry

- `201`: capture accepted; includes correlationId, evidence fields and isNew.
- `201` with `isNew=false`: existing capture key, not a second payment.
- `401`: missing/incorrect HMAC or unavailable receiver secret.
- `422`: message parse/correlation failure; investigate and correct the source data.
- `413`: repository ingress body limit exceeded (16 MiB configured).
- `404`: wrong route, old deployed version or missing queried evidence; diagnose.
- `5xx` or timeout: delivery outcome uncertain; inquire before controlled redelivery.

201 means evidence capture, NOT payment approval, credit, settlement finality,
certificate issuance, Ops email delivery or confirmed Service Bus publication.
Duplicate keys are `(uetr, source, bank_reference)` for confirmations and
`(source, account, statement_reference, statement_number)` for statements.
Durable SQL Server inserts compare the evidence content fingerprint under
transaction-held key-range locks. Identical retries append a duplicate audit
record without replacing evidence; changed-content retries fail closed and
require investigation. Keys additionally include the configured tenant ID.
Agree handling of subsequent
ACSP-to-ACSC updates using the same bank reference before go-live: the current
store is not an append-only status-history API. Do not invent new bank references
to work around this limitation. Body signatures do not expire.

Internal inquiry routes: GET `/api/v1/evidence?uetr=<UUID>` and
GET `/api/v1/evidence/statements?account=<controlled-account-id>`.
These return captured data, not independently verified bank balances. The current
repository ingress also exposes `/api/v1/evidence`, while those reads have no
application authentication. This is an access-control review blocker before
partner rollout; do not circulate inquiry links containing customer identifiers.
No gateway or authority changes were made in this task.

## FNB Ops and Treasury Ops Requirements

Ask FNB to nominate, through its established relationship channel:

1. A technical integration owner and production-support mailbox, plus incident
   escalation telephone/contact hours. No FNB email addresses are assumed here.
2. A Treasury Operations / reconciliation contact for debit, credit, charges,
   missing statements, duplicate notifications and unresolved bank references.
3. A QA/certification owner, approved test plan, current QA dates, permitted test
   accounts and written endpoint/environment mapping. QA and LIVE must not mix.
4. Its supported delivery methods (HTTPS webhook, bank API, SFTP or other approved
   channel). Email can coordinate support but is not an implemented ingestion API.
5. Exact pacs.002/CAMT/MT versions, encoding, anonymized samples, AcctSvcrRef and
   UETR mapping, debit/credit indicators, reversals, fees, sequence numbers and
   status-update rules. Confirm whether acknowledgements are sync, async or both.
6. Account-report schedule/timezone, intraday and end-of-day windows, maximum body
   size, batching constraints, retry/backoff/redelivery policy and retention period.
7. Sender egress IP ranges if allowlisting is required; TLS/mTLS requirements and
   secure webhook-key exchange/rotation procedure. Supply public trust material
   through approved channels, never private bank keys.
8. The bank's actual incident/SLA and settlement-inquiry process, certification
   acceptance criteria and named sign-off authority. No SLA values are invented.

KoreNet CRM defaults are `acbops@korenet.cloud` (Operations) and
`acbliquidityops@korenet.cloud` (Treasury / Liquidity Ops), configurable through
`CRM_OPS_DESK_EMAIL` and `CRM_TREASURY_OPS_DESK_EMAIL`. These are repository defaults,
not verified live mailbox ownership or delivery. Confirm them before FNB uses them.
Suggested support subject: `FNB inward delivery | <environment> | <correlationId>`.
Use masked account suffixes, message type, time/timezone, HTTP result and bank case
reference. Exchange unredacted statements through restricted storage, not email.

## Service Bus and Notification Ownership

FNB sends HTTPS callbacks to KoreNet. FNB does NOT need to create or publish to
KoreNet Azure Service Bus topics. If FNB offers its own event feed, obtain its
separate schema and access contract; no such external-bus adapter is implemented.

| Internal purpose | Default topic / configuration | Owner |
|---|---|---|
| Captured/duplicate confirmations, statements and network acknowledgements | `korenet-confirmation-responses` / `ICI_EVIDENCE_TOPIC` | KoreNet integration team |
| Parse/correlation and settlement errors | `korenet-settlement-errors` / `ICI_SETTLEMENT_ERROR_TOPIC` | KoreNet Treasury Ops |
| Infrastructure errors | `korenet-infrastructure-errors` / `ICI_INFRA_ERROR_TOPIC` | KoreNet Ops |
| Namespace | `SERVICE_BUS_NAMESPACE_FQDN` | KoreNet platform team; confirm live ConfigMap value |

Events include eventType, correlationId, timestampUtc, source and payload. Existing
publication is best-effort: failures are logged and do not reverse capture. This
service does not itself send Ops/Treasury emails or Teams alerts. An approved
downstream consumer must route topics to those destinations, with verified
subscriptions, RBAC, monitoring, DLQ handling and escalation ownership. Such
subscriptions/notifications were not provisioned or verified by this code change.
Never represent 201 as proof that a bank or Ops recipient received a notification.

## Release Checklist and Sources

- Build the ingestor image containing these changes and pin its immutable digest.
- Verify persistent schema for confirmations/statements/entries/system acknowledgements,
  secret projection, Service Bus routing, actual ingress and restricted evidence access.
- Verify production persistence; the app otherwise uses a development in-memory store.
   `/readyz` alone does not prove SQL Server connectivity or downstream delivery.
- Obtain required rollout approval separately; no payment execution is part of rollout.
- Run authorized QA signed/unsigned, tamper, duplicate, wrong-UETR, multi-message and
  debit/status tests; never inject synthetic confirmations into production evidence.
- Read back exact bank-originated evidence and obtain FNB's delivery sign-off.

Source contracts:
[routes](ici/app.py), [parsers](ici/parsers.py), [HMAC](ici/security.py),
[configuration](ici/config.py), [persistence](ici/store.py), [events](ici/events.py),
[deployment and ingress](../../deploy/inward-confirmation-ingestor/k8s.yaml),
[CRM desk defaults](../crm-portal/app.py).
## Institution-scoped evidence feed candidate

Apply SQL migration `002_scoped_confirmation_evidence_sqlserver.sql` before enabling this binding. Configure the server tenant, one canonical reporting BIC in `ICI_SCOPED_BANK_BIC`, and two different high-entropy secrets in `ICI_SCOPED_CAPTURE_KEY` and `ICI_SCOPED_READER_KEY`. Use independent keys for each tenant and bank binding. Keep the capture and reader credentials in separate trust groups. Serve this feed over authenticated TLS and restrict network access to approved institutional clients. Grant the service only the scoped table read and append access it requires.

Send the exact UTF-8 source bytes to `POST /api/v1/institutional-evidence/{bank}/{message_type}`. Supply `X-Kore-Institution-Signature` with `sha256=<lowercase hex>` for the HMAC-SHA256 of the UTF-8 prefix `korenet.inward-evidence.v1\n{tenant}\ncapture\n{bank}\n{message_type}\n` followed by the original body bytes. The prefix uses LF separators and the canonical lowercase tenant UUID. The embedded UETR comes from the signed body. Retrying identical evidence reuses its event ID. A changed replay against the same bank, UETR, message type and source reference returns a conflict.

Poll `GET /api/v1/institutional-evidence/{bank}?after=0&limit=100` using the reader key and the prefix `korenet.inward-evidence.v1\n{tenant}\nread\n{bank}\n{after}/{limit}/{issued}\n`. Send the same Unix seconds in `X-Kore-Issued-At`. The response contains allowlisted metadata in sequence order. Persist `nextCursor` per tenant and bank only after durable handling, and deduplicate by `eventId`. The reporting BIC identifies the authenticated submission binding. Downstream consumers must validate the evidence against the authorized instruction and verify destination posting independently.

Source candidate scope covers bank-bound inward confirmation capture. Existing PCF, Oracle, Ledger Truth and Finality, ULL, Sentinel, Flight Recorder and UV consumers need their own scoped entitlement, cursor storage and verified adapters before convergence can be claimed.
