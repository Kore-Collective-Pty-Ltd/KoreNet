<#
.SYNOPSIS
    Renders the KoreNet edge-tier manifest for a single bank edge namespace.

.DESCRIPTION
    Reads edge-tier.template.yaml, substitutes ${NAMESPACE}, ${BIC} and
    ${WORKLOAD_IDENTITY_CLIENT_ID}, and writes a rendered multi-document
    manifest to -OutDir. This script renders files only — it NEVER runs
    kubectl. Applying the output into a bank-<bic> namespace is a governed
    runbook action.

.PARAMETER Bic
    Bank BIC (8 or 11 chars), e.g. SBZAZAJJ. Required.

.PARAMETER Namespace
    Target edge namespace. Defaults to "bank-<bic-lowercase>"
    (e.g. bank-sbzazajj).

.PARAMETER WorkloadIdentityClientId
    Azure Workload Identity client ID for the five ServiceAccounts.
    Default empty — when empty, the azure.workload.identity/client-id
    annotation is OMITTED from the rendered ServiceAccounts entirely.

.PARAMETER OutDir
    Output directory. Defaults to rendered/<bic-lowercase> under this
    script's directory.

.EXAMPLE
    ./render.ps1 -Bic SBZAZAJJ

.EXAMPLE
    ./render.ps1 -Bic SDSBSZMB -WorkloadIdentityClientId "11111111-2222-3333-4444-555555555555"
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Bic,

    [Parameter(Mandatory = $false)]
    [string]$Namespace = "bank-$($Bic.ToLower())",

    [Parameter(Mandatory = $false)]
    [string]$WorkloadIdentityClientId = "",

    [Parameter(Mandatory = $false)]
    [string]$OutDir = (Join-Path $PSScriptRoot "rendered/$($Bic.ToLower())")
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Bic = $Bic.Trim().ToUpper()

if ($Bic -notmatch '^[A-Z0-9]{8}([A-Z0-9]{3})?$') {
    throw "Invalid BIC '$Bic'. Expected 8 or 11 alphanumeric characters (e.g. SBZAZAJJ or SBZAZAJJXXX)."
}

$templatePath = Join-Path $PSScriptRoot "edge-tier.template.yaml"
if (-not (Test-Path $templatePath)) {
    throw "Template not found: $templatePath"
}

$content = Get-Content -Path $templatePath -Raw

if ([string]::IsNullOrWhiteSpace($WorkloadIdentityClientId)) {
    # Omit the workload-identity annotation block from all ServiceAccounts.
    $content = $content -replace '(?m)^  annotations:\r?\n    azure\.workload\.identity/client-id: "\$\{WORKLOAD_IDENTITY_CLIENT_ID\}"\r?\n', ''
    Write-Host "WorkloadIdentityClientId not supplied - omitting azure.workload.identity/client-id annotation." -ForegroundColor Yellow
}
else {
    $content = $content.Replace('${WORKLOAD_IDENTITY_CLIENT_ID}', $WorkloadIdentityClientId)
}

$content = $content.Replace('${NAMESPACE}', $Namespace)
$content = $content.Replace('${BIC}', $Bic)

$leftover = [regex]::Matches($content, '\$\{[A-Z_]+\}')
if ($leftover.Count -gt 0) {
    $tokens = ($leftover | ForEach-Object { $_.Value } | Sort-Object -Unique) -join ', '
    throw "Unsubstituted tokens remain after render: $tokens"
}

New-Item -ItemType Directory -Path $OutDir -Force | Out-Null
$outFile = Join-Path $OutDir "edge-tier-$($Bic.ToLower()).yaml"
Set-Content -Path $outFile -Value $content -Encoding utf8NoBOM

Write-Host ""
Write-Host "Rendered edge-tier manifest:" -ForegroundColor Green
Write-Host "  BIC        : $Bic"
Write-Host "  Namespace  : $Namespace"
Write-Host "  Output     : $outFile"
Write-Host ""
Write-Host "GOVERNED ACTION - do not apply ad hoc. When the runbook authorises it:" -ForegroundColor Cyan
Write-Host "  kubectl apply -f `"$outFile`""
Write-Host ""
Write-Host "Prereqs in namespace '$Namespace': 'korenet-secrets' secret (or accept fail-soft optional) and workload-identity binding on the rendered ServiceAccounts."
