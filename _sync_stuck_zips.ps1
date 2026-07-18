Add-Type -AssemblyName System.IO.Compression.FileSystem | Out-Null
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$pz = 'MSTeamsNotification.Module\TeamsAgentManifests\production_zips'

function Sync-ZipId {
  param([string]$Zip,[string]$Old,[string]$New)
  $z = [System.IO.Compression.ZipFile]::Open($Zip,'Update')
  try {
    $e = $z.GetEntry('manifest.json')
    $sr = New-Object System.IO.StreamReader($e.Open())
    $t = $sr.ReadToEnd(); $sr.Dispose()
    $pat = '(?m)^(\s{2}"id":\s*")' + [regex]::Escape($Old) + '(",)\r?$'
    $nt = [regex]::Replace($t, $pat, ('${1}' + $New + '${2}'), 1)
    $e.Delete()
    $ne = $z.CreateEntry('manifest.json')
    $sw = New-Object System.IO.StreamWriter($ne.Open(), (New-Object System.Text.UTF8Encoding($false)))
    $sw.Write($nt); $sw.Flush(); $sw.Dispose()
  } finally { $z.Dispose() }
}

$jobs = @(
  @{ zip = "$pz\autonomous-operator-copilot-manifest-v107.7.7.zip"; old = 'e27d344e-568d-4d2a-bd46-30207143337a'; new = '95f88741-590f-4501-a89d-593debfe2a06' },
  @{ zip = "$pz\invisible-hand-copilot-manifest-v107.7.7.zip";      old = 'e411b173-d423-4f55-a4b4-84e46c5bd18f'; new = '9256a036-4c67-4473-a79c-4295ebde9fc9' }
)
foreach ($j in $jobs) {
  Sync-ZipId -Zip $j.zip -Old $j.old -New $j.new
  $z = [System.IO.Compression.ZipFile]::OpenRead((Resolve-Path $j.zip))
  $e = $z.GetEntry('manifest.json'); $sr = New-Object System.IO.StreamReader($e.Open())
  $zid = ($sr.ReadToEnd() | ConvertFrom-Json).id; $sr.Dispose(); $z.Dispose()
  Write-Host ("{0} -> zip id now {1} (expected {2}) match={3}" -f (Split-Path $j.zip -Leaf), $zid, $j.new, ($zid -eq $j.new))
}
