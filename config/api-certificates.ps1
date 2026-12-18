# KoreNet Production API Certificate Configuration
param(
    [string]$CertificateStore = "CurrentUser\My",
    [string]$KeyVaultName = "korenet-kv",
    [switch]$InstallCertificates,
    [switch]$TestConnection
)

# Certificate Names from Key Vault
$PrimaryCert = "wildcardcloudcert2a355947-4abf-421a-88e0-80df83a72a94"
$VIPCert = "korenetvipe7163959-e107-4c59-a9bb-34d9ee14705c"

Write-Host "KoreNet Production API Certificate Configuration" -ForegroundColor Green
Write-Host "===============================================" -ForegroundColor Green

# Check Azure CLI authentication
Write-Host "Checking Azure CLI authentication..." -ForegroundColor Cyan
$authCheck = az account show --query "user.name" --output tsv 2>$null

if (-not $authCheck) {
    Write-Host "ERROR: Azure CLI not authenticated. Please run 'az login' first." -ForegroundColor Red
    exit 1
}

Write-Host "Authenticated as: $authCheck" -ForegroundColor Green

if ($InstallCertificates) {
    Write-Host "Retrieving certificates from Key Vault..." -ForegroundColor Yellow
    
    # Get Primary Certificate
    Write-Host "Getting primary certificate..." -ForegroundColor Cyan
    try {
        $primaryCertData = az keyvault secret show --name $PrimaryCert --vault-name $KeyVaultName --query value --output tsv
        if ($primaryCertData) {
            Write-Host "Primary certificate retrieved successfully" -ForegroundColor Green
            
            # Save to file for manual import
            $primaryFile = ".\korenet-primary-cert.pfx.txt"
            $primaryCertData | Out-File -FilePath $primaryFile -Encoding UTF8
            Write-Host "Primary certificate saved to: $primaryFile" -ForegroundColor Cyan
        }
    }
    catch {
        Write-Host "Error retrieving primary certificate: $_" -ForegroundColor Red
    }
    
    # Get VIP Certificate  
    Write-Host "Getting VIP certificate..." -ForegroundColor Cyan
    try {
        $vipCertData = az keyvault secret show --name $VIPCert --vault-name $KeyVaultName --query value --output tsv
        if ($vipCertData) {
            Write-Host "VIP certificate retrieved successfully" -ForegroundColor Green
            
            # Save to file for manual import
            $vipFile = ".\korenet-vip-cert.pfx.txt"
            $vipCertData | Out-File -FilePath $vipFile -Encoding UTF8
            Write-Host "VIP certificate saved to: $vipFile" -ForegroundColor Cyan
        }
    }
    catch {
        Write-Host "Error retrieving VIP certificate: $_" -ForegroundColor Red
    }
    
    Write-Host ""
    Write-Host "MANUAL CERTIFICATE INSTALLATION REQUIRED:" -ForegroundColor Yellow
    Write-Host "1. Convert base64 text files to .pfx files" -ForegroundColor White
    Write-Host "2. Import .pfx files into Windows Certificate Store" -ForegroundColor White
    Write-Host "3. Use 'certmgr.msc' to manage certificates" -ForegroundColor White
}

if ($TestConnection) {
    Write-Host "Testing API connections..." -ForegroundColor Cyan
    
    $endpoints = @{
        "KeyManagement" = "https://keys.korenet.cloud"
        "Authentication" = "https://auth.korenet.cloud"
        "Identity" = "https://ids.korenet.cloud" 
        "LickVerification" = "https://lick.korenet.cloud"
        "OpenBanking" = "https://openbanking.korenet.cloud"
    }
    
    foreach ($api in $endpoints.Keys) {
        $endpoint = $endpoints[$api]
        Write-Host "Testing $api..." -NoNewline
        
        try {
            $response = Invoke-WebRequest -Uri "$endpoint/health" -TimeoutSec 5 -ErrorAction SilentlyContinue
            if ($response.StatusCode -eq 200) {
                Write-Host " [OK]" -ForegroundColor Green
            } else {
                Write-Host " [FAIL - $($response.StatusCode)]" -ForegroundColor Yellow
            }
        }
        catch {
            Write-Host " [ERROR]" -ForegroundColor Red
        }
    }
}

Write-Host ""
Write-Host "Configuration complete!" -ForegroundColor Green
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "1. Install certificates manually if needed" -ForegroundColor White
Write-Host "2. Build and run test client: dotnet run --project src\KoreNet.TestClient" -ForegroundColor White