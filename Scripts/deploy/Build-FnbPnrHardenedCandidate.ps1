[CmdletBinding()]
param([switch]$PrepareOnly)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$live = 'korenetsacr.azurecr.io/mcp/runbook-executor@sha256:38cd1e3ae16000b2cc2390e2992733c5879736b6dd31f59559cfa29b0b410c35'
$parent = 'korenet-review/runbook-executor:sentinel-security-scriptfix-20260918'
$parentDigest = 'sha256:d695c26136b285228730e81bbcabca392147594c8d3d28b6bf9c4ce999b7dba8'
$candidateTag = 'korenet-review/runbook-executor:fnb-pnr-hardened-20260918'
$stage = Join-Path ([IO.Path]::GetTempPath()) ('fnb-hardened-integration-' + [guid]::NewGuid().ToString('N'))

function Assert-Image {
    param([string]$Image, [string]$Expected)
    $actual = docker image inspect $Image --format '{{.Id}}'
    if ($LASTEXITCODE -ne 0 -or $actual -cne $Expected) { throw "Local image identity mismatch: $Image" }
}

function Assert-FileHash {
    param([string]$Path, [string]$Expected)
    if ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected) {
        throw "Review required: unexpected artifact hash at $Path"
    }
}

Assert-Image $parent $parentDigest
Assert-Image $live ($live.Split('@')[1])
$scriptSource = Join-Path $root 'Scripts/execute_pnr_golive_route_repair_20260612.py'
Assert-FileHash $scriptSource 'ffc8fdda56af4b805b43168f3e8b2643632bcee0ab83582475abb2bf80d1ceec'
New-Item -ItemType Directory -Path $stage | Out-Null
$index = Join-Path $stage 'live-index.js'
$container = docker create --network none $live
if ($LASTEXITCODE -ne 0) { throw 'Local baseline extraction failed' }
try {
    docker cp "${container}:/app/dist/index.js" $index
    if ($LASTEXITCODE -ne 0) { throw 'Baseline catalog extraction failed' }
} finally {
    docker rm $container | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Local extraction container cleanup failed: $container" }
}
Assert-FileHash $index 'bc39277c1b6922d4d34a17aaa6cfeb6204617166138d9daf358ca988964bac82'
$before = "optionalParams: ['execute', 'timeoutSeconds', 'bootstrapReadiness'],"
$after = "optionalParams: ['execute', 'timeoutSeconds', 'bootstrapReadiness', 'recoveryStartup'],"
$text = [IO.File]::ReadAllText($index)
if ([regex]::Matches($text, [regex]::Escape($before)).Count -ne 1) { throw 'Sentinel catalog merge anchor is not unique' }
[IO.File]::WriteAllText($index, $text.Replace($before, $after), [Text.UTF8Encoding]::new($false))
Assert-FileHash $index '132b12a1c73ad803d9d22d0aa1514e8133299d83686e716a23b0479d605eb8ad'
Copy-Item -LiteralPath $scriptSource -Destination $stage
Copy-Item -LiteralPath (Join-Path $root 'Tools/runbook-executor/Dockerfile.pnr-hardened-integration') -Destination (Join-Path $stage 'Dockerfile')
Assert-FileHash (Join-Path $stage 'execute_pnr_golive_route_repair_20260612.py') 'ffc8fdda56af4b805b43168f3e8b2643632bcee0ab83582475abb2bf80d1ceec'
node --check $index
if ($LASTEXITCODE -ne 0) { throw 'Merged catalog syntax validation failed' }
$imageId = $null
if (-not $PrepareOnly) {
    Assert-Image $parent $parentDigest
    docker build --network none --file (Join-Path $stage 'Dockerfile') --tag $candidateTag $stage
    if ($LASTEXITCODE -ne 0) { throw 'Local integration build failed' }
    Assert-Image $parent $parentDigest
    $imageId = docker image inspect $candidateTag --format '{{.Id}}'
    if ($LASTEXITCODE -ne 0) { throw 'Candidate image inspection failed' }
}
[pscustomobject]@{
    stage = $stage
    parentImageId = $parentDigest
    mergedCatalogSha256 = '132b12a1c73ad803d9d22d0aa1514e8133299d83686e716a23b0479d605eb8ad'
    candidateTag = $candidateTag
    imageId = $imageId
    preparedOnly = [bool]$PrepareOnly
    published = $false
    deployed = $false
} | ConvertTo-Json