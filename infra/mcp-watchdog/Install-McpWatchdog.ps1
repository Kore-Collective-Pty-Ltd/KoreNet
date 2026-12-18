<#
.SYNOPSIS
    Installs the KoreNet MCP Watchdog as a Windows Scheduled Task that runs continuously.

.DESCRIPTION
    Creates a Windows Task Scheduler task that:
      - Runs at system startup and on login
      - Executes mcp-watchdog.ps1 in a hidden PowerShell window
      - Restarts automatically if it crashes (up to 3 times within 1 hour)
      - Logs to infra/mcp-watchdog/logs/

    The task runs as the current user. No elevated privileges are required for
    the watchdog itself (only the scheduled task registration requires admin).

.PARAMETER Uninstall
    Remove the scheduled task instead of installing it.

.PARAMETER DryRun
    Show what would be registered without creating the task.

.EXAMPLE
    # Install (run as Administrator once):
    .\Install-McpWatchdog.ps1

.EXAMPLE
    # Uninstall:
    .\Install-McpWatchdog.ps1 -Uninstall

.NOTES
    Requires Windows Task Scheduler. Run once as Administrator to register.
    After registration the task runs under the current user account without
    requiring further elevation.
#>

[CmdletBinding()]
param(
    [switch]$Uninstall,
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$TaskName        = "KoreNet-MCP-Watchdog"
$TaskDescription = "KoreNet MCP Server health monitor — polls HTTP MCP servers (korenet-mcp, eventbus-mcp, graph-mcp, runbook-mcp) and auto-restarts crashed servers. Publishes alerts to korenet-infrastructure-errors."
$ScriptPath      = Join-Path $PSScriptRoot "mcp-watchdog.ps1"
$SupervisorPath  = Join-Path $PSScriptRoot "mcp-watchdog-supervisor.ps1"
$ConfigPath      = Join-Path $PSScriptRoot "mcp-servers.json"
$LogDir          = Join-Path $PSScriptRoot "logs"

# Ensure log directory exists
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

if ($Uninstall) {
    Write-Host "Removing scheduled task '$TaskName'..." -ForegroundColor Yellow
    if (-not $DryRun) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
        Remove-ItemProperty -Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run" -Name $TaskName -ErrorAction SilentlyContinue
        Write-Host "Autostart registration removed" -ForegroundColor Green
    }
    else {
        Write-Host "[DryRun] Would remove task: $TaskName" -ForegroundColor DarkGray
    }
    return
}

Write-Host ""
Write-Host "Installing KoreNet MCP Watchdog as Scheduled Task" -ForegroundColor Cyan
Write-Host "  Task name : $TaskName"
Write-Host "  Script    : $ScriptPath"
Write-Host "  Config    : $ConfigPath"
Write-Host "  Logs      : $LogDir"
Write-Host ""

if (-not (Test-Path $ScriptPath)) {
    Write-Error "Watchdog script not found: $ScriptPath"
    exit 1
}

if (-not (Test-Path $ConfigPath)) {
    Write-Error "Config not found: $ConfigPath"
    exit 1
}

# Build the PowerShell command line
$psArgs = "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass " +
          "-File `"$ScriptPath`" -ConfigPath `"$ConfigPath`""

# Action: run powershell.exe with the watchdog script
$action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument $psArgs `
    -WorkingDirectory (Split-Path $ScriptPath -Parent)

# Triggers: at startup + at log-on of current user
$triggerStartup = New-ScheduledTaskTrigger -AtStartup
$triggerLogon   = New-ScheduledTaskTrigger -AtLogOn

# Settings: restart on failure, run indefinitely, stop if on battery disabled
$settings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit (New-TimeSpan -Days 0) `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Hours 1) `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew

# Principal for the preferred machine-startup task.
$principal = New-ScheduledTaskPrincipal `
    -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) `
    -LogonType Interactive `
    -RunLevel Highest

$taskDef = New-ScheduledTask `
    -Action $action `
    -Trigger @($triggerStartup, $triggerLogon) `
    -Settings $settings `
    -Principal $principal `
    -Description $TaskDescription

if ($DryRun) {
    Write-Host "[DryRun] Would register scheduled task:" -ForegroundColor DarkGray
    Write-Host ($taskDef | ConvertTo-Json -Depth 5)
    return
}

# Register or update the preferred machine-startup task. Standard users cannot
# register an AtStartup/Highest task, so fall back to a per-user AtLogOn task
# with Limited privileges. Both definitions retain Task Scheduler crash restart.
try {
    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($existing) {
        Write-Host "Task '$TaskName' already exists — updating..." -ForegroundColor Yellow
        Set-ScheduledTask -TaskName $TaskName -Action $action -Trigger @($triggerStartup, $triggerLogon) -Settings $settings -ErrorAction Stop | Out-Null
        Write-Host "Task updated: $TaskName" -ForegroundColor Green
    }
    else {
        Register-ScheduledTask -TaskName $TaskName -InputObject $taskDef -ErrorAction Stop | Out-Null
        Write-Host "Task registered: $TaskName" -ForegroundColor Green
    }
}
catch {
    if ($_.Exception.Message -notmatch '(?i)access is denied|unauthorized') {
        throw
    }
    Write-Host "Machine-startup registration requires elevation; installing per-user logon task." -ForegroundColor Yellow
    $userPrincipal = New-ScheduledTaskPrincipal `
        -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) `
        -LogonType Interactive `
        -RunLevel Limited
    $userTask = New-ScheduledTask `
        -Action $action `
        -Trigger $triggerLogon `
        -Settings $settings `
        -Principal $userPrincipal `
        -Description $TaskDescription
    try {
        Register-ScheduledTask -TaskName $TaskName -InputObject $userTask -Force -ErrorAction Stop | Out-Null
        Write-Host "Per-user task registered: $TaskName" -ForegroundColor Green
    }
    catch {
        if ($_.Exception.Message -notmatch '(?i)access is denied|unauthorized') {
            throw
        }
        $runKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
        $runCommand = "powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$SupervisorPath`""
        if (-not (Test-Path $runKey)) {
            New-Item -Path $runKey -Force -ErrorAction Stop | Out-Null
        }
        New-ItemProperty -Path $runKey -Name $TaskName -Value $runCommand -PropertyType String -Force -ErrorAction Stop | Out-Null
        Write-Host "Task Scheduler is blocked; current-user logon autostart registered: $TaskName" -ForegroundColor Green
    }
}

Write-Host ""
Write-Host "To start immediately:" -ForegroundColor Cyan
Write-Host "  .\mcp-watchdog-supervisor.ps1" -ForegroundColor White
Write-Host ""
Write-Host "To check status:" -ForegroundColor Cyan
Write-Host "  Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run' -Name '$TaskName'" -ForegroundColor White
Write-Host ""
Write-Host "To run a manual health check (no side effects):" -ForegroundColor Cyan
Write-Host "  .\mcp-watchdog.ps1 -Once -DryRun" -ForegroundColor White
Write-Host ""
