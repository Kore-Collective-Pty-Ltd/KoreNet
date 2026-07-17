# FNB domestic RTC / PayShap API (KoreNet mapping)

FNB Open Banking hosts (operator-provided):

| Environment | Base URL |
|-------------|----------|
| Production API | `https://api.fnb.co.za/` |
| Connect (RTC / PayShap) | `https://api.fnbconnect.co.za/` |
| Integration / UAT | `https://integration.fnb.co.za/` |

## FNB paths

| Method | FNB path | Purpose |
|--------|----------|---------|
| POST | `/payments/rtc` | Real-Time Clearing (domestic ZAR, same day) |
| POST | `/payments/immediate` | Immediate payment |
| POST | `/eft/payments` | EFT domestic |
| GET | `/payments/status/{instructionId}` | Instruction status |
| GET | `/payments/history` | Payment history |

OAuth token (typical): `POST {BaseUrl}/auth/oauth2/token` with scope `payments rtc payshap`.

## KoreNet proxy routes

Authenticated (`Bearer` JWT). These call FNB using `FnbApi__*` configuration.

| KoreNet | FNB |
|---------|-----|
| `POST /api/v1/fnb/payments/rtc` | `POST {RtcBaseUrl}/payments/rtc` |
| `POST /api/v1/fnb/payments/immediate` | `POST {RtcBaseUrl}/payments/immediate` |
| `POST /api/v1/fnb/eft/payments` | `POST {RtcBaseUrl}/eft/payments` |
| `GET /api/v1/fnb/payments/status/{instructionId}` | `GET {RtcBaseUrl}/payments/status/{instructionId}` |
| `GET /api/v1/fnb/payments/history` | `GET {RtcBaseUrl}/payments/history` |

Orchestrator RTC rail (existing): `POST /api/v1/rtc/submit` � when `FnbApi:RtcLive=true` and OAuth credentials are present, submits via FNB Connect instead of returning `PAYSHAP_PRODUCTION_BACKEND_UNAVAILABLE`.

## Configuration (`appsettings` / Helm)

```json
"FnbApi": {
  "BaseUrl": "https://api.fnb.co.za",
  "ConnectBaseUrl": "https://api.fnbconnect.co.za",
  "IntegrationBaseUrl": "https://integration.fnb.co.za",
  "RtcBaseUrl": "https://api.fnbconnect.co.za",
  "RtcLive": true,
  "RtcOAuthScope": "payments rtc payshap",
  "RtcPaymentPath": "/payments/rtc",
  "ImmediatePaymentPath": "/payments/immediate",
  "EftPaymentPath": "/eft/payments",
  "PaymentStatusPath": "/payments/status/{instructionId}",
  "PaymentHistoryPath": "/payments/history"
}
```

UAT: set `FnbApi__RtcBaseUrl` and `FnbApi__BaseUrl` to `https://integration.fnb.co.za` (or split token host vs payment host per FNB pack).

## R10k BW Maiden retry (domestic RTC)

Use domestic RTC, not cross-border ISO20022 pain.001:

```http
POST /api/v1/fnb/payments/rtc
Authorization: Bearer <jwt>
Content-Type: application/json

{
  "instructionId": "2e95ab24-459c-4914-b281-b3f828af3b89",
  "senderAccount": "62792142095",
  "beneficiaryAccount": "63143136273",
  "beneficiaryName": "BW Maiden",
  "amount": 10000,
  "currency": "ZAR",
  "reference": "KC-FNB-BW-MAIDEN-10K-PASA-T0",
  "uetr": "2e95ab24-459c-4914-b281-b3f828af3b89",
  "koreId": "KORE-FNB-10K-A0EAD0FBFF",
  "correlationId": "SOV-FNB-BW-10K-A75CC6F02774"
}
```

Prerequisites: `FnbApi__ClientId` / `FnbApi__ClientSecret` on the API pod (Key Vault CSI or portal upload). See `docs/ops/fnb-oauth-keyvault-runbook.md`.
