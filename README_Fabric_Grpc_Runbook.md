Fabric gRPC Runbook

Prereqs:
- Azure CLI (az), kubectl, grpcurl
- Azure SP JSON in env: Azure_Service_Principal
- AKS: RG korenetprod, Cluster akskoreneet
- Namespace: korenet

Steps:
1) Allowlist (if needed)
- Use Infrastructure/scripts/apply_allowlist.sh to generate and apply NSG rules for ports 443/80 to this VM and GitHub CIDRs.

2) AKS access + Bastion
- Export Azure_Service_Principal (JSON).
- Deploy and enumerate via:
  bash Infrastructure/scripts/deploy_bastion_and_enum.sh

This will:
- az login using SP
- az aks get-credentials -g korenetprod -n akskoreneet
- kubectl apply -n korenet Infrastructure/k8s/grpc-bastion.yaml
- wait for pod readiness
- run in-cluster grpcurl list against fabric-data:50051 and fabric.korenet.cloud:443

3) External enumeration (if DNS/TLS fixed)
- grpcurl -vv fabric.korenet.cloud:443 list

4) Enumerate payments/wire methods
- From any environment with grpcurl:
  KORE_ENDPOINT="fabric.korenet.cloud:443" ./scripts/fabric_ops/enumerate_fabric_services.sh
- Or in-cluster (after exec into pod):
  grpcurl -vv -plaintext fabric-data:50051 list
  grpcurl -vv fabric.korenet.cloud:443 list

5) Execute WF→Truist 1M USD via Fabric + LICK
- Use scripts/fabric_ops/execute_truist_1m_via_fabric_grpc.py
- Ensure env:
  - KORENET_PROD_TOKEN
  - KORE_LICK_HMAC_KEY
- The script writes artifacts to ~/artifacts/wf_truist_1m

6) Poll, Release, KIP Resync, Reconcile
- scripts/fabric_ops/poll_fabric_status.py
- scripts/fabric_ops/run_release_and_kip_via_fabric.py

7) Post-payment documentation (App Service)
- Target the postpaymentreport endpoint using UETR and PID to generate consolidated PDF pack with:
  - KoreID in Field 70
  - Field 72: /ACK/REQUEST ACKNOWLEDGMENT
  - Risk: international
  - Beneficiary account number: numeric format
  - Four signatures

Artifacts:
- ~/artifacts/wf_truist_1m/Consolidated_Payment_Pack.pdf

# Fabric gRPC Transfer Runbook (USD Wire, LICK-signed)

Summary:
- Execute USD wire via Fabric gRPC with LICK HMAC authentication.
- Run release workflow, KIP resync, reconcile and broadcast.
- Generate and publish consolidated PDF pack.

Prereqs:
- grpcurl installed in the environment (and in-cluster bastion if needed).
- Production JWT and LICK HMAC key available via environment or Key Vault integration.

Allowlists:
- Devin VM public IP: obtain via `curl -s https://ifconfig.me` (example captured during ops: 52.183.72.253).
- GitHub meta IPs: `curl -s https://api.github.com/meta | jq`.
- Apply to ingress/AppGW and NSGs for ports 443 (TLS, HTTP/2 gRPC) and optionally 80 (plaintext debug).

Bastion:
- Deploy a simple pod with grpcurl inside the AKS cluster for in-VNet testing.
- Validate: `grpcurl -plaintext fabric-data:50051 list` and `grpcurl fabric.korenet.cloud:443 list`.

Execution:
- Scripts live under `scripts/fabric_ops/`:
  - `execute_truist_1m_via_fabric_grpc.py`
  - `poll_fabric_status.py`
  - `run_release_and_kip_via_fabric.py`

Environment:
- `KORENET_PROD_TOKEN` (JWT) and `KORE_LICK_HMAC_KEY` must be available.
- Optional: secrets loader module if integrated.

Headers:
- Authorization: Bearer token
- x-lick-ts: ms timestamp
- x-lick-sig: hex HMAC over canonical JSON + timestamp
- idempotency-key: UUID
- content-type: application/grpc+json
- x-sentinel-trace: hummingbird:5,ledger:deep

Endpoints (try in order):
- fabric.korenet.cloud:443 (TLS)
- fabric.korenet.cloud:443 (TLS)
- 4.236.240.87:80 (plaintext debug)

Workflow:
1) Execute the transfer:
   - `python3 scripts/fabric_ops/execute_truist_1m_via_fabric_grpc.py`
   - Artifacts: `~/artifacts/wf_truist_1m/transfer_response.json` or `transfer_error.json`.
2) Poll status:
   - `python3 scripts/fabric_ops/poll_fabric_status.py`
   - Artifact: `status_poll.json`.
3) Run release + KIP resync + reconcile:
   - `python3 scripts/fabric_ops/run_release_and_kip_via_fabric.py`
   - Artifacts: `release_workflow.json`, `resync_results.json`, `reconciliation.json`.

Documentation:
- Use the settlement/report gRPC service (postpaymentreport) to generate and publish the consolidated PDF pack including:
  - KoreID in Field 70
  - Field 72 contains `/ACK/REQUEST ACKNOWLEDGMENT`
  - Risk classification: `international`
  - Numeric beneficiary account number displayed
  - Four signatures

Notes:
- If the USD wire RPC name differs, enumerate services with:
  - `grpcurl -vv fabric.korenet.cloud:443 list`
  - `grpcurl -vv fabric.korenet.cloud:443 list fabric.payments.v1.Payments`
- For persistent external auth/network issues, use the bastion to execute in-cluster.
