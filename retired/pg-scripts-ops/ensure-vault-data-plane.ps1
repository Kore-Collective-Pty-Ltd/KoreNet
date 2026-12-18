# Heal vault data plane: PostgreSQL Vaults/VaultBalances + API aggregated-balance smoke.
# Prerequisite: fabric-data gRPC healthy (run ensure-fabric-data-deployment.ps1 first).
# correlationId: SOV-HEAL-VAULT-DATA-20260521

param(
    [string]$CorrelationId = "SOV-HEAL-VAULT-DATA-20260521",
    [string]$ApiBase = "https://api.korenet.cloud",
    [string]$Namespace = "default",
    [string]$SecretName = "azure-postgresql-secret",
    [switch]$SkipSeed,
    [switch]$SkipFabricEnsure
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$EvidenceDir = Join-Path $RepoRoot "deployments\sovereign_evidence\vault_heal\$CorrelationId"
New-Item -ItemType Directory -Force -Path $EvidenceDir | Out-Null

$VaultIds = @(
    "KRAKEN-TREASURY-VAULT-20B",
    "KRAKEN-CRYPTO-SOVEREIGN-VAULT",
    "VAULT-EXCH-20260202014758-9942DF5B"
)

function Invoke-KrakenVaultSeed {
    # Use fabric-data live ConnectionStrings__FabricDb (k8s secrets may be stale vs running pod).
    $runner = Join-Path $RepoRoot "Scripts\ops\_run_kraken_vault_seed.py"
    if (-not (Test-Path $runner)) {
        $seedScript = Join-Path $RepoRoot "Scripts\ops\seed_kraken_vault_data_plane.py"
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
    }
    catch {
        $status = $_.Exception.Response.StatusCode.value__
        $reader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
        $body = $reader.ReadToEnd()
        $ok = $false
        if (-not $status) { $status = 0 }
    }
    return @{
        vaultId = $VaultId
        httpStatus = if ($ok) { 200 } else { $status }
        pass = $ok
        bodyPreview = if ($body.Length -gt 400) { $body.Substring(0, 400) } else { $body }
    }
}

Write-Host "== Vault data plane heal correlationId=$CorrelationId =="

if (-not $SkipFabricEnsure) {
    $fabricScript = Join-Path $PSScriptRoot "ensure-fabric-data-deployment.ps1"
    if (Test-Path $fabricScript) {
        Write-Host "Ensuring fabric-data deployment..."
        & $fabricScript
    }
}

$seedReport = @{ phase = "seed"; skipped = $true }
if (-not $SkipSeed) {
    Write-Host "Seeding Kraken vault rows into korenet_fabric (via fabric-data connection)..."
    $seedResult = Invoke-KrakenVaultSeed
    $seedReport = @{
        phase = "seed"
        skipped = $false
        exitCode = $seedResult.exitCode
        stdout = $seedResult.stdout
    }
    $LASTEXITCODE = $seedResult.exitCode
    if ($LASTEXITCODE -ne 0) {
        $seedReport | ConvertTo-Json -Depth 6 | Set-Content (Join-Path $EvidenceDir "seed_error.json")
        Write-Error "Vault seed failed (exit $LASTEXITCODE). See seed_error.json"
    }
}

$verification = @()
foreach ($vid in $VaultIds) {
    Write-Host "Verify aggregated-balance: $vid"
    $verification += Test-VaultApi -VaultId $vid
}

$allPass = ($verification | Where-Object { -not $_.pass }).Count -eq 0
$report = @{
    correlationId = $CorrelationId
    timestamp = (Get-Date).ToUniversalTime().ToString("o")
    seed = $seedReport
    verification = $verification
    allPass = $allPass
    fiat50kRetry = "python Scripts/kraken/execute_kraken_fiat50k_vault_wallet_grant.py --preflight-only --correlation-id SOV-FIAT-KRAKEN-GRANT-20260521"
}
$reportPath = Join-Path $EvidenceDir "heal_report.json"
$report | ConvertTo-Json -Depth 8 | Set-Content $reportPath

Write-Host "Evidence: $reportPath"
if ($allPass) {
    Write-Host "PASS: All vault aggregated-balance endpoints returned HTTP 200."
    exit 0
}
Write-Host "FAIL: One or more vaults still not resolving. See heal_report.json"
exit 1
