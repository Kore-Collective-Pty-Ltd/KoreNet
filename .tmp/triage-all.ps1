$out = "C:\Code\KoreNet\KoreNet\.tmp\triage-all.txt"
Remove-Item $out -ErrorAction SilentlyContinue

# 1. ACR build failure logs
"=== ACR BUILD FAILURE LOGS (df14d) ===" | Out-File $out
az acr task logs --registry korenetsacr --run-id df14d 2>&1 | Select-Object -Last 40 | Out-File $out -Append

# 2. ImagePullBackOff pods and their images
"`n=== ImagePullBackOff PODS ===" | Out-File $out -Append
$imgPullPods = kubectl get pods -n korenet --no-headers 2>&1 | Select-String "ImagePullBackOff" | ForEach-Object { ($_ -split '\s+')[0] }
foreach ($pod in $imgPullPods) {
    $img = kubectl get pod $pod -n korenet -o jsonpath="{.spec.containers[0].image}" 2>&1
    "$pod => $img" | Out-File $out -Append
}

# 3. Current sentinel-enforce image
"`n=== SENTINEL-ENFORCE IMAGE ===" | Out-File $out -Append
kubectl get deployment korenet-akskoreneet-sentinel-enforce -n korenet -o jsonpath="{.spec.template.spec.containers[0].image}" 2>&1 | Out-File $out -Append

# 4. Sample logs from 5 unique new crashers (excluding old 5d RS pods)
"`n=== SAMPLE CRASH LOGS (new pods, last 15 lines each) ===" | Out-File $out -Append
$newCrashers = @(
    "frontend-server-5b9859f598-m7t76",
    "korenet-akskoreneet-escrow-6c547f9976-fcjrl",
    "korenet-akskoreneet-koreorchestrator-5597dcc9bf-9kxqg",
    "korenet-akskoreneet-sentinel-inbound-worker-7666b5b5d6-dzjn6",
    "korenet-akskoreneet-lick-6c5f858978-vjv8m",
    "korenet-akskoreneet-monitoring-5f896f9647-dzkhd",
    "korenet-akskoreneet-integrations-7f6c864bcb-j6bvn",
    "korenet-akskoreneet-kore-orch-6754564f6c-74fqd"
)
foreach ($pod in $newCrashers) {
    "--- $pod ---" | Out-File $out -Append
    kubectl logs $pod -n korenet --previous --tail=15 2>&1 | Out-File $out -Append
}

# 5. Current status of all key deployments
"`n=== KEY DEPLOYMENT STATUS ===" | Out-File $out -Append
kubectl get deployment -n korenet --no-headers 2>&1 | Where-Object { $_ -match "0/" } | Select-Object -First 50 | Out-File $out -Append

# Done
"`n=== DONE ===" | Out-File $out -Append
Get-Content $out
