$ErrorActionPreference = 'Continue'
Set-Location c:\Code\KoreNet\KoreNet

$builds = @(
    @{ image = "korevault";                    file = "KoreVault.Module/Dockerfile" },
    @{ image = "hummingbird";                  file = "Hummingbird.Module/Dockerfile" },
    @{ image = "globalmesh";                   file = "GlobalMesh.Module/Dockerfile" },
    @{ image = "sentinel-web-app";             file = "SentinelWebApp/Dockerfile" },
    @{ image = "kore-performance-benchmarking"; file = "KorePerformance.Benchmarking/Dockerfile" }
)

foreach ($b in $builds) {
    $maxRetries = 3
    $attempt = 0
    $success = $false
    while ($attempt -lt $maxRetries -and -not $success) {
        $attempt++
        Write-Host "[$($b.image)] Attempt $attempt..."
        $out = az acr build --registry korenetsacr `
            --image "$($b.image):77.7.38" `
            --image "$($b.image):latest" `
            --file $b.file . --no-wait 2>&1
        $queued = $out | Select-String "Queued"
        if ($queued) {
            Write-Host "QUEUED: $($b.image) -> $queued"
            $success = $true
        } else {
            Write-Host "ATTEMPT $attempt FAILED: $($out | Select-Object -Last 3)"
            Start-Sleep -Seconds 10
        }
    }
    if (-not $success) {
        Write-Host "FAILED after $maxRetries attempts: $($b.image)"
    }
}
Write-Host "Done."
