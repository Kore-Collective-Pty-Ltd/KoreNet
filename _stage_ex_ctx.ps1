$ErrorActionPreference = 'Stop'
$ctx = 'C:\_exctx'
$src = 'C:\Code\korenetnew'
if (Test-Path $ctx) { Remove-Item $ctx -Recurse -Force }
New-Item -ItemType Directory -Path $ctx | Out-Null

Copy-Item "$src\Directory.Build.props","$src\Directory.Build.targets","$src\Directory.Packages.props","$src\global.json" $ctx -Force

$dirs = @('ExchangeLiquidity.Module','Common.Fabric','KoreNet.Common')
foreach ($d in $dirs) {
  robocopy "$src\$d" "$ctx\$d" /E /XD bin obj .vs node_modules /NFL /NDL /NJH /NJS /NP /R:1 /W:1 | Out-Null
}
# Common.Fabric references Fabric.Data/Protos/*.proto at build time
robocopy "$src\Fabric.Data\Protos" "$ctx\Fabric.Data\Protos" /E /NFL /NDL /NJH /NJS /NP /R:1 /W:1 | Out-Null

$mb = [math]::Round(((Get-ChildItem $ctx -Recurse -File | Measure-Object Length -Sum).Sum/1MB),1)
Write-Host "STAGED_MB=$mb"
Write-Host "DOCKERFILE_PRESENT=$(Test-Path "$ctx\ExchangeLiquidity.Module\Dockerfile")"
