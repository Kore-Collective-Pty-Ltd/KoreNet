<#
.SYNOPSIS
    Start all KoreNet MCP HTTP servers as background Node.js processes.
.DESCRIPTION
    Dynamically reads mcp-servers.json and starts every server whose
    local .js script exists in the servers/ directory. This keeps the
    start script in sync with the watchdog config automatically.
    PID file is written to logs/mcp-servers.pids for the watchdog.
.PARAMETER KillExisting
    Restart only listeners previously started and recorded by this script.
.EXAMPLE
    .\start-mcp-servers.ps1
#>
param(
    [switch]$KillExisting
)

$startupMutex = New-Object System.Threading.Mutex($false, 'Global\KoreNetMcpStartup')
try {
    $startupLockAcquired = $startupMutex.WaitOne(0)
}
catch [System.Threading.AbandonedMutexException] {
    $startupMutex.ReleaseMutex()
    $startupMutex.Dispose()
    Write-Error 'A previous MCP startup abandoned its lock; review it before retrying.'
    exit 1
}
if (-not $startupLockAcquired) {
    $startupMutex.Dispose()
    Write-Error 'Another MCP startup is in progress; no startup was performed.'
    exit 1
}

try {
$ErrorActionPreference = 'Stop'
$NodeExe = 'C:\Program Files\nodejs\node.exe'
$ScriptDir = $PSScriptRoot
$ServersDir = Join-Path $ScriptDir 'servers'
$LogDir = Join-Path $ScriptDir 'logs'
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir '..\..')).Path
$DotEnvPath = Join-Path $RepoRoot '.env'
. (Join-Path $ScriptDir 'mcp-health.ps1')
. (Join-Path $ScriptDir 'mcp-process.ps1')

if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir -Force | Out-Null }

function Write-Log {
    param($Level, $Message, $Server='start-mcp-servers')
    $entry = @{ level=$Level; server=$Server; message=$Message; timestamp=(Get-Date -Format 'o') }
    Write-Host ($entry | ConvertTo-Json -Compress)
}

# Dynamically load server list from mcp-servers.json so the start script
# stays in sync with the watchdog config. Only servers with a local .js
# script in servers/ are started; the rest are container-only.
$McpConfigPath = Join-Path $ScriptDir 'mcp-servers.json'
if (-not (Test-Path $McpConfigPath)) {
    Write-Log 'ERROR' "mcp-servers.json not found at $McpConfigPath"
    exit 1
}
$McpConfig = Get-Content -Path $McpConfigPath -Raw | ConvertFrom-Json
$Servers = @()
foreach ($entry in $McpConfig.servers) {
    $scriptFile = "$($entry.name).js"
    $scriptFullPath = Join-Path $ServersDir $scriptFile

    # Fall back to the local .js referenced in fallbackRestartArgs when the
    # server name does not match its script file (e.g. foundry-toolkit-mcp ->
    # foundry-mcp.js). npx/container-only fallbacks have no local script and are
    # correctly skipped below.
    if (-not (Test-Path $scriptFullPath) -and
        ($entry.PSObject.Properties.Name -contains 'fallbackRestartCommand') -and
        ($entry.fallbackRestartCommand -eq 'node') -and
        $entry.fallbackRestartArgs) {
        $candidate = [string]$entry.fallbackRestartArgs[0]
        if ($candidate -match '\.js$') {
            $candidateFile = Split-Path $candidate -Leaf
            $candidateFull = Join-Path $ServersDir $candidateFile
            if (Test-Path $candidateFull) {
                $scriptFile = $candidateFile
                $scriptFullPath = $candidateFull
            }
        }
    }

    if (Test-Path $scriptFullPath) {
        $Servers += @{
            name   = $entry.name
            port   = [int]$entry.port
            script = $scriptFile
        }
    } else {
        Write-Log 'INFO' "Skipping $($entry.name) - no local script (container-only)"
    }
}
if ($Servers.Count -eq 0) {
    Write-Log 'ERROR' 'No startable servers found (no .js scripts in servers/ directory)'
    exit 1
}
Write-Log 'INFO' "Loaded $($Servers.Count) servers from mcp-servers.json"

function Load-DotEnv {
    param([string]$Path)

    if (-not (Test-Path $Path)) {
        Write-Log 'INFO' "No .env file found at $Path; continuing with current environment"
        return
    }

    $loaded = 0
    $skipped = 0

    foreach ($rawLine in Get-Content -Path $Path -Encoding UTF8) {
        $line = $rawLine.Trim()
        if ([string]::IsNullOrWhiteSpace($line) -or $line.StartsWith('#')) {
            continue
        }

        if ($line.StartsWith('export ')) {
            $line = $line.Substring(7).Trim()
        }

        $eqIndex = $line.IndexOf('=')
        if ($eqIndex -le 0) {
            continue
        }

        $key = $line.Substring(0, $eqIndex).Trim()
        $value = $line.Substring($eqIndex + 1)

        if ($value.Length -ge 2) {
            if (($value.StartsWith('"') -and $value.EndsWith('"')) -or ($value.StartsWith("'") -and $value.EndsWith("'"))) {
                $value = $value.Substring(1, $value.Length - 2)
            }
        }

        if ($key -notmatch '^[A-Za-z_][A-Za-z0-9_]*$') {
            continue
        }

        if ([string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable($key, 'Process'))) {
            [Environment]::SetEnvironmentVariable($key, $value, 'Process')
            $loaded++
        } else {
            $skipped++
        }
    }

    Write-Log 'INFO' "Loaded .env variables (loaded=$loaded, skipped=$skipped)"
}

function Is-UnsetLike {
    param([string]$Value)
    if ([string]::IsNullOrWhiteSpace($Value)) { return $true }
    $trimmed = $Value.Trim()
    if ($trimmed -match '^REPLACE_WITH_') { return $true }
    if ($trimmed -match '^<.+>$') { return $true }
    return $false
}

function Set-ProcessEnv-IfUnsetLike {
    param(
        [string]$Name,
        [string]$Value,
        [string]$Source
    )

    $current = [Environment]::GetEnvironmentVariable($Name, 'Process')
    if ((-not (Is-UnsetLike $Value)) -and (Is-UnsetLike $current)) {
        [Environment]::SetEnvironmentVariable($Name, $Value, 'Process')
        Write-Log 'INFO' "Set $Name from $Source"
        return $true
    }

    return $false
}
function Normalize-FoundryOpenAIEnvironment {
    $foundryEndpoint = [Environment]::GetEnvironmentVariable('AZURE_AI_FOUNDRY_ENDPOINT', 'Process')
    $foundryApiKey = [Environment]::GetEnvironmentVariable('AZURE_AI_FOUNDRY_API_KEY', 'Process')
    $openAiEndpoint = [Environment]::GetEnvironmentVariable('AZURE_OPENAI_ENDPOINT', 'Process')
    $openAiApiKey = [Environment]::GetEnvironmentVariable('AZURE_OPENAI_API_KEY', 'Process')

    if (-not (Is-UnsetLike $foundryEndpoint)) {
        Set-ProcessEnv-IfUnsetLike -Name 'AZURE_OPENAI_ENDPOINT' -Value $foundryEndpoint -Source 'AZURE_AI_FOUNDRY_ENDPOINT' | Out-Null
    }
    if (-not (Is-UnsetLike $openAiEndpoint)) {
        Set-ProcessEnv-IfUnsetLike -Name 'AZURE_AI_FOUNDRY_ENDPOINT' -Value $openAiEndpoint -Source 'AZURE_OPENAI_ENDPOINT' | Out-Null
    }

    if (-not (Is-UnsetLike $foundryApiKey)) {
        Set-ProcessEnv-IfUnsetLike -Name 'AZURE_OPENAI_API_KEY' -Value $foundryApiKey -Source 'AZURE_AI_FOUNDRY_API_KEY' | Out-Null
    }
    if (-not (Is-UnsetLike $openAiApiKey)) {
        Set-ProcessEnv-IfUnsetLike -Name 'AZURE_AI_FOUNDRY_API_KEY' -Value $openAiApiKey -Source 'AZURE_OPENAI_API_KEY' | Out-Null
    }

}
function Get-PidOnPort {
    param([int]$Port)
    $owners = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique)
    if ($owners.Count -gt 1) { throw "Port $Port has multiple listener owners; refusing startup." }
    if ($owners.Count -eq 1) { return [int]$owners[0] }
    return $null
}

function Sync-KoreNetAuthEnvironment {
    $bearerVars = @('KORENET_MCP_JWT', 'KORENET_API_TOKEN', 'KORENET_BEARER_TOKEN')
    $isJwt = { param($v) (-not (Is-UnsetLike $v)) -and ($v.Trim().Split('.').Count -eq 3) }

    $resolved = $null
    $source = $null
    foreach ($scope in @('Process', 'User')) {
        foreach ($name in $bearerVars) {
            $candidate = [Environment]::GetEnvironmentVariable($name, $scope)
            if (& $isJwt $candidate) {
                $resolved = $candidate
                $source = "env:$scope/$name"
                break
            }
        }
        if ($resolved) { break }
    }
    if (-not $resolved) {
        Write-Log 'WARN' 'No KoreNet fleet JWT available; API-calling servers will fail closed (403)'
    }
    else {
        foreach ($name in $bearerVars) {
            $current = [Environment]::GetEnvironmentVariable($name, 'Process')
            if (-not (& $isJwt $current)) {
                [Environment]::SetEnvironmentVariable($name, $resolved, 'Process')
            }
        }
        Write-Log 'INFO' "KoreNet bearer envs populated from $source"
    }

    foreach ($name in @(
        'KORENET_JWT_SECRET', 'GRAPH_TENANT_ID', 'GRAPH_CLIENT_ID', 'GRAPH_CLIENT_SECRET',
        'TEAMS_TEAM_ID', 'TEAMS_CHANNEL_ID', 'TEAMS_WEBHOOK_URL', 'KORENET_AGENT_AUTH_KEY'
    )) {
        if (Is-UnsetLike ([Environment]::GetEnvironmentVariable($name, 'Process'))) {
            $candidate = [Environment]::GetEnvironmentVariable($name, 'User')
            if (-not (Is-UnsetLike $candidate)) {
                [Environment]::SetEnvironmentVariable($name, $candidate, 'Process')
            }
        }
    }
}

Load-DotEnv -Path $DotEnvPath
Sync-KoreNetAuthEnvironment
Normalize-FoundryOpenAIEnvironment

# KoreNet API base URL for the local servers that proxy api.korenet.cloud.
# Default only - an explicit env value always wins (servers still fail closed
# when neither env nor this default applies, e.g. spawned outside this script).
foreach ($apiUrlVar in @('KORENET_API_URL', 'KORENET_API_BASE_URL')) {
    if (Is-UnsetLike ([Environment]::GetEnvironmentVariable($apiUrlVar, 'Process'))) {
        [Environment]::SetEnvironmentVariable($apiUrlVar, 'https://api.korenet.cloud', 'Process')
        Write-Log 'INFO' "Defaulted $apiUrlVar to https://api.korenet.cloud"
    }
}

$ownershipFile = Join-Path $LogDir 'mcp-servers-owned.json'
$previousOwnership = @{}
if (Test-Path -LiteralPath $ownershipFile -PathType Leaf) {
    try {
        $records = Get-Content -LiteralPath $ownershipFile -Raw | ConvertFrom-Json -ErrorAction Stop
        foreach ($property in $records.PSObject.Properties) {
            $previousOwnership[$property.Name] = $property.Value
        }
    }
    catch {
        Write-Log 'ERROR' 'MCP ownership records are unreadable; refusing startup'
        throw
    }
}
$PidMap = @{}
$ownershipMap = @{}
$startupError = $false

foreach ($srv in $Servers) {
    $existingPid = Get-PidOnPort $srv.port
    $scriptPath = Join-Path $ServersDir $srv.script
    $workDir = $ServersDir
    if (-not (Test-Path $scriptPath)) {
        Write-Log 'ERROR' "Server script not found: $scriptPath" $srv.name
        $startupError = $true
        continue
    }

    if ($existingPid) {
        $ownership = Test-McpOwnedListener -Record $previousOwnership[$srv.name] -ListenerPid $existingPid `
            -ExpectedScript $scriptPath -ExpectedExecutable $NodeExe
        if (-not $KillExisting) {
            Write-Log 'INFO' "Port $($srv.port) already listening (PID $existingPid) - skipping" $srv.name
            $PidMap[$srv.name] = $existingPid
            if ($ownership.Owned) { $ownershipMap[$srv.name] = $previousOwnership[$srv.name] }
            continue
        }
        if (-not $ownership.Owned -or (Get-PidOnPort $srv.port) -ne $existingPid) {
            Write-Log 'ERROR' "Refusing to stop unverified listener on port $($srv.port) ($($ownership.Reason))" $srv.name
            $startupError = $true
            $PidMap[$srv.name] = $existingPid
            continue
        }
        Write-Log 'WARN' "Stopping verified MCP listener PID $existingPid" $srv.name
        Stop-Process -Id $existingPid -Force -ErrorAction Stop
        Start-Sleep -Milliseconds 500
        if (Get-PidOnPort $srv.port) {
            Write-Log 'ERROR' "Port $($srv.port) remains occupied after stopping the verified listener" $srv.name
            $startupError = $true
            continue
        }
    }

    $logFile = Join-Path $LogDir "$($srv.name).log"
    Write-Log 'INFO' "Starting $($srv.name) on port $($srv.port)" $srv.name

    $proc = Start-Process -FilePath $NodeExe `
        -ArgumentList @("`"$scriptPath`"") `
        -WorkingDirectory $workDir `
        -RedirectStandardOutput $logFile `
        -RedirectStandardError "$logFile.err" `
        -NoNewWindow -PassThru

    $PidMap[$srv.name] = $proc.Id
    $ownershipMap[$srv.name] = @{
        pid = $proc.Id
        startedUtc = $proc.StartTime.ToUniversalTime().ToString("o")
        scriptPath = $scriptPath
    }
    Write-Log 'INFO' "Started PID $($proc.Id)" $srv.name
}

# Write PID file
$pidFile = Join-Path $LogDir 'mcp-servers.pids'
$PidMap | ConvertTo-Json | Set-Content -Path $pidFile -Encoding UTF8
$ownershipMap | ConvertTo-Json -Depth 4 | Set-Content -Path $ownershipFile -Encoding UTF8
Write-Log 'INFO' "PID file written to $pidFile"

Start-Sleep -Seconds 2
Write-Log 'INFO' 'Running health checks...'
$allHealthy = $true
foreach ($srv in $Servers) {
    $healthOk = $false
    $uri = "http://127.0.0.1:$($srv.port)/health"
    for ($attempt = 1; $attempt -le 5 -and -not $healthOk; $attempt++) {
        $result = Test-McpHealth -Name $srv.name -HealthUrl $uri -McpUrl '' -TimeoutSeconds 5
        if ($result.Healthy) {
            Write-Log 'INFO' "Health OK (attempt $attempt)" $srv.name
            $healthOk = $true
        }
        else {
            Write-Log 'WARN' "Health not ready (attempt $attempt, reason $($result.Reason), HTTP $($result.StatusCode))" $srv.name
        }
        if (-not $healthOk) { Start-Sleep -Seconds 2 }
    }
    if (-not $healthOk) {
        Write-Log 'WARN' "Health check failed after retries - see infra/mcp-watchdog/logs/$($srv.name).log" $srv.name
        $allHealthy = $false
    }
}

if ($allHealthy -and -not $startupError) {
    Write-Log 'INFO' "All $($Servers.Count) KoreNet MCP servers started and healthy"
    exit 0
} else {
    Write-Log 'ERROR' 'Some servers could not be started or verified - check watchdog logs'
    exit 1
}
}
finally {
    $startupMutex.ReleaseMutex()
    $startupMutex.Dispose()
}
