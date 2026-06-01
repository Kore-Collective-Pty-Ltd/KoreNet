<#
.SYNOPSIS
    Start all 8 KoreNet MCP HTTP servers as background Node.js processes.
.DESCRIPTION
    Starts korenet-mcp (9091), eventbus-mcp (9092), graph-mcp (9093), runbook-mcp (9094),
    fabric-proxy-mcp (9101), redis-mcp (9110), devin-mcp (9111), foundry-mcp (9112).
    No npm install required - uses only Node.js built-in modules.
    PID file is written to logs/mcp-servers.pids for the watchdog.
.PARAMETER KillExisting
    Kill any process already occupying ports 9091-9094 before starting.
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

if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir -Force | Out-Null }

$Servers = @(
    @{ name='korenet-mcp';       port=9091; script='korenet-mcp.js'       },
    @{ name='eventbus-mcp';      port=9092; script='eventbus-mcp.js'      },
    @{ name='graph-mcp';         port=9093; script='graph-mcp.js'         },
    @{ name='runbook-mcp';       port=9094; script='runbook-mcp.js'       },
    @{ name='fabric-proxy-mcp';  port=9101; script='fabric-proxy-mcp.js' },
    @{ name='redis-mcp';         port=9110; script='redis-mcp.js'         },
    @{ name='devin-mcp';         port=9111; script='devin-mcp.js'         },
    @{ name='foundry-mcp';       port=9112; script='foundry-mcp.js'       }
)

function Write-Log {
    param($Level, $Message, $Server='start-mcp-servers')
    $entry = @{ level=$Level; server=$Server; message=$Message; timestamp=(Get-Date -Format 'o') }
    Write-Host ($entry | ConvertTo-Json -Compress)
}

function Get-PidOnPort {
    param([int]$Port)
    $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($conn) { return $conn.OwningProcess }
    return $null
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

# Health check after short delay
Start-Sleep -Seconds 2
Write-Log 'INFO' 'Running health checks...'
$allHealthy = $true
foreach ($srv in $Servers) {
    $healthOk = $false
    $uri = "http://127.0.0.1:$($srv.port)/health"
    $wc = New-Object System.Net.WebClient
    $wc.Headers.Add('Accept','application/json')
    $body = $wc.DownloadString($uri)
    if ($body -match '"healthy"') {
        Write-Log 'INFO' "Health OK" $srv.name
        $healthOk = $true
    }
    if (-not $healthOk) {
        Write-Log 'WARN' "Health check failed (server may still be starting)" $srv.name
        $allHealthy = $false
    }
}

if ($allHealthy) {
    Write-Log 'INFO' 'All KoreNet MCP servers started and healthy'
} else {
    Write-Log 'WARN' 'Some servers may not be ready yet - check logs in infra/mcp-watchdog/logs/'
}
