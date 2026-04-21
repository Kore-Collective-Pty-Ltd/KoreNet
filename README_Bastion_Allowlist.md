Bastion and Allowlist Instructions

Allowlist:
- Apply inbound allow rules on Fabric ingress/AppGW/NSG for:
  - Ports: 443 (TLS, HTTP/2 gRPC) and optionally 80 (plaintext debug)
  - Sources:
    - Devin VM public IP: see artifacts at ~/artifacts/wf_truist_1m/devin_vm_public_ip.txt
    - GitHub CIDRs (hooks/actions/git): see ~/artifacts/wf_truist_1m/github_allowlist_cidrs.txt
- Helper script to generate Azure NSG commands:
  - Infrastructure/scripts/apply_allowlist.sh
  - Usage (example):
    - export AZ_RESOURCE_GROUP="MC_KoreNet-RG_korenet-cluster_eastus"
    - export AZ_NSG_NAME="aks-agentpool-30761937-nsg"
    - bash Infrastructure/scripts/apply_allowlist.sh
  - This creates a runnable command file under ~/artifacts/wf_truist_1m/azure_allowlist_commands_*.sh. Execute it in an az-authenticated shell.

AKS access + Bastion:
- Automated helper: Infrastructure/scripts/deploy_bastion_and_enum.sh
  - Requires env Azure_Service_Principal (JSON), az, kubectl.
  - Defaults: RG=korenetprod, AKS=akskoreneet, namespace=korenet.
  - It will:
    - az login (SP) and set subscription
    - az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing
    - kubectl apply -n korenet Infrastructure/k8s/grpc-bastion.yaml
    - wait for Ready and enumerate services with grpcurl
- Manual steps:
  - kubectl apply -f Infrastructure/k8s/grpc-bastion.yaml -n korenet
  - kubectl -n korenet wait --for=condition=Ready pod/grpc-bastion --timeout=180s

Exec grpcurl inside:
- kubectl -n korenet exec -it pod/grpc-bastion -- sh
- grpcurl -plaintext fabric-data:50051 list
- grpcurl -vv fabric.korenet.cloud:443 list

External grpcurl tests (after allowlist):
- grpcurl -vv fabric.korenet.cloud:443 list
- grpcurl -vv fabric.korenet.cloud:443 list
- grpcurl -vv -plaintext 4.236.240.87:80 list

Next:
- Enumerate Payments service to locate USD wire RPC.
- Run scripts under scripts/fabric_ops/ for execution, status polling, release/KIP/resync and reconciliation.
- Generate consolidated PDF via postpaymentreport using UETR/PID.
