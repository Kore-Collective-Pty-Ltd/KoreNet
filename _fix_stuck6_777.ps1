<#
  _fix_stuck6_777.ps1
  Resolve the 6 phantom-locked fleet agents to a single org 107.7.7 catalog entry.

  Phantom cause: these agents' old catalog entries were deleted this session, but a
  dangling org-wide install entitlement still holds the Teams externalId (manifest.id),
  so Graph create returns 409 and update returns 404 (the reported AppId does not exist).

  Fix strategy (per agent):
    1. Try a CLEAN create with the ORIGINAL package id (phantom may have propagated away).
    2. On 409 Conflict, mint a FRESH Teams package id (top-level manifest.id ONLY),
       repackage the v107.7.7 ZIP, and create clean. botId / webApplicationInfo.id /
       declarativeAgent id are left UNCHANGED so bot messaging, SSO and Copilot wiring
       are fully preserved.

  Default = dry-run. Pass -Execute to act. -Only <slug,slug> to scope.
#>
[CmdletBinding()]
param(
  [switch]$Execute,
  [string[]]$Only
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
Add-Type -AssemblyName System.IO.Compression | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem | Out-Null

$correlationId = [guid]::NewGuid().ToString()
$tdir = 'MSTeamsNotification.Module\TeamsAgentManifests'
$pz   = Join-Path $tdir 'production_zips'
$mapPath = '_zip777_map.json'

$stuck = @('admiral-togo','autonomous-operator','eternal-dragon-kingdom','invisible-hand','korehq','the-scribe')
if ($Only) { $stuck = $stuck | Where-Object { $Only -contains $_ } }

function Write-Line([string]$m){ Write-Host $m }

# --- Graph sign-in (warm token cache; headless) ---
Import-Module Microsoft.Graph.Authentication -ErrorAction Stop
Connect-MgGraph -Scopes 'AppCatalog.ReadWrite.All' -NoWelcome -ErrorAction Stop | Out-Null
$ctx = Get-MgContext
Write-Line "connected: $($ctx.Account)  execute=$Execute  correlationId=$correlationId  agents=$($stuck.Count)"

# --- helpers ---------------------------------------------------------------
function Set-TopLevelId {
  param([string]$Text,[string]$OldId,[string]$NewId)
  # Replace ONLY the 2-space-indented top-level id line: `  "id": "<old>",`
  # tolerate trailing CR (CRLF manifests) before end-of-line anchor
  $pattern = '(?m)^(\s{2}"id":\s*")' + [regex]::Escape($OldId) + '(",)\r?$'
  $rx = [regex]::new($pattern)
  if ($rx.Matches($Text).Count -ne 1) {
    throw "top-level id pattern matched $($rx.Matches($Text).Count) times (expected 1)"
  }
  return $rx.Replace($Text, ('${1}' + $NewId + '${2}'), 1)
}

function Set-ZipTopLevelId {
  param([string]$ZipPath,[string]$OldId,[string]$NewId)
  # Rewrite manifest.json's top-level id inside the zip using a SINGLE Update handle
  # (avoids the file-lock caused by separate OpenRead + Open('Update') handles).
  $zip = [System.IO.Compression.ZipFile]::Open($ZipPath,'Update')
  try {
    $e = $zip.GetEntry('manifest.json')
    if ($null -eq $e) { throw "manifest.json not found in $ZipPath" }
    $sr = New-Object System.IO.StreamReader($e.Open())
    $txt = $sr.ReadToEnd(); $sr.Dispose()
    $new = Set-TopLevelId -Text $txt -OldId $OldId -NewId $NewId
    $e.Delete()
    $ne = $zip.CreateEntry('manifest.json')
    $sw = New-Object System.IO.StreamWriter($ne.Open(), (New-Object System.Text.UTF8Encoding($false)))
    $sw.Write($new); $sw.Flush(); $sw.Dispose()
  } finally { $zip.Dispose() }
}

function Try-CreateApp {
  param([string]$ZipPath)
  # returns @{ ok=$true; id=<catalogId>; ext=<externalId> } or @{ ok=$false; conflict=$bool; error=<msg> }
  try {
    $resp = Invoke-MgGraphRequest -Method POST `
      -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps' `
      -InputFilePath $ZipPath -ContentType 'application/zip' -ErrorAction Stop
    return @{ ok=$true; id=$resp.id; ext=$resp.externalId }
  } catch {
    $msg = $_.Exception.Message
    if ($_.ErrorDetails -and $_.ErrorDetails.Message) { $msg = $msg + ' | ' + ($_.ErrorDetails.Message -replace '\s+',' ') }
    $conflict = $msg -match 'already exists|Conflict|409'
    return @{ ok=$false; conflict=$conflict; error=$msg }
  }
}
# ---------------------------------------------------------------------------

$map = @{}
if (Test-Path $mapPath) {
  (Get-Content $mapPath -Raw | ConvertFrom-Json) | ForEach-Object { $map[$_.slug] = $_ }
}

$results = @()
foreach ($slug in $stuck) {
  $srcManifest = Join-Path $tdir "$slug\manifest.json"
  $zipPath     = Join-Path $pz  "$slug-copilot-manifest-v107.7.7.zip"
  if (-not (Test-Path $srcManifest)) { Write-Line "$slug`tSKIP no source manifest"; continue }
  if (-not (Test-Path $zipPath))     { Write-Line "$slug`tSKIP no v107.7.7 zip"; continue }

  $raw = Get-Content $srcManifest -Raw
  $m   = $raw | ConvertFrom-Json
  $oldId = $m.id
  $name  = $m.name.short

  if (-not $Execute) {
    Write-Line ("{0,-26} DRY would create (origId {1}); on 409 -> re-GUID + repackage" -f $slug,$oldId)
    continue
  }

  Write-Line ("{0,-26} attempt-1 create with original id {1}" -f $slug,$oldId)
  $r = Try-CreateApp -ZipPath $zipPath
  if ($r.ok) {
    Write-Line ("{0,-26} CREATED (orig id kept) catalogId={1} ext={2}" -f $slug,$r.id,$r.ext)
    $results += [pscustomobject]@{ slug=$slug; catalogId=$r.id; ext=$r.ext; reGuid=$false }
    continue
  }

  # attempt-1 failed. Distinguish phantom-lock (409) from RAI/content violation.
  $rai = $r.error -match 'RAIViolation|Responsible AI|Jailbreak|InvalidDeclarativeCopilot'
  if (-not $r.conflict) {
    $tag = if ($rai) { 'RAI-BLOCKED' } else { 'CREATE-FAIL' }
    $short = ($r.error -replace '\s+',' ')
    if ($short.Length -gt 240) { $short = $short.Substring(0,240) + '...' }
    Write-Line ("{0,-26} {1}: {2}" -f $slug,$tag,$short)
    $results += [pscustomobject]@{ slug=$slug; catalogId=$null; ext=$oldId; reGuid=$false; rai=$rai; error=$r.error }
    continue
  }

  # 409 conflict -> phantom entitlement holds the externalId. Mint a fresh package id.
  $newId = [guid]::NewGuid().ToString()
  Write-Line ("{0,-26} 409 phantom lock on {1} -> re-GUID top-level id to {2}" -f $slug,$oldId,$newId)

  # 1) edit source manifest (durable source of truth)
  $newSrc = Set-TopLevelId -Text $raw -OldId $oldId -NewId $newId
  Set-Content -LiteralPath $srcManifest -Value $newSrc -Encoding utf8 -NoNewline

  # 2) work on a TEMP copy of the zip (the Graph SDK still holds a read handle on the
  #    original from attempt-1; a copy is a read op that coexists with it).
  $tmpZip = [System.IO.Path]::Combine([System.IO.Path]::GetTempPath(), "$slug-777-$newId.zip")
  Copy-Item -LiteralPath $zipPath -Destination $tmpZip -Force
  Set-ZipTopLevelId -ZipPath $tmpZip -OldId $oldId -NewId $newId

  # 3) create clean with the fresh id from the temp copy
  $r2 = Try-CreateApp -ZipPath $tmpZip
  [GC]::Collect(); [GC]::WaitForPendingFinalizers()   # release SDK file handles
  if ($r2.ok) {
    Write-Line ("{0,-26} CREATED (fresh id {1}) catalogId={2} ext={3}" -f $slug,$newId,$r2.id,$r2.ext)
    # sync the durable artifact to the new id (best-effort; handle may briefly linger)
    try { Copy-Item -LiteralPath $tmpZip -Destination $zipPath -Force }
    catch { Write-Line ("{0,-26} WARN could not sync durable zip: {1}" -f $slug,$_.Exception.Message) }
    Remove-Item -LiteralPath $tmpZip -Force -ErrorAction SilentlyContinue
    if ($map.ContainsKey($slug)) { $map[$slug].ext = $newId }
    $results += [pscustomobject]@{ slug=$slug; catalogId=$r2.id; ext=$newId; reGuid=$true; rai=$false }
  } else {
    $short2 = ($r2.error -replace '\s+',' ')
    if ($short2.Length -gt 240) { $short2 = $short2.Substring(0,240) + '...' }
    Remove-Item -LiteralPath $tmpZip -Force -ErrorAction SilentlyContinue
    Write-Line ("{0,-26} CREATE-FAIL after re-GUID: {1}" -f $slug,$short2)
    $results += [pscustomobject]@{ slug=$slug; catalogId=$null; ext=$newId; reGuid=$true; rai=$false; error=$r2.error }
  }
}

if ($Execute) {
  # persist updated externalId map
  ($map.Values | Sort-Object slug) | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $mapPath -Encoding utf8
  $done = @($results | Where-Object { $_.catalogId }).Count
  Write-Line ""
  Write-Line "SUMMARY correlationId=$correlationId  created=$done / $($results.Count)"
  $results | ForEach-Object {
    $tag = if ($_.catalogId) { 'OK  ' } elseif ($_.rai) { 'RAI ' } else { 'FAIL' }
    $e = ($_.error -replace '\s+',' ')
    if ($e -and $e.Length -gt 160) { $e = $e.Substring(0,160) + '...' }
    Write-Line ("  {0} {1,-26} ext={2} reGuid={3} {4}" -f $tag,$_.slug,$_.ext,$_.reGuid,$e)
  }
  # emit created ids for the enable-for-everyone step
  $results | Where-Object { $_.catalogId } | Select-Object slug,catalogId,ext |
    ConvertTo-Json -Depth 4 | Set-Content -LiteralPath '_stuck6_created.json' -Encoding utf8
}
