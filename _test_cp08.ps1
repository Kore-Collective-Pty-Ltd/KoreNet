# _test_cp08.ps1 — Sovereign Stack cp08 Test Suite (15 modules)
# Tests: /health, /status, /overview, /metrics, /lick/authenticate, /gfo/execute, /cross-integration/sync
# GET requests do NOT pass -Body. POST requests pass a minimal JSON body.

$BASE = "https://fastapi.korenet.cloud"
$passed = 0
$failed = 0
$errors = @()

function Test-Endpoint {
    param(
        [string]$Label,
        [string]$Method,
        [string]$Url,
        [hashtable]$Body = $null
    )
    try {
        if ($Method -eq "GET") {
            $resp = Invoke-WebRequest -Uri $Url -Method GET -UseBasicParsing -TimeoutSec 10 -ErrorAction Stop
        } else {
            $jsonBody = if ($Body) { ($Body | ConvertTo-Json -Compress) } else { '{}' }
            $resp = Invoke-WebRequest -Uri $Url -Method $Method -Body $jsonBody -ContentType "application/json" -UseBasicParsing -TimeoutSec 10 -ErrorAction Stop
        }
        if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 300) {
            Write-Host "  [PASS] $Label ($($resp.StatusCode))" -ForegroundColor Green
            $script:passed++
        } else {
            Write-Host "  [FAIL] $Label — HTTP $($resp.StatusCode)" -ForegroundColor Red
            $script:failed++
            $script:errors += "$Label HTTP $($resp.StatusCode)"
        }
    } catch {
        Write-Host "  [FAIL] $Label — $($_.Exception.Message)" -ForegroundColor Red
        $script:failed++
        $script:errors += "$Label $($_.Exception.Message)"
    }
}

function Test-Module {
    param([string]$Name, [string]$Prefix)
    Write-Host "`n=== $Name ===" -ForegroundColor Cyan
    Test-Endpoint "$Name /health"               GET  "$BASE$Prefix/health"
    Test-Endpoint "$Name /status"               GET  "$BASE$Prefix/status"
    Test-Endpoint "$Name /overview"             GET  "$BASE$Prefix/overview"
    Test-Endpoint "$Name /metrics"              GET  "$BASE$Prefix/metrics"
    Test-Endpoint "$Name POST lick/authenticate" POST "$BASE$Prefix/lick/authenticate" @{ token = "test" }
    Test-Endpoint "$Name POST gfo/execute"       POST "$BASE$Prefix/gfo/execute"       @{ token = "test" }
    Test-Endpoint "$Name POST cross-integration/sync" POST "$BASE$Prefix/cross-integration/sync" @{ token = "test" }
}

# cp08 modules
Test-Module "LICK Dashboard"       "/api/lick-dashboard"
Test-Module "KoreAudit"            "/api/koreaudit"
Test-Module "Treasury Dashboard"   "/api/treasury-dashboard"
Test-Module "OneKore"              "/api/onekore"
Test-Module "GBCC Dashboard"       "/api/gbcc-dashboard"
Test-Module "KIP Dashboard"        "/api/kip-dashboard"
Test-Module "Quantum"              "/api/quantum"
Test-Module "KoreNation"           "/api/korenation"
Test-Module "Blockchain Monitor"   "/api/blockchain-monitor"
Test-Module "Atomic Settlement"    "/api/atomic-settlement"
Test-Module "Bonds Dashboard"      "/api/bonds"
Test-Module "Card Portal"          "/api/card"
Test-Module "Stablecoin"           "/api/stablecoin"
Test-Module "FX Dashboard"         "/api/forex"
Test-Module "Global Passport"      "/api/global-passport"

$total = $passed + $failed
Write-Host "`n================================================" -ForegroundColor Yellow
Write-Host "RESULT: $passed passed / $failed failed (total $total)" -ForegroundColor $(if ($failed -eq 0) { "Green" } else { "Red" })
if ($errors.Count -gt 0) {
    Write-Host "`nFailed tests:" -ForegroundColor Red
    $errors | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
}
