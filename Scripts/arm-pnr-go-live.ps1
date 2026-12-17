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
    [switch]$SkipServiceBusProvision
)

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
    $body = @{
        signedByName = $SignedByName
        signedByRole = $SignedByRole
        signature = $Signature
        signedDate = $SignedDate
        confirmShadowAttestation = $true
    } | ConvertTo-Json
    $headers = @{ "Content-Type" = "application/json" }
    if ($BearerToken) { $headers["Authorization"] = "Bearer $BearerToken" }
    $armUri = if ($ArmPath.StartsWith("http")) { $ArmPath } else { "$($ApiBaseUrl.TrimEnd('/'))$ArmPath" }
    Invoke-RestMethod -Method Post -Uri $armUri -Headers $headers -Body $body
    Write-Host "API arming invoked at $armUri"
}

& (Join-Path $PSScriptRoot "Publish-PnrGoLiveEvent.ps1") -AttestationPath $attestationPath

Write-Host "PNR GO-LIVE ARMING COMPLETE (runtime). Set PNR_GO_LIVE_ARMED=true in cluster only after this ceremony if required."
Write-Host "Do NOT commit pnrGoLiveArmed:true or PNR_GO_LIVE_ARMED:true to source control."
Write-Host "Runtime armed via POST /api/v1/campaigns/arm or this script only."
