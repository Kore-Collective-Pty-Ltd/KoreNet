

Production Resync with LICK Authentication

HMAC mode (preferred)
- Source secret: Azure Key Vault 'koreconfigsa' secret name 'KORE-LICK-HMAC-KEY' (exported into env as LICK_HMAC_SECRET, base64 or raw)
- Env:
  - LICK_AUTH_MODE=hmac
  - LICK_HMAC_SECRET=<value from KORE-LICK-HMAC-KEY>
  - KORENET_API_URL=https://api.korenet.cloud/api/v1
  - KIP_OUT_DIR=kip_out_resync
- Run:
  PYTHONPATH=. python Scripts/resync_all_payments_with_kip.py --page-size 1000 --layout slip --since 2025-01-01

Bearer mode
- Env:
  - LICK_AUTH_MODE=bearer
  - LICK_BEARER=...
- Run:
gRPC transport (default)
- Env:
  - RESYNC_TRANSPORT=grpc|rest|auto (default grpc)
  - FABRIC_GRPC_URL=fabric.korenet.cloud:443 (fallback to SENTINEL_GRPC_URL)
  - LICK_AUTH_MODE=hmac
  - LICK_HMAC_SECRET=<from Key Vault KORE-LICK-HMAC-KEY>
- Run:
  PYTHONPATH=. RESYNC_TRANSPORT=grpc FABRIC_GRPC_URL=fabric.korenet.cloud:443 python Scripts/resync_all_payments_with_kip.py --page-size 1000 --layout slip --since 2025-01-01

  PYTHONPATH=. python Scripts/resync_all_payments_with_kip.py --force

Pagination, retries, idempotency
- The resync uses gRPC Fabric by default for history with pagination, and can fall back to REST in auto mode. It retries on transient failures, and skips already generated packs unless --force is used.
- Use --since/--until to limit time window.

Append third-party PDFs
- Add multiple --append-pdf flags to include external PDFs into the consolidated pack.


Resync all historical payments with KIP (LICK authorized)
- Env:
  - KORENET_API_URL=https://api.korenet.cloud/api/v1
  - LICK_BEARER=... (or LICK_TOKEN=...)
  - KIP_OUT_DIR=kip_out_resync (optional)
  - KIP_BANK_STYLE=hsbc_hk (optional)
  - KIP_LAYOUT=slip|full (optional)
  - KIP_OFFLINE_PAYMENTS_JSON=/path/to/offline_payments.json (fallback)
- Run:
  python Scripts/resync_all_payments_with_kip.py
- Output: Consolidated packs under KIP_OUT_DIR with an index json of generated packs.
- Optional:
  - KIP_FORCE_OFFLINE=1 to always use KIP_OFFLINE_PAYMENTS_JSON



KIP Packs

Usage
- Generate full pack:
  python -m kip_pack.cli generate --pid P1 --uetr U1 --trn T1 --amount 100000 --ccy USD --sender-bic ABCDUS33 --receiver-bic CITIUS33 --ordering "Kore Treasury" --beneficiary-name "Acme Corp" --beneficiary-account 1234567890 --kore-id KORE-TXN-AAAA1111-BBBB --mode swift --beneficiary-country ZA --bank-style hsbc_hk --out-dir kip_out_hsbc
- Generate slip layout:
  python -m kip_pack.cli generate --pid P2 --uetr U2 --trn T2 --amount 50000 --ccy ZAR --sender-bic SBZAZAJJ --receiver-bic FIRNZAJJ --ordering "Kore Treasury" --beneficiary-name "Acme SA" --beneficiary-account 9876543210 --kore-id KORE-TXN-CCCC2222-DDDD --mode swift --beneficiary-country ZA --bank-style barclays --layout slip --out-dir kip_out_barclays
- Post-payment report:
  python -m kip_pack.cli postpaymentreport --pid P3 --uetr U3 --trn T3 --amount 2500 --ccy EUR --sender-bic DEUTDEFF --receiver-bic BUKBGB22 --ordering "Kore Treasury EU" --beneficiary-name "Acme EU" --beneficiary-account 1122334455 --kore-id KORE-TXN-EEEE3333-FFFF --mode iso --beneficiary-country DE --bank-style standard_bank --layout slip --out-dir kip_out_standard_bank

Bank styles
- Available: hsbc_hk, absa, citi, bper, barclays, standard_bank, nedbank, capitec, fnb
- Templates live in kip_pack/templates/*.json and support:
  company_name, registration_number, header_title, footer_text, theme_color, bank_display_name, logo_path, header_bar_color, accent_color, font_family, body_font_size, heading_font_size, footer_font_size, slip_layout, header_compact

Compliance and validators
- SWIFT MT103 Field 70 includes KoreID (from KoreIdService)
- Field 72 includes /ACK/REQUEST ACKNOWLEDGMENT
- Beneficiary account must be numeric
- Append external PDFs to the consolidated pack:
  python -m kip_pack.cli generate --pid P4 --uetr U4 --trn T4 --amount 123 --ccy USD --sender-bic CITIUS33 --receiver-bic BUKBGB22 --ordering "Kore Treasury" --beneficiary-name "Example Ltd" --beneficiary-account 1234567890 --kore-id KORE-TXN-XXXX0000-YYYY --mode swift --beneficiary-country US --bank-style citi --layout full --append-pdf /path/to/invoice.pdf --append-pdf /path/to/receipt.pdf --out-dir kip_out_citi
- ZA beneficiaries marked domestic; non-ZA international
- Format continuity enforced: swift or iso end-to-end

Tracer configuration
- Env vars at runtime:
  SENTINEL_BEARER, SENTINEL_GRPC_URL (default https://sentinel.korenet.cloud:443), SENTINEL_MODE (rest|grpc|mock; default rest)
- Tests default to mock mode; production set rest or grpc

Outputs
- Each run produces: PDF, DOCX, JSON, CSV under --out-dir
- Slip layout renders a concise slip cover then a full pack

Branding
- Kore Collective registration number 2020/118214/07 is included in templates
- Optional logo_path supported; do not commit proprietary assets
KIP Pack – Generation, Tracing, and Post-Payment Reports

Environment variables:
- KORENET_API_URL (default: https://api.korenet.cloud/api/v1)
- SENTINEL_GRPC_URL (default: https://sentinel.korenet.cloud:443)
- SENTINEL_BEARER
- SENTINEL_MODE: rest|grpc|mock (default rest)

Tracer level presets:
- standard: hummingbird:3, sniffsniff:3, ledger:3
- deep: hummingbird:4, sniffsniff:4, ledger:5
- downstream: ledger:deep, sniffsniff:5

CLI examples:
- python -m kip_pack.cli generate --bank-template hsbc_hk --mode swift --ccy USD --beneficiary-country HK --uetr 111... --pid PID123 --out kip_out_hsbc
- python -m kip_pack.cli postpaymentreport --uetr 111... --pid PID123 --levels deep --bank-template citi

Notes:
- Letterhead includes Kore Collective registration number 2020/118214/07.
- MT103 Field 70 must include KoreID; Field 72 must include /ACK/REQUEST ACKNOWLEDGMENT.
- Beneficiary account numbers must be numeric; ZA=domestic, others=international classification.

# KIP Pack

Consolidated transaction documentation packs (PDF/DOCX/JSON/CSV) including SWIFT MT103 or ISO 20022 PACS.008, validators, traces, and bank-styled letterheads.

Company registration: 2020/118214/07

## Environment

- SENTINEL_BEARER: bearer token for Sentinel tracer (required for live traces)
- SENTINEL_GRPC_URL: default https://sentinel.korenet.cloud:443
- SENTINEL_MODE: grpc|rest|mock (default rest)
- KORENET_API_URL: default https://api.korenet.cloud/api/v1

## CLI

Two modes:
- generate: build a pack from provided parameters
- postpaymentreport: build a post-payment report pack using UETR/PID inputs

Examples:
- python -m kip_pack.cli generate --pid TEST-001 --uetr 11111111-1111-1111-1111-111111111111 --trn TRN001 --amount 50000 --ccy ZAR --sender-bic KORENETVXXX --receiver-bic ABSAZAJJXXX --ordering "Kore Treasury" --beneficiary-name "ACME ZA" --beneficiary-account 1234567890 --kore-id KORE-TXN-ABCDEFGH-ABCD --mode swift --beneficiary-country ZA --bank-style absa --out-dir kip_out
- python -m kip_pack.cli postpaymentreport --pid TEST-002 --uetr 22222222-2222-2222-2222-222222222222 --amount 1000000 --ccy USD --sender-bic KORENETVXXX --receiver-bic CITIUS33XXX --ordering "Kore Treasury" --beneficiary-name "ACME US" --beneficiary-account 9876543210 --kore-id KORE-TXN-HGFEDCBA-DCBA --mode swift --beneficiary-country US --bank-style citi --out-dir kip_out

Bank styles available: hsbc_hk, absa, citi, bper, barclays, standard_bank, nedbank, capitec, fnb

Layout:
- Use --layout slip to generate a compact bank-branded payment slip followed by the full comprehensive pack.
- Default is --layout full; templates can set slip_layout=true to default to slip cover.

Template fields (JSON):
- company_name, registration_number, header_title, footer_text, theme_color, bank_display_name
- header_bar_color, accent_color, font_family, body_font_size, heading_font_size, footer_font_size
- slip_layout (bool), header_compact (bool), logo_path (optional path; not committed)

Notes:
- Field 70 includes KoreID; Field 72 includes /ACK/REQUEST ACKNOWLEDGMENT.
- Non-ZA beneficiaries are classified as international; ZA as domestic.
- Message format continuity is enforced across the workflow.
- All documents include registration number 2020/118214/07.
