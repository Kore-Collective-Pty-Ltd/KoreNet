# 🔧 KoreNet API Connectivity Testing and Repair Tool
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

Write-Host "🚀 KoreNet Connectivity Testing and Repair Tool" -ForegroundColor Green
Write-Host "=" * 60 -ForegroundColor Gray
Write-Host "📅 Date: $((Get-Date).ToString('yyyy-MM-dd HH:mm:ss')) UTC" -ForegroundColor Cyan
Write-Host "🔧 Testing $($KoreNetEndpoints.Count) endpoints" -ForegroundColor Yellow
Write-Host ""

function Test-DNSResolution {
    param([string]$Hostname)
    
    try {
        $dnsResult = Resolve-DnsName -Name $Hostname -ErrorAction Stop
        $ip = $dnsResult | Where-Object {$_.Type -eq "A"} | Select-Object -First 1 -ExpandProperty IPAddress
        Write-Host "   ✅ DNS Resolution: $Hostname -> $ip" -ForegroundColor Green
        return $true
    }
    catch {
        Write-Host "   ❌ DNS Resolution Failed: $Hostname -> $($_.Exception.Message)" -ForegroundColor Red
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
            $tcpClient.EndConnect($connect)
            $tcpClient.Close()
            Write-Host "   ✅ Port $Port Open: $Hostname`:$Port" -ForegroundColor Green
            return $true
        } else {
            Write-Host "   ❌ Port $Port Closed: $Hostname`:$Port (timeout)" -ForegroundColor Red
            return $false
        }
    }
    catch {
        Write-Host "   ❌ Port Test Failed: $Hostname`:$Port -> $($_.Exception.Message)" -ForegroundColor Red
        return $false
    }
    finally {
        if ($tcpClient) { $tcpClient.Close() }
    }
}

function Test-SSLCertificate {
    param([string]$Url)
    
    try {
        $uri = [System.Uri]$Url
        $hostname = $uri.Host
        $port = if ($uri.Port -eq -1) { 443 } else { $uri.Port }
        
        # Get SSL certificate information
        $tcpClient = New-Object System.Net.Sockets.TcpClient($hostname, $port)
        $sslStream = New-Object System.Net.Security.SslStream($tcpClient.GetStream())
        $sslStream.AuthenticateAsClient($hostname)
        
        $cert = $sslStream.RemoteCertificate
        $cert2 = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2($cert)
        
        $certInfo = @{
            Subject = $cert2.Subject
            Issuer = $cert2.Issuer
            NotBefore = $cert2.NotBefore
            NotAfter = $cert2.NotAfter
            IsValid = $cert2.NotAfter -gt (Get-Date)
            Thumbprint = $cert2.Thumbprint
        }
        
        if ($certInfo.IsValid) {
            $daysUntilExpiry = [math]::Round(($certInfo.NotAfter - (Get-Date)).TotalDays)
            Write-Host "   ✅ SSL Certificate Valid: Expires in $daysUntilExpiry days" -ForegroundColor Green
        } else {
            Write-Host "   ❌ SSL Certificate EXPIRED: $($certInfo.NotAfter)" -ForegroundColor Red
            $script:CertificateIssues += @{
                Url = $Url
                Issue = "Certificate Expired"
                Details = $certInfo
            }
        }
        
        $sslStream.Close()
        $tcpClient.Close()
        
        return $certInfo.IsValid
    }
    catch {
        Write-Host "   ❌ SSL Certificate Error: $($_.Exception.Message)" -ForegroundColor Red
        $script:CertificateIssues += @{
            Url = $Url
            Issue = "SSL Connection Failed"
            Details = $_.Exception.Message
        }
        return $false
    }
}

function Test-HTTPConnectivity {
    param([string]$BaseUrl, [string[]]$Paths)
    
    foreach ($path in $Paths) {
        $url = "$BaseUrl$path"
        Write-Host "   🌐 Testing: $url" -ForegroundColor Cyan
        
        try {
            # Create web request with timeout
            $request = [System.Net.WebRequest]::Create($url)
            $request.Timeout = 15000 # 15 seconds
            $request.Method = "GET"
            $request.UserAgent = "KoreNet-Connectivity-Tool/1.0"
            
            # Ignore SSL certificate errors for diagnostic purposes
            [System.Net.ServicePointManager]::ServerCertificateValidationCallback = {$true}
            [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.SecurityProtocolType]::Tls12 -bor [System.Net.SecurityProtocolType]::Tls13
            
            $response = $request.GetResponse()
            $statusCode = [int]$response.StatusCode
            
            Write-Host "   📡 Status: $statusCode" -ForegroundColor Yellow
            
            if ($statusCode -ge 200 -and $statusCode -lt 300) {
                # Read response content
                $stream = $response.GetResponseStream()
                $reader = New-Object System.IO.StreamReader($stream)
                $content = $reader.ReadToEnd()
                $reader.Close()
                $stream.Close()
                
                if ($content.Length -gt 0) {
                    $preview = if ($content.Length -gt 100) { $content.Substring(0, 100) + "..." } else { $content }
                    Write-Host "   ✅ API Response: $preview" -ForegroundColor Green
                }
                
                $response.Close()
                return @{Success = $true; Status = "SUCCESS"; StatusCode = $statusCode}
            }
            elseif ($statusCode -eq 404 -or $statusCode -eq 405) {
                Write-Host "   ⚠️  Path not found, but server responding ($statusCode)" -ForegroundColor Yellow
                $response.Close()
                continue
            }
            else {
                Write-Host "   ❌ HTTP Error: $statusCode" -ForegroundColor Red
                $response.Close()
            }
        }
        catch [System.Net.WebException] {
            $webEx = $_.Exception
            if ($webEx.Response) {
                $statusCode = [int]$webEx.Response.StatusCode
                Write-Host "   ❌ HTTP Error: $statusCode - $($webEx.Message)" -ForegroundColor Red
            } else {
                Write-Host "   🔌 Connection Error: $($webEx.Message)" -ForegroundColor Red
            }
        }
        catch [System.Exception] {
            Write-Host "   💥 Unexpected Error: $($_.Exception.Message)" -ForegroundColor Red
        }
    }
    
    return @{Success = $false; Status = "ALL_PATHS_FAILED"}
}

function Test-EndpointConnectivity {
    param([string]$Name, [string]$Url)
    
    Write-Host "`n🔍 Testing: $Name ($Url)" -ForegroundColor Magenta
    
    # Parse URL
    try {
        $uri = [System.Uri]$Url
        $hostname = $uri.Host
        $port = if ($uri.Port -eq -1) { if ($uri.Scheme -eq "https") { 443 } else { 80 } } else { $uri.Port }
        $isHttps = $uri.Scheme -eq "https"
    }
    catch {
        Write-Host "   ❌ Invalid URL format: $Url" -ForegroundColor Red
        return @{Success = $false; Status = "INVALID_URL"}
    }
    
    # Skip localhost if not available
    if ($hostname -eq "localhost") {
        $netstat = netstat -an | Select-String ":$($uri.Port).*LISTENING"
        if (-not $netstat) {
            Write-Host "   ⚠️  Localhost service not running on port $($uri.Port)" -ForegroundColor Yellow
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
    
    # Test SSL Certificate (for HTTPS only)
    if ($isHttps) {
        $sslOk = Test-SSLCertificate -Url $Url
        if (-not $sslOk -and $Detailed) {
            Write-Host "   ⚠️  SSL certificate issues detected" -ForegroundColor Yellow
        }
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
        Write-Host "   ✅ WORKING: $($endpoint.Key)" -ForegroundColor Green
    } else {
        $FailedEndpoints += @{Name = $endpoint.Key; Url = $endpoint.Value; Status = $result.Status}
        Write-Host "   ❌ FAILED: $($endpoint.Key) ($($result.Status))" -ForegroundColor Red
    }
}

# Generate summary report
Write-Host "`n📊 CONNECTIVITY SUMMARY:" -ForegroundColor White
Write-Host "=" * 40 -ForegroundColor Gray
Write-Host "✅ Working Endpoints: $($WorkingEndpoints.Count)" -ForegroundColor Green
Write-Host "❌ Failed Endpoints: $($FailedEndpoints.Count)" -ForegroundColor Red
Write-Host "🔒 Certificate Issues: $($CertificateIssues.Count)" -ForegroundColor Yellow

if ($WorkingEndpoints.Count -gt 0) {
    Write-Host "`n🎉 WORKING API ENDPOINTS:" -ForegroundColor Green
    foreach ($working in $WorkingEndpoints) {
        Write-Host "   ✅ $($working.Name): $($working.Url)" -ForegroundColor Green
    }
    
    # Set primary endpoint
    $primaryEndpoint = $WorkingEndpoints[0]
    Write-Host "`n💡 CONFIGURATION UPDATE:" -ForegroundColor Cyan
    Write-Host "`$env:KORENET_API_URL = '$($primaryEndpoint.Url)'" -ForegroundColor White
}

if ($FailedEndpoints.Count -gt 0) {
    Write-Host "`n💥 FAILED ENDPOINTS REQUIRING FIXES:" -ForegroundColor Red
    foreach ($failed in $FailedEndpoints) {
        Write-Host "   ❌ $($failed.Name): $($failed.Url) [$($failed.Status)]" -ForegroundColor Red
        
        switch ($failed.Status) {
            "DNS_FAILURE" {
                Write-Host "      🛠️  Fix: Check DNS configuration, try 8.8.8.8 or 1.1.1.1" -ForegroundColor Yellow
            }
            "PORT_CLOSED" {
                Write-Host "      🛠️  Fix: Check firewall, verify service deployment" -ForegroundColor Yellow
            }
            "ALL_PATHS_FAILED" {
                Write-Host "      🛠️  Fix: Service may be down, check deployment status" -ForegroundColor Yellow
            }
            "LOCALHOST_NOT_RUNNING" {
                Write-Host "      🛠️  Fix: Start local development server" -ForegroundColor Yellow
            }
        }
    }
}

if ($CertificateIssues.Count -gt 0) {
    Write-Host "`n🔒 SSL CERTIFICATE ISSUES:" -ForegroundColor Yellow
    foreach ($certIssue in $CertificateIssues) {
        Write-Host "   🔒 $($certIssue.Url): $($certIssue.Issue)" -ForegroundColor Yellow
    }
    
    if ($FixCertificates) {
        Write-Host "`n🔧 ATTEMPTING CERTIFICATE REPAIRS..." -ForegroundColor Cyan
        # Certificate repair logic would go here
        Write-Host "   ⚠️  Certificate repair requires Azure CLI and appropriate permissions" -ForegroundColor Yellow
    }
}

# Generate JSON report
$report = @{
    timestamp = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ss.fffZ")
    test_type = "KORENET_CONNECTIVITY_REPAIR"
    working_endpoints = $WorkingEndpoints
    failed_endpoints = $FailedEndpoints
    certificate_issues = $CertificateIssues
    total_tested = $KoreNetEndpoints.Count
    success_rate = [math]::Round(($WorkingEndpoints.Count / $KoreNetEndpoints.Count) * 100, 2)
    status = if ($WorkingEndpoints.Count -gt 0) { "PARTIAL_SUCCESS" } else { "FAILURE" }
}

$reportFile = "korenet_connectivity_report_$((Get-Date).ToString('yyyyMMdd_HHmmss')).json"
$report | ConvertTo-Json -Depth 10 | Out-File -FilePath $reportFile -Encoding UTF8

Write-Host "`n📄 Report saved: $reportFile" -ForegroundColor Cyan

# Exit with appropriate code
if ($WorkingEndpoints.Count -gt 0) {
    Write-Host "`n🎉 SUCCESS: Found $($WorkingEndpoints.Count) working endpoint(s)" -ForegroundColor Green
    exit 0
} else {
    Write-Host "`n💥 FAILURE: No working endpoints found" -ForegroundColor Red
    Write-Host "🆘 Contact system administrator or check Azure deployments" -ForegroundColor Yellow
    exit 1
}