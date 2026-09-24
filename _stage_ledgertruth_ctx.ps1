param([string]$Root = 'C:\Code\KoreNet-LedgerTruthBuild', [string]$Ctx = 'C:\Code\_lt-acr-ctx')

$ErrorActionPreference = 'Stop'

# Walk ProjectReference edges from the entry project so the build context contains
# exactly the projects the compiler needs and nothing else.
$entry = Join-Path $Root 'src\KoreNet.LedgerTruth\KoreNet.LedgerTruth.csproj'
$seen = @{}
$queue = [System.Collections.Queue]::new()
$queue.Enqueue((Resolve-Path $entry).Path)

# Common.Fabric consumes Fabric.Data through a Protobuf include rather than a
# ProjectReference, so seed its closure explicitly or the walk never reaches it.
$protoRoot = Join-Path $Root 'Fabric.Data\Fabric.Data.csproj'
if (Test-Path $protoRoot) { $queue.Enqueue((Resolve-Path $protoRoot).Path) }

while ($queue.Count -gt 0) {
    $proj = $queue.Dequeue()
    if ($seen.ContainsKey($proj)) { continue }
    $seen[$proj] = $true
    if (-not (Test-Path $proj)) { continue }

    $dir = Split-Path $proj -Parent
    foreach ($m in [regex]::Matches((Get-Content $proj -Raw), 'ProjectReference\s+Include="([^"]+)"')) {
        $rel = $m.Groups[1].Value -replace '/', '\'
        $full = [IO.Path]::GetFullPath((Join-Path $dir $rel))
        $queue.Enqueue($full)
    }
}

$projDirs = $seen.Keys | ForEach-Object { Split-Path $_ -Parent } | Sort-Object -Unique
Write-Output "projects=$($seen.Count)"

if (Test-Path $Ctx) { Remove-Item -Recurse -Force $Ctx }
New-Item -ItemType Directory -Force -Path $Ctx | Out-Null

foreach ($d in $projDirs) {
    $rel = $d.Substring($Root.Length).TrimStart('\')
    $dest = Join-Path $Ctx $rel
    New-Item -ItemType Directory -Force -Path (Split-Path $dest -Parent) | Out-Null
    robocopy $d $dest /E /XD bin obj node_modules /NFL /NDL /NJH /NJS /NP | Out-Null
}

# Root-level build files the SDK resolves implicitly.
foreach ($f in @('Directory.Build.props', 'Directory.Build.targets', 'global.json', 'NuGet.config', 'nuget.config', 'Directory.Packages.props')) {
    $s = Join-Path $Root $f
    if (Test-Path $s) { Copy-Item $s (Join-Path $Ctx $f) -Force }
}

# Common.Fabric consumes Fabric.Data via a Protobuf include, not a ProjectReference,
# so the closure walk above does not reach it.
foreach ($extra in @('Fabric.Data', 'RailSync.Module')) {
    $s = Join-Path $Root $extra
    if (Test-Path $s) {
        robocopy $s (Join-Path $Ctx $extra) /E /XD bin obj node_modules /NFL /NDL /NJH /NJS /NP | Out-Null
    }
}

$size = (Get-ChildItem $Ctx -Recurse -File | Measure-Object Length -Sum).Sum
$count = (Get-ChildItem $Ctx -Recurse -File).Count
[pscustomobject]@{
    Projects  = $seen.Count
    Files     = $count
    SizeMB    = [math]::Round($size / 1MB, 1)
    HasEntry  = Test-Path (Join-Path $Ctx 'src\KoreNet.LedgerTruth\KoreNet.LedgerTruth.csproj')
} | ConvertTo-Json
