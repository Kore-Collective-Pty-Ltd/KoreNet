Post-payment report gRPC client (postpaymentreport)

Overview
- Triggers the App Service gRPC method that generates the consolidated post-payment documentation pack for a settled transfer.
- Inputs: UETR, PID, risk override, post-payment release flags.
- Output: JSON response from the service which should include job/report identifiers or links.

File
- Tools/postpaymentreport_client.py

Prereqs
- Python 3.12+
- pip install grpcio

Environment variables
- KORENET_UETR: UETR if not passed as argv
- KORENET_PID: PID if not passed as argv
- KORENET_RISK_OVERRIDE: true/false (default: true)
- KORENET_POST_PAYMENT_RELEASE: true/false (default: true)
- KORENET_GRPC_TARGET: default api.korenet.cloud:443
- KORENET_GRPC_AUTHORITY: default api.korenet.cloud
- KORENET_PROD_TOKEN: Bearer token if required
- KORENET_REPORTS_PKG: package name (default payments.docs.v1)
- KORENET_REPORTS_SVC: service name (default PostPaymentReports)
- KORENET_REPORTS_METHOD: method name (default PostPaymentReport)

Usage
- With args:
  python3 Tools/postpaymentreport_client.py bfj-20250913-uetr-094206 BFJ-20250913094206
- With env:
  export KORENET_UETR=bfj-20250913-uetr-094206
  export KORENET_PID=BFJ-20250913094206
  python3 Tools/postpaymentreport_client.py

Notes
- The client uses a dynamic unary-unary call, so ensure package/service/method envs match the deployed App Service gRPC signature.
- Adds x-idempotency-key metadata: UETR:{uetr}|PID:{pid}.
- If the response contains URLs, download the PDFs separately and verify contents (release notes with 4 signatures, MT103 + ACK, PACS, compliance, reconciliation, consolidated pack).
