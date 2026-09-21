<#
.SYNOPSIS
    Builds KoreNet against the SDK required by global.json.

.DESCRIPTION
    Resolves the .NET SDK explicitly rather than trusting PATH. On developer machines the
    Azure Logic Apps VS Code extension prepends its own bundled SDK (6.0/8.0) to the
    terminal PATH, so a bare `dotnet` call cannot build net10.0 projects and reports the
    required SDK as missing when it is in fact installed.

    Sets DOTNET_ROOT and prepends the resolved root to PATH so child processes — msbuild,
    dotnet-ef, test hosts — inherit the same SDK.
#>
[CmdletBinding()]
param(
    [string]$Configuration = 'Release',
    [string]$Solution = 'KoreNet.Solution.sln',
    [switch]$SkipTests
)

$ErrorActionPreference = 'Stop'
$repoRoot = $PSScriptRoot
Push-Location $repoRoot

function Resolve-KoreNetSdk {
    param([int]$RequiredMajor)

    $candidates = @(
        $env:DOTNET_ROOT
        'C:\Program Files\dotnet'
        '/usr/share/dotnet'
        '/usr/lib/dotnet'
        # PATH last: it may resolve to an extension-bundled SDK.
        (Get-Command dotnet -ErrorAction SilentlyContinue | ForEach-Object { Split-Path $_.Source -Parent })
    ) | Where-Object { $_ } | Select-Object -Unique

    foreach ($root in $candidates) {
        foreach ($leaf in @('dotnet.exe', 'dotnet')) {
            $exe = Join-Path $root $leaf
            if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { continue }

            $sdks = & $exe --list-sdks 2>$null
            if ($LASTEXITCODE -ne 0 -or -not $sdks) { continue }

            if ($sdks | Where-Object { $_ -match '^(\d+)\.' -and [int]$Matches[1] -eq $RequiredMajor }) {
                return [pscustomobject]@{ Root = $root; Exe = $exe }
            }
        }
    }
    return $null
}

try {
    $globalJson = Join-Path $repoRoot 'global.json'
    if (-not (Test-Path -LiteralPath $globalJson)) {
        throw "global.json not found. The SDK requirement cannot be determined; refusing to build against an unknown SDK."
    }
    $pinned = (Get-Content -LiteralPath $globalJson -Raw | ConvertFrom-Json).sdk.version
    if (-not $pinned) { throw 'global.json does not pin sdk.version.' }
    $requiredMajor = ([version]$pinned).Major

    Write-Host '=== KoreNet Build ===' -ForegroundColor Cyan
    Write-Host "global.json requires SDK $pinned" -ForegroundColor Yellow

    $sdk = Resolve-KoreNetSdk -RequiredMajor $requiredMajor
    if (-not $sdk) {
        Write-Host "PATH dotnet resolves to: $((Get-Command dotnet -ErrorAction SilentlyContinue).Source)" -ForegroundColor Red
        throw "global.json requires SDK $pinned but no .NET $requiredMajor.x SDK was found. Install it; do not re-pin global.json to work around a missing SDK."
    }

    $env:DOTNET_ROOT = $sdk.Root
    $env:PATH = "$($sdk.Root)$([IO.Path]::PathSeparator)$env:PATH"
    $env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'

    Write-Host "SDK root     : $($sdk.Root)" -ForegroundColor Green
    Write-Host "Selected SDK : $(& $sdk.Exe --version)" -ForegroundColor Green
    Write-Host ''

    Write-Host "Restoring $Solution ..." -ForegroundColor Yellow
    & $sdk.Exe restore $Solution
    if ($LASTEXITCODE -ne 0) { throw "restore failed with exit code $LASTEXITCODE" }

    Write-Host ''
    Write-Host "Building $Solution ($Configuration) ..." -ForegroundColor Yellow
    & $sdk.Exe build $Solution -c $Configuration --no-restore
    if ($LASTEXITCODE -ne 0) { throw "build failed with exit code $LASTEXITCODE" }

    if (-not $SkipTests) {
        Write-Host ''
        Write-Host 'Running tests...' -ForegroundColor Yellow
        & $sdk.Exe test $Solution -c $Configuration --no-build
        if ($LASTEXITCODE -ne 0) { throw "tests failed with exit code $LASTEXITCODE" }
    }

    Write-Host ''
    Write-Host 'Build completed successfully.' -ForegroundColor Green
    exit 0
}
catch {
    Write-Host ''
    Write-Host "BUILD FAILED: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
finally {
    Pop-Location
}
