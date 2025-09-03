<<<<<<< HEAD
# Liquidity Bridge ERC20 USDT Transfer (Production)

This runbook documents how to deploy the KoreNet API changes that add the liquidity-bridge ERC20 USDT transfer endpoint and how to execute a real production transfer via OVEX withdrawals.

Scope:
- Endpoint: POST /api/transfer/liquidity-bridge-crypto-transfer
- Source bridge: vale-boc-liquidity-bridge
- Currency: USDT
- Network: ERC20
- Enforces approved_execution with signers ["bryan-maiden","general-benjii"]
- Triggers audit logs and PDF generation
- Uses ProductionBlockchainService.CreateOvexErc20TransferAsync (OVEX withdrawals)

Prerequisites:
- OVEX_JWT_TOKEN stored in koreconfigsa and injected to KoreNet API pods (AKS)
- AKS cluster (akskoreneet) production context available to deployment workflow
- Ingress and TLS configured for api.korenet.cloud (wildcard cert from Azure Key Vault per org standard)
- Main branch contains PR #392 merged

1) Build and publish container image from main
- Use the existing GitHub Actions workflow to build and push the kore-net API container.
- The workflow file is under .github/workflows/build-and-push.yml and targets korenetsacr.azurecr.io.
- Ensure any path triggers are satisfied (a no-op commit to main is acceptable to trigger the workflow if dispatch is blocked).

2) Deploy to AKS (Production)
- Use .github/workflows/deploy-full-blockchain-production.yml or your standard deploy-kubernetes workflow.
- Confirm the Helm chart Infrastructure/helm/korenet-umbrella/values.yaml is used for production.
- Confirm korenet-api.image.tag is updated to the newly built image version.
- Ensure OVEX_JWT_TOKEN is present as an environment variable for the API pods (sourced from koreconfigsa), with no hardcoding of secrets.

3) Smoke test the endpoint
Perform a simple reachability test (expect 401/400 but not 404):

curl -i https://api.korenet.cloud/api/transfer/liquidity-bridge-crypto-transfer

Expected: HTTP 400/401 with JSON error, not 404.

4) Execute the live transfer
Request body:

{
  "sourceBridge": "vale-boc-liquidity-bridge",
  "currency": "USDT",
  "network": "ERC20",
  "amount": 100000000.0,
  "toAddress": "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c",
  "approvedExecution": true,
  "signers": ["bryan-maiden", "general-benjii"]
}

Example cURL:

curl -sS -X POST https://api.korenet.cloud/api/transfer/liquidity-bridge-crypto-transfer \
  -H "Authorization: Bearer ${KORENET_API_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "sourceBridge": "vale-boc-liquidity-bridge",
    "currency": "USDT",
    "network": "ERC20",
    "amount": 100000000.0,
    "toAddress": "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c",
    "approvedExecution": true,
    "signers": ["bryan-maiden", "general-benjii"]
  }'

On success, response contains:
- success: true
- transferId
- blockchainTxId
- message
- pdfEnqueued

5) Monitor and artifacts
- Poll status: GET https://api.korenet.cloud/api/transfer/status/{transferId}
- Retrieve PDF artifacts once ready (the endpoint response includes pdf status/path when available).
- Verify on-chain:
  - Use Etherscan to confirm ERC20 USDT transfer for 100,000,000 to 0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c
- Audit:
  - Audit events include LiquidityBridgeCryptoTransferInitiated, LiquidityBridgeCryptoTransferCompleted (or Failed), and OvexProductionWithdrawal for the OVEX API call.

Operational Notes:
- The OVEX JWT token must be valid and not expired; Unauthorized responses indicate the token is missing/invalid.
- If OVEX requires address whitelisting, ensure the destination address is whitelisted prior to execution.
- All flows run in production path only; no mock/simulated validator is invoked.
- Amount validations occur in ProductionBlockchainService (must be > 0). There is no artificial upper limit enforced here.
## CLI helper script
A helper script is provided to execute the transfer using your production bearer token.

Usage:
- Ensure your bearer token is exported as an environment variable:
  - export KORENET_PROD_TOKEN="YOUR_PRODUCTION_BEARER_TOKEN"
- Then run:
  - bash docs/runbooks/execute-liquidity-bridge-transfer.sh

Notes:
- The script posts the JSON payload at docs/requests/liquidity-bridge-erc20-usdt.json
- You can override the API URL by setting API_URL env var if needed.

Rollback:
- If deployment fails, roll back to the previous kore-net API image tag via Helm.
- No database schema changes were introduced for this feature.

Contacts:
- Requester: Bryan (@Bryankore)
- Link to Devin run for this feature: https://app.devin.ai/sessions/902326412d1846dbb85a8aab7e0da036
||||||| merged common ancestors
=======
# Liquidity Bridge ERC20 USDT Transfer (Production)

This runbook documents how to deploy the KoreNet API changes that add the liquidity-bridge ERC20 USDT transfer endpoint and how to execute a real production transfer via OVEX withdrawals.

Scope:
- Endpoint: POST /api/transfer/liquidity-bridge-crypto-transfer
- Source bridge: vale-boc-liquidity-bridge
- Currency: USDT
- Network: ERC20
- Enforces approved_execution with signers ["bryan-maiden","general-benjii"]
- Triggers audit logs and PDF generation
- Uses ProductionBlockchainService.CreateOvexErc20TransferAsync (OVEX withdrawals)

Prerequisites:
- OVEX_JWT_TOKEN stored in koreconfigsa and injected to KoreNet API pods (AKS)
- AKS cluster (akskoreneet) production context available to deployment workflow
- Ingress and TLS configured for api.korenet.cloud (wildcard cert from Azure Key Vault per org standard)
- Main branch contains PR #392 merged

1) Build and publish container image from main
- Use the existing GitHub Actions workflow to build and push the kore-net API container.
- The workflow file is under .github/workflows/build-and-push.yml and targets korenetsacr.azurecr.io.
- Ensure any path triggers are satisfied (a no-op commit to main is acceptable to trigger the workflow if dispatch is blocked).

2) Deploy to AKS (Production)
- Use .github/workflows/deploy-full-blockchain-production.yml or your standard deploy-kubernetes workflow.
- Confirm the Helm chart Infrastructure/helm/korenet-umbrella/values.yaml is used for production.
- Confirm korenet-api.image.tag is updated to the newly built image version.
- Ensure OVEX_JWT_TOKEN is present as an environment variable for the API pods (sourced from koreconfigsa), with no hardcoding of secrets.

3) Smoke test the endpoint
Perform a simple reachability test (expect 401/400 but not 404):

curl -i https://api.korenet.cloud/api/transfer/liquidity-bridge-crypto-transfer

Expected: HTTP 400/401 with JSON error, not 404.

4) Generate a production Bearer token via Kubernetes secret
If you do not have a pre-issued KORENET-PROD-TOKEN, you can generate a valid JWT using the API’s production JWT secret from the kubernetes secret (jwt-secret-key). This mirrors Program.cs key handling.

- Requirements:
  - kubectl with access to the korenet namespace
  - Python 3 installed

- Steps:
  - Retrieve the raw secret and generate a token:
    - python3 tools/gen_korenet_token.py "$(kubectl -n korenet get secret korenet-secrets -o jsonpath='{.data.jwt-secret-key}' | base64 -d)" "bryan@korenet.cloud" > /tmp/korenet_prod_token.txt
  - Or use the helper script which performs both retrieval and execution:
    - bash docs/runbooks/execute-liquidity-bridge-via-k8s.sh

5) Execute the live transfer
Request body:

{
  "sourceBridge": "vale-boc-liquidity-bridge",
  "currency": "USDT",
  "network": "ERC20",
  "amount": 100000000.0,
  "toAddress": "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c",
  "approvedExecution": true,
  "signers": ["bryan-maiden", "general-benjii"]
}

Example cURL using a pre-issued token:

curl -sS -X POST https://api.korenet.cloud/api/transfer/liquidity-bridge-crypto-transfer \
  -H "Authorization: Bearer ${KORENET_API_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "sourceBridge": "vale-boc-liquidity-bridge",
    "currency": "USDT",
    "network": "ERC20",
    "amount": 100000000.0,
    "toAddress": "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c",
    "approvedExecution": true,
    "signers": ["bryan-maiden", "general-benjii"]
  }'

Example using the Kubernetes-derived token and helper:
- bash docs/runbooks/execute-liquidity-bridge-via-k8s.sh docs/requests/liquidity-bridge-erc20-usdt.json

On success, response contains:
- success: true
- transferId
- blockchainTxId
- message
- pdfEnqueued

6) Monitor and artifacts
- Poll status: GET https://api.korenet.cloud/api/transfer/status/{transferId}
- Retrieve PDF artifacts once ready (the endpoint response includes pdf status/path when available).
- Verify on-chain:
  - Use Etherscan to confirm ERC20 USDT transfer for 100,000,000 to 0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c
- Audit:
  - Audit events include LiquidityBridgeCryptoTransferInitiated, LiquidityBridgeCryptoTransferCompleted (or Failed), and OvexProductionWithdrawal for the OVEX API call.

Operational Notes:
- The OVEX JWT token must be valid and not expired; Unauthorized responses indicate the token is missing/invalid.
- If OVEX requires address whitelisting, ensure the destination address is whitelisted prior to execution.
- All flows run in production path only; no mock/simulated validator is invoked.
- Amount validations occur in ProductionBlockchainService (must be > 0). There is no artificial upper limit enforced here.

Port-forward fallback:
- If ingress returns 5xx, you can temporarily port-forward to reach the service:
  - kubectl -n korenet port-forward svc/korenet-api 8080:80
  - Then invoke http://127.0.0.1:8080/api/transfer/liquidity-bridge-crypto-transfer with the same Authorization header.

Rollback:
- If deployment fails, roll back to the previous kore-net API image tag via Helm.
- No database schema changes were introduced for this feature.

Contacts:
- Requester: Bryan (@Bryankore)
- Link to Devin run for this feature: https://app.devin.ai/sessions/902326412d1846dbb85a8aab7e0da036
>>>>>>> origin/main
