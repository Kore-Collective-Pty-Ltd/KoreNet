<#
.SYNOPSIS
    Health check and watchdog for all KoreNet MCP servers.
.DESCRIPTION
    Checks health endpoints, restarts failed servers, logs to structured JSON.
    Designed to run as a scheduled task or continuously in the background.
.EXAMPLE
    .\health-check.ps1
    .\health-check.ps1 -Continuous -IntervalSeconds 30
#>
param(
    [switch]$Continuous,
    [int]$IntervalSeconds = 30,
    [int]$MaxRestarts = 3
)

$ErrorActionPreference = 'Continue'
$ScriptDir = $PSScriptRoot
$LogDir = Join-Path $ScriptDir 'logs'
$ConfigPath = Join-Path $ScriptDir 'agent-mcp-integration.json'
$PidFile = Join-Path $LogDir 'mcp-servers.pids'

if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir -Force | Out-Null }

$config = Get-Content $ConfigPath -Raw | ConvertFrom-Json
$restartCounts = @{}

function Write-HealthLog {
    param($Level, $Message, $Server='health-check', $Data=$null)
    $entry = @{
        timestamp = (Get-Date -Format 'o')
        level = $Level
        server = $Server
        message = $Message
    }
    if ($Data) { $entry.data = $Data }
    $json = $entry | ConvertTo-Json -Compress
    Write-Host $json
    Add-Content -Path (Join-Path $LogDir 'health-check.log') -Value $json -Encoding UTF8
}

function Test-ServerHealth {
    param([string]$Url)
    try {
        $wc = New-Object System.Net.WebClient
        $wc.Headers.Add('Accept','application/json')
        $body = $wc.DownloadString($Url)
        return $body -match '"healthy"'
    }
    catch {
        return $false
    }
}

function Get-ServerPid {
    param([string]$ServerName)
    if (-not (Test-Path $PidFile)) { return $null }
    $pids = Get-Content $PidFile -Raw | ConvertFrom-Json
    if ($pids.$ServerName) { return $pids.$ServerName }
    return $null
}

function Restart-McpServer {
    param([string]$ServerName, [int]$Port)
    
    if (-not $restartCounts.ContainsKey($ServerName)) {
        $restartCounts[$ServerName] = 0
    }
    
    if ($restartCounts[$ServerName] -ge $MaxRestarts) {
        Write-HealthLog 'ERROR' "Max restart limit reached ($MaxRestarts) - not restarting" $ServerName
        return $false
    }
    
    Write-HealthLog 'WARN' 'Attempting restart' $ServerName
    
    # Kill existing process
    $existingPid = Get-ServerPid $ServerName
    if ($existingPid) {
        Write-HealthLog 'INFO' "Killing PID $existingPid" $ServerName
        Stop-Process -Id $existingPid -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 1
    }
    
    # Restart via start-mcp-servers.ps1
    $startScript = Join-Path $ScriptDir 'start-mcp-servers.ps1'
    if (Test-Path $startScript) {
        & $startScript -KillExisting
        $restartCounts[$ServerName]++
        Write-HealthLog 'INFO' "Restarted (count: $($restartCounts[$ServerName]))" $ServerName
        return $true
    } else {
        Write-HealthLog 'ERROR' "Start script not found: $startScript" $ServerName
        return $false
    }
}

function Invoke-HealthCheck {
    Write-HealthLog 'INFO' 'Starting health check cycle'
    $allHealthy = $true
    
    foreach ($serverName in $config.mcpServers.PSObject.Properties.Name) {
        $serverConfig = $config.mcpServers.$serverName
        
        # Only check HTTP servers (not stdio)
        if (-not $serverConfig.healthEndpoint) { continue }
        
        $healthy = Test-ServerHealth $serverConfig.healthEndpoint
        
        if ($healthy) {
            Write-HealthLog 'INFO' 'Health OK' $serverName
        } else {
            Write-HealthLog 'ERROR' 'Health check failed' $serverName
            $allHealthy = $false
            
            if ($config.autostart.restartOnFailure) {
                $port = [int]($serverConfig.url -replace '.*:(\d+).*', '$1')
                Restart-McpServer $serverName $port
            }
        }
    }
    
    if ($allHealthy) {
        Write-HealthLog 'INFO' 'All MCP servers healthy'
    } else {
        Write-HealthLog 'WARN' 'Some MCP servers unhealthy'
    }
    
    return $allHealthy
}

# Main loop
Write-HealthLog 'INFO' 'MCP Health Check Watchdog started' 'health-check' @{ continuous=$Continuous; interval=$IntervalSeconds; maxRestarts=$MaxRestarts }

if ($Continuous) {
    Write-Host "Running in continuous mode (interval: $IntervalSeconds seconds, Ctrl+C to stop)" -ForegroundColor Cyan
    while ($true) {
        Invoke-HealthCheck | Out-Null
        Start-Sleep -Seconds $IntervalSeconds
    }
} else {
    $result = Invoke-HealthCheck
    exit $(if ($result) { 0 } else { 1 })
}
