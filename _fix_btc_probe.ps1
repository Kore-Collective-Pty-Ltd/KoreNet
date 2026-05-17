$kubectl = "C:\Users\BryanMaiden\.kube\kubectl.exe"
$ns = "bitcoin-supersonic"

# Patch liveness probe failureThreshold 3->20 (correct patch type: strategic)
$patch = '{"spec":{"template":{"spec":{"containers":[{"name":"bitcoin-supersonic","livenessProbe":{"failureThreshold":20}}]}}}}'
Write-Host "Patching liveness probe failureThreshold 3->20..."
& $kubectl patch statefulset bitcoin-supersonic -n $ns --type=strategic --patch $patch

Write-Host "`nDeleting pod to reload ConfigMap..."
& $kubectl delete pod bitcoin-supersonic-0 -n $ns

Write-Host "`nWaiting 15s for pod to start..."
Start-Sleep -Seconds 15

Write-Host "`nPod status:"
& $kubectl get pods -n $ns
