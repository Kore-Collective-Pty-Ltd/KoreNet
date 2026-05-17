$env:PATH = "C:\Users\BryanMaiden\.kube;C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin;" + $env:PATH

Write-Host "=== Liveness Probes ==="
kubectl get deployment kore-bank-artifacts kore-regulator-packs kore-verification-portal -n kore-system -o jsonpath="{range .items[*]}{.metadata.name}: delay={.spec.template.spec.containers[0].livenessProbe.initialDelaySeconds} period={.spec.template.spec.containers[0].livenessProbe.periodSeconds} fail={.spec.template.spec.containers[0].livenessProbe.failureThreshold}{'\n'}{end}" 2>&1

Write-Host ""
Write-Host "=== Current logs (live, not previous) ==="
kubectl logs kore-bank-artifacts-5d49c65997-7slqf -n kore-system --tail=5 2>&1
kubectl logs kore-regulator-packs-5869b8496f-brbhp -n kore-system --tail=5 2>&1
kubectl logs kore-verification-portal-74dc958bd4-2fzmk -n kore-system --tail=5 2>&1

Write-Host ""
Write-Host "=== Events ==="
kubectl get events -n kore-system --field-selector reason=BackOff --sort-by=".lastTimestamp" 2>&1 | Select-Object -Last 10
