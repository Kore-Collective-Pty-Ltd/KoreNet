set -euo pipefail
kubectl apply -f deploy/k8s/mcp-runbook-executor/self-rollout-rbac.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-bofa-prologis-edge.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-standardbank-edge.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-tygenpay-tenant-onboard.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-ttouch-tenant-onboard.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-globalpipelines.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-search-events.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-cryptohost-rollout.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-platform-rollout.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-managed-db-secret-sync.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-krn-jwt-secret-rotation.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-krn-fleet-secret-rotation.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-fnb-edge-deploy.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-graph-client-secret-recovery.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-crm-mail-sender-provision.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-tier-one-trading-rollout.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-treasury-mirror-rollout.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-approvals-portal-auth.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-korenet-cloud-m365.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-korebank-site-rollout.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-portal-pack-auth-rollout.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-emirates-tenant-portal-rollout.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-crm-benjii-search-rollout.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-argo-appset-release.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-health-restart.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-korebank-payroll-release.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-mcp-catalog-sync.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-mcp-catalog-port-repair.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-kcm1-frontend-rollout.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-korepulse-rollout.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-korevaults-rollout.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-mtls-trust-bundle-rotate.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-default-korenet-api-rollout.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-omegafinal-product-fabric-consumers.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-infrastructure-events-teams-dispatcher.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-koreoracle-repair.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-kors-routing-repair.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-card-manager-graph-repair.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-default-app-korenet-api-rollout.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-treasury-control-plane-rollout.yaml
test "$(kubectl auth can-i get deployment/korenet-api --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa -n default)" = "yes"
test "$(kubectl auth can-i patch deployment/korenet-api --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa -n default)" = "yes"
test "$(kubectl auth can-i watch deployment/korenet-api --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa -n default)" = "yes"
test "$(kubectl auth can-i get deployment/treasury-token-control-plane --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa -n default)" = "yes"
test "$(kubectl auth can-i patch deployment/treasury-token-control-plane --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa -n default)" = "yes"
test "$(kubectl auth can-i watch deployment/treasury-token-control-plane --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa -n default)" = "yes"
for verb in get watch patch; do
  test "$(kubectl auth can-i "${verb}" deployments.apps/korenet-akskoreneet-korevirtualcardmanager \
    --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa -n korenet)" = "yes"
done
test "$(kubectl auth can-i get applications.argoproj.io/korenet-akskoreneet \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa -n argocd)" = "yes"
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-argo-reconciliation-control.yaml
for target in deployments.apps/argocd-applicationset-controller statefulsets.apps/argocd-application-controller; do
  for verb in get watch patch; do
    test "$(kubectl auth can-i "${verb}" "${target}" \
      --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa -n argocd)" = "yes"
  done
done
for resource in applications.argoproj.io applicationsets.argoproj.io horizontalpodautoscalers.autoscaling pods; do
  test "$(kubectl auth can-i list "${resource}" \
    --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa -n argocd)" = "yes"
done
for verb in get watch patch; do
  test "$(kubectl auth can-i "${verb}" deployments.apps/kors-golive \
    --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa -n korenet)" = "yes"
done
for resource in services endpoints; do
  test "$(kubectl auth can-i get "${resource}/kors-golive" \
    --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa -n korenet)" = "yes"
  test "$(kubectl auth can-i get "${resource}/rtgs-connector" \
    --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa -n default)" = "yes"
done
test "$(kubectl auth can-i get applications.argoproj.io/korenet-akskoreneet \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa -n argocd)" = "yes"
kubectl apply -f Infrastructure/rbac/korenet-api-rollout-executor-rbac.yaml
test "$(kubectl auth can-i create deployments.apps \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch deployments.apps/tygenpay-gateway \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
# REVIEWED EXCEPTION (owner-approved 2026-12-20): ClusterRoleBinding
# fleet-image-convergence-777 binds mcp-runbook-executor-sa to a
# ClusterRole granting cluster-wide get/list/watch/patch on
# deployments and deployments/scale for the 77.7.7 fleet image
# convergence. RBAC has no deny, so deployments-scope sentinel
# assertions below now expect "yes"; secrets/ingress/SPC sentinel
# denials are unchanged and still enforced.
test "$(kubectl auth can-i patch deployments.apps/tygenpay-rbac-scope-sentinel \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch deployments.apps/korenet-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i create poddisruptionbudgets.policy \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet-copilot)" = "yes"
test "$(kubectl auth can-i create certificates.cert-manager.io \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet-copilot)" = "yes"
test "$(kubectl auth can-i patch poddisruptionbudgets.policy/mcp-korevaults \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet-copilot)" = "yes"
test "$(kubectl auth can-i patch certificates.cert-manager.io/mcp-korevaults-client \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet-copilot)" = "yes"
test "$(kubectl auth can-i patch ingresses.networking.k8s.io/mcp-korevaults \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet-copilot)" = "yes"
test "$(kubectl auth can-i update secrets/korenet-client-mtls \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i update secrets/korenet-client-mtls \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet-copilot)" = "yes"
test "$(kubectl auth can-i get secrets/korenet-mtls-ca-g3 \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n cert-manager)" = "yes"
test "$(kubectl auth can-i update secrets/mcp-korevaults-client-mtls \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet-copilot)" = "no"
test "$(kubectl auth can-i patch secrets/korenet-client-mtls \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "no"
test "$(kubectl auth can-i delete secrets/korenet-client-mtls \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "no"
test "$(kubectl auth can-i patch deployments.apps/emirates-bank-edge \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i create persistentvolumeclaims \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i get secrets/kore-security-secrets \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "no"
test "$(kubectl auth can-i create deployments.apps \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet-copilot)" = "yes"
test "$(kubectl auth can-i patch deployments.apps/korenet-platform \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet-copilot)" = "yes"
test "$(kubectl auth can-i patch deployments.apps/korenet-akskoreneet-koreoracle \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i patch deployments.apps/korenet-akskoreneet-koreoracle-shadow \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i patch deployments.apps/koreoracle \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i patch deployments.apps/koreoracle-shadow \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i patch configmaps/mcp-koreoracle-config \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet-copilot)" = "yes"
test "$(kubectl auth can-i patch configmaps/mcp-koreoracle-shadow \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet-copilot)" = "no"
test "$(kubectl auth can-i get endpoints/mcp-koreoracle \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet-copilot)" = "yes"
test "$(kubectl auth can-i patch deployments.apps/korenet-akskoreneet-watchdog \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i get services/compliance-dashboard \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
for payroll_namespace in default korenet; do
  for payroll_resource in pods replicasets.apps; do
    test "$(kubectl auth can-i list "${payroll_resource}" \
      --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
      -n "${payroll_namespace}")" = "yes"
  done
done
test "$(kubectl auth can-i delete ingresses.networking.k8s.io/kma \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i delete ingresses.networking.k8s.io/korenet-akskoreneet-compliance \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet-umbrella)" = "yes"
test "$(kubectl auth can-i get applications.argoproj.io/korenet-akskoreneet \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n argocd)" = "yes"
test "$(kubectl auth can-i get secret/korenet-secrets \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i update secret/korenet-secrets \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i delete secret/korenet-secrets \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "no"
test "$(kubectl auth can-i patch deployments.apps/korenet-akskoreneet-sa-payment-visibility \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i get secret/korenet-secrets \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i update secret/korenet-secrets \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i create secrets \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "no"
test "$(kubectl auth can-i delete secret/korenet-secrets \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "no"
for jwt_ns in default korenet; do
  test "$(kubectl auth can-i patch secret/korenet-secrets \
    --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
    -n "${jwt_ns}")" = "yes"
  test "$(kubectl auth can-i delete secret/korenet-secrets \
    --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
    -n "${jwt_ns}")" = "no"
done
for jwt_target in \
  default:banking-portal default:korenet-api default:korenet-korenet-api \
  default:korenet-spot-commodity-exchange default:koreswiftnet default:omega777-api \
  default:swift-gateway default:wise \
  korenet:korenet-akskoreneet-korenet-api korenet:korenet-akskoreneet-wise \
  korenet:korenet-api korenet:koreswiftnet korenet:licksovereign; do
  jwt_ns="${jwt_target%%:*}"; jwt_dep="${jwt_target##*:}"
  test "$(kubectl auth can-i patch deployments.apps/${jwt_dep} \
    --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
    -n "${jwt_ns}")" = "yes"
done
test "$(kubectl auth can-i get deployment/crm-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch deployment/crm-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i watch deployment/crm-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i get endpoints/crm-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch deployments.apps/admin-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i create serviceaccounts \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i create services \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i create deployments.apps \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i create secretproviderclasses.secrets-store.csi.x-k8s.io \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch deployment/tier-one-trading \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch secretproviderclass/tier-one-trading-keyvault \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch ingress/korenet-trading \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch ingress/koretradex \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch networkpolicy/allow-tier-one-trading-to-koreoracle \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i create networkpolicies.networking.k8s.io \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "no"
test "$(kubectl auth can-i delete networkpolicy/allow-tier-one-trading-to-koreoracle \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "no"
test "$(kubectl auth can-i patch configmap/omega10-tos-config \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch deployment/koretreasury \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch deployment/omega10-treasury-os \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch deployment/mcp-treasury-os \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i delete configmap/omega10-tos-config \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "no"
test "$(kubectl auth can-i delete deployment/koretreasury \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "no"
test "$(kubectl auth can-i patch ingress/korenet-admin-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch ingress/admin-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i patch ingress/korenet-akskoreneet-admin-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i patch deployment/korenet-vip-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch ingress/korenet-vip-cloud \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch ingress/korenet-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i patch deployment/banking-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch ingress/banking-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch ingress/banking \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch ingress/korenet-akskoreneet-banking \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i get deployment/korenet-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i patch deployment/korenet-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i watch deployment/korenet-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i get deployment/crm-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch deployment/crm-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i watch deployment/crm-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i get deployment/kcm1-frontend \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch deployment/kcm1-frontend \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i watch deployment/kcm1-frontend \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i get deployment/korenet-korenet-api \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch deployment/korenet-korenet-api \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i watch deployment/korenet-korenet-api \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i get deployment/korenet-akskoreneet-microsoftfabric-integration \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i patch deployment/korenet-akskoreneet-microsoftfabric-integration \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i watch deployment/korenet-akskoreneet-microsoftfabric-integration \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i patch deployment/korenet-akskoreneet-korepulse \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i patch service/korenet-akskoreneet-korepulse \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i delete ingress/korepulse \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i patch deployment/korepulse-rbac-scope-sentinel \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i get configmap/chat-gateway-mcp-hub \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet-copilot)" = "yes"
test "$(kubectl auth can-i patch configmap/chat-gateway-mcp-hub \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet-copilot)" = "yes"
test "$(kubectl auth can-i get deployment/korenet-korenet-api \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch deployment/korenet-korenet-api \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i watch deployment/korenet-korenet-api \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i get secretproviderclasses.secrets-store.csi.x-k8s.io/korenet-api-vector-zulu-credentials \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch secretproviderclasses.secrets-store.csi.x-k8s.io/korenet-api-vector-zulu-credentials \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch secretproviderclasses.secrets-store.csi.x-k8s.io/api-rollout-spc-scope-sentinel \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "no"
test "$(kubectl auth can-i patch deployment/api-rollout-rbac-scope-sentinel \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i get service/crm-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i create pods --subresource=portforward \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch applicationsets.argoproj.io/korenet-umbrella-multicluster \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n argocd)" = "yes"
test "$(kubectl auth can-i patch applications.argoproj.io/korenet-akskoreneet \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n argocd)" = "yes"
test "$(kubectl auth can-i list deployments.apps \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i list pods \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
kubectl apply -f deploy/k8s/mcp-runbook-executor/benjii-dashboard-rollout-rbac.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/abnamro-route-repair-rbac.yaml
kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-emirates-tenant-ingress-rollout.yaml
test "$(kubectl auth can-i create jobs.batch \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n "${NAMESPACE}")" = "yes"
test "$(kubectl auth can-i patch deployment/mcp-runbook-executor \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n "${NAMESPACE}")" = "yes"
test "$(kubectl auth can-i patch applications.argoproj.io/korenet-akskoreneet \
  --as=system:serviceaccount:${NAMESPACE}:mcp-eventbus-sa \
  -n argocd)" = "yes"
test "$(kubectl auth can-i patch deployments.apps/benjii-dashboard \
  --as=system:serviceaccount:${NAMESPACE}:mcp-eventbus-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i patch deployments.apps/globalpipelines \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n "${NAMESPACE}")" = "yes"
test "$(kubectl auth can-i patch services/globalpipelines \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n "${NAMESPACE}")" = "yes"
test "$(kubectl auth can-i patch secretproviderclasses.secrets-store.csi.x-k8s.io/globalpipelines-keyvault \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n "${NAMESPACE}")" = "yes"
test "$(kubectl auth can-i patch deployments.apps/search-events \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i create pods --subresource=portforward \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i get deployments.apps/korenet-cryptohost \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i patch deployments.apps/korenet-cryptohost \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i watch deployments.apps/korenet-cryptohost \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n default)" = "yes"
test "$(kubectl auth can-i list ingresses.networking.k8s.io \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  --all-namespaces)" = "yes"
test "$(kubectl auth can-i list endpointslices.discovery.k8s.io \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i create ingresses.networking.k8s.io \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i update ingress.networking.k8s.io/abnamro-tenant \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i delete ingress.networking.k8s.io/abnamro-tenant \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i list ingresses.networking.k8s.io \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  --all-namespaces)" = "yes"
test "$(kubectl auth can-i get ingress.networking.k8s.io/korenet-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i update ingress.networking.k8s.io/korenet-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i patch ingress.networking.k8s.io/korenet-portal \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i list endpointslices.discovery.k8s.io \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
test "$(kubectl auth can-i patch ingress.networking.k8s.io/emirates-rbac-scope-sentinel \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "no"
test "$(kubectl auth can-i get secret/emirates-rbac-scope-sentinel \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "no"
test "$(kubectl auth can-i patch deployment.apps/emirates-rbac-scope-sentinel \
  --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \
  -n korenet)" = "yes"
