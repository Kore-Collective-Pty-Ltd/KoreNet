$ErrorActionPreference = 'Stop'
$ctx = 'C:\_igctx'
$src = 'C:\Code\korenetnew'
if (Test-Path $ctx) { Remove-Item $ctx -Recurse -Force }
New-Item -ItemType Directory -Path $ctx | Out-Null

# root shaping files required by the Dockerfile restore
Copy-Item "$src\Directory.Build.props","$src\Directory.Build.targets","$src\Directory.Packages.props","$src\global.json" $ctx -Force

$dirs = @('InspectorGadget.Module','Common.Fabric','Sentinel.Core','Fabric.Data','KoreCardGateway.Module','RailSync.Module','KoreNet.Common')
foreach ($d in $dirs) {
  robocopy "$src\$d" "$ctx\$d" /E /XD bin obj .vs node_modules /NFL /NDL /NJH /NJS /NP /R:1 /W:1 | Out-Null
}
# KoreNet.Messaging lives under src/ and is referenced transitively by RailSync.Module
robocopy "$src\src\KoreNet.Messaging" "$ctx\src\KoreNet.Messaging" /E /XD bin obj .vs node_modules /NFL /NDL /NJH /NJS /NP /R:1 /W:1 | Out-Null

$mb = [math]::Round(((Get-ChildItem $ctx -Recurse -File | Measure-Object Length -Sum).Sum/1MB),1)
Write-Host "STAGED_MB=$mb"
Write-Host "DOCKERFILE_PRESENT=$(Test-Path "$ctx\InspectorGadget.Module\Dockerfile")"
