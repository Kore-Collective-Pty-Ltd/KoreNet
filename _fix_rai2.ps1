<#
  _fix_rai2.ps1  — publish RAI-remediated agents from freshly-built ZIPs.
  Builds a clean zip from the agent source folder (avoids the externally-locked
  production zip), creates in the org catalog, and re-GUIDs on 409 (phantom lock).
#>
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Slug)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
Add-Type -AssemblyName System.IO.Compression | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem | Out-Null

$correlationId = [guid]::NewGuid().ToString()
$tdir = 'MSTeamsNotification.Module\TeamsAgentManifests'
$src  = Join-Path $tdir $Slug
$srcManifest = Join-Path $src 'manifest.json'
$mapPath = '_zip777_map.json'

Import-Module Microsoft.Graph.Authentication -ErrorAction Stop
Connect-MgGraph -Scopes 'AppCatalog.ReadWrite.All' -NoWelcome -ErrorAction Stop | Out-Null
Write-Host "connected: $((Get-MgContext).Account)  slug=$Slug  correlationId=$correlationId"

function New-FreshZip {
  param([string]$SrcDir)
  $tmp = [System.IO.Path]::Combine([System.IO.Path]::GetTempPath(), "$Slug-fresh-$([guid]::NewGuid()).zip")
  if (Test-Path $tmp) { Remove-Item $tmp -Force }
  [System.IO.Compression.ZipFile]::CreateFromDirectory($SrcDir, $tmp,
    [System.IO.Compression.CompressionLevel]::Optimal, $false)
  return $tmp
}

function Set-TopLevelId {
  param([string]$Text,[string]$OldId,[string]$NewId)
  $pattern = '(?m)^(\s{2}"id":\s*")' + [regex]::Escape($OldId) + '(",)\r?$'
  $rx = [regex]::new($pattern)
  if ($rx.Matches($Text).Count -ne 1) { throw "top-level id matched $($rx.Matches($Text).Count) (expected 1)" }
  return $rx.Replace($Text, ('${1}' + $NewId + '${2}'), 1)
}

function Set-ZipTopLevelId {
  param([string]$Zip,[string]$Old,[string]$New)
  $z = [System.IO.Compression.ZipFile]::Open($Zip,'Update')
  try {
    $e = $z.GetEntry('manifest.json'); $sr = New-Object System.IO.StreamReader($e.Open())
    $t = $sr.ReadToEnd(); $sr.Dispose()
    $nt = Set-TopLevelId -Text $t -OldId $Old -NewId $New
    $e.Delete(); $ne = $z.CreateEntry('manifest.json')
    $sw = New-Object System.IO.StreamWriter($ne.Open(), (New-Object System.Text.UTF8Encoding($false)))
    $sw.Write($nt); $sw.Flush(); $sw.Dispose()
  } finally { $z.Dispose() }
}

function Try-Create {
  param([string]$Zip)
  try {
    $r = Invoke-MgGraphRequest -Method POST -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps' `
      -InputFilePath $Zip -ContentType 'application/zip' -ErrorAction Stop
    return @{ ok=$true; id=$r.id; ext=$r.externalId }
  } catch {
    $m = $_.Exception.Message
    if ($_.ErrorDetails -and $_.ErrorDetails.Message) { $m += ' | ' + ($_.ErrorDetails.Message -replace '\s+',' ') }
    return @{ ok=$false; conflict=($m -match 'already exists|Conflict|409'); rai=($m -match 'RAIViolation|Jailbreak|InvalidDeclarativeCopilot'); error=$m }
  }
}

$raw = Get-Content $srcManifest -Raw
$oldId = ($raw | ConvertFrom-Json).id
$zip = New-FreshZip -SrcDir (Resolve-Path $src)
Write-Host "built fresh zip -> $zip (id=$oldId)"

$r = Try-Create -Zip $zip
[GC]::Collect(); [GC]::WaitForPendingFinalizers()
if ($r.ok) {
  Write-Host "CREATED (orig id) catalogId=$($r.id) ext=$($r.ext)"
  Remove-Item $zip -Force -ErrorAction SilentlyContinue
  return
}

$short = ($r.error -replace '\s+',' '); if ($short.Length -gt 260) { $short = $short.Substring(0,260)+'...' }
if ($r.rai) { Write-Host "RAI-BLOCKED still: $short"; Remove-Item $zip -Force -ErrorAction SilentlyContinue; exit 2 }
if (-not $r.conflict) { Write-Host "CREATE-FAIL: $short"; Remove-Item $zip -Force -ErrorAction SilentlyContinue; exit 3 }

# 409 phantom -> re-GUID SOURCE then REBUILD a fresh zip (never edit the uploaded one)
$newId = [guid]::NewGuid().ToString()
Write-Host "409 phantom on $oldId -> re-GUID top-level id to $newId (rebuild)"
$newSrc = Set-TopLevelId -Text $raw -OldId $oldId -NewId $newId
Set-Content -LiteralPath $srcManifest -Value $newSrc -Encoding utf8 -NoNewline
$zip2 = New-FreshZip -SrcDir (Resolve-Path $src)
$r2 = Try-Create -Zip $zip2
[GC]::Collect(); [GC]::WaitForPendingFinalizers()
if ($r2.ok) {
  Write-Host "CREATED (fresh id $newId) catalogId=$($r2.id) ext=$($r2.ext)"
  if (Test-Path $mapPath) {
    $map = @{}; (Get-Content $mapPath -Raw | ConvertFrom-Json) | ForEach-Object { $map[$_.slug]=$_ }
    if ($map.ContainsKey($Slug)) { $map[$Slug].ext = $newId }
    ($map.Values | Sort-Object slug) | ConvertTo-Json -Depth 6 | Set-Content $mapPath -Encoding utf8
  }
  Remove-Item $zip -Force -ErrorAction SilentlyContinue
} else {
  $s2 = ($r2.error -replace '\s+',' '); if ($s2.Length -gt 260) { $s2 = $s2.Substring(0,260)+'...' }
  Write-Host "CREATE-FAIL after re-GUID (rai=$($r2.rai)): $s2"
  Remove-Item $zip -Force -ErrorAction SilentlyContinue
  exit 4
}
