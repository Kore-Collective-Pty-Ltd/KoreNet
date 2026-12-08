# Ingress host+path ownership audit (G-P1-006)
Generated: 2026-12-05T07:50:11.484471+00:00
Hosts: 804 | Ingresses: 829 | Path collisions: 202 (contested backends: 183)

| Host+Path | Winner | Winner ready | Claimants | Backends | Flags |
|---|---|---|---|---|---|
| `accounts.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-unified-account-view -> korenet-akskoreneet-unified-account-view (2026-09-30) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `afri-commodity-nexus.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-afri-commodity-nexus -> korenet-akskoreneet-afri-commodity-nexus (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `afri-token.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-afri-token -> korenet-akskoreneet-afri-token (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `africa.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-africa-dashboard -> korenet-akskoreneet-africa-dashboard (2026-07-26) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `alie-grpc.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-alie-grpc -> korenet-akskoreneet-alie (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `alie.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-alie -> korenet-akskoreneet-alie (2026-10-03) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api-origin.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/` (Prefix) | korenet/korenet-api -> korenet-api (2026-10-18) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/intake` (Prefix) | default/korenet-api-bank-doc-fastapi -> korenet-korenet-api (2026-06-13) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/onboard` (Prefix) | default/korenet-api-bank-doc-fastapi -> korenet-korenet-api (2026-06-13) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/open-banking` (Prefix) | default/korenet-api-bank-doc-fastapi -> korenet-korenet-api (2026-06-13) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/rails` (Prefix) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/swift` (Prefix) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/swift/pacs002/status` (Prefix) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/swift/pacs008` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/swift/pacs008/submit` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/ull` (Prefix) | default/korenet-api-sovereign-routes -> korenet-korenet-api (2026-06-08) | 2 | 3 | 3 | CONTESTED, LOSER_HAS_ENDPOINTS, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/ull/status` (Prefix) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/ull/transaction` (Prefix) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/ach` (Prefix) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/ach/submit` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/admin` (Prefix) | default/korenet-api -> korenet-korenet-api (2026-04-15) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/v1/approvals` (Prefix) | default/korenet-api -> korenet-korenet-api (2026-04-15) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/v1/blockchain` (Prefix) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/certification` (Prefix) | default/korenet-api-bank-doc-fastapi -> korenet-korenet-api (2026-06-13) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/v1/claims/health` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/client-apps` (Prefix) | default/korenet-api-sovereign-routes -> korenet-korenet-api (2026-06-08) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/v1/insurance/health` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/ledger` (Prefix) | default/korenet-api -> korenet-korenet-api (2026-04-15) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/v1/open-banking` (Prefix) | default/korenet-api-bank-doc-fastapi -> korenet-korenet-api (2026-06-13) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/v1/oracle` (Prefix) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/oracle/sanctions` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/oracle/sanctions-screen` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/pacs008/submit` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/payment-mirror` (Prefix) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/payment-mirror/` (Prefix) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/payment-mirror/mint` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/posting` (Prefix) | default/korenet-api -> korenet-korenet-api (2026-04-15) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/v1/sa-topology` (Prefix) | default/korenet-api-bank-doc-fastapi -> korenet-korenet-api (2026-06-13) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/v1/settlements` (Prefix) | default/korenet-api-sovereign-routes -> korenet-korenet-api (2026-06-08) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/v1/sovereign` (Prefix) | default/korenet-api -> korenet-korenet-api (2026-04-15) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/v1/sovereign/ecosystem` (Prefix) | default/korenet-api-bank-doc-fastapi -> korenet-korenet-api (2026-06-13) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/v1/sovereign/stack` (Prefix) | default/korenet-api-bank-doc-fastapi -> korenet-korenet-api (2026-06-13) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/v1/swift` (Prefix) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/swift/pacs008` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/treasury` (Prefix) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/treasury/reservations/prepare` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/ull/status` (Prefix) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/universal-ledger` (Prefix) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/universal-ledger/blockchain-bridge/health` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/vault-ecosystem` (Prefix) | default/korenet-api-bank-doc-fastapi -> korenet-korenet-api (2026-06-13) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/v1/vault/VZ-BTC-VAULT/balance` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/vault/VZ-USD-VAULT/balance` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/vault/VZ-USDT-VAULT/balance` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/vaults/VZ-BTC-VAULT/balance` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/vaults/VZ-USD-VAULT/balance` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/vaults/VZ-USDT-VAULT/balance` (Exact) | korenet/korenet-akskoreneet-korenet-api-sovereign-external -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `api.korenet.cloud/api/v1/visibility` (Prefix) | default/korenet-api-sovereign-routes -> korenet-korenet-api (2026-06-08) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/api/v1/zero-trust` (Prefix) | default/korenet-api-sovereign-routes -> korenet-korenet-api (2026-06-08) | 2 | 2 | 1 | SAME_BACKEND |
| `api.korenet.cloud/health` (Prefix) | default/korenet-api-visibility-routes -> korenet-korenet-api (2026-06-13) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `apikoremesh.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-apikoremesh -> korenet-akskoreneet-apikoremesh (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `assets.korenet.cloud/` (Prefix) | korenet/controlcenter -> controlcenter-frontend (2026-07-15) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `autoheal-monitoring.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-autoheal-monitoring -> korenet-akskoreneet-autoheal-monitoring (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `azureaifoundry.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-azureaifoundry -> korenet-akskoreneet-azureaifoundry (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `balkc-ledger.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-balkc-ledger -> korenet-akskoreneet-balkc-ledger (2026-06-21) | 0 | 2 | 2 | CONTESTED, WINNER_NO_ENDPOINTS, LOSER_HAS_ENDPOINTS |
| `bank.korenet.cloud/` (Prefix) | default/bank-dashboard -> bank-dashboard (2026-04-14) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `barclays.bank.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `bhb.bank.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `blockchainmonitor.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-blockchainmonitor -> korenet-akskoreneet-blockchainmonitor (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `boa.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `bridge-bsc-polygon.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-bridge-bsc-polygon -> korenet-akskoreneet-bridge-bsc-polygon (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `bridge-eth-btc.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-bridge-eth-btc -> korenet-akskoreneet-bridge-eth-btc (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `bridge-tron-eth.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-bridge-tron-eth -> korenet-akskoreneet-bridge-tron-eth (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `bullion-backed-carbon.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-bullion-backed-carbon -> korenet-akskoreneet-bullion-backed-carbon (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `carbon-credits.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-carbon-credits -> korenet-akskoreneet-carbon-credits (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `cardgateway.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korecardgateway -> korenet-akskoreneet-korecardgateway (2026-09-05) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `cardportal.korenet.cloud/` (Prefix) | default/cardportal -> cardportal (2026-04-16) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `command-dashboard.korenet.cloud/` (Prefix) | korenet/command-dashboard -> command-dashboard (2026-07-15) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `command.korenet.cloud/` (Prefix) | korenet/controlcenter -> controlcenter-frontend (2026-07-15) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `commandos.korenet.cloud/` (Prefix) | korenet/command-dashboard -> command-dashboard (2026-07-15) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `community-projects-tax.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-community-projects-tax -> korenet-akskoreneet-community-projects-tax (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `control.korenet.cloud/` (Prefix) | korenet/controlcenter -> controlcenter-frontend (2026-07-15) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `correspondence.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-cardcorrespondence -> korenet-akskoreneet-cardcorrespondence (2026-09-05) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `credential-lifecycle.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-credential-lifecycle -> korenet-akskoreneet-credential-lifecycle (2026-04-26) | 3 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `credit-recon.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korevault-credit-reconciliation -> korenet-akskoreneet-korevault-credit-reconciliation (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `cryptohostservice.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-cryptohostservice -> korenet-akskoreneet-cryptohostservice (2026-06-21) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `deploy-job.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-deploy-job -> korenet-akskoreneet-deploy-job (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `devinai-integration.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-devinai-integration -> korenet-akskoreneet-devinai-integration (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `dex.korenet.cloud/` (Prefix) | default/dex-dashboard -> dex-dashboard (2026-05-08) | 1 | 2 | 1 | SAME_BACKEND |
| `diamond-certification.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-diamond-certification -> korenet-akskoreneet-diamond-certification (2026-06-21) | 0 | 2 | 2 | CONTESTED, WINNER_NO_ENDPOINTS, LOSER_HAS_ENDPOINTS |
| `doctor.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-koredoctor -> korenet-akskoreneet-koredoctor (2026-05-25) | 0 | 2 | 2 | CONTESTED, WINNER_NO_ENDPOINTS, LOSER_HAS_ENDPOINTS |
| `dstar.bank.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `eib.bank.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `elite.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-elite-bank -> korenet-akskoreneet-elite-bank (2026-06-21) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `energy-credits.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-energy-credits -> korenet-akskoreneet-energy-credits (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `enforcement.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-sentinel-enforce -> korenet-akskoreneet-sentinel-enforce (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `enterprise-orchestration.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-enterprise-orchestration -> korenet-akskoreneet-enterprise-orchestration (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `entities.korenet.cloud/` (Prefix) | korenet/controlcenter -> controlcenter-frontend (2026-07-15) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `entitires.korenet.cloud/` (Prefix) | korenet/controlcenter -> controlcenter-frontend (2026-07-15) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `escrow.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-escrow -> korenet-akskoreneet-escrow (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `fidelity.bank.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `fnb.korenet.cloud/api` (Prefix) | korenet/korenet-tenants-api -> korenet-akskoreneet-korenet-api (2026-06-13) | 2 | 3 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `form-43-101.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-form-43-101 -> korenet-akskoreneet-form-43-101 (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `fux-token.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-fux-token -> korenet-akskoreneet-fux-token (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `fx.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-fx -> korenet-akskoreneet-fx (2026-06-21) | 6 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `gfv-tokens.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-gfv-tokens -> korenet-akskoreneet-gfv-tokens (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `globalmesh.korenet.cloud/` (Prefix) | korenet/globalmesh-dashboard -> globalmesh-dashboard (2026-09-30) | 1 | 3 | 3 | CONTESTED, LOSER_HAS_ENDPOINTS, LOSER_HAS_ENDPOINTS |
| `gold-tourism.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-gold-tourism -> korenet-akskoreneet-gold-tourism (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `governance-dashboard.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-governance-dashboard -> korenet-akskoreneet-governance-dashboard (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `grafana.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-grafana-dashboard -> korenet-akskoreneet-grafana-dashboard (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `green-bonds.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-green-bonds -> korenet-akskoreneet-green-bonds (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `gssc-grpc.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-gssc-grpc -> korenet-akskoreneet-gssc (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `gssc.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-gssc -> korenet-akskoreneet-gssc (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `help-token.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-help-token -> korenet-akskoreneet-help-token (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `hummingbird.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-hummingbird -> korenet-akskoreneet-hummingbird (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `iot-rfid-tracking.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-iot-rfid-tracking -> korenet-akskoreneet-iot-rfid-tracking (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `jpm.bank.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `jpmorgan.bank.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `kcsa.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-kcsa -> korenet-akskoreneet-kcsa (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `koreai-integration.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-koreai-integration -> korenet-akskoreneet-koreai-integration (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `korebridge.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korebridge -> korenet-akskoreneet-korebridge (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `korecard-grpc.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korecard-grpc -> korenet-akskoreneet-korecard-grpc (2026-05-25) | 17 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `korecard.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korecard -> korenet-akskoreneet-korecard (2026-05-25) | 17 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `korechain-api.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korechain-api -> korenet-akskoreneet-korechain-api (2026-06-21) | 4 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `korechain-listener.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korechain-listener -> korenet-akskoreneet-korechain-listener (2026-05-25) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `koredoctor.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-koredoctor -> korenet-akskoreneet-koredoctor (2026-05-25) | 0 | 2 | 2 | CONTESTED, WINNER_NO_ENDPOINTS, LOSER_HAS_ENDPOINTS |
| `koreexchange.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-koreexchange -> korenet-akskoreneet-koreexchange (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `koreguard.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-koreguard -> korenet-akskoreneet-koreguard (2026-06-21) | 0 | 2 | 2 | CONTESTED, WINNER_NO_ENDPOINTS, LOSER_HAS_ENDPOINTS |
| `koreid.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-koreid -> korenet-akskoreneet-koreid (2026-05-25) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `koremesh.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-koremesh -> korenet-akskoreneet-koremesh (2026-06-21) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `korenation.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korenation -> korenet-akskoreneet-korenation (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `korenet-api-client.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korenet-api-client -> korenet-akskoreneet-korenet-api-client (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `koreoracle.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-koreoracle -> korenet-akskoreneet-koreoracle (2026-05-25) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `korepay.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korepay -> korenet-akskoreneet-korepay (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `korequantum-grpc.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korequantum-grpc -> korenet-akskoreneet-korequantum (2026-06-21) | 3 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `korequantum.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korequantum -> korenet-akskoreneet-korequantum (2026-06-21) | 3 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `korerouter.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korerouter -> korenet-akskoreneet-korerouter (2026-05-25) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `koretreasury-grpc.korenet.cloud/` (Prefix) | default/treasury-grpc -> treasury (2026-04-14) | 1 | 2 | 2 | CONTESTED |
| `koretunnel.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-koretunnel -> korenet-akskoreneet-koretunnel (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `korevalues.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korevalues -> korenet-akskoreneet-korevalues (2026-05-25) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `korevaultdao.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korevaultdao -> korenet-akskoreneet-korevaultdao (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `ledger-finality.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-sentinel-ledger-finality -> korenet-akskoreneet-sentinel-ledger-finality (2026-06-21) | 1 | 3 | 3 | CONTESTED, LOSER_HAS_ENDPOINTS, LOSER_HAS_ENDPOINTS |
| `ledger-finality.korenet.cloud/health` (Exact) | korenet/korenet-akskoreneet-sentinel-ledger-finality-health -> korenet-akskoreneet-sentinel-ledger-finality (2026-09-22) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `ledger-finality.korenet.cloud/health/live` (Exact) | korenet/korenet-akskoreneet-sentinel-ledger-finality-health -> korenet-akskoreneet-sentinel-ledger-finality (2026-09-22) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `ledger-finality.korenet.cloud/health/ready` (Exact) | korenet/korenet-akskoreneet-sentinel-ledger-finality-health -> korenet-akskoreneet-sentinel-ledger-finality (2026-09-22) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `lick.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-lick -> korenet-akskoreneet-lick (2026-05-25) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `liquidity-grpc.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-alie-grpc -> korenet-akskoreneet-alie (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `liquidity.korenet.cloud/` (Prefix) | default/omega30-liquidity-intelligence -> omega30-liquidity-intelligence (2026-09-30) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `liquiditycard.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-liquiditycard -> korenet-akskoreneet-liquiditycard (2026-05-25) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `migration-runner.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-migration-runner -> korenet-akskoreneet-migration-runner (2026-06-21) | 0 | 2 | 2 | CONTESTED, WINNER_NO_ENDPOINTS |
| `monetary-v2.korenet.cloud/` (Prefix) | korenet/monetary-v2-evidence -> monetary-v2-evidence (2026-11-20) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `monitoring.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-monitoring -> korenet-akskoreneet-monitoring (2026-05-25) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `morrison.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-morrison -> korenet-akskoreneet-morrison (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `nomfc-community.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-nomfc-community -> korenet-akskoreneet-nomfc-community (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `nvc.bank.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `nvidiaaifoundry-integration.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-nvidiaaifoundry-integration -> korenet-akskoreneet-nvidiaaifoundry-integration (2026-06-21) | 0 | 2 | 2 | CONTESTED, WINNER_NO_ENDPOINTS, LOSER_HAS_ENDPOINTS |
| `one-korenet.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-one-korenet -> korenet-akskoreneet-one-korenet (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `one.korenet.cloud/` (Prefix) | default/onekore -> one-korenet (2026-11-01) | 2 | 2 | 2 | CONTESTED |
| `onofframp.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-onofframp -> korenet-akskoreneet-onofframp (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `openbanking.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api (2026-10-03) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `ops.korenet.cloud/` (Prefix) | korenet/ops-dashboard -> command-dashboard (2026-09-30) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `oracle.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-koreoracle -> korenet-akskoreneet-koreoracle (2026-05-25) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `partners.korenet.cloud/` (Prefix) | korenet/controlcenter -> controlcenter-frontend (2026-07-15) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `paymentreconciliation.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-paymentreconciliation -> korenet-akskoreneet-paymentreconciliation (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `physical-storage-network.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-physical-storage-network -> korenet-akskoreneet-physical-storage-network (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `prometheus.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-prometheus -> korenet-akskoreneet-prometheus (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `quantum-handshake.korenet.cloud/` (Prefix) | korenet/quantum-handshake -> quantum-handshake (2026-10-18) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `quest.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-quest -> korenet-akskoreneet-quest (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `reconciliation-cron.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-reconciliation-cron -> korenet-akskoreneet-reconciliation-cron (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `satellite-verification.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-satellite-verification -> korenet-akskoreneet-satellite-verification (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `sentinel-enforce.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-sentinel-enforce -> korenet-akskoreneet-sentinel-enforce (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `sentinel-persona.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-sentinel-persona -> korenet-akskoreneet-sentinel-persona (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `settlement-authority.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-settlement-authority -> korenet-akskoreneet-settlement-authority (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `settlement-grpc.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-settlement-authority-grpc -> korenet-akskoreneet-settlement-authority (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `shadow-balancing.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-shadow-balancing -> korenet-akskoreneet-shadow-balancing (2026-06-21) | 0 | 2 | 2 | CONTESTED, WINNER_NO_ENDPOINTS, LOSER_HAS_ENDPOINTS |
| `signalr-integration.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-signalr-integration -> korenet-akskoreneet-signalr-integration (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `skr-issuance.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-skr-issuance -> korenet-akskoreneet-skr-issuance (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `sniffsniff.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-sniffsniff -> korenet-akskoreneet-sniffsniff (2026-06-21) | 0 | 2 | 2 | CONTESTED, WINNER_NO_ENDPOINTS, LOSER_HAS_ENDPOINTS |
| `spot-commodity-exchange.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-spot-commodity-exchange -> korenet-akskoreneet-spot-commodity-exchange (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `sshdelivery-grpc.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-koresshdelivery-grpc -> korenet-akskoreneet-koresshdelivery (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `sshdelivery.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-koresshdelivery -> korenet-akskoreneet-koresshdelivery (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `stability-grpc.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-gssc-grpc -> korenet-akskoreneet-gssc (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `stability.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-gssc -> korenet-akskoreneet-gssc (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `stablecoin.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-stablecoin -> korenet-akskoreneet-stablecoin (2026-05-25) | 0 | 2 | 2 | CONTESTED, WINNER_NO_ENDPOINTS, LOSER_HAS_ENDPOINTS |
| `stripe-injector.korenet.cloud/` (Prefix) | default/korenet-stripe-webhook-injector -> korenet-stripe-webhook-injector (2026-04-22) | 1 | 2 | 2 | CONTESTED |
| `sustainable-gold.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-sustainable-gold -> korenet-akskoreneet-sustainable-gold (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `swiftnet.korenet.cloud/` (Prefix) | default/koreswiftnet -> koreswiftnet (2026-04-15) | 5 | 2 | 2 | CONTESTED |
| `teams.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-teams-teams-integration -> korenet-akskoreneet-teams-teams-integration (2026-06-08) | 2 | 2 | 2 | CONTESTED |
| `tokenization.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-tokenization -> korenet-akskoreneet-tokenization (2026-06-21) | 0 | 2 | 2 | CONTESTED, WINNER_NO_ENDPOINTS, LOSER_HAS_ENDPOINTS |
| `treasury-dashboard-build.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-treasury-dashboard-build -> korenet-akskoreneet-treasury-dashboard-build (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `treasury-grpc.korenet.cloud/` (Prefix) | default/treasury-grpc -> treasury (2026-04-14) | 1 | 2 | 2 | CONTESTED |
| `treasury.korenet.cloud/` (Prefix) | default/treasury-dashboard -> treasury-dashboard (2026-04-16) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `ual.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-ual -> korenet-akskoreneet-ual (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `ucc.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-ucc -> korenet-akskoreneet-ucc (2026-06-21) | 0 | 2 | 2 | CONTESTED, WINNER_NO_ENDPOINTS, LOSER_HAS_ENDPOINTS |
| `ufg.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-ufg -> korenet-akskoreneet-ufg (2026-06-21) | 0 | 2 | 2 | CONTESTED, WINNER_NO_ENDPOINTS, LOSER_HAS_ENDPOINTS |
| `vale.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-vale -> korenet-akskoreneet-vale (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `validation.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-validation -> korenet-akskoreneet-validation (2026-05-25) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `vector-api.korenet.cloud/api/v1/vector-zulu/proposals` (Prefix) | korenet/korenet-akskoreneet-korenet-api-vector-zulu -> korenet-akskoreneet-korenet-api (2026-08-14) | 2 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `virtualcards.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-korevirtualcardmanager -> korenet-akskoreneet-korevirtualcardmanager (2026-09-05) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `watchdog.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-watchdog -> korenet-akskoreneet-watchdog (2026-05-25) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `workflow-job.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-workflow-job -> korenet-akskoreneet-workflow-job (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
| `workflow.korenet.cloud/` (Prefix) | korenet/korenet-akskoreneet-workflow-job -> korenet-akskoreneet-workflow-job (2026-06-21) | 1 | 2 | 2 | CONTESTED, LOSER_HAS_ENDPOINTS |
