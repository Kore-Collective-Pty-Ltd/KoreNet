# KoreNet System Status Verification Script
# Comprehensive check of all KoreNet v7.7.7 components
# Including ledger watcher, SuperAdmin auth, and banking systems

param(
    [Parameter(Mandatory=$false)]
    [switch]$Detailed,
    
    [Parameter(Mandatory=$false)]
    [switch]$CheckAuth,
    
    [Parameter(Mandatory=$false)]
    [switch]$CheckBanking,
    
    [Parameter(Mandatory=$false)]
    [switch]$ExportReport
)

function Write-Status {
    param([string]$Message, [string]$Color = "White")
    Write-Host "🔍 $Message" -ForegroundColor $Color
}

function Write-Success {
    param([string]$Message)
    Write-Host "✅ $Message" -ForegroundColor Green
}

function Write-Warning {
    param([string]$Message)
    Write-Host "⚠️  $Message" -ForegroundColor Yellow
}

function Write-Error {
    param([string]$Message)
    Write-Host "❌ $Message" -ForegroundColor Red
}

function Get-PodStatus {
    param([string]$Namespace, [string]$AppLabel)
    
    try {
        $pods = kubectl get pods -n $Namespace -l app=$AppLabel --no-headers 2>$null
        if ($pods) {
            $runningPods = ($pods | Where-Object { $_ -match "Running" }).Count
            $totalPods = ($pods | Measure-Object).Count
            return @{
                Running = $runningPods
                Total = $totalPods
                Status = if ($runningPods -eq $totalPods -and $totalPods -gt 0) { "Healthy" } elseif ($runningPods -gt 0) { "Partial" } else { "Down" }
                Pods = $pods
            }
        } else {
            return @{
                Running = 0
                Total = 0
                Status = "Not Found"
                Pods = $null
            }
        }
    } catch {
        return @{
            Running = 0
            Total = 0
            Status = "Error"
            Pods = $null
        }
    }
}

$report = @{
    Timestamp = Get-Date
    SystemVersion = "v7.7.7"
    Components = @{}
    Authentication = @{}
    Banking = @{}
    URLs = @{}
    Summary = @{}
}

Write-Status "KoreNet v7.7.7 System Status Check" "Magenta"
Write-Status "Timestamp: $(Get-Date)" "Cyan"

# Check Core Components
Write-Status "`n📊 Core System Components:" "Blue"

# Ledger Watcher
$ledgerWatcher = Get-PodStatus -Namespace "korenet-ledger-watcher" -AppLabel "ledger-watcher"
$report.Components["LedgerWatcher"] = $ledgerWatcher

switch ($ledgerWatcher.Status) {
    "Healthy" { Write-Success "Ledger Watcher: $($ledgerWatcher.Running)/$($ledgerWatcher.Total) pods running" }
    "Partial" { Write-Warning "Ledger Watcher: $($ledgerWatcher.Running)/$($ledgerWatcher.Total) pods running" }
    "Down" { Write-Error "Ledger Watcher: All pods down" }
    "Not Found" { Write-Warning "Ledger Watcher: Not deployed" }
    "Error" { Write-Error "Ledger Watcher: Check failed" }
}

# Production Services
$production = Get-PodStatus -Namespace "korenet-production" -AppLabel "korenet-api"
$report.Components["Production"] = $production

switch ($production.Status) {
    "Healthy" { Write-Success "Production API: $($production.Running)/$($production.Total) pods running" }
    "Partial" { Write-Warning "Production API: $($production.Running)/$($production.Total) pods running" }
    "Down" { Write-Error "Production API: All pods down" }
    "Not Found" { Write-Warning "Production API: Not deployed" }
    "Error" { Write-Error "Production API: Check failed" }
}

# GlobalMesh
$globalMesh = Get-PodStatus -Namespace "korenet" -AppLabel "globalmesh"
$report.Components["GlobalMesh"] = $globalMesh

switch ($globalMesh.Status) {
    "Healthy" { Write-Success "GlobalMesh: $($globalMesh.Running)/$($globalMesh.Total) pods running" }
    "Partial" { Write-Warning "GlobalMesh: $($globalMesh.Running)/$($globalMesh.Total) pods running" }
    "Down" { Write-Error "GlobalMesh: All pods down" }
    "Not Found" { Write-Warning "GlobalMesh: Not deployed" }
    "Error" { Write-Error "GlobalMesh: Check failed" }
}

# SuperAdmin Authentication
if ($CheckAuth) {
    Write-Status "`n🔐 SuperAdmin Authentication Status:" "Blue"
    
    $superAdmin = Get-PodStatus -Namespace "korenet-superadmin" -AppLabel "korenet-superadmin-dashboard"
    $report.Authentication["SuperAdmin"] = $superAdmin
    
    switch ($superAdmin.Status) {
        "Healthy" { Write-Success "SuperAdmin Dashboard: $($superAdmin.Running)/$($superAdmin.Total) pods running" }
        "Partial" { Write-Warning "SuperAdmin Dashboard: $($superAdmin.Running)/$($superAdmin.Total) pods running" }
        "Down" { Write-Error "SuperAdmin Dashboard: All pods down" }
        "Not Found" { Write-Warning "SuperAdmin Dashboard: Not deployed" }
        "Error" { Write-Error "SuperAdmin Dashboard: Check failed" }
    }
    
    # Check authentication methods
    try {
        $authConfigMap = kubectl get configmap korenet-auth-config -n korenet-superadmin -o json 2>$null | ConvertFrom-Json
        if ($authConfigMap) {
            $authMethods = $authConfigMap.data."auth-methods" -split ","
            Write-Success "Available Auth Methods: $($authMethods -join ', ')"
            $report.Authentication["Methods"] = $authMethods
        } else {
            Write-Warning "Authentication configuration not found"
        }
    } catch {
        Write-Warning "Could not check authentication configuration"
    }
    
    # Check RBAC
    try {
        $clusterRole = kubectl get clusterrole korenet-superadmin-role --no-headers 2>$null
        if ($clusterRole) {
            Write-Success "SuperAdmin RBAC: Configured"
            $report.Authentication["RBAC"] = "Configured"
        } else {
            Write-Warning "SuperAdmin RBAC: Not found"
            $report.Authentication["RBAC"] = "Missing"
        }
    } catch {
        Write-Warning "Could not check RBAC configuration"
    }
}

# Banking Systems
if ($CheckBanking) {
    Write-Status "`n🏦 Banking Systems Status:" "Blue"
    
    $bankingService = Get-PodStatus -Namespace "korenet-banking" -AppLabel "banking-api"
    $report.Banking["Service"] = $bankingService
    
    switch ($bankingService.Status) {
        "Healthy" { Write-Success "Banking API: $($bankingService.Running)/$($bankingService.Total) pods running" }
        "Partial" { Write-Warning "Banking API: $($bankingService.Running)/$($bankingService.Total) pods running" }
        "Down" { Write-Error "Banking API: All pods down" }
        "Not Found" { Write-Warning "Banking API: Not deployed" }
        "Error" { Write-Error "Banking API: Check failed" }
    }
    
    # Check banking configurations
    try {
        $bankingConfigMap = kubectl get configmap korenet-banking-config -n korenet-banking -o json 2>$null | ConvertFrom-Json
        if ($bankingConfigMap) {
            $banks = $bankingConfigMap.data."supported-banks" -split ","
            Write-Success "Supported Banks: $($banks.Count) banks configured"
            $report.Banking["SupportedBanks"] = $banks.Count
        } else {
            Write-Warning "Banking configuration not found"
        }
    } catch {
        Write-Warning "Could not check banking configuration"
    }
}

# Check Services and URLs
Write-Status "`n🌐 Service URLs and Access:" "Blue"

$services = @{
    "Ledger Watcher GUI" = @{
        URL = "http://localhost:9100"
        PortForward = "kubectl port-forward -n korenet-ledger-watcher svc/ledger-watcher-gui 9100:80"
    }
    "GlobalMesh Dashboard" = @{
        URL = "http://localhost:8080"
        PortForward = "kubectl port-forward -n korenet svc/globalmesh-dashboard 8080:80"
    }
    "SuperAdmin Dashboard" = @{
        URL = "https://superadmin.korenet.cloud"
        Ingress = "kubectl get ingress -n korenet-superadmin"
    }
    "Banking Portal" = @{
        URL = "https://banking.korenet.cloud"
        Ingress = "kubectl get ingress -n korenet-banking"
    }
}

foreach ($serviceName in $services.Keys) {
    $service = $services[$serviceName]
    Write-Host "  🔗 $serviceName" -ForegroundColor Cyan
    Write-Host "     URL: $($service.URL)" -ForegroundColor White
    
    if ($service.PortForward) {
        Write-Host "     Port Forward: $($service.PortForward)" -ForegroundColor Gray
    }
    if ($service.Ingress) {
        Write-Host "     Check Ingress: $($service.Ingress)" -ForegroundColor Gray
    }
}

$report.URLs = $services

# Detailed Information
if ($Detailed) {
    Write-Status "`n📋 Detailed System Information:" "Blue"
    
    # All namespaces
    Write-Status "KoreNet Namespaces:" "Yellow"
    try {
        $namespaces = kubectl get namespaces | Where-Object { $_ -match "korenet" }
        foreach ($ns in $namespaces) {
            Write-Host "  $ns" -ForegroundColor Cyan
        }
    } catch {
        Write-Warning "Could not retrieve namespaces"
    }
    
    # All services
    Write-Status "All KoreNet Services:" "Yellow"
    try {
        $allServices = kubectl get services --all-namespaces | Where-Object { $_ -match "korenet" }
        foreach ($svc in $allServices) {
            Write-Host "  $svc" -ForegroundColor Cyan
        }
    } catch {
        Write-Warning "Could not retrieve services"
    }
    
    # Resource usage
    Write-Status "Resource Usage:" "Yellow"
    try {
        kubectl top nodes 2>$null
        kubectl top pods --all-namespaces | Where-Object { $_ -match "korenet" } 2>$null
    } catch {
        Write-Warning "Could not retrieve resource usage (metrics-server may not be available)"
    }
}

# Generate Summary
Write-Status "`n📈 System Summary:" "Blue"

$totalComponents = 0
$healthyComponents = 0
$partialComponents = 0
$downComponents = 0

foreach ($component in $report.Components.Values) {
    $totalComponents++
    switch ($component.Status) {
        "Healthy" { $healthyComponents++ }
        "Partial" { $partialComponents++ }
        "Down" { $downComponents++ }
    }
}

$report.Summary = @{
    TotalComponents = $totalComponents
    HealthyComponents = $healthyComponents
    PartialComponents = $partialComponents
    DownComponents = $downComponents
    OverallHealth = if ($healthyComponents -eq $totalComponents) { "Excellent" } 
                   elseif ($healthyComponents + $partialComponents -eq $totalComponents) { "Good" }
                   elseif ($healthyComponents -gt 0) { "Degraded" }
                   else { "Critical" }
}

Write-Host "  🎯 Overall Health: " -NoNewline -ForegroundColor White
switch ($report.Summary.OverallHealth) {
    "Excellent" { Write-Host "$($report.Summary.OverallHealth)" -ForegroundColor Green }
    "Good" { Write-Host "$($report.Summary.OverallHealth)" -ForegroundColor Yellow }
    "Degraded" { Write-Host "$($report.Summary.OverallHealth)" -ForegroundColor Orange }
    "Critical" { Write-Host "$($report.Summary.OverallHealth)" -ForegroundColor Red }
}

Write-Host "  📊 Components: $healthyComponents healthy, $partialComponents partial, $downComponents down" -ForegroundColor Cyan

# Export Report
if ($ExportReport) {
    $reportFile = "korenet-system-status-$(Get-Date -Format 'yyyyMMdd-HHmmss').json"
    $report | ConvertTo-Json -Depth 10 | Out-File -FilePath $reportFile -Encoding UTF8
    Write-Success "System status report exported to: $reportFile"
}

# Final Status
Write-Status "`n🚀 KoreNet v7.7.7 Status Check Complete!" "Green"

if ($report.Summary.OverallHealth -eq "Excellent") {
    Write-Success "🎉 All systems operational and ready for SuperAdmin access!"
} elseif ($report.Summary.OverallHealth -eq "Good") {
    Write-Success "✅ Systems mostly operational with minor issues"
} else {
    Write-Warning "⚠️  Some systems need attention - check details above"
}

Write-Host "`n🔐 SuperAdmin bryan@korenet.cloud status: " -NoNewline -ForegroundColor White
if ($CheckAuth -and $report.Authentication.SuperAdmin.Status -eq "Healthy") {
    Write-Host "READY FOR ACCESS" -ForegroundColor Green
} elseif ($CheckAuth) {
    Write-Host "AUTHENTICATION NEEDS SETUP" -ForegroundColor Yellow
} else {
    Write-Host "USE -CheckAuth TO VERIFY" -ForegroundColor Cyan
}