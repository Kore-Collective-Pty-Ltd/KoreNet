# Provisions PNR EventBus queues on Azure Service Bus (Premium namespace).
# Idempotent: skips entities that already exist.
param(
    [string]$Namespace = "korenet-servicebus",
    [string]$ResourceGroup = "korenet-rg"
)

$ErrorActionPreference = "Stop"
$topics = @(
    "pnr.ingested", "pnr.classified", "pnr.ticket.created", "pnr.acknowledged", "pnr.assigned",
    "pnr.approval.requested", "pnr.approval.approved", "pnr.approval.rejected",
    "pnr.executed", "pnr.verified", "pnr.audit.complete", "pnr.sla.warning", "pnr.sla.breached",
    "pnr.policy.violation", "pnr.go_live.armed", "pnr.go_live.revoked",
    "pnr.kill.armed", "pnr.kill.revoked", "pnr.ready", "pnr.not.ready"
)

Write-Host "Provisioning PNR topics/queues on $Namespace ..."
foreach ($name in $topics) {
    $exists = az servicebus queue show --resource-group $ResourceGroup --namespace-name $Namespace --name $name 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  Creating queue: $name"
        az servicebus queue create --resource-group $ResourceGroup --namespace-name $Namespace --name $name --enable-partitioning false | Out-Null
    } else {
        Write-Host "  Exists: $name"
    }
}
Write-Host "PNR Service Bus provisioning complete."
