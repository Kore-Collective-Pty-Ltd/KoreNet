# KoreNet API Connectivity Testing and Repair Tool
# PowerShell version for comprehensive endpoint testing

param(
    [switch]$Detailed,
    [switch]$FixCertificates
)

# Define all KoreNet endpoints to test
$KoreNetEndpoints = @{
    "Production API" = "https://api.korenet.cloud"
    "VIP API" = "https://api.korenet.vip" 
    "Veterinary API" = "https://api.kore.vet"
    "Azure Web App" = "https://korenet-api.azurewebsites.net"
    "Local Development" = "http://localhost:8081"
    "Azure Container App" = "https://korenet-production-api.azurecontainerapps.io"
    "Key Management" = "https://keys.korenet.cloud"
    "Authentication" = "https://auth.korenet.cloud"
    "Identity Services" = "https://ids.korenet.cloud"
    "Lick Verification" = "https://lick.korenet.cloud"
    "Open Banking" = "https://openbanking.korenet.cloud"
    "Vault Services" = "https://vault.korenet.cloud"
    "Settlement Services" = "https://settlement.korenet.cloud"
    "Bank Portal" = "https://bank.korenet.cloud"
}

$HealthPaths = @("/api/health", "/health", "/api/status", "/status", "/")

$WorkingEndpoints = @()
$FailedEndpoints = @()
$CertificateIssues = @()

Write-Host "KoreNet Connectivity Testing and Repair Tool" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Gray
Write-Host "Date: $((Get-Date).ToString('yyyy-MM-dd HH:mm:ss')) UTC" -ForegroundColor Cyan
Write-Host "Testing $($KoreNetEndpoints.Count) endpoints" -ForegroundColor Yellow
Write-Host ""

function Test-DNSResolution {
    param([string]$Hostname)
    
    try {
        $dnsResult = Resolve-DnsName -Name $Hostname -ErrorAction Stop
        $ip = $dnsResult | Where-Object {$_.Type -eq "A"} | Select-Object -First 1 -ExpandProperty IPAddress
        Write-Host "   DNS Resolution: $Hostname -> $ip" -ForegroundColor Green
        return $true
    }
    catch {
        Write-Host "   DNS Resolution Failed: $Hostname -> $($_.Exception.Message)" -ForegroundColor Red
        return $false
    }
}

function Test-PortConnectivity {
    param([string]$Hostname, [int]$Port)
    
    try {
        $tcpClient = New-Object System.Net.Sockets.TcpClient
        $connect = $tcpClient.BeginConnect($Hostname, $Port, $null, $null)
        $wait = $connect.AsyncWaitHandle.WaitOne(5000, $false)
        
        if ($wait) {
            try {
                $tcpClient.EndConnect($connect)
                Write-Host "   Port $Port Open: $Hostname`:$Port" -ForegroundColor Green
                return $true
            }
            catch {
                Write-Host "   Port $Port Connection Failed: $Hostname`:$Port" -ForegroundColor Red
                return $false
            }
            finally {
                $tcpClient.Close()
            }
        } else {
            Write-Host "   Port $Port Closed: $Hostname`:$Port (timeout)" -ForegroundColor Red
            $tcpClient.Close()
            return $false
        }
    }
    catch {
        Write-Host "   Port Test Failed: $Hostname`:$Port -> $($_.Exception.Message)" -ForegroundColor Red
        return $false
    }
}

function Test-HTTPConnectivity {
    param([string]$BaseUrl, [string[]]$Paths)
    
    foreach ($path in $Paths) {
        $url = "$BaseUrl$path"
        Write-Host "   Testing: $url" -ForegroundColor Cyan
        
        try {
            # Ignore SSL certificate errors for diagnostic purposes
            [System.Net.ServicePointManager]::ServerCertificateValidationCallback = {$true}
            [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.SecurityProtocolType]::Tls12
            
            $response = Invoke-WebRequest -Uri $url -TimeoutSec 15 -ErrorAction Stop
            $statusCode = $response.StatusCode
            
            Write-Host "   Status: $statusCode" -ForegroundColor Yellow
            
            if ($statusCode -ge 200 -and $statusCode -lt 300) {
                $preview = if ($response.Content.Length -gt 100) { $response.Content.Substring(0, 100) + "..." } else { $response.Content }
                Write-Host "   API Response: $preview" -ForegroundColor Green
                return @{Success = $true; Status = "SUCCESS"; StatusCode = $statusCode}
            }
            elseif ($statusCode -eq 404 -or $statusCode -eq 405) {
                Write-Host "   Path not found, but server responding ($statusCode)" -ForegroundColor Yellow
                continue
            }
            else {
                Write-Host "   HTTP Error: $statusCode" -ForegroundColor Red
            }
        }
        catch {
            Write-Host "   Connection Error: $($_.Exception.Message)" -ForegroundColor Red
        }
    }
    
    return @{Success = $false; Status = "ALL_PATHS_FAILED"}
}

function Test-EndpointConnectivity {
    param([string]$Name, [string]$Url)
    
    Write-Host "`nTesting: $Name ($Url)" -ForegroundColor Magenta
    
    # Parse URL
    try {
        $uri = [System.Uri]$Url
        $hostname = $uri.Host
        $port = if ($uri.Port -eq -1) { if ($uri.Scheme -eq "https") { 443 } else { 80 } } else { $uri.Port }
    }
    catch {
        Write-Host "   Invalid URL format: $Url" -ForegroundColor Red
        return @{Success = $false; Status = "INVALID_URL"}
    }
    
    # Skip localhost if not available
    if ($hostname -eq "localhost") {
        $netstat = netstat -an | Select-String ":$($uri.Port).*LISTENING"
        if (-not $netstat) {
            Write-Host "   Localhost service not running on port $($uri.Port)" -ForegroundColor Yellow
            return @{Success = $false; Status = "LOCALHOST_NOT_RUNNING"}
        }
    }
    
    # Test DNS (skip for localhost)
    if ($hostname -ne "localhost") {
        $dnsOk = Test-DNSResolution -Hostname $hostname
        if (-not $dnsOk) {
            return @{Success = $false; Status = "DNS_FAILURE"}
        }
    }
    
    # Test Port Connectivity
    $portOk = Test-PortConnectivity -Hostname $hostname -Port $port
    if (-not $portOk) {
        return @{Success = $false; Status = "PORT_CLOSED"}
    }
    
    # Test HTTP Connectivity
    $httpResult = Test-HTTPConnectivity -BaseUrl $Url -Paths $HealthPaths
    
    return $httpResult
}

# Main connectivity testing loop
foreach ($endpoint in $KoreNetEndpoints.GetEnumerator()) {
    $result = Test-EndpointConnectivity -Name $endpoint.Key -Url $endpoint.Value
    
    if ($result.Success) {
        $WorkingEndpoints += @{Name = $endpoint.Key; Url = $endpoint.Value; Status = $result.Status}
        Write-Host "   WORKING: $($endpoint.Key)" -ForegroundColor Green
    } else {
        $FailedEndpoints += @{Name = $endpoint.Key; Url = $endpoint.Value; Status = $result.Status}
        Write-Host "   FAILED: $($endpoint.Key) ($($result.Status))" -ForegroundColor Red
    }
}

# Generate summary report
Write-Host "`nCONNECTIVITY SUMMARY:" -ForegroundColor White
Write-Host "========================" -ForegroundColor Gray
Write-Host "Working Endpoints: $($WorkingEndpoints.Count)" -ForegroundColor Green
Write-Host "Failed Endpoints: $($FailedEndpoints.Count)" -ForegroundColor Red

if ($WorkingEndpoints.Count -gt 0) {
    Write-Host "`nWORKING API ENDPOINTS:" -ForegroundColor Green
    foreach ($working in $WorkingEndpoints) {
        Write-Host "   $($working.Name): $($working.Url)" -ForegroundColor Green
    }
    
    # Set primary endpoint
    $primaryEndpoint = $WorkingEndpoints[0]
    Write-Host "`nCONFIGURATION UPDATE:" -ForegroundColor Cyan
    Write-Host "`$env:KORENET_API_URL = '$($primaryEndpoint.Url)'" -ForegroundColor White
}

if ($FailedEndpoints.Count -gt 0) {
    Write-Host "`nFAILED ENDPOINTS REQUIRING FIXES:" -ForegroundColor Red
    foreach ($failed in $FailedEndpoints) {
        Write-Host "   $($failed.Name): $($failed.Url) [$($failed.Status)]" -ForegroundColor Red
        
        switch ($failed.Status) {
            "DNS_FAILURE" {
                Write-Host "      Fix: Check DNS configuration, try 8.8.8.8 or 1.1.1.1" -ForegroundColor Yellow
            }
            "PORT_CLOSED" {
                Write-Host "      Fix: Check firewall, verify service deployment" -ForegroundColor Yellow
            }
            "ALL_PATHS_FAILED" {
                Write-Host "      Fix: Service may be down, check deployment status" -ForegroundColor Yellow
            }
            "LOCALHOST_NOT_RUNNING" {
                Write-Host "      Fix: Start local development server" -ForegroundColor Yellow
            }
        }
    }
}

# Generate JSON report
$report = @{
    timestamp = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ss.fffZ")
    test_type = "KORENET_CONNECTIVITY_REPAIR"
    working_endpoints = $WorkingEndpoints
    failed_endpoints = $FailedEndpoints
    total_tested = $KoreNetEndpoints.Count
    success_rate = [math]::Round(($WorkingEndpoints.Count / $KoreNetEndpoints.Count) * 100, 2)
    status = if ($WorkingEndpoints.Count -gt 0) { "PARTIAL_SUCCESS" } else { "FAILURE" }
}

$reportFile = "korenet_connectivity_report_$((Get-Date).ToString('yyyyMMdd_HHmmss')).json"
$report | ConvertTo-Json -Depth 10 | Out-File -FilePath $reportFile -Encoding UTF8

Write-Host "`nReport saved: $reportFile" -ForegroundColor Cyan

# Exit with appropriate code
if ($WorkingEndpoints.Count -gt 0) {
    Write-Host "`nSUCCESS: Found $($WorkingEndpoints.Count) working endpoint(s)" -ForegroundColor Green
} else {
    Write-Host "`nFAILURE: No working endpoints found" -ForegroundColor Red
    Write-Host "Contact system administrator or check Azure deployments" -ForegroundColor Yellow
}