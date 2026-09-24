<#
PowerShell diagnostic collector for KoreNet connectivity issues.
Saves output files into the local deliverables/ops_tickets folder.
#>

$OutDir = Join-Path -Path (Get-Location) -ChildPath 'deliverables\ops_tickets'
if (-not (Test-Path $OutDir)) { New-Item -Path $OutDir -ItemType Directory -Force | Out-Null }

Write-Host "Gathering public IP..."
try {
    $publicIp = Invoke-RestMethod -Uri 'https://api.ipify.org'
    $publicIp | Out-File -FilePath (Join-Path $OutDir 'public_ip.txt') -Encoding utf8
    Write-Host "Public IP: $publicIp"
} catch {
    $_ | Out-String | Out-File -FilePath (Join-Path $OutDir 'public_ip_error.txt') -Encoding utf8
}

Write-Host "Resolving DNS for api.korenet.cloud..."
try {
    Resolve-DnsName api.korenet.cloud | Out-File -FilePath (Join-Path $OutDir 'dns_resolution.txt') -Encoding utf8
} catch {
    $_ | Out-String | Out-File -FilePath (Join-Path $OutDir 'dns_resolution_error.txt') -Encoding utf8
}

Write-Host "TCP connectivity check to 4.236.240.87:443..."
try {
    Test-NetConnection -ComputerName 4.236.240.87 -Port 443 -InformationLevel Detailed | Out-File -FilePath (Join-Path $OutDir 'tcp_check.txt') -Encoding utf8
} catch {
    $_ | Out-String | Out-File -FilePath (Join-Path $OutDir 'tcp_check_error.txt') -Encoding utf8
}

Write-Host "Running tracert (may take 30s)..."
try {
    tracert -h 30 api.korenet.cloud > (Join-Path $OutDir 'tracert.txt')
} catch {
    $_ | Out-String | Out-File -FilePath (Join-Path $OutDir 'tracert_error.txt') -Encoding utf8
}

Write-Host "Attempting short HTTPS health check..."
try {
    Invoke-RestMethod -Uri 'https://api.korenet.cloud/api/health' -Method Get -TimeoutSec 10 | Out-File -FilePath (Join-Path $OutDir 'http_check_result.txt') -Encoding utf8
} catch {
    $_ | Out-String | Out-File -FilePath (Join-Path $OutDir 'http_check_error.txt') -Encoding utf8
}

Write-Host "Collecting local network configuration..."
try {
    ipconfig /all | Out-File -FilePath (Join-Path $OutDir 'ipconfig_all.txt') -Encoding utf8
} catch {
    $_ | Out-String | Out-File -FilePath (Join-Path $OutDir 'ipconfig_error.txt') -Encoding utf8
}

Write-Host "Done. Diagnostic files saved to $OutDir"
