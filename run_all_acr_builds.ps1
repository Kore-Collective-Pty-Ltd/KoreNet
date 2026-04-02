$root = "c:\Code\KoreNetFinal\KoreNet"
$registry = "korenetsacr"
$tag = "77.7.7"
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
