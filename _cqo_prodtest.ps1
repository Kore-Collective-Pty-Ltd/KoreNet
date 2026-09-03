$ErrorActionPreference = 'SilentlyContinue'
Set-Location 'C:\Code\korenetnew\CelestialQuantumOrchestrator.Module'
$env:KORENET_JWT_SECRET = 'local-validation-only-not-a-real-secret-32chars!!'
$env:ASPNETCORE_ENVIRONMENT = 'Production'
$env:FABRIC_DATA_GRPC_ENDPOINT = 'https://api.korenet.cloud'

$out = "$env:TEMP\_cqo_prod.log"
$err = "$env:TEMP\_cqo_prod_err.log"
Remove-Item $out, $err -ErrorAction SilentlyContinue

$p = Start-Process -FilePath 'dotnet' `
    -ArgumentList 'run', '-c', 'Release', '--no-build' `
    -PassThru -NoNewWindow -RedirectStandardOutput $out -RedirectStandardError $err
Start-Sleep -Seconds 20

try {
    $r = Invoke-WebRequest 'http://127.0.0.1:8080/readyz' -TimeoutSec 25 -SkipHttpErrorCheck
    "READYZ -> HTTP $($r.StatusCode)"
    $r.Content.Substring(0, [Math]::Min(500, $r.Content.Length))
}
catch { "READYZ ERR: $($_.Exception.Message)" }

Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue

Write-Host "`n=== unresolved services (if any) ==="
$all = (Get-Content $out, $err -Raw -ErrorAction SilentlyContinue)
$m = [regex]::Matches("$all", "Unable to resolve service for type '([^']+)'")
if ($m.Count -gt 0) { $m | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique | ForEach-Object { "  $_" } }
else { "  NONE - DI graph resolves" }
