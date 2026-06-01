param([string]$Image = "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix1")

Write-Host "Starting mass-patch of 7.7.7 stub deployments..."

# Get all deployment names+container names with 7.7.7 images
$allDeployments = kubectl get deployments -o jsonpath="{range .items[*]}{.metadata.name}{'\t'}{.spec.template.spec.containers[0].name}{'\t'}{.spec.template.spec.containers[0].image}{'\n'}{end}" 2>&1
$stubs = $allDeployments | Where-Object { $_ -match "7\.7\.7" } | ForEach-Object {
    $parts = $_ -split "\t"
    [PSCustomObject]@{ DeployName = $parts[0]; ContainerName = $parts[1]; Image = $parts[2] }
}

Write-Host "Found $($stubs.Count) deployments to patch"

$patched = 0
$failed = 0
$failedNames = @()
$i = 0

foreach ($stub in $stubs) {
    $i++
    if ($i % 50 -eq 0) { Write-Host "Progress: $i/$($stubs.Count) (patched=$patched, failed=$failed)" }
    
    $result = kubectl set image "deployment/$($stub.DeployName)" "*=$Image" 2>&1
    if ($LASTEXITCODE -eq 0) {
        $patched++
    } else {
        $failed++
        $failedNames += "$($stub.DeployName): $result"
    }
}

Write-Host "`n=== SUMMARY ==="
Write-Host "Successfully patched: $patched / $($stubs.Count)"
Write-Host "Failed: $failed"
if ($failedNames.Count -gt 0) {
    Write-Host "`nFirst 10 failures:"
    $failedNames | Select-Object -First 10 | ForEach-Object { Write-Host "  $_" }
}
