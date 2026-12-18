#!/usr/bin/env powershell
<#
.SYNOPSIS
    KoreNet Ledger Watcher v7.7.7 - Production Validation Script
.DESCRIPTION
    Comprehensive validation script for KoreNet Ledger Watcher deployment
    Tests health, metrics, connectivity, and operational status
.AUTHOR
    KoreNet DevOps Team
.VERSION
    v7.7.7
#>

param(
    [string]$LedgerWatcherUrl = "http://localhost:9100",
    [string]$ContainerName = "ledger-watcher-v7.7.7",
    [switch]$Detailed,
    [switch]$ContinuousMonitoring
)

function Write-ColorOutput {
    param([string]$Message, [string]$Color = "White")
    # Validate color parameter to prevent invalid values
    $validColors = @("Black", "DarkBlue", "DarkGreen", "DarkCyan", "DarkRed", "DarkMagenta", "DarkYellow", "Gray", "DarkGray", "Blue", "Green", "Cyan", "Red", "Magenta", "Yellow", "White")
    if ($Color -notin $validColors) {
        $Color = "White"
    }
    Write-Host $Message -ForegroundColor $Color
}

function Test-LedgerWatcherHealth {
    Write-ColorOutput "`n🏥 Health Check" "Cyan"
    Write-ColorOutput "===============" "Cyan"
    
    try {
        $health = Invoke-RestMethod -Uri "$LedgerWatcherUrl/health" -Method GET -TimeoutSec 10
        Write-ColorOutput "✅ Service Status: $($health.status)" "Green"
        Write-ColorOutput "🆔 Instance ID: $($health.instance)" "Yellow"
        Write-ColorOutput "📊 Active Workers: $($health.activeWorkers)" "Yellow"
        Write-ColorOutput "⏳ Pending TX: $($health.pendingTx)" "Yellow"
        Write-ColorOutput "⏰ Uptime: $([math]::Round($health.uptime, 2)) seconds" "Yellow"
        return $true
    } catch {
        Write-ColorOutput "❌ Health check failed: $($_.Exception.Message)" "Red"
        return $false
    }
}

function Test-LedgerWatcherMetrics {
    Write-ColorOutput "`n📊 Metrics Check" "Cyan"
    Write-ColorOutput "=================" "Cyan"
    
    try {
        $metricsText = Invoke-RestMethod -Uri "$LedgerWatcherUrl/metrics" -Method GET -TimeoutSec 10
        $allMetrics = $metricsText -split "`n" | Where-Object { $_ -match "^[a-zA-Z]" -and $_ -notmatch "^#" }
        $korenetMetrics = $allMetrics | Where-Object { $_ -match "korenet_" }
        
        Write-ColorOutput "✅ Total metrics exposed: $($allMetrics.Count)" "Green"
        Write-ColorOutput "✅ KoreNet-specific metrics: $($korenetMetrics.Count)" "Green"
        
        # Key metrics breakdown
        $keyMetrics = @{
            "Transaction Discovery" = ($korenetMetrics | Where-Object { $_ -match "korenet_tx_discovered_total" }).Count
            "Transaction Processing" = ($korenetMetrics | Where-Object { $_ -match "korenet_tx_posted_total" }).Count
            "API Response Times" = ($korenetMetrics | Where-Object { $_ -match "korenet_api_response_time_seconds" }).Count
            "Active Workers" = ($korenetMetrics | Where-Object { $_ -match "korenet_active_workers" }).Count
            "Pending Transactions" = ($korenetMetrics | Where-Object { $_ -match "korenet_pending_tx_count" }).Count
        }
        
        foreach ($metric in $keyMetrics.GetEnumerator()) {
            $status = if ($metric.Value -gt 0) { "✅" } else { "⚠️" }
            Write-ColorOutput "$status $($metric.Key): $($metric.Value) metrics" "White"
        }
        
        return $true
    } catch {
        Write-ColorOutput "❌ Metrics check failed: $($_.Exception.Message)" "Red"
        return $false
    }
}

function Test-ContainerStatus {
    Write-ColorOutput "`n🐳 Container Status" "Cyan"
    Write-ColorOutput "==================" "Cyan"
    
    try {
        $containerInfo = docker inspect $ContainerName 2>$null | ConvertFrom-Json
        if ($containerInfo) {
            $state = $containerInfo.State
            Write-ColorOutput "✅ Container found: $ContainerName" "Green"
            Write-ColorOutput "🏃 Status: $($state.Status)" "Yellow"
            Write-ColorOutput "💚 Healthy: $($state.Health.Status)" "Yellow"
            Write-ColorOutput "🔄 Restart Count: $($state.RestartCount)" "Yellow"
            Write-ColorOutput "⏰ Started: $($state.StartedAt)" "Yellow"
            
            # Port mappings
            $ports = $containerInfo.NetworkSettings.Ports
            if ($ports.'9100/tcp') {
                $hostPort = $ports.'9100/tcp'[0].HostPort
                Write-ColorOutput "🌐 Port Mapping: 0.0.0.0:$hostPort->9100/tcp" "Yellow"
            }
            
            return $true
        } else {
            Write-ColorOutput "❌ Container '$ContainerName' not found" "Red"
            return $false
        }
    } catch {
        Write-ColorOutput "❌ Container check failed: $($_.Exception.Message)" "Red"
        return $false
    }
}

function Test-NetworkConnectivity {
    Write-ColorOutput "`n🌐 Network Connectivity" "Cyan"
    Write-ColorOutput "=======================" "Cyan"
    
    $endpoints = @{
        "KoreNet API (mapped)" = "4.236.240.87"
        "Ledger Watcher Health" = "localhost"
    }
    
    $results = @{}
    foreach ($endpoint in $endpoints.GetEnumerator()) {
        try {
            $connection = Test-NetConnection -ComputerName $endpoint.Value -Port 443 -InformationLevel Quiet -WarningAction SilentlyContinue
            if ($connection) {
                Write-ColorOutput "✅ $($endpoint.Key): Connected" "Green"
                $results[$endpoint.Key] = $true
            } else {
                Write-ColorOutput "❌ $($endpoint.Key): Failed" "Red"
                $results[$endpoint.Key] = $false
            }
        } catch {
            Write-ColorOutput "❌ $($endpoint.Key): Error - $($_.Exception.Message)" "Red"
            $results[$endpoint.Key] = $false
        }
    }
    
    return $results
}

function Test-LogsAccess {
    Write-ColorOutput "`n📝 Logs Access" "Cyan"
    Write-ColorOutput "==============" "Cyan"
    
    try {
        $recentLogs = docker logs $ContainerName --tail 10 2>$null
        if ($recentLogs) {
            Write-ColorOutput "✅ Container logs accessible" "Green"
            if ($Detailed) {
                Write-ColorOutput "`nRecent log entries:" "White"
                $recentLogs[-5..-1] | ForEach-Object { Write-ColorOutput "  $_" "Gray" }
            }
            return $true
        } else {
            Write-ColorOutput "⚠️ No recent logs found" "Yellow"
            return $false
        }
    } catch {
        Write-ColorOutput "❌ Logs access failed: $($_.Exception.Message)" "Red"
        return $false
    }
}

function Show-ValidationSummary {
    param([hashtable]$Results)
    
    Write-ColorOutput "`n📋 Validation Summary" "Cyan"
    Write-ColorOutput "=====================" "Cyan"
    
    $totalChecks = $Results.Count
    $passedChecks = ($Results.Values | Where-Object { $_ -eq $true }).Count
    $failedChecks = $totalChecks - $passedChecks
    
    Write-ColorOutput "📊 Total Checks: $totalChecks" "White"
    Write-ColorOutput "✅ Passed: $passedChecks" "Green"
    Write-ColorOutput "❌ Failed: $failedChecks" "Red"
    Write-ColorOutput "📈 Success Rate: $([math]::Round(($passedChecks/$totalChecks)*100, 1))%" "Yellow"
    
    if ($passedChecks -eq $totalChecks) {
        Write-ColorOutput "`n🚀 KoreNet Ledger Watcher v7.7.7 is FULLY OPERATIONAL!" "Green"
        Write-ColorOutput "   Ready for production workload!" "Green"
    } elseif ($passedChecks -ge ($totalChecks * 0.8)) {
        Write-ColorOutput "`n⚠️ KoreNet Ledger Watcher v7.7.7 is MOSTLY OPERATIONAL" "Yellow"
        Write-ColorOutput "   Some non-critical issues detected - review failed checks" "Yellow"
    } else {
        Write-ColorOutput "`n❌ KoreNet Ledger Watcher v7.7.7 has CRITICAL ISSUES" "Red"
        Write-ColorOutput "   Immediate attention required!" "Red"
    }
}

function Start-ContinuousMonitoring {
    Write-ColorOutput "`n🔄 Starting Continuous Monitoring..." "Cyan"
    Write-ColorOutput "Press Ctrl+C to stop" "Yellow"
    
    while ($true) {
        Clear-Host
        Write-ColorOutput "🔍 KoreNet Ledger Watcher v7.7.7 - Live Monitoring" "Cyan"
        Write-ColorOutput "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" "Gray"
        Write-ColorOutput ("=" * 60) "Cyan"
        
        Test-LedgerWatcherHealth | Out-Null
        Start-Sleep -Seconds 5
    }
}

# Main execution
Write-ColorOutput "🚀 KoreNet Ledger Watcher v7.7.7 - Production Validation" "Cyan"
Write-ColorOutput ("=" * 60) "Cyan"
Write-ColorOutput "⏰ Started: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" "Gray"

if ($ContinuousMonitoring) {
    Start-ContinuousMonitoring
    return
}

# Run all validation tests
$validationResults = @{}
$validationResults["Health Check"] = Test-LedgerWatcherHealth
$validationResults["Metrics Check"] = Test-LedgerWatcherMetrics
$validationResults["Container Status"] = Test-ContainerStatus
$networkResults = Test-NetworkConnectivity
foreach ($result in $networkResults.GetEnumerator()) {
    $validationResults["Network: $($result.Key)"] = $result.Value
}
$validationResults["Logs Access"] = Test-LogsAccess

# Show summary
Show-ValidationSummary -Results $validationResults

Write-ColorOutput "`n🏁 Validation completed at $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" "Gray"