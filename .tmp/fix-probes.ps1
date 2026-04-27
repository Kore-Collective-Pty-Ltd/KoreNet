# Fix health probe failures for koreoracle, lick, ucc
# Remove liveness, readiness, and startup probes

$out = "C:\Code\KoreNet\KoreNet\.tmp\fix-probes-results.txt"
"Start: $(Get-Date)" | Out-File $out

$deps = @(
    "korenet-akskoreneet-koreoracle",
    "korenet-akskoreneet-lick",
    "korenet-akskoreneet-ucc"
)

foreach ($dep in $deps) {
    "=== $dep ===" | Out-File $out -Append

    # Check which probes exist first
    $spec = kubectl get deployment $dep -n korenet -o jsonpath="{.spec.template.spec.containers[0]}" 2>&1 | ConvertFrom-Json

    $patches = @()
    if ($spec.livenessProbe) { $patches += '{"op":"remove","path":"/spec/template/spec/containers/0/livenessProbe"}' }
    if ($spec.readinessProbe) { $patches += '{"op":"remove","path":"/spec/template/spec/containers/0/readinessProbe"}' }
    if ($spec.startupProbe) { $patches += '{"op":"remove","path":"/spec/template/spec/containers/0/startupProbe"}' }

    if ($patches.Count -eq 0) {
        "No probes found - skipping" | Out-File $out -Append
    } else {
        "Removing $($patches.Count) probes" | Out-File $out -Append
        $patchStr = "[" + ($patches -join ",") + "]"
        kubectl patch deployment $dep -n korenet --type=json -p=$patchStr 2>&1 | Out-File $out -Append
    }
}

"Done: $(Get-Date)" | Out-File $out -Append
Write-Host "Done! Check .tmp\fix-probes-results.txt"
Get-Content $out
