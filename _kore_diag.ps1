$env:PATH = "C:\Users\BryanMaiden\.kube;C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin;" + $env:PATH

Write-Host "=== kore-bank-artifacts tags ==="
az acr repository show-tags --name korenetsacr --repository kore-bank-artifacts --orderby time_desc --top 5 --output tsv 2>&1

Write-Host "=== kore-regulator-packs tags ==="
az acr repository show-tags --name korenetsacr --repository kore-regulator-packs --orderby time_desc --top 5 --output tsv 2>&1

Write-Host "=== kore-verification-portal tags ==="
az acr repository show-tags --name korenetsacr --repository kore-verification-portal --orderby time_desc --top 5 --output tsv 2>&1

Write-Host "=== liveness probes ==="
kubectl get deployment kore-bank-artifacts -n kore-system -o jsonpath="{.spec.template.spec.containers[0].livenessProbe.initialDelaySeconds}" 2>&1
Write-Host ""
kubectl get deployment kore-regulator-packs -n kore-system -o jsonpath="{.spec.template.spec.containers[0].livenessProbe.initialDelaySeconds}" 2>&1
Write-Host ""
kubectl get deployment kore-verification-portal -n kore-system -o jsonpath="{.spec.template.spec.containers[0].livenessProbe.initialDelaySeconds}" 2>&1
