<#
  Repair the 4 still-broken dashboards (dex/exchange/gbcc/governance).
  Root cause: their deployed :7.7.7 image's CMD runs gunicorn, but gunicorn was not
  installed in that image. Source requirements.txt now includes gunicorn (already fixed,
  same as the working auth/benjii/command/compliance dashboards), so a fresh ACR build
  produces a working image. Then set-image + health-gated rollout.
#>
param(
    [string]$Tag = 'gunicorn-fix-20260622',
    [string]$Registry = 'korenetsacr',
    [string]$Namespace = 'default'
)
$ErrorActionPreference = 'Continue'
$dash = @('dex-dashboard','exchange-dashboard','gbcc-dashboard','governance-dashboard')

$built = @(); $buildFailed = @()
foreach ($d in $dash) {
    $ctx = "services/$d"
    if (-not (Test-Path (Join-Path $ctx 'Dockerfile'))) { Write-Host "[skip] no Dockerfile at $ctx"; $buildFailed += $d; continue }
    Write-Host "`n=== [build] ${d}:${Tag} (context $ctx) ==="
    az acr build --registry $Registry --image "${d}:${Tag}" $ctx 2>&1 | Select-Object -Last 4
    if ($LASTEXITCODE -eq 0) { $built += $d; Write-Host "  [ok] built ${d}:${Tag}" }
    else { $buildFailed += $d; Write-Host "  [FAIL] build ${d}" }
}

Write-Host "`n=== BUILD SUMMARY === built=$($built -join ',')  failed=$($buildFailed -join ',')"
if ($built.Count -eq 0) { Write-Host 'No images built; aborting rollout.'; exit 1 }

$deployed = @(); $deployFailed = @()
foreach ($d in $built) {
    Write-Host "`n=== [deploy] $d -> ${d}:${Tag} ==="
    kubectl set image "deployment/$d" "${d}=${Registry}.azurecr.io/${d}:${Tag}" -n $Namespace 2>&1
    $st = kubectl rollout status "deployment/$d" -n $Namespace --timeout=150s 2>&1 | Out-String
    if ($LASTEXITCODE -eq 0 -and $st -match 'successfully rolled out') { $deployed += $d; Write-Host "  [ok] $d rolled out" }
    else { $deployFailed += $d; Write-Host "  [FAIL] $d rollout: $($st.Trim())" }
}

Write-Host "`n================ DASHBOARD REPAIR SUMMARY ================"
Write-Host "Built : $($built -join ', ')"
Write-Host "Rolled out OK : $($deployed -join ', ')"
if ($buildFailed.Count) { Write-Host "Build failed  : $($buildFailed -join ', ')" }
if ($deployFailed.Count) { Write-Host "Rollout failed: $($deployFailed -join ', ')" }
