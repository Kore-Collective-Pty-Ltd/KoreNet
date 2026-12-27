# Payment initiation for approval

The gateway exposes `payments.initiate` over MCP and `POST /tool/payments.initiate` over REST. Direct MCP also supports `payments_initiate`. The ChatGPT edge only exposes the dotted name. A successful call creates an approval request in the existing KoreNet API and may notify approvers. It never votes, reserves, dispatches or settles. Do not use a production instruction for a smoke test.

## Activation

Deploy the approval service change before the gateway. The API must accept delegated Entra access tokens for its own audience, expose a subject claim, and have a configured integrity key, shared cache and applicable bank_transfer approval rule. This change grants no permissions and supplies no rules.

| Component | Required configuration |
| --- | --- |
| ChatGPT Entra edge | Set PAYMENT_GATEWAY_CLIENT_ID to the gateway app ID. Use the existing confidential client credential and delegated consent for the gateway KoreNet.Write scope. Use an HTTPS MCP_UPSTREAM. |
| Approval API | Use the existing Entra authentication scheme at `/api/Approval/delegated-initiation`. Set `Approvals__Delegation__GatewayClientId` to the gateway app UUID, `Approvals__Delegation__Audience` to the approval resource audience and `Approvals__Delegation__Scope` to the delegated scope name. Only accept an audience already registered on the API. Check the Redis pending queue with two distinct approvals in staging. |
| Gateway | Use the existing ENTRA_TENANT_ID, ENTRA_CLIENT_ID and AZURE_FEDERATED_TOKEN_FILE for on-behalf-of exchange. Set PAYMENT_APPROVAL_ORIGIN to the trusted HTTPS API origin without a trailing slash and PAYMENT_APPROVAL_SCOPE to its delegated api:// resource scope. |
| Mandates | Mount a read-only PAYMENT_MANDATES_FILE from the authoritative, revocation-aware mandate registry. The gateway reads it on each request. Remove revoked rows and keep only current enabled entries. Never source it from chat. |
| Journal | Mount PAYMENT_JOURNAL_DIR on a dedicated persistent volume shared by all replicas with exclusive mkdir, fsync and atomic rename. Restrict access to the gateway. Preserve it on rollback. |

The UTF-8 mandate file is a JSON array. Each row binds an opaque mandateId to tenantId and objectId (Entra UUIDs), debtorAccountId, creditorAccountId, consentId (opaque registry IDs), currency (ZAR), maxAmount (two-decimal string), routes (array), expiresAt (UTC ISO timestamp) and enabled (true). Require a unique match. The registry owner must validate consent and both account identities before publication. No bank credentials or account numbers belong in this file or tool arguments.

## Calling and reconciliation

Provide mandateId, amount as a positive two-decimal string, currency ZAR, reference, route (OPEN_BANKING_QUANTUM or KORENET_API_V13), settlement T+0 and a fresh idempotencyKey UUID for each independent instruction. An optional correlationId UUID identifies the attempt. The requested route and timing are preserved in the approval metadata only. No alternative rail is selected.

The first response includes the original pending receipt, its approval threshold and expiry, and dispatched=false. A replay returns that historical receipt with replayed=true. Check current status using the requestId in the approval system. Never infer current approval or credit from a replay.

Reuse the same key for retries. A changed instruction conflicts for the same tenant and user. Historical receipts remain accessible to that user after mandate expiry. They grant no new authority. Monitor free space and inode counts on the journal volume. Expand or migrate the journal with writers quiesced and verify every claim and receipt before switching mounts. Never prune claims on a timer. After a claim without a valid receipt, reconcile the original correlation ID against the approval service, its audit and pending requests. Do not change keys, delete locks or retry manually until the outcome is resolved. A failed response may occur after approvers were notified.

Verify with TypeScript compilation, the gateway paymentInitiation.test.cjs tests, the edge test_payment_initiation.py tests and PaymentInitiationApprovalTests in KoreNet.API.Tests. For rollback, remove the edge exposure and disable the mandate mount. Reconcile any outstanding approvals separately.
