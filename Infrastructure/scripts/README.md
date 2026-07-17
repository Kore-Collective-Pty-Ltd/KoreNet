Scripts for production operations

- deploy-4.5.1.sh
  Deploys korenet-enterprise with 4.5.1, creates TLS secrets from Key Vault, and waits for rollout.
  Usage:
    AZURE_SERVICE_PRINCIPAL_JSON='{"clientId":"...","clientSecret":"...","tenantId":"...","subscriptionId":"..."}' \
    TLS_PFX_PASSWORD="" \
    bash Infrastructure/scripts/deploy-4.5.1.sh

- enforce-tls-secrets.sh
  Standardizes ingress TLS secrets to korenet-api-tls (*.korenet.cloud) and korenet-vip-tls (*.korenet.vip).
  Usage:
    NAMESPACE=korenet bash Infrastructure/scripts/enforce-tls-secrets.sh

- enforce-http2-grpc.sh
  Enforces HTTP/2 and gRPC annotations on ingresses. Sets backend-protocol=GRPC when ports suggest gRPC (50051/50052/443), otherwise proxy HTTP/2.
  Usage:
    NAMESPACE=korenet bash Infrastructure/scripts/enforce-http2-grpc.sh

- enforce-svc-grpc.sh
  Patches Services to set appProtocol: grpc and name for ports 50051/50052.
  Usage:
    NAMESPACE=korenet bash Infrastructure/scripts/enforce-svc-grpc.sh

- patch-deploy-http2.sh
  Adds required ASP.NET Core/Kestrel environment variables to enable HTTP/2 and gRPC in workloads.
  Usage:
    NAMESPACE=korenet bash Infrastructure/scripts/patch-deploy-http2.sh

- btc-recreate-pvc.sh
  Recreates the Bitcoin Core PVC with managed-csi-premium and 16TB capacity, scaling the StatefulSet safely.
  Usage:
    NAMESPACE=korenet STS_NAME=bitcoin-node STORAGE_CLASS=managed-csi-premium PVC_SIZE=16384Gi bash Infrastructure/scripts/btc-recreate-pvc.sh

- scale-to-19.sh
  Scales AKS nodepool to 19 and sets all deploys/HPAs in korenet to 19 replicas.
  Usage:
    AZURE_SERVICE_PRINCIPAL_JSON='{"clientId":"...","clientSecret":"...","tenantId":"...","subscriptionId":"..."}' \
    TARGET_NODES=19 \
    NAMESPACE=korenet \
    bash Infrastructure/scripts/scale-to-19.sh

- audit-and-restart-non-451.sh
  Audits deployments not using image tag 4.5.1 and restarts them.
  Usage:
    NAMESPACE=korenet REQUIRED_TAG=4.5.1 bash Infrastructure/scripts/audit-and-restart-non-451.sh

- deploy-when-images-ready.sh
  Waits for required 4.5.1 images to be available in ACR, then deploys korenet-enterprise, enforces TLS/HTTP2/gRPC, recreates BTC PVC to 16TB premium, cleans redundants, and verifies the cluster.
  Usage:
    Azure_Service_Principal='{"clientId":"...","clientSecret":"...","tenantId":"...","subscriptionId":"..."}' \
    NAMESPACE=korenet \
    ACR=korenetsacr.azurecr.io \
    KEYVAULT_NAME=koreconfigsa \
    REQUIRED_TAG=4.5.1 \
    TLS_PFX_PASSWORD="" \
    bash Infrastructure/scripts/deploy-when-images-ready.sh

- cleanup-redundant.sh
  Scales to zero and deletes workloads in korenet that do not belong to the korenet-enterprise instance.
  Usage:
    NAMESPACE=korenet KEEP_INSTANCE=korenet-enterprise bash Infrastructure/scripts/cleanup-redundant.sh

- verify-payments-4.5.1.sh
  Verifies required 4.5.1 payment/infrastructure images exist in ACR and reports missing ones.
  Usage:
    ACR=korenetsacr.azurecr.io bash Infrastructure/scripts/verify-payments-4.5.1.sh

- verify-cluster.sh
  Summarizes cluster state: ingress TLS/http2/grpc, service grpc ports, deployment env flags, BTC PVC, images not 4.5.1, unhealthy pods.
  Usage:
    NAMESPACE=korenet REQUIRED_TAG=4.5.1 bash Infrastructure/scripts/verify-cluster.sh
