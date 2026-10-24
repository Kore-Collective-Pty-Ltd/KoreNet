#!/usr/bin/env pwsh
# Patch CRM payroll service key into korenet-secrets and restart crm-portal.
# Keys with $ must be passed in single quotes, e.g. -ServiceKey '<service-key-from-keyvault>'
# (double-quoted strings expand $_ and corrupt the key).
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

$patchFile = [System.IO.Path]::GetTempFileName()
try {
    Set-Content -LiteralPath $patchFile -Value $patch -Encoding utf8NoBOM
    kubectl patch secret $SecretName -n $Namespace --type merge --patch-file $patchFile
} finally {
    Remove-Item -LiteralPath $patchFile -Force -ErrorAction SilentlyContinue
}

# Do not kubectl set env with interpolated strings — $_ in keys breaks under double quotes.
# crm-portal reads CRM_API_KEY via secretKeyRef in services/crm-portal/k8s.yaml.
kubectl rollout restart "deployment/$DeploymentName" -n $Namespace
kubectl rollout status "deployment/$DeploymentName" -n $Namespace --timeout=180s

Write-Host "CRM service key configured (secret-only; no kubectl set env literals)." -ForegroundColor Green
Write-Host "Use header X-API-Key or X-KoreNet-Service-Key after crm-portal image >= 77.7.63-ultra." -ForegroundColor Green
