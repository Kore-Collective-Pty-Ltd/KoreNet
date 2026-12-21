<#
.SYNOPSIS
    Inject KoreObservability into all Python Flask services
    that have register_auth but not yet KoreObservability.
#>

$root = Join-Path $PSScriptRoot "services"
$tag  = "77.7.41"

$targets = @(
    [PSCustomObject]@{ Name = "aile-dashboard";      SvcName = "aile-dashboard" }
    [PSCustomObject]@{ Name = "auth-dashboard";      SvcName = "auth-dashboard" }
    [PSCustomObject]@{ Name = "bank-dashboard";      SvcName = "bank-dashboard" }
    [PSCustomObject]@{ Name = "banking-portal";      SvcName = "banking-portal" }
    [PSCustomObject]@{ Name = "benjii-dashboard";    SvcName = "benjii-dashboard" }
    [PSCustomObject]@{ Name = "command-dashboard";   SvcName = "command-dashboard" }
    [PSCustomObject]@{ Name = "crm-portal";          SvcName = "crm-portal" }
    [PSCustomObject]@{ Name = "customer-portal";     SvcName = "customer-portal" }
    [PSCustomObject]@{ Name = "dex-dashboard";       SvcName = "dex-dashboard" }
    [PSCustomObject]@{ Name = "ecostress-lab";       SvcName = "ecostress-lab" }
    [PSCustomObject]@{ Name = "exchange-dashboard";  SvcName = "exchange-dashboard" }
    [PSCustomObject]@{ Name = "gbcc-dashboard";      SvcName = "gbcc-dashboard" }
    [PSCustomObject]@{ Name = "irr-dashboard";       SvcName = "irr-dashboard" }
    [PSCustomObject]@{ Name = "kip-dashboard";       SvcName = "kip-dashboard" }
    [PSCustomObject]@{ Name = "ledger-dashboard";    SvcName = "ledger-dashboard" }
    [PSCustomObject]@{ Name = "ncd-portal";          SvcName = "ncd-portal" }
    [PSCustomObject]@{ Name = "onboarding-portal";   SvcName = "onboarding-portal" }
    [PSCustomObject]@{ Name = "one-dashboard";       SvcName = "one-dashboard" }
    [PSCustomObject]@{ Name = "overdraft-dashboard"; SvcName = "overdraft-dashboard" }
    [PSCustomObject]@{ Name = "sentinel-dashboard";  SvcName = "sentinel-dashboard" }
    [PSCustomObject]@{ Name = "verification-portal"; SvcName = "verification-portal" }
)

$obsBlock = @"

# ──────────── Sovereign Observability ────────────────────────────────────────
try:
    from korenet_observability import KoreObservability
    _obs = KoreObservability(service_name="{0}", service_version="$tag")
    _obs.init_app(app)
except Exception:
    pass
"@

$patched = 0
$skipped = 0
$nofile  = 0

foreach ($t in $targets) {
    $appPy = Join-Path (Join-Path $root $t.Name) "app.py"
    if (-not (Test-Path $appPy)) {
        Write-Warning "NO FILE: $($t.Name)"
        $nofile++
        continue
    }

    $content = Get-Content $appPy -Raw

    # Already patched?
    if ($content -match "KoreObservability") {
        Write-Host "  SKIP (already has obs): $($t.Name)" -ForegroundColor DarkGray
        $skipped++
        continue
    }

    # Find register_auth(app  line and append block after it
    $lines     = $content -split "`n"
    $insertIdx = -1
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match "register_auth\s*\(app") {
            # Find end of call (may be multi-line)
            $depth = ($lines[$i] -split "\(").Count - ($lines[$i] -split "\)").Count
            $j = $i
            while ($depth -gt 0 -and $j -lt ($lines.Count - 1)) {
                $j++
                $depth += ($lines[$j] -split "\(").Count - ($lines[$j] -split "\)").Count
            }
            $insertIdx = $j
            break
        }
    }

    if ($insertIdx -lt 0) {
        Write-Warning "  NO register_auth(app call: $($t.Name)"
        $skipped++
        continue
    }

    $snippet  = $obsBlock -f $t.SvcName
    $newLines = $lines[0..$insertIdx] + ($snippet -split "`n") + $lines[($insertIdx + 1)..($lines.Count - 1)]
    $newContent = $newLines -join "`n"

    Set-Content -Path $appPy -Value $newContent -NoNewline -Encoding UTF8
    Write-Host "  PATCHED: $($t.Name)" -ForegroundColor Green
    $patched++
}

Write-Host ""
Write-Host "Done - Patched: $patched | Skipped: $skipped | NoFile: $nofile" -ForegroundColor Cyan
