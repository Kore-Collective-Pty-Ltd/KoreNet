param(
  [string]$Namespace = "korenet"
)

kubectl create namespace $Namespace --dry-run=client -o yaml | kubectl apply -f -

# Inject policy into ConfigMap file (simple placeholder note)
kubectl apply -f "../k8s/configmap-ncd-policy.yaml"

Write-Host "Applied ConfigMap ncd-policy in namespace $Namespace"
Write-Host "Patch Sentinel deployment using ../k8s/sentinel-deployment-patch.yaml (kustomize/helm preferred)."
