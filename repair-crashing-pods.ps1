#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Repair all crashing Kubernetes pods with parallel execution
.DESCRIPTION
    Identifies and repairs crashing pods across all namespaces
    - Parallel execution: 60 concurrent jobs
    - Iterations: 20 repeats
#>

param(
    [int]$ParallelLimit = 60,
    [int]$Iterations = 20,
    [string]$Namespace = "all",
    [switch]$DryRun
)

$ErrorActionPreference = "Continue"
$ProgressPreference = "SilentlyContinue"

Write-Host "╔════════════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║       KoreNet Pod Crash Repair Orchestrator v2.0              ║" -ForegroundColor Cyan
Write-Host "╠════════════════════════════════════════════════════════════════╣" -ForegroundColor Cyan
Write-Host "║  Parallel Jobs: $($ParallelLimit.ToString().PadRight(47))║" -ForegroundColor Cyan
Write-Host "║  Iterations: $($Iterations.ToString().PadRight(50))║" -ForegroundColor Cyan
Write-Host "║  Namespace: $($Namespace.PadRight(51))║" -ForegroundColor Cyan
Write-Host "╚════════════════════════════════════════════════════════════════╝" -ForegroundColor Cyan
Write-Host ""

function Get-CrashingPods {
    param([string]$ns)
    
    $namespaceArg = if ($ns -eq "all") { "--all-namespaces" } else { "-n $ns" }
    
    try {
        $pods = kubectl get pods $namespaceArg -o json 2>$null | ConvertFrom-Json
        
        $crashing = @()
        foreach ($pod in $pods.items) {
            $podName = $pod.metadata.name
            $podNs = $pod.metadata.namespace
            $phase = $pod.status.phase
            
            $isCrashing = $false
            
            # Check pod phase
            if ($phase -in @("Failed", "Unknown", "Pending")) {
                $isCrashing = $true
            }
            
            # Check container statuses
            foreach ($container in $pod.status.containerStatuses) {
                if ($container.state.waiting) {
                    $reason = $container.state.waiting.reason
                    if ($reason -in @("CrashLoopBackOff", "ImagePullBackOff", "ErrImagePull", "CreateContainerConfigError", "InvalidImageName")) {
                        $isCrashing = $true
                    }
                }
                if ($container.state.terminated) {
                    if ($container.state.terminated.exitCode -ne 0) {
                        $isCrashing = $true
                    }
                }
                if ($container.restartCount -gt 5) {
                    $isCrashing = $true
                }
            }
            
            if ($isCrashing) {
                $crashing += @{
                    Name = $podName
                    Namespace = $podNs
                    Phase = $phase
                    RestartCount = ($pod.status.containerStatuses | Measure-Object -Property restartCount -Sum).Sum
                }
            }
        }
        
        return $crashing
    }
    catch {
        Write-Warning "Error getting pods: $_"
        return @()
    }
}

function Repair-Pod {
    param(
        [hashtable]$Pod,
        [int]$Iteration,
        [bool]$IsDryRun
    )
    
    $podName = $Pod.Name
    $podNs = $Pod.Namespace
    $timestamp = Get-Date -Format "HH:mm:ss"
    
    try {
        Write-Host "[$timestamp] [Iter:$Iteration] [NS:$podNs] Repairing pod: $podName (Restarts: $($Pod.RestartCount))" -ForegroundColor Yellow
        
        if ($IsDryRun) {
            Write-Host "  [DRY-RUN] Would delete pod: kubectl delete pod $podName -n $podNs --grace-period=0 --force" -ForegroundColor DarkGray
            return @{ Success = $true; Pod = $podName; Namespace = $podNs; Action = "DRY-RUN" }
        }
        
        # Delete pod to trigger recreation by deployment/statefulset
        $result = kubectl delete pod $podName -n $podNs --grace-period=0 --force 2>&1
        
        if ($LASTEXITCODE -eq 0) {
            Write-Host "  ✓ Successfully deleted pod $podName" -ForegroundColor Green
            
            # Wait for pod to be recreated
            Start-Sleep -Seconds 2
            
            # Check if pod is coming back healthy
            $newPod = kubectl get pod $podName -n $podNs -o json 2>$null | ConvertFrom-Json
            
            return @{
                Success = $true
                Pod = $podName
                Namespace = $podNs
                Action = "DELETED"
                NewPhase = $newPod.status.phase
            }
        }
        else {
            Write-Host "  ✗ Failed to delete pod: $result" -ForegroundColor Red
            return @{ Success = $false; Pod = $podName; Namespace = $podNs; Error = $result }
        }
    }
    catch {
        Write-Host "  ✗ Exception repairing pod: $_" -ForegroundColor Red
        return @{ Success = $false; Pod = $podName; Namespace = $podNs; Error = $_.Exception.Message }
    }
}

# Main execution
$totalRepaired = 0
$totalFailed = 0
$iterationStats = @()

for ($iteration = 1; $iteration -le $Iterations; $iteration++) {
    Write-Host "`n═══════════════════════════════════════════════════════════════" -ForegroundColor Magenta
    Write-Host "  ITERATION $iteration of $Iterations" -ForegroundColor Magenta
    Write-Host "═══════════════════════════════════════════════════════════════" -ForegroundColor Magenta
    
    # Discover crashing pods
    Write-Host "🔍 Scanning for crashing pods..." -ForegroundColor Cyan
    $crashingPods = Get-CrashingPods -ns $Namespace
    
    if ($crashingPods.Count -eq 0) {
        Write-Host "✓ No crashing pods found in iteration $iteration" -ForegroundColor Green
        $iterationStats += @{ Iteration = $iteration; Found = 0; Repaired = 0; Failed = 0 }
        continue
    }
    
    Write-Host "Found $($crashingPods.Count) crashing pods" -ForegroundColor Yellow
    
    # Repair pods in parallel
    $jobs = @()
    $results = [System.Collections.Concurrent.ConcurrentBag[hashtable]]::new()
    
    $crashingPods | ForEach-Object -Parallel {
        $pod = $_
        $iter = $using:iteration
        $isDry = $using:DryRun.IsPresent
        $resultsRef = $using:results
        
        # Import repair function in parallel context
        $repairScript = {
            param($Pod, $Iteration, $IsDryRun)
            
            $podName = $Pod.Name
            $podNs = $Pod.Namespace
            $timestamp = Get-Date -Format "HH:mm:ss"
            
            try {
                if ($IsDryRun) {
                    return @{ Success = $true; Pod = $podName; Namespace = $podNs; Action = "DRY-RUN" }
                }
                
                $result = kubectl delete pod $podName -n $podNs --grace-period=0 --force 2>&1
                
                if ($LASTEXITCODE -eq 0) {
                    Start-Sleep -Milliseconds 500
                    return @{
                        Success = $true
                        Pod = $podName
                        Namespace = $podNs
                        Action = "DELETED"
                    }
                }
                else {
                    return @{ Success = $false; Pod = $podName; Namespace = $podNs; Error = $result }
                }
            }
            catch {
                return @{ Success = $false; Pod = $podName; Namespace = $podNs; Error = $_.Exception.Message }
            }
        }
        
        $result = & $repairScript -Pod $pod -Iteration $iter -IsDryRun $isDry
        $resultsRef.Add($result)
        
    } -ThrottleLimit $ParallelLimit
    
    # Process results
    $iterRepaired = 0
    $iterFailed = 0
    
    foreach ($result in $results) {
        if ($result.Success) {
            $iterRepaired++
            $totalRepaired++
        }
        else {
            $iterFailed++
            $totalFailed++
        }
    }
    
    $iterationStats += @{
        Iteration = $iteration
        Found = $crashingPods.Count
        Repaired = $iterRepaired
        Failed = $iterFailed
    }
    
    Write-Host "`n📊 Iteration $iteration summary: Repaired=$iterRepaired Failed=$iterFailed" -ForegroundColor Cyan
    
    # Wait between iterations
    if ($iteration -lt $Iterations) {
        Write-Host "⏳ Waiting 5 seconds before next iteration..." -ForegroundColor DarkGray
        Start-Sleep -Seconds 5
    }
}

# Final summary
Write-Host "`n`n╔════════════════════════════════════════════════════════════════╗" -ForegroundColor Green
Write-Host "║                    FINAL SUMMARY                               ║" -ForegroundColor Green
Write-Host "╠════════════════════════════════════════════════════════════════╣" -ForegroundColor Green
Write-Host "║  Total Pods Repaired: $($totalRepaired.ToString().PadRight(42))║" -ForegroundColor Green
Write-Host "║  Total Pods Failed: $($totalFailed.ToString().PadRight(44))║" -ForegroundColor Green
Write-Host "╚════════════════════════════════════════════════════════════════╝" -ForegroundColor Green

Write-Host "`n📋 Iteration Details:" -ForegroundColor Cyan
$iterationStats | ForEach-Object {
    Write-Host "  Iteration $($_.Iteration): Found=$($_.Found) Repaired=$($_.Repaired) Failed=$($_.Failed)" -ForegroundColor White
}

if ($DryRun) {
    Write-Host "`n⚠️  DRY-RUN MODE - No actual changes were made" -ForegroundColor Yellow
}

Write-Host "`n✅ Pod repair orchestration complete!" -ForegroundColor Green
