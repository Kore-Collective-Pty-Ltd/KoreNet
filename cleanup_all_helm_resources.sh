#!/bin/bash
# Clean up all Helm-managed resources that might conflict with umbrella chart

echo "Deleting all ServiceAccounts with Helm annotations..."
kubectl get serviceaccounts -n default -o json | jq -r '.items[] | select(.metadata.annotations["meta.helm.sh/release-name"] != null) | .metadata.name' | while read sa; do
  echo "Deleting ServiceAccount: $sa"
  kubectl delete serviceaccount "$sa" -n default --ignore-not-found=true
done

echo ""
echo "Deleting all ConfigMaps with Helm annotations..."
kubectl get configmaps -n default -o json | jq -r '.items[] | select(.metadata.annotations["meta.helm.sh/release-name"] != null) | .metadata.name' | while read cm; do
  echo "Deleting ConfigMap: $cm"
  kubectl delete configmap "$cm" -n default --ignore-not-found=true
done

echo ""
echo "Deleting all Secrets with Helm annotations..."
kubectl get secrets -n default -o json | jq -r '.items[] | select(.metadata.annotations["meta.helm.sh/release-name"] != null and .type != "kubernetes.io/service-account-token") | .metadata.name' | while read secret; do
  echo "Deleting Secret: $secret"
  kubectl delete secret "$secret" -n default --ignore-not-found=true
done

echo ""
echo "Cleanup complete. All Helm-managed resources removed."
