# KoreNet: Azure Key Vault Secret Matrix and Webhook Catalog (Placeholders)

Scope
- Vault: koreconfigsa
- App Service: korenetapi-prod
- Use double-underscore keys in App Settings when binding hierarchical configuration.
- All values are placeholders; no real credentials.

Legend
- KV Secret: Name created in Azure Key Vault
- AppSetting: App Service key (double-underscore)
- Webhook: API endpoint on korenetapi-prod
- Sign: Expected signature/auth header
- Status: Referenced (exists in code/workflows) or Suggested (to standardize)

Core connection strings (Referenced)
- RabbitMQ
  - KV Secret: RabbitMQ-ConnectionString
  - AppSetting: ConnectionStrings__RabbitMQ
  - Example: amqp://korenet:password@rabbitmq:5672/
- Redis
  - KV Secret: Redis-ConnectionString
  - AppSetting: ConnectionStrings__Redis
  - Example: redis:6379,password=<redacted:rotate>,ssl=False,abortConnect=False
- FabricDb
  - KV Secret: FabricDb-ConnectionString
  - AppSetting: ConnectionStrings__FabricDb
  - Example: Server=fabricdb;Database=KoreNetFabric;User Id=sa;Password=ChangeMe123!;TrustServerCertificate=true;
- Azure Blob
  - KV Secret: Azure-Blob-ConnectionString
  - AppSetting: Azure__Blob__ConnectionString
  - Example: DefaultEndpointsProtocol=https;AccountName=storage;AccountKey=xxxx;EndpointSuffix=core.windows.net

Stripe (Referenced)
- KV Secrets: STRIPE_WEBHOOK_SECRET, STRIPE_API_KEY
- AppSettings: Stripe__WebhookSecret, Stripe__ApiKey (or env STRIPE_WEBHOOK_SECRET, STRIPE_API_KEY)
- Webhook: /api/v1/webhooks/stripe-payment-webhook
- Sign: Stripe-Signature
- Placeholders: whsec_xxx, sk_live_xxx

Coinbase (Commerce or Exchange) (Suggested)
- KV Secrets: COINBASE_API_KEY, COINBASE_API_SECRET, COINBASE_WEBHOOK_SHARED_SECRET
- AppSettings: Coinbase__ApiKey, Coinbase__ApiSecret, Coinbase__WebhookSharedSecret
- Webhook: /api/v1/webhooks/coinbase
- Sign: X-CC-Webhook-Signature
- Placeholders: cb_key_xxx, cb_secret_xxx, cb_whsec_xxx

Paystack (Suggested)
- KV Secrets: PAYSTACK_SECRET_KEY, PAYSTACK_WEBHOOK_SECRET
- AppSettings: Paystack__SecretKey, Paystack__WebhookSecret
- Webhook: /api/v1/webhooks/paystack
- Sign: x-paystack-signature
- Placeholders: ps_sk_live_xxx, ps_whsec_xxx

Binance (Suggested)
- KV Secrets: BINANCE_API_KEY, BINANCE_API_SECRET
- AppSettings: Binance__ApiKey, Binance__ApiSecret
- Webhook: (optional) /api/v1/webhooks/binance
- Sign: X-Binance-Signature (HMAC if implemented)
- Placeholders: binance_key_xxx, binance_secret_xxx

OVEX (Referenced for JWT; webhook optional)
- KV Secrets: OVEX_JWT_TOKEN
- AppSettings: Ovex__JwtToken
- Webhook: (optional) /api/v1/webhooks/ovex
- Sign: Authorization: Bearer or X-Ovex-Signature
- Placeholder: eyJxxx

OKX (Referenced)
- KV Secrets: OKX-API-KEY, OKX-SECRET-KEY, OKX-PASSPHRASE
- AppSettings: Okx__ApiKey, Okx__SecretKey, Okx__Passphrase
- Webhook: (optional) /api/v1/webhooks/okx
- Sign: X-OKX-Signature (HMAC if implemented)
- Placeholders: okx_key_xxx, okx_secret_xxx, okx_passphrase_xxx

Kraken (Suggested)
- KV Secrets: KRAKEN_API_KEY, KRAKEN_API_SECRET
- AppSettings: Kraken__ApiKey, Kraken__ApiSecret
- Webhook: (optional) /api/v1/webhooks/kraken
- Sign: X-Kraken-Signature (HMAC if implemented)
- Placeholders: kraken_key_xxx, kraken_secret_xxx

VALR (Referenced)
- KV Secrets: VALR-API-KEY, VALR-API-SECRET
- AppSettings: Valr__ApiKey, Valr__ApiSecret
- Webhook: (optional) /api/v1/webhooks/valr
- Sign: X-VALR-SIGNATURE
- Placeholders: valr_key_xxx, valr_secret_xxx

Wise (TransferWise) (Suggested; services exist)
- KV Secrets: WISE_API_TOKEN, WISE_PROFILE_ID, WISE_WEBHOOK_PUBLIC_KEY_PEM (Wise-published RSA public key for X-Signature-SHA256, bound to `Wise:WebhookPublicKeyPem`; optional `Wise:WebhookPublicKeyPemNext` during key rotation)
- AppSettings: WiseBusiness__ApiToken, WiseBusiness__ProfileId, Wise__WebhookPublicKeyPem
- Webhook: /api/v1/integrations/wise/webhooks (legacy alias /api/v1/webhooks/wise)
- Sign: X-Signature-SHA256 (RSA SHA-256 over the raw body; dedupe key is the payload SHA-256, X-Delivery-Id is recorded)
- Placeholders: wise_live_xxx, 12345678

Card processor (generic) (Suggested)
- KV Secrets: CARD_PROCESSOR_API_KEY, CARD_WEBHOOK_SECRET
- AppSettings: Card__Processor__ApiKey, Card__Webhook__Secret
- Webhook: /api/v1/webhooks/card
- Sign: X-Card-Signature (HMAC)
- Placeholders: cp_live_xxx, card_whsec_xxx

Morrison (Card issuance module) (Suggested)
- KV Secrets: MORRISON_API_KEY, MORRISON_WEBHOOK_SECRET
- AppSettings: Morrison__ApiKey, Morrison__WebhookSecret
- Webhook: /api/v1/webhooks/morrison
- Sign: X-Morrison-Signature (HMAC)
- Placeholders: morrison_live_xxx, morrison_whsec_xxx

Yellow Card (Suggested)
- KV Secrets: YELLOWCARD_API_KEY, YELLOWCARD_API_SECRET, YELLOWCARD_WEBHOOK_SECRET
- AppSettings: YellowCard__ApiKey, YellowCard__ApiSecret, YellowCard__WebhookSecret
- Webhook: /api/v1/webhooks/yellowcard
- Sign: X-YellowCard-Signature (HMAC)
- Placeholders: yc_live_key_xxx, yc_live_secret_xxx, yc_whsec_xxx

Bybit (Suggested)
- KV Secrets: BYBIT_API_KEY, BYBIT_API_SECRET
- AppSettings: Bybit__ApiKey, Bybit__ApiSecret
- Webhook: (optional) /api/v1/webhooks/bybit
- Sign: X-BYBIT-SIGN
- Placeholders: bybit_key_xxx, bybit_secret_xxx

Gate.io (Suggested)
- KV Secrets: GATEIO_API_KEY, GATEIO_API_SECRET
- AppSettings: Gateio__ApiKey, Gateio__ApiSecret
- Webhook: (optional) /api/v1/webhooks/gateio
- Sign: X-Gateio-Signature
- Placeholders: gateio_key_xxx, gateio_secret_xxx

Bitfinex (Suggested)
- KV Secrets: BITFINEX_API_KEY, BITFINEX_API_SECRET
- AppSettings: Bitfinex__ApiKey, Bitfinex__ApiSecret
- Webhook: (optional) /api/v1/webhooks/bitfinex
- Sign: X-BFX-SIGNATURE
- Placeholders: bitfinex_key_xxx, bitfinex_secret_xxx

Luno (Suggested)
- KV Secrets: LUNO_API_KEY, LUNO_API_SECRET
- AppSettings: Luno__ApiKey, Luno__ApiSecret
- Webhook: (optional) /api/v1/webhooks/luno
- Sign: X-Luno-Signature
- Placeholders: luno_key_xxx, luno_secret_xxx

Bitstamp (Suggested)
- KV Secrets: BITSTAMP_API_KEY, BITSTAMP_API_SECRET
- AppSettings: Bitstamp__ApiKey, Bitstamp__ApiSecret
- Webhook: (optional) /api/v1/webhooks/bitstamp
- Sign: X-Stamp-Signature
- Placeholders: bitstamp_key_xxx, bitstamp_secret_xxx

Vale (liquidity bridge) (Suggested)
- KV Secrets: VALE_API_KEY or VALE_JWT_TOKEN
- AppSettings: Vale__ApiKey or Vale__JwtToken
- Webhook: /api/v1/webhooks/vale
- Sign: X-Vale-Signature
- Placeholders: vale_live_xxx or vale_jwt_xxx

Generic processor (Suggested)
- KV Secrets: PROC_API_KEY, PROC_WEBHOOK_SECRET
- AppSettings: Processor__ApiKey, Processor__WebhookSecret
- Webhook: /api/v1/webhooks/processor
- Sign: X-Processor-Signature
- Placeholders: proc_live_xxx, proc_whsec_xxx

Blockchain/compliance/external (Referenced)
- TRON
  - KV Secret: TRON_API_KEY
  - AppSetting: Tron__ApiKey
  - Placeholder: tron_key_xxx
- Bitcoin RPC
  - KV Secrets: BITCOIN_RPC_USER, BITCOIN_RPC_PASSWORD
  - AppSettings: Bitcoin__Rpc__User, Bitcoin__Rpc__Password
  - Placeholders: btcuser, btcpwd
- Chainalysis
  - KV Secret: CHAINALYSIS_API_KEY
  - AppSetting: Chainalysis__ApiKey
  - Placeholder: ch_live_xxx
- Elliptic
  - KV Secret: ELLIPTIC_API_KEY
  - AppSetting: Elliptic__ApiKey
  - Placeholder: el_live_xxx
- BitGo
  - KV Secret: BITGO_ACCESS_TOKEN
  - AppSetting: Bitgo__AccessToken
  - Placeholder: bitgo_xxx
- BlockCypher
  - KV Secret: BLOCKCYPHER_TOKEN
  - AppSetting: BlockCypher__Token
  - Placeholder: bc_xxx
- PayLockX
  - KV Secret: PAYLOCKX_API_KEY
  - AppSetting: Paylockx__ApiKey
  - Placeholder: plx_live_xxx

Internal webhook-style endpoints (Referenced)
- /api/open-banking/webhooks/settlement (internal headers; no HMAC yet)
- /api/pacs/webhook (internal headers; no HMAC yet)

Notes
- Keep AlwaysOn=true; ensure Managed Identity has Key Vault Secrets User on koreconfigsa.
- Replace placeholders with production values; App Service will resolve KV refs automatically.
