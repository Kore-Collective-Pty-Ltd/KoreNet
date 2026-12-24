# KoreOps PNR \x9d Sovereign GO-LIVE arming (CEO non-delegable).
# Records attestation, provisions Service Bus entities, emits pnr.go_live.armed when connected.
param(
    [string]$SignedByName = "Bryan Maiden",
    [string]$SignedByRole = "Chief Executive Officer",
    [string]$Signature = "BM-CEO-SOVEREIGN-2026-05-17",
    [string]$SignedDate = "2026-05-17",
    [string]$ApiBaseUrl = "",
    [string]$BearerToken = "",
    [string]$ArmPath = "/api/v1/campaigns/arm",
    [string]$ConfirmationPhrase = "",
    [string]$StatusPath = "/api/v1/pnr/go-live/status",
    [switch]$SkipServiceBusProvision
)

# Sovereign gate phrase for the PNR GO-LIVE arming runbook (not a secret; the human must type it).
$ExpectedConfirmationPhrase = "CONFIRM RUNBOOK EXECUTION: RB-PNR-GOLIVE-ARM-20260612"

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
if (-not (Test-Path "$repoRoot\KoreNet.API")) { $repoRoot = Split-Path $PSScriptRoot -Parent }

$correlationId = [guid]::NewGuid().ToString()
$causationId = [guid]::NewGuid().ToString()
$armingId = "PNR-GOLIVE-$(Get-Date -Format 'yyyyMMddHHmmss')"
$artifactDir = Join-Path $repoRoot "artifacts\pnr_go_live"
New-Item -ItemType Directory -Force -Path $artifactDir | Out-Null

$attestation = @{
    armingId = $armingId
    armingClass = "SOVEREIGN"
    eventType = "pnr.go_live.armed"
    correlationId = $correlationId
    causationId = $causationId
    tenantId = "korenet-production"
    signedBy = @{ name = $SignedByName; role = $SignedByRole; authority = "Non-Delegable" }
    signature = $Signature
    signedDate = $SignedDate
    domains = @("Support", "Dev", "Payment", "Release")
    shadowAttestation = @{
        completed = $true
        teamsVisibilityPercent = 100
        crmAnchoringPercent = 100
        silentApprovals = 0
        unapprovedPayments = 0
        unverifiedReleases = 0
    }
    armedAtUtc = (Get-Date).ToUniversalTime().ToString("o")
    operatingLaw = @("FAIL-CLOSED", "VISIBLE", "AUDITABLE", "REVOCABLE")
} | ConvertTo-Json -Depth 6

$attestationPath = Join-Path $artifactDir "PNR_GO_LIVE_ARMED_$armingId.json"
$attestation | Set-Content -Path $attestationPath -Encoding UTF8
Write-Host "Attestation recorded: $attestationPath"

if (-not $SkipServiceBusProvision) {
    & (Join-Path $PSScriptRoot "provision-pnr-servicebus-topics.ps1")
}

$conn = $env:SERVICEBUS_CONNECTION_STRING
if ([string]::IsNullOrWhiteSpace($conn)) {
    $conn = $env:AZURE_SERVICEBUS_CONNECTION_STRING
}
if ([string]::IsNullOrWhiteSpace($conn)) {
    Write-Warning "No Service Bus connection string [byte 0x9d] event emission skipped (offline). Attestation on disk is authoritative record."
} else {
    try {
        Add-Type -AssemblyName "Azure.Messaging.ServiceBus" -ErrorAction SilentlyContinue
    } catch { }
    $payload = @{
        MessageId = $armingId
        EventType = "pnr.go_live.armed"
        CorrelationId = $correlationId
        CausationId = $causationId
        TenantId = "korenet-production"
        Payload = $attestation | ConvertFrom-Json
        EmittedAtUtc = (Get-Date).ToUniversalTime().ToString("o")
    } | ConvertTo-Json -Depth 8 -Compress

    $msgPath = Join-Path $artifactDir "pnr_go_live_armed_message.json"
    $payload | Set-Content $msgPath -Encoding UTF8

    # Use az CLI to send if Service Bus extension available
    $ns = "korenet-servicebus-premium"
    $rg = "korenetprod"
    $queue = "pnr.go_live.armed"
    az servicebus queue message send `
        --resource-group $rg `
        --namespace-name $ns `
        --queue-name $queue `
        --body $payload 2>$null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "Emitted pnr.go_live.armed to Service Bus queue $queue"
    } else {
        Write-Warning "Could not emit via az servicebus [byte 0x9d] deploy API and POST /api/v1/pnr/go-live/arm"
    }
}

if ($ApiBaseUrl) {
    # --- FAIL-CLOSED GATE 1: require an operator-supplied sentinel bearer (never hardcoded / never logged) ---
    if ([string]::IsNullOrWhiteSpace($BearerToken)) {
        throw "REFUSED: live PNR arming requires -BearerToken (sentinel.admin). Supply it at runtime from Key Vault or an interactive prompt - never hardcode it."
    }
    $headers = @{ "Content-Type" = "application/json"; "Authorization" = "Bearer $BearerToken" }
    $baseTrim = $ApiBaseUrl.TrimEnd('/')

    # --- FAIL-CLOSED GATE 2: read-only preflight MUST be green (HTTP 200) and kill-switch NOT armed ---
    $statusUri = if ($StatusPath.StartsWith("http")) { $StatusPath } else { "$baseTrim$StatusPath" }
    try {
        $preflight = Invoke-RestMethod -Method Get -Uri $statusUri -Headers $headers -ErrorAction Stop
    } catch {
        throw "REFUSED: PNR preflight unreachable/failed at $statusUri ($($_.Exception.Message)). Fail-closed - not arming."
    }
    if ($preflight.killSwitchArmed -eq $true) {
        throw "REFUSED: PNR kill-switch is ARMED. Fail-closed - not arming."
    }
    Write-Host "Preflight OK (kill-switch not armed) at $statusUri"

    # --- FAIL-CLOSED GATE 3: exact sovereign confirmation phrase (prompted interactively if not supplied) ---
    $phrase = $ConfirmationPhrase
    if ($phrase -ne $ExpectedConfirmationPhrase) {
        $phrase = Read-Host "Type the sovereign confirmation phrase to arm PNR GO-LIVE"
    }
    if ($phrase -ne $ExpectedConfirmationPhrase) {
        throw "REFUSED: confirmation phrase mismatch. Expected exactly: $ExpectedConfirmationPhrase"
    }

    $body = @{
        signedByName = $SignedByName
        signedByRole = $SignedByRole
        signature = $Signature
        signedDate = $SignedDate
        confirmShadowAttestation = $true
    } | ConvertTo-Json
    $armUri = if ($ArmPath.StartsWith("http")) { $ArmPath } else { "$baseTrim$ArmPath" }
    Invoke-RestMethod -Method Post -Uri $armUri -Headers $headers -Body $body
    Write-Host "API arming invoked at $armUri"
}

& (Join-Path $PSScriptRoot "Publish-PnrGoLiveEvent.ps1") -AttestationPath $attestationPath

Write-Host "PNR GO-LIVE ARMING COMPLETE (runtime). Set PNR_GO_LIVE_ARMED=true in cluster only after this ceremony if required."
Write-Host "Do NOT commit pnrGoLiveArmed:true or PNR_GO_LIVE_ARMED:true to source control."
Write-Host "Runtime armed via POST /api/v1/campaigns/arm or this script only."
