# Provisions PNR EventBus queues on Azure Service Bus (Premium namespace).
# Idempotent: skips entities that already exist.
# Uses Service Bus Administration SDK (SAS) — avoids Azure ARM MFA policy on az cli.
param(
    [string]$Namespace = "korenet-servicebus-premium",
    [string]$ResourceGroup = "korenetprod",
    [switch]$UseAzCli
)

if (-not $UseAzCli) {
    & (Join-Path $PSScriptRoot "provision-pnr-servicebus-topics-sdk.ps1") -Namespace $Namespace -ResourceGroup $ResourceGroup
    return
}

$ErrorActionPreference = "Stop"
$topics = @(
    "pnr.ingested", "pnr.classified", "pnr.ticket.created", "pnr.acknowledged", "pnr.assigned",
    "pnr.approval.requested", "pnr.approval.approved", "pnr.approval.rejected",
    "pnr.executed", "pnr.verified", "pnr.audit.complete", "pnr.sla.warning", "pnr.sla.breached",
    "pnr.policy.violation", "pnr.go_live.armed", "pnr.go_live.revoked",
    "pnr.kill.armed", "pnr.kill.revoked", "pnr.day1.attested", "pnr.ready", "pnr.not.ready"
)

Write-Host "Provisioning PNR topics/queues on $Namespace ..."
foreach ($name in $topics) {
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    az servicebus queue show --resource-group $ResourceGroup --namespace-name $Namespace --name $name 2>$null | Out-Null
    $exists = ($LASTEXITCODE -eq 0)
    $ErrorActionPreference = $prevEap
    if (-not $exists) {
        Write-Host "  Creating queue: $name"
        az servicebus queue create --resource-group $ResourceGroup --namespace-name $Namespace --name $name | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Failed to create queue $name" }
    } else {
        Write-Host "  Exists: $name"
    }
}
Write-Host "PNR Service Bus provisioning complete."
