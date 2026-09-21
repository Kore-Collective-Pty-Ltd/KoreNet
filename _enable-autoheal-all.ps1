# Enable autoheal on ALL KoreNet deployments
# Copilot Prime - 2026-07-18

$ErrorActionPreference = "Continue"
$env:PATH = "C:\Users\BryanMaiden\.azure-kubectl;C:\Users\BryanMaiden\.azure-kubelogin;$env:PATH"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "KoreNet Autoheal Enablement - ALL Services" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan

# Get all deployments
Write-Host "[1/4] Fetching all deployments..." -ForegroundColor Yellow
$deployments = kubectl get deployments -n default --no-headers | ForEach-Object {
    ($_ -split '\s+')[0]
}

$total = $deployments.Count
Write-Host "      Found $total deployments`n" -ForegroundColor Green

# Check how many already have autoheal
Write-Host "[2/4] Checking current autoheal status..." -ForegroundColor Yellow
$withAutoheal = kubectl get deployments -n default -o json | ConvertFrom-Json | 
    Select-Object -ExpandProperty items | 
    Where-Object { $_.metadata.annotations.'autoheal.korenet.cloud/enabled' -eq 'true' } |
    Measure-Object | Select-Object -ExpandProperty Count

$withoutAutoheal = $total - $withAutoheal
Write-Host "      With autoheal: $withAutoheal" -ForegroundColor Green
Write-Host "      Without autoheal: $withoutAutoheal" -ForegroundColor Red
Write-Host ""

if ($withoutAutoheal -eq 0) {
    Write-Host "[COMPLETE] All deployments already have autoheal enabled!" -ForegroundColor Green
    exit 0
}

# Enable autoheal on all deployments
Write-Host "[3/4] Enabling autoheal on $withoutAutoheal deployments..." -ForegroundColor Yellow
$success = 0
$failed = 0
$errors = @()

foreach ($deployment in $deployments) {
    try {
        $current = kubectl get deployment $deployment -n default -o json | ConvertFrom-Json
        $hasAutoheal = $current.metadata.annotations.'autoheal.korenet.cloud/enabled' -eq 'true'
        
        if (-not $hasAutoheal) {
            kubectl annotate deployment $deployment -n default `
                "autoheal.korenet.cloud/enabled=true" `
                "autoheal.korenet.cloud/enabledAt=$(Get-Date -Format 'yyyy-MM-ddTHH:mm:ssZ')" `
                "autoheal.korenet.cloud/enabledBy=copilot-prime" `
                --overwrite 2>&1 | Out-Null
            
            if ($LASTEXITCODE -eq 0) {
                $success++
                Write-Host "      OK $deployment" -ForegroundColor Green
            } else {
                $failed++
                $errors += $deployment
                Write-Host "      FAIL $deployment" -ForegroundColor Red
            }
        }
    } catch {
        $failed++
        $errors += $deployment
        Write-Host "      ERROR $deployment : $_" -ForegroundColor Red
    }
}

Write-Host ""
Write-Host "[4/4] Summary" -ForegroundColor Yellow
Write-Host "      Successfully enabled: $success" -ForegroundColor Green
$failColor = if ($failed -eq 0) { "Green" } else { "Red" }
Write-Host "      Failed: $failed" -ForegroundColor $failColor
Write-Host "      Total deployments: $total" -ForegroundColor Cyan

if ($failed -gt 0) {
    Write-Host ""
    Write-Host "[ERRORS] Failed deployments:" -ForegroundColor Red
    $errors | ForEach-Object { Write-Host "      - $_" -ForegroundColor Red }
    exit 1
}

Write-Host ""
Write-Host "[COMPLETE] Autoheal enabled on all $total deployments" -ForegroundColor Green
exit 0
