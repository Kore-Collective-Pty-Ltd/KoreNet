<#
.SYNOPSIS
    Install KoreNet MCP Server Watchdog as a Windows Scheduled Task for autostart.
.DESCRIPTION
    Creates a scheduled task that:
    - Runs at system startup
    - Starts available local MCP servers without terminating existing listeners
    - Runs continuous health monitoring through the watchdog supervisor
    - Restarts failed servers automatically
    - Runs as the current user with elevated privileges
.EXAMPLE
    .\install-autostart.ps1
    .\install-autostart.ps1 -Uninstall
#>
param(
    [switch]$Uninstall
)

$ErrorActionPreference = 'Stop'
$TaskName = "KoreNet MCP Server Watchdog"
$ScriptDir = $PSScriptRoot

if ($Uninstall) {
    Write-Host "Uninstalling scheduled task: $TaskName" -ForegroundColor Yellow
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Scheduled task removed." -ForegroundColor Green
    exit 0
}

# Check if running as Administrator
$currentPrincipal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
$isAdmin = $currentPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Error "This script must be run as Administrator to create scheduled tasks."
    Write-Host "Right-click PowerShell and select 'Run as Administrator', then try again." -ForegroundColor Yellow
    exit 1
}

Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  Installing KoreNet MCP Server Watchdog" -ForegroundColor Cyan
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""

# Remove existing task if it exists
Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue

# Create trigger: at system startup
$trigger = New-ScheduledTaskTrigger -AtStartup

$supervisorScript = Join-Path $ScriptDir "mcp-watchdog-supervisor.ps1"
if (-not (Test-Path -LiteralPath $supervisorScript -PathType Leaf)) {
    throw "MCP watchdog supervisor not found: $supervisorScript"
}
$action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$supervisorScript`"" `
    -WorkingDirectory $ScriptDir

# Settings
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit (New-TimeSpan -Hours 0) `
    -MultipleInstances IgnoreNew `
    -Priority 4

# Principal: run as current user with highest privileges
$principal = New-ScheduledTaskPrincipal `
    -UserId $env:USERNAME `
    -LogonType S4U `
    -RunLevel Highest

Register-ScheduledTask `
    -TaskName $TaskName `
    -Trigger $trigger `
    -Action $action `
    -Settings $settings `
    -Principal $principal `
    -Description "Starts and monitors KoreNet MCP servers (korenet-mcp, eventbus-mcp, graph-mcp, runbook-mcp) at system startup. Automatically restarts failed servers." | Out-Null

Write-Host "Scheduled task created successfully!" -ForegroundColor Green
Write-Host ""
Write-Host "Task details:" -ForegroundColor Cyan
Write-Host "  Name:        $TaskName" -ForegroundColor Gray
Write-Host "  Trigger:     At system startup" -ForegroundColor Gray
Write-Host "  Action:      Start MCP servers + health monitoring" -ForegroundColor Gray
Write-Host "  User:        $env:USERNAME (elevated)" -ForegroundColor Gray
Write-Host ""
Write-Host "To test the task:" -ForegroundColor Yellow
Write-Host "  Start-ScheduledTask -TaskName '$TaskName'" -ForegroundColor White
Write-Host ""
Write-Host "To uninstall:" -ForegroundColor Yellow
Write-Host "  .\install-autostart.ps1 -Uninstall" -ForegroundColor White
Write-Host ""
Write-Host "================================================================" -ForegroundColor Cyan
