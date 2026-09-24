# ============================================================================
# WCF Service Auto-Fix Deployment Script
# For Legacy IIS/Windows Server WCF Services
# ============================================================================

param(
    [string]$TargetServer = "localhost",
    [string]$DeploymentPath = "C:\inetpub\wwwroot\KoreNetWCF",
    [string]$AppPoolName = "KoreNetWCFPool",
    [string]$IISAppName = "KoreNetWCF",
    [string]$ProjectPath = "",
    [string]$ConfigFile = ""
)

# Initialize logging
$LogPath = Join-Path $PSScriptRoot ("Deploy_" + (Get-Date -Format "yyyyMMdd_HHmmss") + ".json")
$DeployLog = @{
    StartTime = (Get-Date).ToString("s")
    TargetServer = $TargetServer
    DeploymentPath = $DeploymentPath
    Steps = @()
}

Write-Host "================================================" -ForegroundColor Cyan
Write-Host "WCF Service Auto-Fix Deployment" -ForegroundColor Cyan
Write-Host "Target: $TargetServer" -ForegroundColor Cyan
Write-Host "================================================" -ForegroundColor Cyan

# Step 1: Verify prerequisites
$Step1 = @{ Step = "Verify Prerequisites"; Status = ""; Details = "" }
try {
    # Check if running on Windows
    if (-not $IsWindows -and -not ($PSVersionTable.PSVersion.Major -le 5)) {
        throw "This script must run on Windows with PowerShell 5.1 or PowerShell 7+ on Windows"
    }
    
    # Check IIS installation
    if ($TargetServer -eq "localhost") {
        $IISInstalled = Get-WindowsFeature -Name Web-Server -ErrorAction SilentlyContinue
        if (-not $IISInstalled -or $IISInstalled.InstallState -ne "Installed") {
            throw "IIS is not installed on this server"
        }
    }
    
    $Step1.Status = "OK"
    $Step1.Details = "Prerequisites verified"
} catch {
    $Step1.Status = "Failed"
    $Step1.Details = $_.Exception.Message
    Write-Host "Prerequisites check failed: $($_.Exception.Message)" -ForegroundColor Red
}
$DeployLog.Steps += $Step1

# Step 2: Create deployment directory
$Step2 = @{ Step = "Create Deployment Directory"; Status = ""; Details = "" }
try {
    if ($TargetServer -eq "localhost") {
        if (-not (Test-Path $DeploymentPath)) {
            New-Item -ItemType Directory -Path $DeploymentPath -Force | Out-Null
        }
        $Step2.Status = "OK"
        $Step2.Details = "Directory created: $DeploymentPath"
    } else {
        # Remote deployment
        Invoke-Command -ComputerName $TargetServer -ScriptBlock {
            param($path)
            if (-not (Test-Path $path)) {
                New-Item -ItemType Directory -Path $path -Force | Out-Null
            }
        } -ArgumentList $DeploymentPath
        $Step2.Status = "OK"
        $Step2.Details = "Remote directory created: $DeploymentPath"
    }
} catch {
    $Step2.Status = "Failed"
    $Step2.Details = $_.Exception.Message
    Write-Host "Directory creation failed: $($_.Exception.Message)" -ForegroundColor Red
}
$DeployLog.Steps += $Step2

# Step 3: Deploy auto-fix script
$Step3 = @{ Step = "Deploy Auto-Fix Script"; Status = ""; Details = "" }
try {
    $AutoFixScriptSource = Join-Path $PSScriptRoot "..\..\..\sentinel-ecosystem\scripts\wcf-service-autofix-enhanced.ps1"
    $AutoFixScriptDest = Join-Path $DeploymentPath "wcf-service-autofix-enhanced.ps1"
    
    if (Test-Path $AutoFixScriptSource) {
        Copy-Item -Path $AutoFixScriptSource -Destination $AutoFixScriptDest -Force
        $Step3.Status = "OK"
        $Step3.Details = "Auto-fix script deployed"
    } else {
        # Create inline version if source not found
        $InlineScript = @'
# Inline WCF Auto-Fix Script
# See full documentation in sentinel-ecosystem/scripts/WCF-SERVICE-AUTOFIX-DOCUMENTATION.md

param(
    [string]$AppPath = "C:\inetpub\wwwroot\KoreNetWCF",
    [string]$AppPoolName = "KoreNetWCFPool",
    [string]$IISAppName = "KoreNetWCF"
)

Write-Host "Running WCF Auto-Fix for $IISAppName" -ForegroundColor Green

# Import WebAdministration
Import-Module WebAdministration -ErrorAction Stop

# Check and fix .svc handler mapping
$Handler = Get-WebConfigurationProperty -Filter "system.webServer/handlers/add" -PSPath "IIS:\Sites\$IISAppName" -Name "name" | Where-Object { $_ -like "*svc*" }
if (-not $Handler) {
    Write-Host "Adding .svc handler mapping..." -ForegroundColor Yellow
    Add-WebConfigurationProperty -PSPath "IIS:\Sites\$IISAppName" -Filter "system.webServer/handlers" -Name "." -Value @{
        name='svc-Integrated'
        path='*.svc'
        verb='*'
        type='System.ServiceModel.Activation.ServiceHttpHandlerFactory, System.ServiceModel.Activation, Version=4.0.0.0, Culture=neutral, PublicKeyToken=31bf3856ad364e35'
        resourceType='Unspecified'
        preCondition='integratedMode'
    }
    Write-Host "Handler mapping added" -ForegroundColor Green
}

# Restart app pool
Write-Host "Restarting app pool: $AppPoolName" -ForegroundColor Yellow
Restart-WebAppPool -Name $AppPoolName
Write-Host "App pool restarted" -ForegroundColor Green

Write-Host "Auto-fix complete!" -ForegroundColor Green
'@
        $InlineScript | Out-File -FilePath $AutoFixScriptDest -Encoding UTF8
        $Step3.Status = "OK"
        $Step3.Details = "Inline auto-fix script created"
    }
} catch {
    $Step3.Status = "Failed"
    $Step3.Details = $_.Exception.Message
}
$DeployLog.Steps += $Step3

# Step 4: Create IIS app pool
$Step4 = @{ Step = "Create IIS App Pool"; Status = ""; Details = "" }
try {
    Import-Module WebAdministration -ErrorAction Stop
    
    if (-not (Test-Path "IIS:\AppPools\$AppPoolName")) {
        New-WebAppPool -Name $AppPoolName
        Set-ItemProperty "IIS:\AppPools\$AppPoolName" -Name managedRuntimeVersion -Value "v4.0"
        Set-ItemProperty "IIS:\AppPools\$AppPoolName" -Name enable32BitAppOnWin64 -Value $false
        $Step4.Status = "Created"
        $Step4.Details = "App pool created: $AppPoolName"
    } else {
        $Step4.Status = "Exists"
        $Step4.Details = "App pool already exists: $AppPoolName"
    }
} catch {
    $Step4.Status = "Failed"
    $Step4.Details = $_.Exception.Message
}
$DeployLog.Steps += $Step4

# Step 5: Create IIS application
$Step5 = @{ Step = "Create IIS Application"; Status = ""; Details = "" }
try {
    if (-not (Test-Path "IIS:\Sites\Default Web Site\$IISAppName")) {
        New-WebApplication -Name $IISAppName -Site "Default Web Site" -PhysicalPath $DeploymentPath -ApplicationPool $AppPoolName
        $Step5.Status = "Created"
        $Step5.Details = "IIS application created: $IISAppName"
    } else {
        $Step5.Status = "Exists"
        $Step5.Details = "IIS application already exists: $IISAppName"
    }
} catch {
    $Step5.Status = "Failed"
    $Step5.Details = $_.Exception.Message
}
$DeployLog.Steps += $Step5

# Step 6: Deploy monitoring integration
$Step6 = @{ Step = "Deploy Monitoring"; Status = ""; Details = "" }
try {
    $AppInsightsKey = "90092763-b33d-4c87-afe3-93a5bbfecda2"
    $WebConfigPath = Join-Path $DeploymentPath "Web.config"
    
    $MonitoringNote = @"
Application Insights Integration:
- Instrumentation Key: $AppInsightsKey
- Connection String configured in App Service
- Auto-collection enabled for requests, dependencies, exceptions
- Custom telemetry available via TelemetryClient
"@
    
    $MonitoringNote | Out-File -FilePath (Join-Path $DeploymentPath "MONITORING.txt") -Encoding UTF8
    $Step6.Status = "OK"
    $Step6.Details = "Monitoring documentation created"
} catch {
    $Step6.Status = "Failed"
    $Step6.Details = $_.Exception.Message
}
$DeployLog.Steps += $Step6

# Step 7: Create sample WCF service
$Step7 = @{ Step = "Create Sample WCF Service"; Status = ""; Details = "" }
try {
    $SampleSvc = Join-Path $DeploymentPath "KoreOps.svc"
    if (-not (Test-Path $SampleSvc)) {
        @'
<%@ ServiceHost Language="C#" Debug="true" Service="KoreNet.WCF.KoreOps" %>
'@ | Out-File -FilePath $SampleSvc -Encoding UTF8
        
        $Step7.Status = "Created"
        $Step7.Details = "Sample service created: KoreOps.svc"
    } else {
        $Step7.Status = "Exists"
        $Step7.Details = "Service already exists"
    }
} catch {
    $Step7.Status = "Failed"
    $Step7.Details = $_.Exception.Message
}
$DeployLog.Steps += $Step7

# Finalize log
$DeployLog.EndTime = (Get-Date).ToString("s")
$DeployLog | ConvertTo-Json -Depth 10 | Out-File -FilePath $LogPath -Encoding UTF8

Write-Host "`n================================================" -ForegroundColor Cyan
Write-Host "Deployment Complete!" -ForegroundColor Green
Write-Host "Log saved to: $LogPath" -ForegroundColor Cyan
Write-Host "================================================" -ForegroundColor Cyan

# Summary
$SuccessSteps = ($DeployLog.Steps | Where-Object { $_.Status -in @("OK", "Created", "Exists") }).Count
$TotalSteps = $DeployLog.Steps.Count
Write-Host "`nSummary: $SuccessSteps/$TotalSteps steps successful" -ForegroundColor $(if($SuccessSteps -eq $TotalSteps){"Green"}else{"Yellow"})

# Next steps
Write-Host "`nNext Steps:" -ForegroundColor Cyan
Write-Host "1. Review deployment log at: $LogPath"
Write-Host "2. Run auto-fix script: $DeploymentPath\wcf-service-autofix-enhanced.ps1"
Write-Host "3. Deploy actual WCF service assemblies to: $DeploymentPath\bin"
Write-Host "4. Test service at: http://localhost/$IISAppName/KoreOps.svc"
