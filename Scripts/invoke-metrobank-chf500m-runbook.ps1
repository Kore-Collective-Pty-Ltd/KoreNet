[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$ConfirmationPhrase,

    [Parameter()]
    [string]$PythonExe = "python",

    [Parameter()]
    [switch]$Execute
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$expectedConfirmation = "CONFIRM RUNBOOK EXECUTION: RB-METROBANK-CHF500M-KIP-POSTCOMPLETE-GFO777"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = (Resolve-Path (Join-Path $scriptDir "..")).Path
$targetScript = Join-Path $repoRoot "retrieve_metrobank_500m_chf_bank_docs_kip_resync_gfo36_sovereign.py"
$artifactDir = Join-Path $repoRoot "artifacts\runbooks"
$payloadPath = Join-Path $artifactDir "metrobank-kip-resync-payload.json"

$koreId = "KORE-TXN-09052601/C5CB9FB6-D914"
$uetr = "4109baed-8d8a-425a-a597-d16bfafadb1c"
$transactionRef = "KC-NOSTRO-METROBANK-CHF-2026-05-09-F523E9"

$evidenceFiles = @(
    ".bankbridge_pop_body.txt",
    "bankbridge-pop-payload.json",
    "bankbridge_deposit_body_2.txt",
    "bankbridge_deposit_body_3.txt",
    "retrieve_metrobank_500m_chf_bank_docs_kip_resync_gfo36_sovereign.py"
)

function Require-Path {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path,

        [Parameter(Mandatory = $true)]
        [string]$Description
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        throw "Missing $Description: $Path"
    }
}

function Require-AnyEnvironmentVariable {
    param(
        [Parameter(Mandatory = $true)]
        [string[]]$Names,

        [Parameter(Mandatory = $true)]
        [string]$Description
    )

    foreach ($name in $Names) {
        $value = [Environment]::GetEnvironmentVariable($name)
        if (-not [string]::IsNullOrWhiteSpace($value)) {
            return $name
        }
    }

    throw "Missing $Description. Set one of: $($Names -join ', ')"
}

if ($ConfirmationPhrase -cne $expectedConfirmation) {
    throw "Confirmation phrase mismatch. Expected: $expectedConfirmation"
}

foreach ($relativePath in $evidenceFiles) {
    Require-Path -Path (Join-Path $repoRoot $relativePath) -Description "evidence file"
}

$jwtVariable = Require-AnyEnvironmentVariable -Names @("KORENET_JWT_SECRET", "JWT_SECRET") -Description "JWT secret"
$lickVariable = Require-AnyEnvironmentVariable -Names @("LICK_HMAC_SECRET", "KORE_LICK_HMAC_KEY") -Description "LICK HMAC secret"

Require-Path -Path $targetScript -Description "MetroBank sovereign workflow script"

if (-not (Test-Path -LiteralPath $artifactDir)) {
    New-Item -ItemType Directory -Path $artifactDir | Out-Null
}

$payload = [ordered]@{
    koreId = $koreId
    transactionRef = $transactionRef
    uetr = $uetr
    includeTraces = $true
    includeCompliance = $true
    includeVaultOps = $true
}

$payload | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $payloadPath -Encoding ascii

Write-Host "MetroBank CHF 500M runbook wrapper ready." -ForegroundColor Green
Write-Host "Confirmation phrase accepted." -ForegroundColor Green
Write-Host "Kore ID: $koreId"
Write-Host "UETR: $uetr"
Write-Host "Transaction reference: $transactionRef"
Write-Host "JWT source: $jwtVariable"
Write-Host "LICK source: $lickVariable"
Write-Host "KIP payload written to: $payloadPath"

if (-not $Execute) {
    Write-Host "Dry-run only. No workflow executed." -ForegroundColor Yellow
    Write-Host "Re-run with -Execute to invoke: $targetScript" -ForegroundColor Yellow
    exit 0
}

Push-Location $repoRoot
try {
    & $PythonExe $targetScript
    if ($LASTEXITCODE -ne 0) {
        throw "MetroBank sovereign workflow failed with exit code $LASTEXITCODE"
    }
}
finally {
    Pop-Location
}