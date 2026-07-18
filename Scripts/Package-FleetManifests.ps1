#Requires -Version 7.0
<#
.SYNOPSIS
  Build upload-ready Teams app packages (manifest.json + color.png + outline.png) for every
  fleet agent manifest. Output zips are what a Teams Service Admin uploads via Teams Admin
  Center (Manage apps > Upload) — needed because app-only publish/update to the org catalog
  is 403 for the available service principals.

.PARAMETER OutDir  Destination folder for the .zip packages.
#>
[CmdletBinding()]
param(
    [string]$OutDir = (Join-Path $PSScriptRoot '..\MSTeamsNotification.Module\TeamsAgentManifests\_packages')
)
$ErrorActionPreference = 'Stop'
$manifestRoot = Join-Path $PSScriptRoot '..\MSTeamsNotification.Module\TeamsAgentManifests'
$manifestRoot = (Resolve-Path $manifestRoot).Path
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$OutDir = (Resolve-Path $OutDir).Path

$dirs = Get-ChildItem $manifestRoot -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'manifest.json') }
$built = 0; $skipped = @()
foreach ($d in ($dirs | Sort-Object Name)) {
    $manifest = Join-Path $d.FullName 'manifest.json'
    $color   = Join-Path $d.FullName 'color.png'
    $outline = Join-Path $d.FullName 'outline.png'
    if (-not (Test-Path $color) -or -not (Test-Path $outline)) { $skipped += "$($d.Name) (missing icon)"; continue }
    # Validate JSON parses and check for the known-bad RSC name before packaging.
    $raw = Get-Content $manifest -Raw
    if ($raw -match 'Files\.Read\.Group') { $skipped += "$($d.Name) (still has invalid Files.Read.Group)"; continue }
    $null = $raw | ConvertFrom-Json
    $zip = Join-Path $OutDir "$($d.Name).zip"
    if (Test-Path $zip) { Remove-Item $zip -Force }
    $tmp = Join-Path $env:TEMP "pkg-$($d.Name)"
    if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $tmp | Out-Null
    # Include ALL package files referenced by the manifest (declarative-agent manifest, API
    # plugin, OpenAPI spec, icons); exclude repo scratch (_*) and docs (*.md).
    Get-ChildItem $d.FullName -File | Where-Object { $_.Name -notmatch '^_' -and $_.Extension -ne '.md' } |
        ForEach-Object { Copy-Item $_.FullName (Join-Path $tmp $_.Name) -Force }
    Compress-Archive -Path (Join-Path $tmp '*') -DestinationPath $zip -Force
    Remove-Item $tmp -Recurse -Force
    $built++
}
Write-Host "Packages built: $built -> $OutDir"
if ($skipped.Count) { Write-Host "Skipped:`n  $($skipped -join "`n  ")" }
