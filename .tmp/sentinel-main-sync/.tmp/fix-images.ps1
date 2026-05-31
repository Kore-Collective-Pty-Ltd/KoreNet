# Fix ImagePullBackOff pods and old 7.7.7 image pods with livefix2
$livefix2 = "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix2"
$out = "C:\Code\KoreNet\KoreNet\.tmp\fix-images-results.txt"
"Start: $(Get-Date)" | Out-File $out

$deps = @(
    # ImagePullBackOff deployments
    "korenet-akskoreneet-atomic-settlement-service",
    "korenet-akskoreneet-benjii-frontend",
    "korenet-akskoreneet-sa-payment-visibility",
    "korenet-akskoreneet-sentinel-enforce",
    "korenet-akskoreneet-sentinel-forceclear-engine",
    "korenet-akskoreneet-settlement-authority",
    "korenet-akskoreneet-treasury-assert",
    # Old 7.7.7 image deployments
    "korenet-akskoreneet-ledger-truth",
    "korenet-akskoreneet-sovereign-core",
    "korenet-akskoreneet-sentinel-worker"
)

foreach ($dep in $deps) {
    "=== $dep ===" | Out-File $out -Append
    $containers = kubectl get deployment $dep -n korenet -o jsonpath="{.spec.template.spec.containers[*].name}" 2>&1
    if (-not $containers -or $containers -like "*not found*") {
        "SKIPPED (not found)" | Out-File $out -Append
        continue
    }
    $containerList = ($containers -split '\s+') | Where-Object { $_ -ne "" }
    foreach ($c in $containerList) {
        $result = kubectl set image "deployment/$dep" -n korenet "${c}=${livefix2}" 2>&1
        $result | Out-File $out -Append
    }
}

# Also check globalmesh-dashboard (no prefix)
"=== globalmesh-dashboard (no prefix check) ===" | Out-File $out -Append
$img = kubectl get deployment globalmesh-dashboard -n korenet -o jsonpath="{.spec.template.spec.containers[0].image}" 2>&1
"Current image: $img" | Out-File $out -Append
if ($img -like "*7.7.7*" -or $img -like "*77.7.7*") {
    $c = kubectl get deployment globalmesh-dashboard -n korenet -o jsonpath="{.spec.template.spec.containers[0].name}" 2>&1
    kubectl set image deployment/globalmesh-dashboard -n korenet "${c}=${livefix2}" 2>&1 | Out-File $out -Append
}

# Check korenet-akskoreneet-globalmesh-dashboard (with prefix)
"=== korenet-akskoreneet-globalmesh-dashboard (prefix check) ===" | Out-File $out -Append
$img2 = kubectl get deployment korenet-akskoreneet-globalmesh-dashboard -n korenet -o jsonpath="{.spec.template.spec.containers[0].image}" 2>&1
"Current image: $img2" | Out-File $out -Append

"Done: $(Get-Date)" | Out-File $out -Append
Write-Host "Done! Check .tmp\fix-images-results.txt"
Get-Content $out
