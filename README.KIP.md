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

Bank styles available: hsbc_hk, absa, citi

Notes:
- Field 70 includes KoreID; Field 72 includes /ACK/REQUEST ACKNOWLEDGMENT.
- Non-ZA beneficiaries are classified as international; ZA as domestic.
- Message format continuity is enforced across the workflow.
