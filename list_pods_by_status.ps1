# List Kubernetes Pods by Status with Count
# Date: 2026-03-25

param(
    [string]$Namespace = ""
)

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Pod Status Report" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Build kubectl command
$kubectlCmd = if ($Namespace) {
    "kubectl get pods -n $Namespace"
} else {
    "kubectl get pods --all-namespaces"
}

Write-Host "Fetching pod information..." -ForegroundColor Yellow
Write-Host ""

# Get all pods
$podsOutput = Invoke-Expression "$kubectlCmd 2>&1" | Out-String

if ($podsOutput -match "Error|failed to get token") {
    Write-Host "⚠ Authentication required. Please run:" -ForegroundColor Red
    Write-Host "  az login" -ForegroundColor Yellow
    Write-Host "  az aks get-credentials --resource-group korenetprod --name akskoreneet" -ForegroundColor Yellow
    exit 1
}

# Parse and count by status
$statusCounts = @{}
$lines = $podsOutput -split "`n" | Where-Object { $_ -notmatch "^NAMESPACE|^$" }

foreach ($line in $lines) {
    # Extract status from the line (4th column for all-namespaces, 3rd for single namespace)
    $columns = $line -split '\s+' | Where-Object { $_ -ne '' }
    
    if ($Namespace) {
        $status = $columns[2]  # 3rd column for single namespace
    } else {
        $status = $columns[3]  # 4th column for all namespaces
    }
    
    if ($status -and $status -ne "STATUS") {
        if ($statusCounts.ContainsKey($status)) {
            $statusCounts[$status]++
        } else {
            $statusCounts[$status] = 1
        }
    }
}

# Display results
Write-Host "Pod Status Summary:" -ForegroundColor Cyan
Write-Host ""

$statusCounts.GetEnumerator() | 
    Sort-Object Value -Descending | 
    ForEach-Object {
        $statusColor = switch ($_.Key) {
            "Running" { "Green" }
            "Completed" { "Green" }
            "Pending" { "Yellow" }
            "ContainerCreating" { "Yellow" }
            "CrashLoopBackOff" { "Red" }
            "Error" { "Red" }
            "Failed" { "Red" }
            default { "White" }
        }
        
        $percentage = [math]::Round(($_.Value / ($statusCounts.Values | Measure-Object -Sum).Sum) * 100, 1)
        Write-Host "  $($_.Key.PadRight(25)) : " -NoNewline
        Write-Host "$($_.Value.ToString().PadLeft(4)) pods  ($percentage%)" -ForegroundColor $statusColor
    }

Write-Host ""
Write-Host "Total Pods: $(($statusCounts.Values | Measure-Object -Sum).Sum)" -ForegroundColor Cyan
Write-Host ""

# Show breakdown by namespace if all-namespaces
if (-not $Namespace) {
    Write-Host "Top 10 Namespaces by Pod Count:" -ForegroundColor Cyan
    Write-Host ""
    
    $namespaceCounts = @{}
    foreach ($line in $lines) {
        $columns = $line -split '\s+' | Where-Object { $_ -ne '' }
        $ns = $columns[0]
        
        if ($ns -and $ns -ne "NAMESPACE") {
            if ($namespaceCounts.ContainsKey($ns)) {
                $namespaceCounts[$ns]++
            } else {
                $namespaceCounts[$ns] = 1
            }
        }
    }
    
    $namespaceCounts.GetEnumerator() | 
        Sort-Object Value -Descending | 
        Select-Object -First 10 |
        ForEach-Object {
            Write-Host "  $($_.Key.PadRight(30)) : $($_.Value.ToString().PadLeft(4)) pods" -ForegroundColor Gray
        }
    
    Write-Host ""
}

Write-Host "========================================" -ForegroundColor Cyan
