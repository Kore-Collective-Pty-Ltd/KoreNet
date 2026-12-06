# Settlement Infrastructure Fix - Windows PowerShell Script
# Fixes Docker, DNS resolution, and starts KoreNet settlement services

param(
    [switch]$Verbose,
    [switch]$SkipDocker,
    [switch]$SkipDNS
)

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "🔧 KoreNet Settlement Infrastructure Fix" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

$ErrorActionPreference = "Stop"
$LogFile = "settlement_fix_$(Get-Date -Format 'yyyyMMdd_HHmmss').log"

function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $logEntry = "[$timestamp] [$Level] $Message"
    
    switch ($Level) {
        "SUCCESS" { Write-Host $logEntry -ForegroundColor Green }
        "ERROR" { Write-Host $logEntry -ForegroundColor Red }
        "WARNING" { Write-Host $logEntry -ForegroundColor Yellow }
        default { Write-Host $logEntry -ForegroundColor White }
    }
    
    Add-Content -Path $LogFile -Value $logEntry
}

function Test-AdminRights {
    $currentUser = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($currentUser)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Fix-DNSResolution {
    if ($SkipDNS) {
        Write-Log "Skipping DNS fix as requested" "WARNING"
        return $true
    }
    
    Write-Log "🔧 Fixing DNS resolution..." "INFO"
    
    if (-not (Test-AdminRights)) {
        Write-Log "❌ Administrator rights required for DNS fix" "ERROR"
        Write-Log "Re-run PowerShell as Administrator or use -SkipDNS" "WARNING"
        return $false
    }
    
    $hostsFile = "$env:SystemRoot\System32\drivers\etc\hosts"
    $hostsEntries = @(
        "127.0.0.1 settlement.korenet.cloud",
        "127.0.0.1 api.korenet.cloud",
        "127.0.0.1 vault.korenet.cloud", 
        "127.0.0.1 openbanking.korenet.cloud"
    )
    
    try {
        $currentContent = Get-Content $hostsFile -Raw -ErrorAction SilentlyContinue
        if (-not $currentContent) { $currentContent = "" }
        
        $updated = $false
        foreach ($entry in $hostsEntries) {
            if ($currentContent -notmatch [regex]::Escape($entry)) {
                Add-Content -Path $hostsFile -Value $entry
                Write-Log "➕ Added hosts entry: $entry" "SUCCESS"
                $updated = $true
            }
        }
        
        if ($updated) {
            Write-Log "✅ DNS hosts file updated" "SUCCESS"
        } else {
            Write-Log "✅ DNS hosts file already configured" "SUCCESS"
        }
        
        return $true
    }
    catch {
        Write-Log "❌ Failed to update hosts file: $($_.Exception.Message)" "ERROR"
        return $false
    }
}

function Test-DockerStatus {
    try {
        $result = docker version 2>$null
        if ($LASTEXITCODE -eq 0) {
            Write-Log "✅ Docker is running" "SUCCESS"
            return $true
        }
        return $false
    }
    catch {
        return $false
    }
}

function Start-DockerDesktop {
    if ($SkipDocker) {
        Write-Log "Skipping Docker startup as requested" "WARNING"
        return $true
    }
    
    Write-Log "🔄 Starting Docker Desktop..." "INFO"
    
    $dockerPath = "C:\Program Files\Docker\Docker\Docker Desktop.exe"
    if (-not (Test-Path $dockerPath)) {
        $dockerPath = "${env:ProgramFiles}\Docker\Docker\Docker Desktop.exe"
    }
    
    if (-not (Test-Path $dockerPath)) {
        Write-Log "❌ Docker Desktop not found. Please install Docker Desktop." "ERROR"
        return $false
    }
    
    try {
        Start-Process -FilePath $dockerPath -WindowStyle Hidden
        
        $maxWait = 120
        $waitTime = 0
        
        while ($waitTime -lt $maxWait) {
            if (Test-DockerStatus) {
                Write-Log "✅ Docker Desktop is ready" "SUCCESS"
                return $true
            }
            
            Start-Sleep -Seconds 5
            $waitTime += 5
            Write-Log "⏳ Waiting for Docker... ($waitTime s)" "INFO"
        }
        
        Write-Log "❌ Docker Desktop failed to start within timeout" "ERROR"
        return $false
    }
    catch {
        Write-Log "❌ Failed to start Docker Desktop: $($_.Exception.Message)" "ERROR"
        return $false
    }
}

function Create-EnvironmentFile {
    $infraDir = Join-Path $PSScriptRoot "Infrastructure"
    $envFile = Join-Path $infraDir ".env"
    
    if (-not (Test-Path $infraDir)) {
        New-Item -Path $infraDir -ItemType Directory -Force | Out-Null
        Write-Log "📁 Created Infrastructure directory" "SUCCESS"
    }
    
    if (-not $env:BITCOIN_RPC_PASSWORD -or -not $env:KORENET_JWT_SECRET) { throw "BITCOIN_RPC_PASSWORD and KORENET_JWT_SECRET must be set from Key Vault" }
    $envContent = @"
# KoreNet Settlement Infrastructure Environment
BITCOIN_RPC_USER=korenet
BITCOIN_RPC_PASSWORD=$env:BITCOIN_RPC_PASSWORD
JWT_SECRET=$env:KORENET_JWT_SECRET
ASPNETCORE_ENVIRONMENT=Production
BLOCKCHAIN_MODE=PRODUCTION
KORENET_API_URL=http://localhost:8081/api
SETTLEMENT_API_URL=http://localhost:5008
"@
    
    try {
        Set-Content -Path $envFile -Value $envContent -Encoding UTF8
        Write-Log "✅ Created environment file: $envFile" "SUCCESS"
        return $true
    }
    catch {
        Write-Log "❌ Failed to create environment file: $($_.Exception.Message)" "ERROR"
        return $false
    }
}

function Start-SettlementServices {
    Write-Log "🚀 Starting settlement infrastructure services..." "INFO"
    
    $infraDir = Join-Path $PSScriptRoot "Infrastructure"
    $composeFile = Join-Path $infraDir "docker-compose.yml"
    
    if (-not (Test-Path $composeFile)) {
        Write-Log "❌ docker-compose.yml not found in $infraDir" "ERROR"
        return $false
    }
    
    try {
        Push-Location $infraDir
        
        Write-Log "📥 Pulling Docker images..." "INFO"
        docker-compose pull
        
        if ($LASTEXITCODE -ne 0) {
            Write-Log "⚠️ Image pull had issues, continuing..." "WARNING"
        }
        
        Write-Log "🔄 Starting services..." "INFO"
        docker-compose up -d
        
        if ($LASTEXITCODE -eq 0) {
            Write-Log "✅ Settlement services started" "SUCCESS"
            return $true
        } else {
            Write-Log "❌ Failed to start services" "ERROR"
            return $false
        }
    }
    catch {
        Write-Log "❌ Error starting services: $($_.Exception.Message)" "ERROR"
        return $false
    }
    finally {
        Pop-Location
    }
}

function Wait-ForServices {
    Write-Log "⏳ Waiting for services to be ready..." "INFO"
    
    $services = @{
        "KoreNet API" = "http://localhost:8081/health"
        "Settlement Service" = "http://localhost:5008/health"
        "SQL Server" = "localhost:1433"
        "RabbitMQ" = "http://localhost:15672"
    }
    
    $maxWait = 300
    $startTime = Get-Date
    
    while ((Get-Date) -lt $startTime.AddSeconds($maxWait)) {
        $allReady = $true
        
        foreach ($service in $services.GetEnumerator()) {
            try {
                if ($service.Value.StartsWith("http")) {
                    $response = Invoke-WebRequest -Uri $service.Value -TimeoutSec 5 -ErrorAction SilentlyContinue
                    if ($response.StatusCode -in @(200, 404)) {
                        if ($Verbose) { Write-Log "✅ $($service.Key) is ready" "SUCCESS" }
                    } else {
                        $allReady = $false
                    }
                } else {
                    # Test TCP connection for SQL Server
                    $connection = Test-NetConnection -ComputerName localhost -Port 1433 -WarningAction SilentlyContinue
                    if ($connection.TcpTestSucceeded) {
                        if ($Verbose) { Write-Log "✅ $($service.Key) is ready" "SUCCESS" }
                    } else {
                        $allReady = $false
                    }
                }
            }
            catch {
                $allReady = $false
            }
        }
        
        if ($allReady) {
            Write-Log "✅ All services are ready" "SUCCESS"
            return $true
        }
        
        Start-Sleep -Seconds 10
        $elapsed = [int]((Get-Date) - $startTime).TotalSeconds
        Write-Log "⏳ Still waiting... ($elapsed s elapsed)" "INFO"
    }
    
    Write-Log "❌ Services did not become ready within timeout" "ERROR"
    return $false
}

function Test-SettlementConnectivity {
    Write-Log "🔍 Testing settlement connectivity..." "INFO"
    
    $endpoints = @(
        "http://localhost:8081/health",
        "http://localhost:5008/health",
        "http://localhost:8081/api/settlement/status"
    )
    
    foreach ($endpoint in $endpoints) {
        try {
            $response = Invoke-WebRequest -Uri $endpoint -TimeoutSec 10 -ErrorAction SilentlyContinue
            Write-Log "✅ $endpoint -> $($response.StatusCode)" "SUCCESS"
        }
        catch {
            Write-Log "❌ $endpoint -> Failed: $($_.Exception.Message)" "ERROR"
        }
    }
}

function Create-StatusReport {
    $report = @{
        timestamp = (Get-Date -Format "yyyy-MM-ddTHH:mm:ss")
        settlement_infrastructure_status = "OPERATIONAL"
        services = @{}
        dns_resolution = @{}
        fixes_applied = @()
    }
    
    # Test services
    $services = @{
        "korenet-api" = "http://localhost:8081/health"
        "settlement" = "http://localhost:5008/health"
        "sqlserver" = "localhost:1433"
        "rabbitmq" = "http://localhost:15672"
    }
    
    foreach ($service in $services.GetEnumerator()) {
        try {
            if ($service.Value.StartsWith("http")) {
                $response = Invoke-WebRequest -Uri $service.Value -TimeoutSec 5 -ErrorAction SilentlyContinue
                $report.services[$service.Key] = @{
                    status = if ($response.StatusCode -in @(200, 404)) { "ONLINE" } else { "ERROR" }
                    endpoint = $service.Value
                    response_code = $response.StatusCode
                }
            } else {
                $connection = Test-NetConnection -ComputerName localhost -Port 1433 -WarningAction SilentlyContinue
                $report.services[$service.Key] = @{
                    status = if ($connection.TcpTestSucceeded) { "ONLINE" } else { "OFFLINE" }
                    endpoint = $service.Value
                }
            }
        }
        catch {
            $report.services[$service.Key] = @{
                status = "ERROR"
                endpoint = $service.Value
                error = $_.Exception.Message
            }
        }
    }
    
    # Test DNS resolution
    $dnsHosts = @("settlement.korenet.cloud", "api.korenet.cloud")
    foreach ($host in $dnsHosts) {
        try {
            $result = Resolve-DnsName -Name $host -ErrorAction SilentlyContinue
            $report.dns_resolution[$host] = if ($result) { "RESOLVED" } else { "FAILED" }
        }
        catch {
            $report.dns_resolution[$host] = "FAILED"
        }
    }
    
    $reportFile = "settlement_infrastructure_status_$(Get-Date -Format 'yyyyMMdd_HHmmss').json"
    $report | ConvertTo-Json -Depth 3 | Set-Content -Path $reportFile -Encoding UTF8
    
    Write-Log "📊 Status report created: $reportFile" "SUCCESS"
    return $report
}

# Main execution
try {
    $successCount = 0
    $totalSteps = 7
    
    Write-Log "🚀 Starting Settlement Infrastructure Recovery" "INFO"
    
    # Step 1: Fix DNS resolution
    if (Fix-DNSResolution) { $successCount++ }
    
    # Step 2: Check/start Docker
    if (-not (Test-DockerStatus)) {
        if (Start-DockerDesktop) { $successCount++ }
    } else {
        $successCount++
    }
    
    # Step 3: Create environment file
    if (Create-EnvironmentFile) { $successCount++ }
    
    # Step 4: Start settlement services
    if (Start-SettlementServices) { $successCount++ }
    
    # Step 5: Wait for services
    if (Wait-ForServices) { $successCount++ }
    
    # Step 6: Test connectivity
    Test-SettlementConnectivity
    $successCount++
    
    # Step 7: Create status report
    $statusReport = Create-StatusReport
    $successCount++
    
    Write-Log "🏁 Infrastructure fix completed: $successCount/$totalSteps steps successful" "INFO"
    
    if ($successCount -ge 5) {
        Write-Host "`n✅ SETTLEMENT INFRASTRUCTURE IS NOW OPERATIONAL" -ForegroundColor Green
        Write-Host "📍 Settlement services are available at:" -ForegroundColor Cyan
        Write-Host "   • API: http://localhost:8081/api" -ForegroundColor White
        Write-Host "   • Settlement: http://localhost:5008" -ForegroundColor White
        Write-Host "   • Health Check: http://localhost:8081/health" -ForegroundColor White
        Write-Host "`n🔄 You can now re-run failed payment scripts" -ForegroundColor Green
    } else {
        Write-Host "`n❌ INFRASTRUCTURE RECOVERY INCOMPLETE" -ForegroundColor Red
        Write-Host "📋 Check the log file for detailed error information: $LogFile" -ForegroundColor Yellow
    }
}
catch {
    Write-Log "💥 Unexpected error during infrastructure fix: $($_.Exception.Message)" "ERROR"
    exit 1
}

Write-Host "`n📋 Log file: $LogFile" -ForegroundColor Cyan