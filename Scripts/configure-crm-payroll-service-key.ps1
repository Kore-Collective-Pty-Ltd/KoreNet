#!/usr/bin/env pwsh
# Patch CRM payroll service key into korenet-secrets and crm-portal deployment.
param(
    [Parameter(Mandatory = $true)]
    [string]$ServiceKey,
    [string]$Namespace = "default",
    [string]$SecretName = "korenet-secrets",
    [string]$DeploymentName = "crm-portal"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function B64([string]$Plain) {
    return [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Plain))
}

$b64 = B64 $ServiceKey
$patch = @{
    data = @{
        KORENET_SERVICE_SECRET = $b64
        CRM_PAYROLL_SERVICE_KEY  = $b64
        CRM_API_KEY              = $b64
    }
} | ConvertTo-Json -Compress

kubectl patch secret $SecretName -n $Namespace --type merge -p $patch
kubectl set env "deployment/$DeploymentName" -n $Namespace `
    "KORENET_SERVICE_SECRET=$ServiceKey" `
    "CRM_API_KEY=$ServiceKey"
kubectl rollout restart "deployment/$DeploymentName" -n $Namespace
kubectl rollout status "deployment/$DeploymentName" -n $Namespace --timeout=180s

Write-Host "CRM service key configured. Deploy updated crm-portal image for /api/payroll/emergency-case routes." -ForegroundColor Green
