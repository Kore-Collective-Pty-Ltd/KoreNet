# Apply banking.korenet.cloud + bank-api.korenet.cloud fixes (GoDaddy TLS, BFF routes).
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "Applying bank-api ingress (wildcard-korenet-cloud-tls)..."
kubectl apply -f (Join-Path $Root "k8s/bank-api-ingress.yaml")

Write-Host "Patching banking ingress TLS to wildcard-korenet-cloud-tls..."
kubectl patch ingress korenet-banking -n default --type=merge --patch-file (Join-Path $Root "k8s/banking-tls-patch.json")

Write-Host "Setting portal API URL (in-cluster) and route-patch startup..."
kubectl set env deployment/korenet-banking -n default `
  KORENET_API_URL=http://korenet-api.default.svc.cluster.local:8080 `
  BANKING_PUBLIC_API_URL=https://bank-api.korenet.cloud

kubectl patch deployment korenet-banking -n default --patch-file (Join-Path $Root "k8s/korenet-banking-route-patch.yaml")

Write-Host "Waiting for rollouts..."
kubectl rollout status deployment/korenet-banking -n default --timeout=180s
kubectl rollout status deployment/korenet-api -n default --timeout=180s

Write-Host "Smoke checks..."
curl.exe -skS -m 20 -w "`nbank-api health HTTP:%{http_code}`n" https://bank-api.korenet.cloud/api/banking/health
curl.exe -skS -m 20 -w "`nbanking portal health HTTP:%{http_code}`n" https://banking.korenet.cloud/health

Write-Host "Done."
