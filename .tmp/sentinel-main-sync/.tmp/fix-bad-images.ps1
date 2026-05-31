$ErrorActionPreference = 'Continue'
$livefix2 = "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix2"
$badImageDeployments = @(
    "korenet-akskoreneet-dead-man-switch",
    "korenet-akskoreneet-deployment-orchestrator",
    "korenet-akskoreneet-financialdataproviders",
    "kesf",
    "ifich"
)

foreach ($d in $badImageDeployments) {
    $result = kubectl set image deployment/$d -n korenet "*=$livefix2" 2>&1
    Write-Host "$d => $result"
}

Write-Host "=== SETTLEMENT-AUTHORITY DESCRIBE ==="
kubectl describe pod -n korenet -l app=korenet-akskoreneet-settlement-authority 2>&1 | Select-String "Warning|Error|Missing|configmap|secret|cannot|fail" | Select-Object -First 15

Write-Host "=== SA-PAYMENT-VISIBILITY DESCRIBE ==="
kubectl describe pod -n korenet -l "app=korenet-akskoreneet-sa-payment-visibility" 2>&1 | Select-String "Warning|Error|Missing|configmap|secret|cannot|fail" | Select-Object -First 15

Write-Host "=== KOREBTC-NODE-0 DESCRIBE ==="
kubectl describe pod korenet-akskoreneet-korebtc-node-0 -n korenet 2>&1 | Select-String "Warning|Error|Missing|configmap|secret|cannot|fail" | Select-Object -First 15
