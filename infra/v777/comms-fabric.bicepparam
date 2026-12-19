// Bicep parameters for the V777 eventing redundancy IaC.
// Provide the Log Analytics workspace resource ID at deploy time (never hardcode
// a subscription/rg you don't own). Example placeholder shown — override via
// deploy-fabric.ps1 -LogAnalyticsWorkspaceId or `az deployment ... -p`.
using './comms-fabric.bicep'

param environment = 'prod'
param serviceBusNamespaceName = 'korenet-servicebus-premium'
param eventHubSku = 'Standard'
param eventHubCapacity = 1

// REQUIRED: full resource ID of the Log Analytics workspace for diagnostics.
// Format: /subscriptions/<sub>/resourceGroups/<rg>/providers/Microsoft.OperationalInsights/workspaces/<name>
param logAnalyticsWorkspaceId = ''
