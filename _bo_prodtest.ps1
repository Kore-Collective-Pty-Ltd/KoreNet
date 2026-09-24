$ErrorActionPreference = 'SilentlyContinue'
Set-Location 'C:\Code\korenetnew\BankOnboarding.Module'
$env:KORENET_JWT_SECRET = 'local-validation-only-not-a-real-secret-32chars!!'
$env:ASPNETCORE_ENVIRONMENT = 'Production'
# Unreachable on purpose: readiness should report not-ready, not fail DI.
$env:DATABASE_CONNECTION_STRING = 'Host=127.0.0.1;Port=59999;Database=x;Username=x;Password=x'

$out = "$env:TEMP\_bo_prod.log"
$err = "$env:TEMP\_bo_prod_err.log"
Remove-Item $out, $err -ErrorAction SilentlyContinue

$p = Start-Process -FilePath 'dotnet' `
    -ArgumentList 'run', '-c', 'Release', '--no-build' `
    -PassThru -NoNewWindow -RedirectStandardOutput $out -RedirectStandardError $err
Start-Sleep -Seconds 20

foreach ($path in '/health', '/readyz', '/api/bank-onboarding/telemetry') {
    try {
        $r = Invoke-WebRequest "http://127.0.0.1:8080$path" -TimeoutSec 20 -SkipHttpErrorCheck
        "  $path -> HTTP $($r.StatusCode)"
    }
    catch { "  $path -> ERR $($_.Exception.Message)" }
}

Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue

Write-Host "`n=== unresolved services (if any) ==="
$all = (Get-Content $out, $err -Raw -ErrorAction SilentlyContinue)
$m = [regex]::Matches("$all", "Unable to resolve service for type '([^']+)'")
if ($m.Count -gt 0) { $m | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique | ForEach-Object { "  $_" } }
else { "  NONE - DI graph resolves" }

Write-Host "=== startup ==="
Select-String -Path $out -Pattern 'Now listening|Application started' | ForEach-Object { "  $($_.Line.Trim())" }
