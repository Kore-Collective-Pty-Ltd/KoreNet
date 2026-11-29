# FNB API Payment Enablement Escalation — Client JP5994

**To:** FNB Business Banking / API Support (Open Banking)
**From:** Bryan Maiden, Kore Collective (Pty) Ltd — KoreNet operations
**Date:** 2026-11-25
**Priority:** High — settlement-blocking
**Subject:** Payment initiation refused `AG01 TRANSACTION FORBIDDEN` on issued gateway — request entitlement enablement or clarification

---

## 1. Summary

Our OAuth2 client credentials authenticate successfully against the FNB-issued Open Banking gateway and receive a token carrying the `i_can_payments` scope. However, **every** payment instruction submitted to `POST /paymentExecution/initiate/v1` is accepted at HTTP level (HTTP 200, instructionId issued) and then **rejected asynchronously** in `retrieveReport` with:

```
groupStatus:            RJCT
paymentInformationStatus: RJCT
statusReasonInformation: [{ "reason": "AG01", "additionalInformation": "TRANSACTION FORBIDDEN" }]
```

This has been reproducible since at least **2026-09-17/18** (five instructions then; twelve more on 2026-11-24/25), across amounts from **ZAR 10.00 to ZAR 2,720,000,000.00**, all service-level codes (`SDVA`, `NURG`, `PRIOR`), `batchBooking` true/false, and both debtor accounts `63002389385` and `62890547123`. The uniformity indicates a **product/entitlement-level refusal, not a transaction-validation issue**.

We are requesting FNB to either:

1. **Enable payment initiation** on client profile `JP5994` at `api.p.fnb.co.za/apigateway`, or
2. Confirm that this profile is a **read-only/test profile** and issue the **correct entitled credentials or endpoint** for payment initiation (e.g., the production `paymentExecution` product, RTC, or PayShap proxy endpoints — all of which currently return 404 on this gateway).

## 2. Integration details

| Field | Value |
|---|---|
| Client ID | `JP5994` |
| OAuth token endpoint | `https://api.p.fnb.co.za/apigateway/oauth2/token/v2` |
| Grant type | `client_credentials` (no scope parameter — FNB issues scopes) |
| Scopes observed on issued token | `i_can_consolidate_payment`, `i_can_payments`, `i_can`, `i_can_payshap`, `i_can_tran_hist`, `i_can_call_statement_service`, `i_can_create_notification_service`, `i_can_collections` |
| Payment endpoint used | `POST https://api.p.fnb.co.za/apigateway/paymentExecution/initiate/v1` |
| Status endpoint used | `GET https://api.p.fnb.co.za/apigateway/paymentExecution/retrieveReport/v1/{instructionId}` |
| Debtor accounts tested | `63002389385`, `62890547123` |
| Payload contract | pain.001-shaped credit transfer per FNB-issued `KORE_COLLECTIVE.yaml` OpenAPI contract — `groupHeader`, `paymentInformation` with `debtor`, `debtorAccount`, `creditTransferTransactionInformation` (`endToEndId`, `amount`, `creditor`, `creditorAccount`, `creditorAgent.branchId`, `remittanceInformationUnstructured`), `X-Idempotency-ID` header |

## 3. Evidence — sample rejected instruction

**Initiate request** (abbreviated):

```json
POST /apigateway/paymentExecution/initiate/v1
Authorization: Bearer <token>
X-Idempotency-ID: JP5994-probe-...

{
  "groupHeader": {
    "messageId": "API.PAY.261124.180828.302",
    "creationDateTime": "2026-11-24T18:08:28.302Z",
    "initiatingPartyName": "Kore Collective",
    "initiatingPartyBIC": "FIRNZAJJXXX",
    "totalNumberOfTransactions": 1,
    "totalControlSum": 3000.0
  },
  "paymentInformation": [{
    "paymentInformationId": "API.PAY.261124.180828.302",
    "paymentInformationMethod": "TRF",
    "batchBooking": true,
    "numberOfTransactions": 1,
    "controlSum": 3000.0,
    "paymentTypeInformationServiceLevelCode": "SDVA",
    "requestedExecutionDate": "2026-11-24",
    "debtor": { "name": "Kore Collective" },
    "debtorAccount": { "accountNumber": "63002389385", "accountType": "CACC" },
    "creditTransferTransactionInformation": [{
      "endToEndId": "NCD-MER2CAP-ZAR3000-FNBEXEC-TEST",
      "amount": { "currency": "ZAR", "value": 3000.0 },
      "creditor": { "name": "Kore Collective" },
      "creditorAccount": { "accountNumber": "1053597150", "accountType": "CACC" },
      "creditorAgent": { "branchId": "250655" },
      "remittanceInformationUnstructured": "..."
    }]
  }]
}
```

**Initiate response:** HTTP 200 — `{"instructionId": "JP5994-JP5994-payments-jsonv1-d1a72d4f-4bbb-47f6-92a8-e605eb1d1a11"}`

**Report response** (`retrieveReport/v1/...d1a72d4f...`):

```json
{
  "instructionId": "JP5994-JP5994-payments-jsonv1-d1a72d4f-4bbb-47f6-92a8-e605eb1d1a11",
  "groupHeader": { "messageId": "97a10151-a998-4c26-a27f-308288961ff9", "initiatingPartyName": "Kore Collective", "initiatingPartyBIC": "FIRNZAJ0XXXX", "totalControlSum": 3000.0 },
  "originalGroupHeader": { "originalMessageId": "API.PAY.261124.180828.302", "originalInitiatingPartyBIC": "FIRNZAJJXXX", "originalTotalControlSum": 3000.0 },
  "groupStatus": "RJCT",
  "originalPaymentInformation": [{
    "originalPaymentInformationId": "API.PAY.261124.180828.302",
    "paymentInformationStatus": "RJCT",
    "statusReasonInformation": [{ "reason": "AG01", "additionalInformation": "TRANSACTION FORBIDDEN" }],
    "transactionInfoAndStatus": []
  }]
}
```

Identical `AG01` rejections observed on all of the following instructionIds (all ZAR, all `RJCT`):

| InstructionId (suffix) | Amount | Debtor account |
|---|---|---|
| `...d1a72d4f` | 3,000 | 62890547123 |
| `...32dd37c5` | 3,000 | 63002389385 |
| `...3e3c9f3c` | 59,100,552 | 62890547123 |
| `...6b3118df` | 4,100,000 | 62890547123 |
| `...82f19525` | 500,000,000 | 62890547123 |
| `...16abea48` | 2,720,000,000 | 62890547123 |
| `...5cbd272d` | 5,000,000 | 62890547123 |
| `...59c1c303` | 7,777,777.77 | 62890547123 |
| `...fba514c3` | 7,777,777.77 | 62890547123 |
| `...be570483` (NURG probe) | 10 | 63002389385 |
| `...32fcd424` (PRIOR probe) | 10 | 63002389385 |
| `...5fd53b43` (SDVA probe) | 10 | 63002389385 |

## 4. What we have ruled out

- **Not authentication** — OAuth2 token issued successfully; `retrieveReport` works (reads succeed).
- **Not scopes** — issued token already carries `i_can_payments`, `i_can_payshap`, `i_can_consolidate_payment`.
- **Not amount limits** — ZAR 10.00 probes rejected identically to ZAR 2.72B.
- **Not service level** — `SDVA`, `NURG`, `PRIOR` all rejected identically.
- **Not debtor account** — both `63002389385` and `62890547123` rejected identically.
- **Not payload shape** — payload conforms to the issued OpenAPI contract; validation errors would return synchronous 4xx, not async AG01.
- **Not a KoreNet-side defect** — the same AG01 was observed and documented on 2026-09-18, before recent platform changes.

## 5. What we believe is needed

One of the following, whichever applies to profile `JP5994`:

1. **Payment product activation** — enable the `paymentExecution` (pain.001 credit transfer) product on this client profile and bind it to the intended debtor account(s).
2. **Entitlement clarification** — if `JP5994` is a QA/sandbox profile, confirm and provide the **production** client credentials + endpoint.
3. **Correct API surface** — if payments must use RTC/PayShap proxy or host-to-host channels rather than `paymentExecution`, provide the entitled endpoint paths and credential set (the `/v1/payments/rtc`, `/v1/eft/payments`, `/payshap/*` paths currently return 404 on this gateway).
4. **Transport requirement** — if payment initiation requires an FNB-issued mutual-TLS client certificate in addition to OAuth2, advise the enrolment process (we hold `fnb-transport-key-pem` but no FNB-issued certificate pair).
5. **Trusted-CA enrolment (alternative to per-cert issuance)** — KoreNet operates its own mTLS issuing CA for fleet/edge transport. If FNB supports enrolling a customer CA as a trust anchor for client certificates, we can self-issue thereafter; otherwise please issue the standard FNB client certificate pair. Either path is acceptable — we only need *a* trusted credential, not a specific one.
6. **IP allowlisting for the RTC/ISO surfaces** — `api.fnbconnect.co.za` currently returns `403 forbidden by administrative rules` (IP/geo allowlist) and `integration.fnb.co.za` does not resolve publicly. If these are the entitled payment surfaces, please allowlist our egress IP — we can provide a **static NAT egress IP** on request, or supply the IP ranges your allowlist expects. *Current egress IPs (AKS managed outbound, Standard SKU static — stable for the cluster load balancer lifetime): **`4.156.232.176`, `48.216.145.180`, `48.216.137.226`, `13.92.69.153`, `135.237.67.215`, `128.203.68.11`**. SNAT may source from any of the six — please allowlist all six /32s, or advise if a single pinned IP is required (a NAT Gateway with one static IP can be provisioned).*

## 6. Business impact

Kore Collective operates a licensed settlement platform routing ZAR treasury payments on behalf of institutional clients. Approximately **ZAR 3.4 billion** in client instructions is currently queued behind this entitlement gap (breakdown available under NDA). Every day without resolution extends settlement SLA breaches for named beneficiaries.

We can provide, on request: full request/response captures, token scope dumps, the issued OpenAPI contract reference (`KORE_COLLECTIVE.yaml`), and a screen-share walkthrough of the live rejection.

## 7. Contact

Bryan Maiden — Kore Collective (Pty) Ltd
Operations: KoreNet platform
Reply-to: this thread / bryan@korenet.cloud

---

*Attachments available on request: retrieveReport JSON captures for all 12 instructionIds, OAuth token introspection, KORE_COLLECTIVE.yaml contract extract.*
