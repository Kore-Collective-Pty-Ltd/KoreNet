# Post-deploy guard: keep default namespace korenet-sentinel-enforce at 1 healthy replica.
$ErrorActionPreference = 'Stop'
$Ns = 'default'
$Deploy = 'korenet-sentinel-enforce'

kubectl apply -f "$PSScriptRoot/sentinel-enforce-default-deployment.yaml"
kubectl apply -f "$PSScriptRoot/sentinel-enforce-service.yaml"

foreach ($rs in kubectl get rs -n $Ns -l app.kubernetes.io/name=sentinel-enforce -o jsonpath='{range .items[?(@.spec.replicas>0)]}{.metadata.name}{" "}{.metadata.annotations.deployment\.kubernetes\.io/revision}{"\n"}{end}' 2>$null) {
    if (-not $rs) { continue }
    $parts = $rs.Trim().Split(' ', 2)
    if ($parts.Count -lt 2) { continue }
    $rsName, $rev = $parts[0], $parts[1]
    $currentRev = kubectl get deploy $Deploy -n $Ns -o jsonpath='{.metadata.annotations.deployment\.kubernetes\.io/revision}' 2>$null
    if ($rev -and $currentRev -and $rev -ne $currentRev) {
        Write-Host "Scaling stale RS $rsName (rev $rev, current $currentRev) to 0..." -ForegroundColor Yellow
        kubectl scale rs/$rsName -n $Ns --replicas=0 | Out-Null
    }
}

$badPods = kubectl get pods -n $Ns -l app.kubernetes.io/name=sentinel-enforce -o json 2>$null | ConvertFrom-Json
foreach ($pod in @($badPods.items)) {
    $ready = ($pod.status.containerStatuses | Where-Object { $_.ready }).Count -gt 0
    if (-not $ready) {
        Write-Host "Deleting unhealthy pod $($pod.metadata.name)..." -ForegroundColor Yellow
        kubectl delete pod $pod.metadata.name -n $Ns --force --grace-period=0 2>$null | Out-Null
    }
}

kubectl scale deployment/$Deploy -n $Ns --replicas=1 | Out-Null
kubectl rollout status deployment/$Deploy -n $Ns --timeout=180s
kubectl get deploy $Deploy -n $Ns
kubectl get pods -n $Ns -l app.kubernetes.io/name=sentinel-enforce -o wide
