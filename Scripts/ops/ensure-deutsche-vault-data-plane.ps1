# Heal Deutsche vault data plane: PostgreSQL Vaults/VaultBalances + API aggregated-balance smoke.
# Prerequisite: fabric-data gRPC healthy (run ensure-fabric-data-deployment.ps1 first).
# correlationId: SOV-SEED-DEUTSCHE-VAULT-20260521

param(
    [string]$CorrelationId = "SOV-SEED-DEUTSCHE-VAULT-20260521",
    [string]$ApiBase = "https://api.korenet.cloud",
    [string]$Namespace = "default",
    [switch]$SkipSeed,
    [switch]$SkipFabricEnsure
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$EvidenceDir = Join-Path $RepoRoot "deployments\sovereign_evidence\vault_heal\$CorrelationId"
New-Item -ItemType Directory -Force -Path $EvidenceDir | Out-Null

$VaultIds = @(
    "KORE-USDT-VAULT-20B-DEUTSCHE",
    "DEUTSCHE-TREASURY-VAULT-40B",
    "deutsche-bank-institutional-vault",
    "KORE-USDT-DB-B82B8226"
)

function Invoke-DeutscheVaultSeed {
    $runner = Join-Path $RepoRoot "Scripts\ops\_run_deutsche_vault_seed.py"
    if (-not (Test-Path $runner)) {
        $seedScript = Join-Path $RepoRoot "Scripts\ops\seed_deutsche_vault_data_plane.py"
        $cs = kubectl exec -n $Namespace deploy/fabric-data -- printenv ConnectionStrings__FabricDb 2>$null
        if (-not $cs) { throw "fabric-data ConnectionStrings__FabricDb unavailable" }
        foreach ($part in $cs.Split(';')) {
            if ($part -match '^Host=(.+)$') { $env:KORENET_PG_HOST = $Matches[1] }
            elseif ($part -match '^Database=(.+)$') { $env:KORENET_PG_DB = $Matches[1] }
            elseif ($part -match '^Username=(.+)$') { $env:KORENET_PG_USER = $Matches[1] }
            elseif ($part -match '^Password=(.+)$') { $env:KORENET_PG_PASS = $Matches[1] }
            elseif ($part -match '^Port=(.+)$') { $env:KORENET_PG_PORT = $Matches[1] }
        }
        $out = & python $seedScript 2>&1 | Out-String
        return @{ exitCode = $LASTEXITCODE; stdout = $out }
    }
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $out = & python $runner 2>&1 | Out-String
    $code = $LASTEXITCODE
    $ErrorActionPreference = $prev
    return @{ exitCode = $code; stdout = $out }
}

function Test-VaultApi {
    param([string]$VaultId)
    $uri = "$ApiBase/api/vault/$VaultId/aggregated-balance"
    try {
        $resp = Invoke-WebRequest -Uri $uri -Headers @{ "X-Correlation-Id" = $CorrelationId } -UseBasicParsing -TimeoutSec 45
        $ok = $resp.StatusCode -eq 200
        $body = $resp.Content
        $status = 200
    }
    catch {
        $status = $_.Exception.Response.StatusCode.value__
        $reader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
        $body = $reader.ReadToEnd()
        $ok = $false
        if (-not $status) { $status = 0 }
    }
    $usdt = $null
    if ($ok -and $body) {
        try {
            $parsed = $body | ConvertFrom-Json
            if ($parsed.vaultBalances -and $parsed.vaultBalances.USDT) {
                $usdt = [double]$parsed.vaultBalances.USDT
            }
            elseif ($parsed.VaultBalances -and $parsed.VaultBalances.USDT) {
                $usdt = [double]$parsed.VaultBalances.USDT
            }
        }
        catch { }
    }
    return @{
        vaultId = $VaultId
        httpStatus = if ($ok) { 200 } else { $status }
        pass = $ok
        usdtBalance = $usdt
        bodyPreview = if ($body.Length -gt 400) { $body.Substring(0, 400) } else { $body }
    }
}

Write-Host "== Deutsche vault data plane seed correlationId=$CorrelationId =="

if (-not $SkipFabricEnsure) {
    $fabricScript = Join-Path $PSScriptRoot "ensure-fabric-data-deployment.ps1"
    if (Test-Path $fabricScript) {
        Write-Host "Ensuring fabric-data deployment..."
        & $fabricScript
    }
}

$seedReport = @{ phase = "seed"; skipped = $true }
if (-not $SkipSeed) {
    Write-Host "Seeding Deutsche vault rows into korenet_fabric (via fabric-data connection)..."
    $seedResult = Invoke-DeutscheVaultSeed
    $seedReport = @{
        phase = "seed"
        skipped = $false
        exitCode = $seedResult.exitCode
        stdout = $seedResult.stdout
    }
    if ($seedResult.exitCode -ne 0) {
        $seedReport | ConvertTo-Json -Depth 6 | Set-Content (Join-Path $EvidenceDir "seed_error.json")
        Write-Error "Deutsche vault seed failed (exit $($seedResult.exitCode)). See seed_error.json"
    }
}

$verification = @()
foreach ($vid in $VaultIds) {
    Write-Host "Verify aggregated-balance: $vid"
    $verification += Test-VaultApi -VaultId $vid
}

$primary = $verification | Where-Object { $_.vaultId -eq "KORE-USDT-VAULT-20B-DEUTSCHE" } | Select-Object -First 1
$usdtOk = ($primary.pass -and $primary.usdtBalance -ge 10000)
$allPass = ($verification | Where-Object { -not $_.pass }).Count -eq 0 -and $usdtOk

$report = @{
    correlationId = $CorrelationId
    timestamp = (Get-Date).ToUniversalTime().ToString("o")
    seed = $seedReport
    verification = $verification
    primaryVaultUsdtGte10000 = $usdtOk
    allPass = $allPass
    rerunCommand = "python Scripts/ops/_run_deutsche_vault_seed.py"
    ensureCommand = "powershell -File Scripts/ops/ensure-deutsche-vault-data-plane.ps1"
}
$reportPath = Join-Path $EvidenceDir "heal_report.json"
$report | ConvertTo-Json -Depth 8 | Set-Content $reportPath

Write-Host "Evidence: $reportPath"
if ($allPass) {
    Write-Host "PASS: Deutsche vaults seeded; KORE-USDT-VAULT-20B-DEUTSCHE USDT >= 10000."
    exit 0
}
Write-Host "FAIL: See heal_report.json"
exit 1
