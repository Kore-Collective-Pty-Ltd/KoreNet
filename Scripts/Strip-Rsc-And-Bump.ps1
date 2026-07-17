<#
.SYNOPSIS
  Removes the resource-specific (RSC) permission block from all fleet agent Teams
  manifests and bumps the app version so the catalog will accept a re-upload.

  RSC (group/chat-scoped) permissions require tenant-level resource-specific consent
  which is NOT enabled in this tenant; their presence causes Teams app INSTALL to fail
  with "The required permissions have not been consented to by the caller".

  Removing authorization.permissions.resourceSpecific lets the bots install and work for
  personal / 1:1 / @mention scenarios. This is REVERSIBLE: the generator
  (MSTeamsNotification.Module/Build-AgentManifests.ps1) still emits RSC, so regenerating
  restores it once tenant RSC consent is granted.
#>
[CmdletBinding()]
param(
    [string]$ManifestRoot = (Join-Path $PSScriptRoot '..\MSTeamsNotification.Module\TeamsAgentManifests'),
    [string]$NewVersion   = '100.6.0'
)

$ErrorActionPreference = 'Stop'
$correlationId = [guid]::NewGuid().ToString()
function L([string]$sev,[string]$msg,$ctx){ [pscustomobject]@{ timestamp=(Get-Date).ToUniversalTime().ToString('o'); severity=$sev; source='Strip-Rsc-And-Bump'; correlationId=$correlationId; message=$msg; context=$ctx } | ConvertTo-Json -Compress -Depth 10 | Write-Output }

$dirs = Get-ChildItem $ManifestRoot -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'manifest.json') }
$rscStripped = 0; $versionBumped = 0; $total = 0; $changed = @()

foreach ($d in ($dirs | Sort-Object Name)) {
    $f = Join-Path $d.FullName 'manifest.json'
    $total++
    $j = Get-Content $f -Raw | ConvertFrom-Json
    $dirty = $false

    # 1. Remove RSC block (resourceSpecific), and collapse now-empty parents.
    $auth = $j.PSObject.Properties['authorization']
    if ($auth -and $j.authorization.PSObject.Properties['permissions']) {
        $perms = $j.authorization.permissions
        if ($perms.PSObject.Properties['resourceSpecific']) {
            $perms.PSObject.Properties.Remove('resourceSpecific')
            $rscStripped++; $dirty = $true
        }
        # collapse empty permissions
        if (@($perms.PSObject.Properties).Count -eq 0) {
            $j.authorization.PSObject.Properties.Remove('permissions')
            $dirty = $true
        }
    }
    # collapse empty authorization
    if ($j.PSObject.Properties['authorization'] -and @($j.authorization.PSObject.Properties).Count -eq 0) {
        $j.PSObject.Properties.Remove('authorization')
        $dirty = $true
    }

    # 2. Bump app version so catalog accepts the re-upload.
    if ($j.version -ne $NewVersion) { $j.version = $NewVersion; $versionBumped++; $dirty = $true }

    if ($dirty) {
        ($j | ConvertTo-Json -Depth 40) | Set-Content -Path $f -Encoding UTF8
        $changed += $d.Name
    }
}

L INFO 'RSC strip + version bump complete' @{ total=$total; rscStripped=$rscStripped; versionBumped=$versionBumped; newVersion=$NewVersion; changed=($changed -join ',') }
Write-Host ''
Write-Host "manifests scanned        : $total"
Write-Host "RSC block removed        : $rscStripped"
Write-Host "version set to $NewVersion : $versionBumped"
