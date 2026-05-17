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
$reportPath = Join-Path $artifactDir "metrobank-readiness-report.json"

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

$readinessReport = [ordered]@{
    generatedAtUtc = [DateTime]::UtcNow.ToString("o")
    runbookId = "RB-METROBANK-CHF500M-KIP-POSTCOMPLETE-GFO777"
    executeRequested = [bool]$Execute
    status = "validating"
    anchors = [ordered]@{
        koreId = $koreId
        uetr = $uetr
        transactionRef = $transactionRef
    }
    checks = @()
    payloadPath = $payloadPath
    workflowPath = $targetScript
}

function Add-ReadinessCheck {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,

        [Parameter(Mandatory = $true)]
        [string]$Status,

        [Parameter(Mandatory = $true)]
        [string]$Detail
    )

    $script:readinessReport.checks += [ordered]@{
        name = $Name
        status = $Status
        detail = $Detail
    }
}

function Require-Path {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path,

        [Parameter(Mandatory = $true)]
        [string]$Description
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        throw "Missing ${Description}: $Path"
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
        if ([string]::IsNullOrWhiteSpace($value)) {
            continue
        }

        $trimmed = $value.Trim()
        if ($trimmed -match '^<.*>$' -or $trimmed -match '^\[.*\]$' -or $trimmed -ieq 'changeme') {
            throw "Invalid $Description in ${name}. Replace the placeholder value with a real secret."
        }

        if (-not [string]::IsNullOrWhiteSpace($trimmed)) {
            return $name
        }
    }

    throw "Missing $Description. Set one of: $($Names -join ', ')"
}

try {
    if ($ConfirmationPhrase -cne $expectedConfirmation) {
        throw "Confirmation phrase mismatch. Expected: $expectedConfirmation"
    }

    Add-ReadinessCheck -Name "confirmation" -Status "ok" -Detail "Expected confirmation phrase accepted."

    foreach ($relativePath in $evidenceFiles) {
        $resolvedPath = Join-Path $repoRoot $relativePath
        Require-Path -Path $resolvedPath -Description "evidence file"
        Add-ReadinessCheck -Name "evidence" -Status "ok" -Detail "Found $relativePath"
    }

    $jwtVariable = Require-AnyEnvironmentVariable -Names @("KORENET_JWT_SECRET", "JWT_SECRET") -Description "JWT secret"
    Add-ReadinessCheck -Name "jwt-secret" -Status "ok" -Detail "Using environment variable $jwtVariable"

    $lickVariable = Require-AnyEnvironmentVariable -Names @("LICK_HMAC_SECRET", "KORE_LICK_HMAC_KEY") -Description "LICK HMAC secret"
    Add-ReadinessCheck -Name "lick-secret" -Status "ok" -Detail "Using environment variable $lickVariable"

    Require-Path -Path $targetScript -Description "MetroBank sovereign workflow script"
    Add-ReadinessCheck -Name "workflow-script" -Status "ok" -Detail "Found workflow script at $targetScript"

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
    Add-ReadinessCheck -Name "payload" -Status "ok" -Detail "KIP payload written to $payloadPath"

    Write-Host "MetroBank CHF 500M runbook wrapper ready." -ForegroundColor Green
    Write-Host "Confirmation phrase accepted." -ForegroundColor Green
    Write-Host "Kore ID: $koreId"
    Write-Host "UETR: $uetr"
    Write-Host "Transaction reference: $transactionRef"
    Write-Host "JWT source: $jwtVariable"
    Write-Host "LICK source: $lickVariable"
    Write-Host "KIP payload written to: $payloadPath"
    Write-Host "Readiness report: $reportPath"

    if (-not $Execute) {
        $readinessReport.status = "ready"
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

    Add-ReadinessCheck -Name "workflow-execution" -Status "ok" -Detail "Workflow completed successfully."
    $readinessReport.status = "executed"
}
catch {
    $readinessReport.status = "failed"
    $readinessReport.error = $_.Exception.Message
    Add-ReadinessCheck -Name "failure" -Status "error" -Detail $_.Exception.Message
    throw
}
finally {
    if (-not (Test-Path -LiteralPath $artifactDir)) {
        New-Item -ItemType Directory -Path $artifactDir | Out-Null
    }

    $readinessReport.generatedAtUtc = [DateTime]::UtcNow.ToString("o")
    $readinessReport | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $reportPath -Encoding ascii
}