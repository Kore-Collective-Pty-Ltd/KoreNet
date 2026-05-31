param([int]$ThrottleLimit = 10, [string]$Image = "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix1")

Write-Host "Starting mass-patch of 7.7.7 stub deployments..."

# Get all deployment names with 7.7.7 images
$stubs = kubectl get deployments -o jsonpath="{range .items[*]}{.metadata.name}{'\t'}{.spec.template.spec.containers[0].image}{'\n'}{end}" 2>&1 |
    Where-Object { $_ -match "7\.7\.7" } |
    ForEach-Object { ($_ -split "\t")[0] }

Write-Host "Found $($stubs.Count) deployments to patch"

$patched = 0
$failed = 0
$errors = @()

# Process in batches using Start-Job for parallelism
$batchSize = $ThrottleLimit
$batches = [Math]::Ceiling($stubs.Count / $batchSize)

for ($b = 0; $b -lt $batches; $b++) {
    $batch = $stubs | Select-Object -Skip ($b * $batchSize) -First $batchSize
    $batchNum = $b + 1
    Write-Host "Batch ${batchNum}/${batches}: patching $($batch.Count) deployments..."
    
    $jobs = @()
    foreach ($name in $batch) {
        $jobs += Start-Job -ScriptBlock {
            param($deployName, $img)
            # Get container name
            $cname = kubectl get deployment $deployName -o jsonpath="{.spec.template.spec.containers[0].name}" 2>&1
            if ($LASTEXITCODE -ne 0) { return "FAIL:$deployName:notfound" }
            
            # Strategic merge patch: update image + replace probes with simple http on 8080
            $patch = @{
                spec = @{
                    template = @{
                        spec = @{
                            containers = @(
                                @{
                                    name  = $cname
                                    image = $img
                                    livenessProbe = @{
                                        httpGet = @{ path = "/health"; port = 8080 }
                                        initialDelaySeconds = 30
                                        periodSeconds = 30
                                        failureThreshold = 3
                                    }
                                    readinessProbe = @{
                                        httpGet = @{ path = "/health"; port = 8080 }
                                        initialDelaySeconds = 10
                                        periodSeconds = 10
                                        failureThreshold = 3
                                    }
                                    startupProbe = $null
                                }
                            )
                        }
                    }
                }
            } | ConvertTo-Json -Depth 10 -Compress

            kubectl patch deployment $deployName --type strategic --patch $patch 2>&1 | Out-Null
            if ($LASTEXITCODE -eq 0) { return "OK:$deployName" } else { return "FAIL:$deployName:patcherror" }
        } -ArgumentList $name, $Image
    }
    
    # Wait for all jobs in this batch
    $results = $jobs | Wait-Job | Receive-Job
    $jobs | Remove-Job -Force
    
    foreach ($r in $results) {
        if ($r -match "^OK:") { $patched++ }
        else { $failed++; $errors += $r }
    }
    Write-Host "  Batch done. Total patched: $patched, failed: $failed"
}

Write-Host "`n=== SUMMARY ==="
Write-Host "Successfully patched: $patched"
Write-Host "Failed: $failed"
if ($errors.Count -gt 0) {
    Write-Host "`nFailed deployments:"
    $errors | Select-Object -First 20 | ForEach-Object { Write-Host "  $_" }
}
