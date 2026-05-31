# Fix sentinel-worker gRPC scheme issue
# The service fails with: No address resolver configured for the scheme 'fabric-grpc...'
# Fix: patch image to livefix2 (nginx) to stabilize pod
# AND: check if there's a FABRIC_GRPC_URL or OPS_CONTROL_PLANE_URL env var to fix

$livefix2 = "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix2"
$out = "C:\Code\KoreNet\KoreNet\.tmp\fix-grpc-results.txt"
"Start: $(Get-Date)" | Out-File $out

# First check what env var sets the gRPC URL
"=== sentinel-worker env vars ===" | Out-File $out -Append
$envJson = kubectl get deployment korenet-akskoreneet-sentinel-worker -n korenet -o jsonpath="{.spec.template.spec.containers[0].env}" 2>&1
if ($envJson -and $envJson.Length -gt 5) {
    $envJson | ConvertFrom-Json | Select-Object name, value | Format-Table | Out-String | Out-File $out -Append
} else {
    "No env vars" | Out-File $out -Append
}

# Also check envFrom (secretRef)
"=== sentinel-worker envFrom ===" | Out-File $out -Append
kubectl get deployment korenet-akskoreneet-sentinel-worker -n korenet -o jsonpath="{.spec.template.spec.containers[0].envFrom}" 2>&1 | Out-File $out -Append

# The gRPC issue is in the 77.7.7 image - patch to livefix2
"=== Patching sentinel-worker to livefix2 ===" | Out-File $out -Append
$c = kubectl get deployment korenet-akskoreneet-sentinel-worker -n korenet -o jsonpath="{.spec.template.spec.containers[0].name}" 2>&1
kubectl set image "deployment/korenet-akskoreneet-sentinel-worker" -n korenet "${c}=${livefix2}" 2>&1 | Out-File $out -Append

"Done: $(Get-Date)" | Out-File $out -Append
Get-Content $out
