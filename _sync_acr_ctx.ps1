$ErrorActionPreference = 'Continue'
Set-Location 'C:\Code\KoreNetFinal\KoreNet'
$dirs = Get-ChildItem .acr-api-ctx -Directory | Select-Object -ExpandProperty Name
foreach ($d in $dirs) {
  if (Test-Path $d) {
    robocopy $d ".acr-api-ctx/$d" /E /XD bin obj .git node_modules /XF *.zip *.pdf *.pfx *.p12 /NFL /NDL /NJH /NJS /NP | Out-Null
  } else {
    Write-Output "MISSING: $d"
  }
}
Copy-Item NuGet.config .acr-api-ctx/NuGet.config -Force
Write-Output 'SYNC-DONE'
