#Requires -Version 7.0
<#
.SYNOPSIS
  Consolidate teams-secrets + mcp-bus-secrets into korenet-secrets (one secret throughout).

.DESCRIPTION
  Merges legacy secret objects into the canonical korenet-secrets in each namespace.
  Preserves all existing korenet-secrets keys. Does not delete legacy secrets (safe rollback).

.PARAMETER Namespaces
  Namespaces to consolidate (default: korenet, korenet-copilot).

.EXAMPLE
  .\Scripts\Consolidate-KoreNetSecrets.ps1
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [string[]]$Namespaces = @('korenet', 'korenet-copilot'),
    [string]$TargetSecret = 'korenet-secrets',
    [string[]]$LegacySecrets = @('teams-secrets', 'mcp-bus-secrets')
)

$ErrorActionPreference = 'Stop'

function Get-SecretDataDecoded {
    param([string]$Name, [string]$Namespace)
    $raw = kubectl get secret $Name -n $Namespace -o json 2>$null
    if ($LASTEXITCODE -ne 0) { return @{} }
    $obj = $raw | ConvertFrom-Json
    $out = @{}
    foreach ($prop in $obj.data.PSObject.Properties) {
        $bytes = [Convert]::FromBase64String([string]$prop.Value)
        $out[$prop.Name] = [Text.Encoding]::UTF8.GetString($bytes)
    }
    return $out
}

Write-Host "`n=== Consolidate to single secret: $TargetSecret ===" -ForegroundColor Cyan

foreach ($ns in $Namespaces) {
    Write-Host "`nNamespace: $ns" -ForegroundColor Cyan
    $merged = Get-SecretDataDecoded -Name $TargetSecret -Namespace $ns

    foreach ($legacy in $LegacySecrets) {
        $legacyData = Get-SecretDataDecoded -Name $legacy -Namespace $ns
        if ($legacyData.Count -eq 0) {
            Write-Host "  [skip] $legacy (not present)" -ForegroundColor DarkGray
            continue
        }
        $added = 0
        foreach ($entry in $legacyData.GetEnumerator()) {
            if (-not $merged.ContainsKey($entry.Key)) {
                $merged[$entry.Key] = $entry.Value
                $added++
            }
        }
        Write-Host "  [merge] $legacy -> $TargetSecret (+$added keys)" -ForegroundColor Green
    }

    if ($merged.Count -eq 0) {
        Write-Warning "  No data to write for $ns"
        continue
    }

    $patchData = @{}
    foreach ($entry in $merged.GetEnumerator()) {
        $patchData[$entry.Key] = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes([string]$entry.Value))
    }
    $patchJson = @{ data = $patchData } | ConvertTo-Json -Compress -Depth 6
    $patchFile = Join-Path $env:TEMP "consolidate-$ns.json"
    Set-Content -Path $patchFile -Value $patchJson -Encoding utf8

    if ($PSCmdlet.ShouldProcess("$TargetSecret/$ns", 'Merge legacy secrets')) {
        kubectl patch secret $TargetSecret -n $ns --type merge --patch-file $patchFile 2>$null
        if ($LASTEXITCODE -ne 0) {
            $dataLines = foreach ($entry in $patchData.GetEnumerator()) {
                "  $($entry.Key): $($entry.Value)"
            }
            $yaml = @"
apiVersion: v1
kind: Secret
metadata:
  name: $TargetSecret
  namespace: $ns
type: Opaque
data:
$($dataLines -join "`n")
"@
            $createFile = Join-Path $env:TEMP "create-$TargetSecret-$ns.yaml"
            Set-Content -Path $createFile -Value $yaml -Encoding utf8
            kubectl apply -f $createFile
        }
        Write-Host "  [ok] $TargetSecret in $ns ($($merged.Count) keys total)" -ForegroundColor Green
    }
}

Write-Host "`nConsolidation complete. Update deployments to reference only $TargetSecret." -ForegroundColor Cyan
Write-Host "Run: .\Scripts\Sync-UnifiedServiceBusConfig.ps1" -ForegroundColor Gray
Write-Host "Run: .\Scripts\patch-mcp-deployments.ps1" -ForegroundColor Gray
