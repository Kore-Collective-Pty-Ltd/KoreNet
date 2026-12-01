param([string]$StageRoot)

$ErrorActionPreference = 'Stop'
$repository = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$destination = if ($StageRoot) { [IO.Path]::GetFullPath($StageRoot) } else {
    Join-Path ([IO.Path]::GetTempPath()) ('teams-review-build-' + [guid]::NewGuid().ToString('N'))
}
if (Test-Path -LiteralPath $destination) { throw 'Build context destination must not already exist' }
$projects = @('Teams.Integration.Module', 'MSTeamsNotification.Module', 'KoreNet.Teams',
    'KoreNet.Common', 'KoreNet.Shared', 'KoreNet.Config', 'Common.Fabric', 'Fabric.Data',
    'RailSync.Module', 'RailSync.Contracts', 'KoreNet.Sentinel.Contracts', 'src/KoreNet.Messaging')
$paths = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
foreach ($name in @('Directory.Build.props', 'Directory.Build.targets', 'Directory.Packages.props', 'global.json')) {
    [void]$paths.Add($name)
}
[void]$paths.Add('src/KoreNet.AzureSql/Protos/korenet_data.proto')
[void]$paths.Add('Common.Fabric/ALIE/alie-spec/pep/opa/data.static.json')
foreach ($project in $projects) {
    foreach ($file in Get-ChildItem (Join-Path $repository $project) -File -Recurse) {
        $relative = [IO.Path]::GetRelativePath($repository, $file.FullName).Replace('\', '/')
        if ($relative -match '/(bin|obj|node_modules|\.git|TestResults)/') { continue }
        if ($file.Extension -in @('.cs', '.csproj', '.props', '.targets', '.proto') -or $file.Name -in @('Dockerfile', 'packages.lock.json')) {
            [void]$paths.Add($relative)
        }
    }
}
foreach ($name in @('RailSync.Module/appsettings.json', 'MSTeamsNotification.Module/appsettings.json',
    'Teams.Integration.Module/appsettings.json', 'MSTeamsNotification.Module/fleet-registry.json',
    'MSTeamsNotification.Module/foundry-assistants.json')) {
    if (Test-Path (Join-Path $repository $name)) { [void]$paths.Add($name) }
}

function Assert-NoCredentialValues($Value) {
    if ($Value -is [Collections.IDictionary]) {
        foreach ($key in $Value.Keys) {
            $child = $Value[$key]
            if ($key -match '(?i)SecretName$' -and $child -is [string] -and $child -match '^[A-Za-z0-9-]{1,127}$') {
                continue
            }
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
    $sourceHash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()
    $configuration = $null
    $externalized = @()
    if ($relative.EndsWith('.json') -and -not $relative.EndsWith('packages.lock.json')) {
        $configuration = Get-Content $source -Raw | ConvertFrom-Json -AsHashtable
        if ($relative -eq 'MSTeamsNotification.Module/appsettings.json') {
            foreach ($key in @('ConnectionString', 'ApiKey')) {
                if ($configuration.ApplicationInsights -and $configuration.ApplicationInsights.Contains($key)) {
                    $configuration.ApplicationInsights[$key] = $null
                    $externalized += "ApplicationInsights:$key"
                }
            }
        }
        Assert-NoCredentialValues $configuration
    }
    if ([IO.File]::ReadAllText($source) -match '-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----') {
        throw "Private-key material is not allowed in build input: $relative"
    }
    $target = Join-Path $destination $relative
    [void][IO.Directory]::CreateDirectory((Split-Path $target -Parent))
    if ($externalized.Count -gt 0) {
        $configuration | ConvertTo-Json -Depth 100 | Set-Content -LiteralPath $target -Encoding utf8NoBOM
    } else {
        Copy-Item -LiteralPath $source -Destination $target
    }
    $hash = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($sourceHash -ne (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()) {
        throw "Build source changed during staging: $relative"
    }
    if ($externalized.Count -eq 0 -and $hash -ne $sourceHash) { throw "Staged copy differs: $relative" }
    $records += [pscustomobject]@{ path = $relative; sha256 = $hash; sourceSha256 = $sourceHash;
        requiredExternalConfiguration = $externalized }
}
$manifest = [pscustomobject]@{ version = 1; source = 'local-working-tree'; productionEligible = $false;
    createdAtUtc = [DateTime]::UtcNow.ToString('o'); files = $records }
$manifest | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $destination 'source-manifest.json') -Encoding utf8NoBOM
Write-Output $destination
