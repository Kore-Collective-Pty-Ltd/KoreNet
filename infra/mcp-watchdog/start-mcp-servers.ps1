<#
.SYNOPSIS
    Start all KoreNet MCP HTTP servers as background Node.js processes.
.DESCRIPTION
    Dynamically reads mcp-servers.json and starts every server whose
    local .js script exists in the servers/ directory. This keeps the
    start script in sync with the watchdog config automatically.
    PID file is written to logs/mcp-servers.pids for the watchdog.
.PARAMETER KillExisting
    Kill any process already occupying the server ports before starting.
.EXAMPLE
    .\start-mcp-servers.ps1 -KillExisting
#>
param(
    [switch]$KillExisting
)

$ErrorActionPreference = 'Stop'
$NodeExe = 'C:\Program Files\nodejs\node.exe'
$ScriptDir = $PSScriptRoot
$ServersDir = Join-Path $ScriptDir 'servers'
$LogDir = Join-Path $ScriptDir 'logs'
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir '..\..')).Path
$DotEnvPath = Join-Path $RepoRoot '.env'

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

function Resolve-AzExecutable {
    $azCmd = Get-Command az -ErrorAction SilentlyContinue
    if ($azCmd) { return $azCmd.Source }

    $candidates = @(
        'C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd',
        'C:\Program Files (x86)\Microsoft SDKs\Azure\CLI2\wbin\az.cmd'
    )

    foreach ($candidate in $candidates) {
        if (Test-Path $candidate) { return $candidate }
    }

    return $null
}

function Invoke-AzQuiet {
    param(
        [string]$AzPath,
        [string[]]$Arguments
    )

    if ([string]::IsNullOrWhiteSpace($AzPath)) {
        return @{ ExitCode = 1; StdOut = ''; StdErr = 'az path missing' }
    }

    $quotedArgs = @()
    foreach ($arg in $Arguments) {
        if ($null -eq $arg) { continue }
        if ($arg -match '[\s"]') {
            $escaped = $arg -replace '"', '\\"'
            $quotedArgs += '"' + $escaped + '"'
        } else {
            $quotedArgs += $arg
        }
    }

    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $AzPath
    $psi.Arguments = ($quotedArgs -join ' ')
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true

    $proc = New-Object System.Diagnostics.Process
    $proc.StartInfo = $psi
    $null = $proc.Start()
    $stdout = $proc.StandardOutput.ReadToEnd()
    $stderr = $proc.StandardError.ReadToEnd()
    $proc.WaitForExit()

    return @{
        ExitCode = $proc.ExitCode
        StdOut = ($stdout | Out-String).Trim()
        StdErr = ($stderr | Out-String).Trim()
    }
}

function Get-KeyVaultSecretValue {
    param(
        [string]$VaultName,
        [string]$SecretName
    )

    $az = Resolve-AzExecutable
    if (-not $az) { return $null }

    $result = Invoke-AzQuiet -AzPath $az -Arguments @(
        'keyvault', 'secret', 'show',
        '--vault-name', $VaultName,
        '--name', $SecretName,
        '--query', 'value',
        '-o', 'tsv',
        '--only-show-errors'
    )
    if ($result.ExitCode -ne 0) { return $null }

    $resolved = ($result.StdOut | Out-String).Trim()
    if ([string]::IsNullOrWhiteSpace($resolved) -or $resolved -eq 'null') {
        return $null
    }

    return $resolved
}

function Resolve-FirstSecretValue {
    param(
        [string]$VaultName,
        [string[]]$SecretCandidates
    )

    foreach ($secretName in $SecretCandidates) {
        $value = Get-KeyVaultSecretValue -VaultName $VaultName -SecretName $secretName
        if (-not (Is-UnsetLike $value)) {
            Write-Log 'INFO' "Resolved key vault secret: $secretName"
            return $value
        }
    }

    return $null
}

function Bootstrap-FoundryFromKoreConfigSa {
    $vaultName = [Environment]::GetEnvironmentVariable('KORENET_KEYVAULT_NAME', 'Process')
    if ([string]::IsNullOrWhiteSpace($vaultName)) { $vaultName = 'koreconfigsa' }

    $az = Resolve-AzExecutable
    if (-not $az) {
        Write-Log 'WARN' 'Azure CLI not found; skipping koreconfigsa Foundry bootstrap'
        return
    }

    $accountResult = Invoke-AzQuiet -AzPath $az -Arguments @('account', 'show', '--query', 'id', '-o', 'tsv', '--only-show-errors')
    $accountCheck = $accountResult.StdOut
    if ($accountResult.ExitCode -ne 0 -or [string]::IsNullOrWhiteSpace(($accountCheck | Out-String).Trim())) {
        Write-Log 'WARN' 'Azure CLI is not authenticated; skipping koreconfigsa Foundry bootstrap'
        return
    }

    $foundryEndpoint = Resolve-FirstSecretValue -VaultName $vaultName -SecretCandidates @(
        'AZURE-AI-FOUNDRY-ENDPOINT',
        'AZURE_AI_FOUNDRY_ENDPOINT',
        'AZURE-OPENAI-ENDPOINT',
        'AZURE_OPENAI_ENDPOINT',
        'Azure-OpenAI-Endpoint'
    )

    $foundryApiKey = Resolve-FirstSecretValue -VaultName $vaultName -SecretCandidates @(
        'AZURE-AI-FOUNDRY-API-KEY',
        'AZURE_AI_FOUNDRY_API_KEY',
        'AZURE-OPENAI-API-KEY',
        'AZURE_OPENAI_API_KEY',
        'Azure-OpenAI-ApiKey',
        'api-key'
    )

    $openAiEndpoint = Resolve-FirstSecretValue -VaultName $vaultName -SecretCandidates @(
        'AZURE-OPENAI-ENDPOINT',
        'AZURE_OPENAI_ENDPOINT',
        'Azure-OpenAI-Endpoint',
        'AZURE-AI-FOUNDRY-ENDPOINT',
        'AZURE_AI_FOUNDRY_ENDPOINT'
    )

    $openAiApiKey = Resolve-FirstSecretValue -VaultName $vaultName -SecretCandidates @(
        'AZURE-OPENAI-API-KEY',
        'AZURE_OPENAI_API_KEY',
        'Azure-OpenAI-ApiKey',
        'AZURE-AI-FOUNDRY-API-KEY',
        'AZURE_AI_FOUNDRY_API_KEY',
        'api-key'
    )

    $openAiApiVersion = Resolve-FirstSecretValue -VaultName $vaultName -SecretCandidates @(
        'AZURE-OPENAI-API-VERSION',
        'AZURE_OPENAI_API_VERSION',
        'Azure-OpenAI-ApiVersion'
    )

    $openAiDefaultDeployment = Resolve-FirstSecretValue -VaultName $vaultName -SecretCandidates @(
        'OPENAI-DEFAULT-DEPLOYMENT',
        'OPENAI_DEFAULT_DEPLOYMENT',
        'AZURE-OPENAI-DEPLOYMENT',
        'AZURE_OPENAI_DEPLOYMENT'
    )

    $foundryEndpointMode = Resolve-FirstSecretValue -VaultName $vaultName -SecretCandidates @(
        'FOUNDRY-ENDPOINT-MODE',
        'FOUNDRY_ENDPOINT_MODE',
        'AZURE-AI-FOUNDRY-MODE',
        'AZURE_AI_FOUNDRY_MODE'
    )

    $projectApiVersion = Resolve-FirstSecretValue -VaultName $vaultName -SecretCandidates @(
        'AZURE-AI-PROJECT-API-VERSION',
        'AZURE_AI_PROJECT_API_VERSION'
    )

    Set-ProcessEnv-IfUnsetLike -Name 'AZURE_AI_FOUNDRY_ENDPOINT' -Value $foundryEndpoint -Source "keyvault:$vaultName" | Out-Null
    Set-ProcessEnv-IfUnsetLike -Name 'AZURE_AI_FOUNDRY_API_KEY' -Value $foundryApiKey -Source "keyvault:$vaultName" | Out-Null
    Set-ProcessEnv-IfUnsetLike -Name 'AZURE_OPENAI_ENDPOINT' -Value $openAiEndpoint -Source "keyvault:$vaultName" | Out-Null
    Set-ProcessEnv-IfUnsetLike -Name 'AZURE_OPENAI_API_KEY' -Value $openAiApiKey -Source "keyvault:$vaultName" | Out-Null

    if (-not (Is-UnsetLike $openAiApiVersion)) {
        [Environment]::SetEnvironmentVariable('AZURE_OPENAI_API_VERSION', $openAiApiVersion, 'Process')
        Write-Log 'INFO' "Set AZURE_OPENAI_API_VERSION from keyvault:$vaultName (override)"
    }

    if (-not (Is-UnsetLike $openAiDefaultDeployment)) {
        [Environment]::SetEnvironmentVariable('OPENAI_DEFAULT_DEPLOYMENT', $openAiDefaultDeployment, 'Process')
        Write-Log 'INFO' "Set OPENAI_DEFAULT_DEPLOYMENT from keyvault:$vaultName (override)"
    }

    if (-not (Is-UnsetLike $foundryEndpointMode)) {
        [Environment]::SetEnvironmentVariable('FOUNDRY_ENDPOINT_MODE', $foundryEndpointMode, 'Process')
        Write-Log 'INFO' "Set FOUNDRY_ENDPOINT_MODE from keyvault:$vaultName (override)"
    }

    if (-not (Is-UnsetLike $projectApiVersion)) {
        [Environment]::SetEnvironmentVariable('AZURE_AI_PROJECT_API_VERSION', $projectApiVersion, 'Process')
        Write-Log 'INFO' "Set AZURE_AI_PROJECT_API_VERSION from keyvault:$vaultName (override)"
    }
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

function Resolve-KubectlExecutable {
    $candidate = 'C:\Users\BryanMaiden\.kube\kubectl.exe'
    if (Test-Path $candidate) { return $candidate }

    $kubectlCmd = Get-Command kubectl -ErrorAction SilentlyContinue
    if ($kubectlCmd) { return $kubectlCmd.Source }

    return $null
}

function Sync-FoundrySecretsToAksSecret {
    $kubectl = Resolve-KubectlExecutable
    if (-not $kubectl) {
        Write-Log 'WARN' 'kubectl not found; skipping AKS secret sync'
        return
    }

    $secretName = [Environment]::GetEnvironmentVariable('KORENET_AKS_SECRET_NAME', 'Process')
    if ([string]::IsNullOrWhiteSpace($secretName)) { $secretName = 'kore-secrets' }

    $namespace = [Environment]::GetEnvironmentVariable('KORENET_AKS_SECRET_NAMESPACE', 'Process')
    if ([string]::IsNullOrWhiteSpace($namespace)) { $namespace = 'default' }

    $context = [Environment]::GetEnvironmentVariable('KORENET_AKS_CONTEXT', 'Process')
    $contextArgs = @()
    if (-not [string]::IsNullOrWhiteSpace($context)) {
        $contextArgs = @('--context', $context)
    }

    $secretMap = [ordered]@{
        'AZURE_AI_FOUNDRY_ENDPOINT' = [Environment]::GetEnvironmentVariable('AZURE_AI_FOUNDRY_ENDPOINT', 'Process')
        'AZURE_AI_FOUNDRY_API_KEY' = [Environment]::GetEnvironmentVariable('AZURE_AI_FOUNDRY_API_KEY', 'Process')
        'AZURE_OPENAI_ENDPOINT' = [Environment]::GetEnvironmentVariable('AZURE_OPENAI_ENDPOINT', 'Process')
        'AZURE_OPENAI_API_KEY' = [Environment]::GetEnvironmentVariable('AZURE_OPENAI_API_KEY', 'Process')
        'AZURE_OPENAI_API_VERSION' = [Environment]::GetEnvironmentVariable('AZURE_OPENAI_API_VERSION', 'Process')
        'AZURE_AI_PROJECT_API_VERSION' = [Environment]::GetEnvironmentVariable('AZURE_AI_PROJECT_API_VERSION', 'Process')
        'FOUNDRY_ENDPOINT_MODE' = [Environment]::GetEnvironmentVariable('FOUNDRY_ENDPOINT_MODE', 'Process')
        'OPENAI_DEFAULT_DEPLOYMENT' = [Environment]::GetEnvironmentVariable('OPENAI_DEFAULT_DEPLOYMENT', 'Process')
    }

    $resolvedEntries = [ordered]@{}
    foreach ($key in $secretMap.Keys) {
        $value = [string]$secretMap[$key]
        if (-not (Is-UnsetLike $value)) {
            $resolvedEntries[$key] = $value
        }
    }

    if ($resolvedEntries.Count -eq 0) {
        Write-Log 'WARN' "No resolved Foundry/OpenAI values available; skipping AKS secret sync for $secretName"
        return
    }

    $secretExists = & $kubectl @contextArgs get secret $secretName -n $namespace --ignore-not-found -o name 2>$null
    $secretExists = ($secretExists | Out-String).Trim()

    if ([string]::IsNullOrWhiteSpace($secretExists)) {
        $createArgs = @('create', 'secret', 'generic', $secretName, '-n', $namespace)
        foreach ($key in $resolvedEntries.Keys) {
            $createArgs += "--from-literal=$key=$($resolvedEntries[$key])"
        }
        & $kubectl @contextArgs @createArgs 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) {
            Write-Log 'INFO' "Created AKS secret $secretName with keys: $($resolvedEntries.Keys -join ', ')"
        } else {
            Write-Log 'WARN' "Failed to create AKS secret $secretName"
        }
        return
    }

    $dataPatch = [ordered]@{}
    foreach ($key in $resolvedEntries.Keys) {
        $dataPatch[$key] = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes([string]$resolvedEntries[$key]))
    }

    $patchObject = @{ data = $dataPatch }
    $patchJson = $patchObject | ConvertTo-Json -Compress
    $tmpPatch = [System.IO.Path]::GetTempFileName()

    try {
        [System.IO.File]::WriteAllText($tmpPatch, $patchJson)
        & $kubectl @contextArgs patch secret $secretName -n $namespace --type=merge --patch-file $tmpPatch 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) {
            Write-Log 'INFO' "Patched AKS secret $secretName with keys: $($resolvedEntries.Keys -join ', ')"
        } else {
            Write-Log 'WARN' "Failed to patch AKS secret $secretName"
        }
    }
    finally {
        if (Test-Path $tmpPatch) { Remove-Item $tmpPatch -Force -ErrorAction SilentlyContinue }
    }
}

function Get-PidOnPort {
    param([int]$Port)
    $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($conn) { return $conn.OwningProcess }
    return $null
}

function Sync-KoreNetAuthEnvironment {
    # The process env is inherited from whatever launched the supervisor (logon
    # Run key, IDE parent, stale shell) and may carry an outdated or non-JWT
    # bearer (e.g. a raw HS256 signing secret, which produces 403s). Canonical
    # order: an existing real JWT in the process env wins -> User-scope env ->
    # Key Vault fleet superadmin JWT. Non-JWT values are treated as stale.
    $vaultName = [Environment]::GetEnvironmentVariable('KORENET_KEYVAULT_NAME', 'Process')
    if ([string]::IsNullOrWhiteSpace($vaultName)) { $vaultName = 'koreconfigsa' }

    $bearerVars = @('KORENET_MCP_JWT', 'KORENET_API_TOKEN', 'KORENET_BEARER_TOKEN')
    $isJwt = { param($v) (-not (Is-UnsetLike $v)) -and ($v.Trim().Split('.').Count -eq 3) }

    $resolved = $null
    $source = $null
    foreach ($n in $bearerVars) {
        $u = [Environment]::GetEnvironmentVariable($n, 'User')
        if (& $isJwt $u) { $resolved = $u; $source = "env:User/$n"; break }
    }
    if (-not $resolved) {
        $resolved = Resolve-FirstSecretValue -VaultName $vaultName -SecretCandidates @('fleet-korenet-fleet-jwt-superadmin', 'JWT-API-KEY')
        if (& $isJwt $resolved) { $source = "keyvault:$vaultName" } else { $resolved = $null }
    }
    if (-not $resolved) {
        Write-Log 'WARN' 'No KoreNet fleet JWT available; API-calling servers will fail closed (403)'
        return
    }
    foreach ($n in $bearerVars) {
        $current = [Environment]::GetEnvironmentVariable($n, 'Process')
        if (-not (& $isJwt $current) -or $current -ne $resolved) {
            [Environment]::SetEnvironmentVariable($n, $resolved, 'Process')
        }
    }
    Write-Log 'INFO' "KoreNet bearer envs synced from $source"

    # HS256 fleet signing secret for clients that mint per-request tokens.
    if (Is-UnsetLike ([Environment]::GetEnvironmentVariable('KORENET_JWT_SECRET', 'Process'))) {
        $s = [Environment]::GetEnvironmentVariable('KORENET_JWT_SECRET', 'User')
        if (Is-UnsetLike $s) { $s = Resolve-FirstSecretValue -VaultName $vaultName -SecretCandidates @('KORENET-JWT-SECRET', 'JWT-SECRET-KEY') }
        if (-not (Is-UnsetLike $s)) {
            [Environment]::SetEnvironmentVariable('KORENET_JWT_SECRET', $s, 'Process')
            Write-Log 'INFO' 'Set KORENET_JWT_SECRET'
        }
    }

    # Teams/Graph env for graph-mcp: refresh User-scope values into the process
    # env so respawned children always carry the provisioned set.
    foreach ($n in @('GRAPH_TENANT_ID','GRAPH_CLIENT_ID','GRAPH_CLIENT_SECRET','TEAMS_TEAM_ID','TEAMS_CHANNEL_ID','TEAMS_WEBHOOK_URL')) {
        if (Is-UnsetLike ([Environment]::GetEnvironmentVariable($n, 'Process'))) {
            $u = [Environment]::GetEnvironmentVariable($n, 'User')
            if (-not (Is-UnsetLike $u)) { [Environment]::SetEnvironmentVariable($n, $u, 'Process') }
        }
    }

    # M365 agent-plugin key for /api/v1/fleet/* calls (foundry.evalStatus etc).
    # Canonical source is the cluster secret korenet-agent-auth-key; fall back to
    # the User-scope env the provisioning script captured at logon.
    if (Is-UnsetLike ([Environment]::GetEnvironmentVariable('KORENET_AGENT_AUTH_KEY', 'Process'))) {
        $k = [Environment]::GetEnvironmentVariable('KORENET_AGENT_AUTH_KEY', 'User')
        if (-not (Is-UnsetLike $k)) {
            [Environment]::SetEnvironmentVariable('KORENET_AGENT_AUTH_KEY', $k, 'Process')
            Write-Log 'INFO' 'Set KORENET_AGENT_AUTH_KEY from env:User'
        }
    }
}

Load-DotEnv -Path $DotEnvPath
# Foundry/OpenAI bootstrap + optional AKS secret sync are best-effort: a missing
# Key Vault, unreachable cluster, or kubectl error must NEVER block starting the
# local MCP servers. Each step is isolated so the fleet always comes up.
$prevEap = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
foreach ($bootstrapStep in @('Sync-KoreNetAuthEnvironment', 'Bootstrap-FoundryFromKoreConfigSa', 'Normalize-FoundryOpenAIEnvironment', 'Sync-FoundrySecretsToAksSecret')) {
    try {
        & $bootstrapStep
    }
    catch {
        Write-Log 'WARN' "Bootstrap step '$bootstrapStep' failed (non-fatal): $($_.Exception.Message)"
    }
}
$ErrorActionPreference = $prevEap

# KoreNet API base URL for the local servers that proxy api.korenet.cloud.
# Default only - an explicit env value always wins (servers still fail closed
# when neither env nor this default applies, e.g. spawned outside this script).
foreach ($apiUrlVar in @('KORENET_API_URL', 'KORENET_API_BASE_URL')) {
    if (Is-UnsetLike ([Environment]::GetEnvironmentVariable($apiUrlVar, 'Process'))) {
        [Environment]::SetEnvironmentVariable($apiUrlVar, 'https://api.korenet.cloud', 'Process')
        Write-Log 'INFO' "Defaulted $apiUrlVar to https://api.korenet.cloud"
    }
}

# Kill existing if requested or if port is busy
foreach ($srv in $Servers) {
    $existingPid = Get-PidOnPort $srv.port
    if ($existingPid) {
        if ($KillExisting) {
            Write-Log 'WARN' "Port $($srv.port) occupied by PID $existingPid - killing" $srv.name
            Stop-Process -Id $existingPid -Force -ErrorAction SilentlyContinue
            Start-Sleep -Milliseconds 500
        } else {
            Write-Log 'WARN' "Port $($srv.port) already occupied by PID $existingPid - skipping $($srv.name). Use -KillExisting to restart." $srv.name
            continue
        }
    }
}

$PidMap = @{}

foreach ($srv in $Servers) {
    $existingPid = Get-PidOnPort $srv.port
    if ($existingPid -and -not $KillExisting) {
        Write-Log 'INFO' "Port $($srv.port) already listening (PID $existingPid) - skipping" $srv.name
        $PidMap[$srv.name] = $existingPid
        continue
    }

    $scriptPath = Join-Path $ServersDir $srv.script
    $workDir = $ServersDir
    if (-not (Test-Path $scriptPath)) {
        Write-Log 'ERROR' "Server script not found: $scriptPath" $srv.name
        continue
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
    Write-Log 'INFO' "Started PID $($proc.Id)" $srv.name
}

# Write PID file
$pidFile = Join-Path $LogDir 'mcp-servers.pids'
$PidMap | ConvertTo-Json | Set-Content -Path $pidFile -Encoding UTF8
Write-Log 'INFO' "PID file written to $pidFile"

# Health check after short delay. Each server is polled with retries so a
# still-starting Node process is not falsely reported down; connection errors
# are caught (never abort the run) and surfaced as structured WARN messages.
Start-Sleep -Seconds 2
Write-Log 'INFO' 'Running health checks...'
$allHealthy = $true
foreach ($srv in $Servers) {
    $healthOk = $false
    $uri = "http://127.0.0.1:$($srv.port)/health"
    for ($attempt = 1; $attempt -le 5 -and -not $healthOk; $attempt++) {
        try {
            $wc = New-Object System.Net.WebClient
            $wc.Headers.Add('Accept','application/json')
            $body = $wc.DownloadString($uri)
            if ($body -match '"healthy"') {
                Write-Log 'INFO' "Health OK (attempt $attempt)" $srv.name
                $healthOk = $true
            } else {
                Write-Log 'INFO' "Health endpoint responded but not yet healthy (attempt $attempt)" $srv.name
            }
        }
        catch {
            Write-Log 'INFO' "Not ready yet on port $($srv.port) (attempt $attempt): $($_.Exception.Message)" $srv.name
        }
        finally {
            if ($wc) { $wc.Dispose() }
        }
        if (-not $healthOk) { Start-Sleep -Seconds 2 }
    }
    if (-not $healthOk) {
        Write-Log 'WARN' "Health check failed after retries - see infra/mcp-watchdog/logs/$($srv.name).log" $srv.name
        $allHealthy = $false
    }
}

if ($allHealthy) {
    Write-Log 'INFO' "All $($Servers.Count) KoreNet MCP servers started and healthy"
} else {
    Write-Log 'WARN' 'Some servers may not be ready yet - check logs in infra/mcp-watchdog/logs/'
}
