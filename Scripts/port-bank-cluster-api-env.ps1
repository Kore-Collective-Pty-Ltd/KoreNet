<#
.SYNOPSIS
Ports korenet-api environment configuration from the prod cluster to the SA bank cluster.

.DESCRIPTION
The bank-cluster korenet-api deployment carries almost no environment configuration while
prod carries 312 vars, which is why it crashes at startup on missing config. This copies:

  * plain-value env vars   (configuration only - no secret material)
  * secretKeyRef env vars  ONLY where the referenced secret AND key already exist in the
                           bank cluster

secretKeyRef entries that cannot resolve locally are reported, never invented. No secret
value is ever read, printed, or copied between clusters - only references are written.
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [string]$ProdContext = 'akskoreneet',
    [string]$BankContext = 'aks-korenet-banks-southafricanorth',
    [string]$Namespace   = 'korenet',
    [string]$Deployment  = 'korenet-api'
)

$ErrorActionPreference = 'Stop'

function Get-Container {
    param([string]$Context)
    $json = kubectl --context $Context get deploy $Deployment -n $Namespace -o json --request-timeout=90s 2>$null
    if (-not $json) { throw "Could not read $Deployment from context '$Context'." }
    ($json | ConvertFrom-Json).spec.template.spec.containers[0]
}

Write-Host 'Reading prod configuration...'
$prodEnv = @(Get-Container -Context $ProdContext | ForEach-Object { $_.env })

Write-Host 'Indexing bank-cluster secrets...'
$bankSecrets = @{}
(kubectl --context $BankContext get secrets -n $Namespace -o json --request-timeout=90s 2>$null |
    ConvertFrom-Json).items |
    ForEach-Object { $bankSecrets[$_.metadata.name] = @($_.data.PSObject.Properties.Name) }

$portable = [System.Collections.Generic.List[object]]::new()
$missing  = [System.Collections.Generic.List[string]]::new()

foreach ($e in $prodEnv) {
    if ($null -ne $e.value) {
        $portable.Add($e)
    }
    elseif ($e.valueFrom.secretKeyRef) {
        $name = $e.valueFrom.secretKeyRef.name
        $key  = $e.valueFrom.secretKeyRef.key
        if ($bankSecrets.ContainsKey($name) -and $bankSecrets[$name] -contains $key) {
            $portable.Add($e)
        }
        else {
            $missing.Add(('{0} <- {1}/{2}' -f $e.name, $name, $key))
        }
    }
    # fieldRef / resourceFieldRef are pod-scoped and deliberately not ported.
}

Write-Host ''
Write-Host ('  portable env vars     : {0}' -f $portable.Count)
Write-Host ('  unresolvable (skipped): {0}' -f $missing.Count)

if ($missing.Count) {
    Write-Host ''
    Write-Host 'Unresolvable - the referenced secret/key does not exist in the bank cluster:'
    $missing | ForEach-Object { Write-Host "    $_" }
}

$patch = @{
    spec = @{ template = @{ spec = @{ containers = @(@{ name = $Deployment; env = $portable }) } } }
} | ConvertTo-Json -Depth 12 -Compress

$patchFile = Join-Path ([System.IO.Path]::GetTempPath()) 'bank-api-env-patch.json'
Set-Content -Path $patchFile -Value $patch -Encoding utf8 -NoNewline -WhatIf:$false

Write-Host ''
Write-Host 'Server dry-run...'
kubectl --context $BankContext patch deploy $Deployment -n $Namespace --type=strategic `
    --patch-file $patchFile --dry-run=server --request-timeout=120s

if ($PSCmdlet.ShouldProcess("$BankContext/$Namespace/$Deployment", 'apply env patch')) {
    kubectl --context $BankContext patch deploy $Deployment -n $Namespace --type=strategic `
        --patch-file $patchFile --request-timeout=120s
    Write-Host ''
    Write-Host 'Applied. Watch the rollout with:'
    Write-Host "  kubectl --context $BankContext rollout status deploy/$Deployment -n $Namespace"
}
