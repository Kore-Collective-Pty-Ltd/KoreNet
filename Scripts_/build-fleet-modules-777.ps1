# Build and push P0/P1 fleet module images to ACR (tag 7.7.7).
# Run from repo root: .\Scripts\build-fleet-modules-777.ps1
# Single module (validated): .\Scripts\build-module-acr.ps1 -Image banking-module -Dockerfile Banking.Module/Dockerfile -Wait
param(
    [string]$Registry = "korenetsacr",
    [string]$Tag = "7.7.7",
    [switch]$Wait,
    [string[]]$Only
)

Set-Location (Split-Path $PSScriptRoot)

$modules = @(
  @{ img = "ull-module"; df = "ULL.Module/Dockerfile" },
  @{ img = "korenation-module"; df = "KoreNation.Module/Dockerfile" },
  @{ img = "koreiso20022-module"; df = "KoreISO20022.Module/Dockerfile" },
  @{ img = "bryan-module"; df = "BRYAN.Module/Dockerfile" },
  @{ img = "laura-module"; df = "LAURA.Module/Dockerfile" },
  @{ img = "life-orchestrator"; df = "LIFE.Orchestrator/Dockerfile" },
  @{ img = "eternal-dragon"; df = "EternalDragon.Module/Dockerfile" },
  @{ img = "fastpass"; df = "FastPass.Module/Dockerfile" },
  @{ img = "eternal-gateway"; df = "EternalGateway.Module/Dockerfile" },
  @{ img = "banking-module"; df = "Banking.Module/Dockerfile" },
  @{ img = "livinci-orchestrator"; df = "services/livinci-orchestrator/Dockerfile" }
)

if ($Only -and $Only.Count -eq 1 -and $Only[0] -match ',') {
  $Only = $Only[0] -split ',' | ForEach-Object { $_.Trim() }
}
if ($Only -and $Only.Count -gt 0) {
  $modules = $modules | Where-Object { $Only -contains $_.img }
}

Write-Host "Building $($modules.Count) fleet modules -> ${Registry}:${Tag}" -ForegroundColor Cyan

$queued = 0
$failed = 0
$buildScript = Join-Path $PSScriptRoot "build-module-acr.ps1"

foreach ($item in $modules) {
  $img = $item.img
  $df = $item.df
  if (-not (Test-Path $df)) {
    Write-Host "SKIP (missing Dockerfile): $img -> $df" -ForegroundColor Yellow
    $failed++
    continue
  }

  $invokeArgs = @{
    Image      = $img
    Dockerfile = $df
    Registry   = $Registry
    Tag        = $Tag
  }
  if ($Wait) { $invokeArgs.Wait = $true }

  try {
    & $buildScript @invokeArgs
    if ($LASTEXITCODE -eq 0) {
      Write-Host "QUEUED: $img" -ForegroundColor Green
      $queued++
    } else {
      $failed++
    }
  } catch {
    Write-Host "FAILED: $img - $_" -ForegroundColor Red
    $failed++
  }
}
Write-Host "`n=== FLEET BUILD SUMMARY ===" -ForegroundColor Cyan
Write-Host "Queued: $queued / $($modules.Count)"
Write-Host "Failed: $failed"

if ($failed -gt 0) { exit 1 }

Write-Host "`nMonitor ACR runs:" -ForegroundColor Cyan
Write-Host '  az acr task list-runs --registry' $Registry '--top 50 -o table'
