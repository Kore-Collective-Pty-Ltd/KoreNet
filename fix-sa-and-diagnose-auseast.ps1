Write-Host "=== STEP 1: Scale SA 'bytes' nodepool 5->8 ===" -ForegroundColor Cyan
az aks nodepool scale `
    -g korenetprod `
    --cluster-name akskorenet-sa `
    --name bytes `
    --node-count 8 `
    --no-wait `
    --subscription 5ebb02ce-71f3-409b-91d3-e33bd7352b03 2>&1
Write-Host "Scaling initiated (--no-wait). 3 new D8s_v3 nodes spinning up." -ForegroundColor Green

Write-Host ""
Write-Host "=== STEP 2: AusEast - identify CrashLoopBackOff pods ===" -ForegroundColor Cyan
$crashPods = kubectl get pods -n korenet-umbrella --context akskoreneet-australiaeast-admin --no-headers 2>&1 |
    Where-Object { $_ -match "CrashLoop" } |
    ForEach-Object { ($_ -split '\s+')[0] }
Write-Host "CrashLoop pods found: $($crashPods.Count)"
$sampleCrash = $crashPods | Select-Object -First 5
foreach ($pod in $sampleCrash) {
    Write-Host ""
    Write-Host "--- logs: $pod ---" -ForegroundColor Yellow
    kubectl logs $pod -n korenet-umbrella --context akskoreneet-australiaeast-admin --tail=30 --previous 2>&1 | Select-Object -Last 30
}

Write-Host ""
Write-Host "=== STEP 3: AusEast - CreateContainerConfigError pods ===" -ForegroundColor Cyan
$configErrPods = kubectl get pods -n korenet-umbrella --context akskoreneet-australiaeast-admin --no-headers 2>&1 |
    Where-Object { $_ -match "CreateContainerConfigError" } |
    ForEach-Object { ($_ -split '\s+')[0] }
Write-Host "ConfigError pods found: $($configErrPods.Count)"
foreach ($pod in $configErrPods) {
    Write-Host ""
    Write-Host "--- describe: $pod ---" -ForegroundColor Yellow
    kubectl describe pod $pod -n korenet-umbrella --context akskoreneet-australiaeast-admin 2>&1 |
        Select-String "Error|Warning|secret|configmap|not found|reason|message" -CaseSensitive:$false | Head -20
}

Write-Host ""
Write-Host "=== STEP 4: AusEast pod state NOW ===" -ForegroundColor Cyan
kubectl get pods -n korenet-umbrella --context akskoreneet-australiaeast-admin --no-headers 2>&1 |
    ForEach-Object { ($_ -split '\s+')[2] } |
    Group-Object | Sort-Object Name |
    ForEach-Object { "{0,-35} {1}" -f $_.Name, $_.Count }

Write-Host ""
Write-Host "=== STEP 5: AusEast - sample Pending pod events (why are pods Pending?) ===" -ForegroundColor Cyan
$pendingPod = kubectl get pods -n korenet-umbrella --context akskoreneet-australiaeast-admin --no-headers 2>&1 |
    Where-Object { $_ -match "\s+Pending\s+" } |
    Select-Object -First 1 |
    ForEach-Object { ($_ -split '\s+')[0] }
if ($pendingPod) {
    Write-Host "Sampling Pending pod: $pendingPod"
    kubectl describe pod $pendingPod -n korenet-umbrella --context akskoreneet-australiaeast-admin 2>&1 |
        Select-String "Events|Error|Warning|reason|FailedScheduling|Insufficient|taint|resource" -CaseSensitive:$false | Select-Object -Last 30
}

Write-Host ""
Write-Host "=== STEP 6: AusEast node count + CPU ===" -ForegroundColor Cyan
kubectl top nodes --context akskoreneet-australiaeast-admin 2>&1 | Select-Object -Last 15
