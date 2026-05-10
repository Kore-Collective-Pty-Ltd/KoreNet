$env:PATH = "C:\Users\BryanMaiden\.kube;" + $env:PATH
$patch = '{"spec":{"template":{"spec":{"containers":[{"name":"prometheus","livenessProbe":{"initialDelaySeconds":180,"failureThreshold":6}}]}}}}'
kubectl patch deployment prometheus -n kip-monitoring -p $patch
Write-Host "Prometheus patch done"
kubectl get deployment prometheus -n kip-monitoring -o jsonpath="{.spec.template.spec.containers[0].livenessProbe.initialDelaySeconds}"
Write-Host ""
