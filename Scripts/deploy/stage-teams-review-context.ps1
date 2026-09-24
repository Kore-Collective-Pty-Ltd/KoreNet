param()

$ErrorActionPreference = 'Stop'
$repository = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$destination = Join-Path ([IO.Path]::GetTempPath()) ('teams-review-build-' + [guid]::NewGuid().ToString('N'))
$projects = @('Teams.Integration.Module', 'MSTeamsNotification.Module', 'KoreNet.Teams',
    'KoreNet.Common', 'KoreNet.Shared', 'KoreNet.Config', 'Common.Fabric', 'Fabric.Data',
    'RailSync.Module', 'src/KoreNet.Messaging')
$paths = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
foreach ($name in @('Directory.Build.props', 'Directory.Build.targets', 'Directory.Packages.props', 'global.json')) {
    [void]$paths.Add($name)
}
foreach ($project in $projects) {
    foreach ($file in Get-ChildItem (Join-Path $repository $project) -File -Recurse) {
        $relative = [IO.Path]::GetRelativePath($repository, $file.FullName).Replace('\', '/')
        if ($relative -match '/(bin|obj|node_modules|\.git|TestResults)/') { continue }
        if ($file.Extension -in @('.cs', '.csproj', '.props', '.targets', '.proto') -or $file.Name -in @('Dockerfile', 'packages.lock.json')) {
            [void]$paths.Add($relative)
        }
    }
}
foreach ($name in @('RailSync.Module/appsettings.json', 'MSTeamsNotification.Module/fleet-registry.json',
    'MSTeamsNotification.Module/foundry-assistants.json')) {
    if (Test-Path (Join-Path $repository $name)) { [void]$paths.Add($name) }
}

function Assert-NoCredentialValues($Value) {
    if ($Value -is [Collections.IDictionary]) {
        foreach ($key in $Value.Keys) {
            $child = $Value[$key]
            if ($key -match '(?i)(password|secret|token|connectionstring|connection_string|apikey|api_key|privatekey)' -and $child -is [string]) {
                if (-not [string]::IsNullOrWhiteSpace($child) -and $child -notmatch '^\$\{[^}]+\}$|^#\{[^}]+\}$|^<[^>]+>$') {
                    throw 'Build configuration contains a populated credential field; values withheld'
                }
            }
            Assert-NoCredentialValues $child
        }
    } elseif ($Value -is [Collections.IEnumerable] -and $Value -isnot [string]) {
        foreach ($child in $Value) { Assert-NoCredentialValues $child }
    }
}

$records = @()
foreach ($relative in ($paths | Sort-Object -CaseSensitive)) {
    $source = Join-Path $repository $relative
    if (-not (Test-Path $source -PathType Leaf)) { throw "Required build input is missing: $relative" }
    if ($relative.EndsWith('.json') -and -not $relative.EndsWith('packages.lock.json')) {
        Assert-NoCredentialValues (Get-Content $source -Raw | ConvertFrom-Json -AsHashtable)
    }
    if ([IO.File]::ReadAllText($source) -match '-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----') {
        throw "Private-key material is not allowed in build input: $relative"
    }
    $target = Join-Path $destination $relative
    [void][IO.Directory]::CreateDirectory((Split-Path $target -Parent))
    Copy-Item -LiteralPath $source -Destination $target
    $hash = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($hash -ne (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()) {
        throw "Build source changed during staging: $relative"
    }
    $records += [pscustomobject]@{ path = $relative; sha256 = $hash }
}
$manifest = [pscustomobject]@{ version = 1; source = 'local-working-tree'; productionEligible = $false;
    createdAtUtc = [DateTime]::UtcNow.ToString('o'); files = $records }
$manifest | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $destination 'source-manifest.json') -Encoding utf8NoBOM
Write-Output $destination