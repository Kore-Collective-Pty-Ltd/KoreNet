$root = "c:\Code\KoreNetFinal\KoreNet"
$registry = "korenetsacr"
$tag = "7.7.7"
$logFile = "$root\acr_build_results_$(Get-Date -Format 'yyyyMMdd_HHmmss').log"

$dockerfiles = Get-ChildItem $root -Recurse -Filter "Dockerfile" -Depth 4 |
    Where-Object { $_.FullName -notmatch '\\charts\\|\\archive\\|\\infra\\|\\cmd\\|\\deploy\\|\\ESSL\\|Common\.Fabric|WCF-Integration' } |
    Select-Object -ExpandProperty FullName

"[$(Get-Date -Format 'HH:mm:ss')] Building $($dockerfiles.Count) images with ThrottleLimit 30" | Tee-Object $logFile

$results = $dockerfiles | ForEach-Object -Parallel {
    $df = $_
    $parentDir = Split-Path $df -Parent
    $leafName = Split-Path $parentDir -Leaf

    # Convert dir name -> image name
    $name = $leafName.ToLower() `
        -replace '\.integration\.module$', '-integration' `
        -replace '\.integration$', '-integration' `
        -replace '\.module$', '' `
        -replace '\.service$', '' `
        -replace '\.', '-' `
        -replace '_', '-' `
        -replace '-{2,}', '-' `
        -replace '^-|-$', ''

    $relFile = $df.Replace("$($using:root)\", '').Replace('\', '/')
    $image = "korenet/$($name):$($using:tag)"

    "[$(Get-Date -Format 'HH:mm:ss')] START  $image  ($relFile)" | Add-Content "$($using:root)\acr_build_running.log"

    # Submit remote build to ACR — no local Docker daemon required.
    # --no-wait returns immediately; run status is tracked in ACR.
    $acrArgs = @('acr', 'build', '--registry', $using:registry,
                 '--image', $image, '--file', $relFile,
                 '--platform', 'linux/amd64', '--no-wait', '.')
    $out = & az @acrArgs 2>&1
    $ok = ($LASTEXITCODE -eq 0)
    $line = "[$(Get-Date -Format 'HH:mm:ss')] $(if ($ok) {'QUEUED'} else {'FAILED'})  $image"
    $line | Add-Content "$($using:root)\acr_build_running.log"
    if (-not $ok -and $out) {
        $out | ForEach-Object { "    $_" } | Add-Content "$($using:root)\acr_build_running.log"
    }
    [pscustomobject]@{ Image = $image; Queued = $ok }
} -ThrottleLimit 30

$succeeded = @($results | Where-Object { $_.Queued }).Count
$failed    = @($results | Where-Object { -not $_.Queued }).Count

"[$(Get-Date -Format 'HH:mm:ss')] Submitted $($dockerfiles.Count) builds: $succeeded queued, $failed failed" |
    Tee-Object $logFile -Append
if ($failed -gt 0) {
    $results | Where-Object { -not $_.Queued } |
        ForEach-Object { "  FAILED  $($_.Image)" } | Tee-Object $logFile -Append
}
