# KoreNet SuperAdmin Certificate Generation Script
# Creates X.509 certificates for bryan@korenet.cloud
# Multiple certificate types for maximum security

param(
    [Parameter(Mandatory=$false)]
    [string]$OutputPath = ".\certificates",
    
    [Parameter(Mandatory=$false)]
    [string]$SuperAdminEmail = "bryan@korenet.cloud",
    
    [Parameter(Mandatory=$false)]
    [int]$ValidityDays = 3650, # 10 years
    
    [Parameter(Mandatory=$false)]
    [string]$KeyVaultName = "korenet-keyvault-prod",
    
    [Parameter(Mandatory=$false)]
    [switch]$UploadToKeyVault
)

# Ensure output directory exists
if (-not (Test-Path $OutputPath)) {
    New-Item -ItemType Directory -Path $OutputPath -Force
    Write-Host "✅ Created certificate directory: $OutputPath" -ForegroundColor Green
}

# Function to create certificate
function New-KoreNetCertificate {
    param(
        [string]$CertName,
        [string]$Subject,
        [string]$KeyUsage,
        [string]$EnhancedKeyUsage,
        [int]$KeyLength = 4096
    )
    
    try {
        Write-Host "🔐 Creating certificate: $CertName" -ForegroundColor Yellow
        
        # Create certificate with PowerShell
        $cert = New-SelfSignedCertificate `
            -Subject $Subject `
            -DnsName @("korenet.cloud", "*.korenet.cloud", "bryan.korenet.cloud") `
            -KeyAlgorithm RSA `
            -KeyLength $KeyLength `
            -NotBefore (Get-Date) `
            -NotAfter (Get-Date).AddDays($ValidityDays) `
            -CertStoreLocation "Cert:\CurrentUser\My" `
            -KeyUsage $KeyUsage `
            -EnhancedKeyUsage $EnhancedKeyUsage `
            -KeyExportPolicy Exportable `
            -KeySpec KeyExchange `
            -Provider "Microsoft Enhanced RSA and AES Cryptographic Provider"
        
        # Export certificate with private key (PFX)
        $pfxPath = Join-Path $OutputPath "$CertName.pfx"
        $pfxPassword = ConvertTo-SecureString -String $env:KORENET_SUPERADMIN_PFX_PASSWORD -Force -AsPlainText
        Export-PfxCertificate -Cert $cert -FilePath $pfxPath -Password $pfxPassword
        
        # Export public certificate (CER)
        $cerPath = Join-Path $OutputPath "$CertName.cer"
        Export-Certificate -Cert $cert -FilePath $cerPath
        
        # Export private key (KEY)
        $keyPath = Join-Path $OutputPath "$CertName.key"
        # Note: Direct private key export requires additional steps in production
        
        Write-Host "✅ Certificate created successfully: $CertName" -ForegroundColor Green
        Write-Host "   📁 PFX: $pfxPath" -ForegroundColor Cyan
        Write-Host "   📁 CER: $cerPath" -ForegroundColor Cyan
        Write-Host "   🔑 Password: (from KORENET_SUPERADMIN_PFX_PASSWORD)" -ForegroundColor Yellow
        
        return @{
            Certificate = $cert
            PfxPath = $pfxPath
            CerPath = $cerPath
            KeyPath = $keyPath
            Password = $env:KORENET_SUPERADMIN_PFX_PASSWORD
        }
        
    } catch {
        Write-Error "❌ Failed to create certificate $CertName : $($_.Exception.Message)"
        return $null
    }
}

Write-Host "🚀 KoreNet SuperAdmin Certificate Generation" -ForegroundColor Magenta
Write-Host "📧 SuperAdmin Email: $SuperAdminEmail" -ForegroundColor Cyan
Write-Host "📅 Validity: $ValidityDays days" -ForegroundColor Cyan
Write-Host "📁 Output Path: $OutputPath" -ForegroundColor Cyan

# 1. Client Authentication Certificate
Write-Host "`n1️⃣  Creating Client Authentication Certificate" -ForegroundColor Blue
$clientCert = New-KoreNetCertificate `
    -CertName "korenet-superadmin-client-auth" `
    -Subject "CN=Bryan Kore SuperAdmin,EmailAddress=$SuperAdminEmail,O=KoreNet,OU=SuperAdmin,C=ZA" `
    -KeyUsage @("DigitalSignature", "KeyEncipherment") `
    -EnhancedKeyUsage @("Client Authentication", "Smart Card Logon")

# 2. Code Signing Certificate
Write-Host "`n2️⃣  Creating Code Signing Certificate" -ForegroundColor Blue
$codeCert = New-KoreNetCertificate `
    -CertName "korenet-superadmin-code-signing" `
    -Subject "CN=KoreNet SuperAdmin Code Signing,EmailAddress=$SuperAdminEmail,O=KoreNet,OU=Development,C=ZA" `
    -KeyUsage @("DigitalSignature") `
    -EnhancedKeyUsage @("Code Signing", "Microsoft Trust List Signing")

# 3. SSL/TLS Certificate
Write-Host "`n3️⃣  Creating SSL/TLS Certificate" -ForegroundColor Blue
$sslCert = New-KoreNetCertificate `
    -CertName "korenet-superadmin-ssl-tls" `
    -Subject "CN=*.korenet.cloud,EmailAddress=$SuperAdminEmail,O=KoreNet,OU=Infrastructure,C=ZA" `
    -KeyUsage @("DigitalSignature", "KeyEncipherment", "DataEncipherment") `
    -EnhancedKeyUsage @("Server Authentication", "Client Authentication")

# 4. Email Encryption Certificate
Write-Host "`n4️⃣  Creating Email Encryption Certificate" -ForegroundColor Blue
$emailCert = New-KoreNetCertificate `
    -CertName "korenet-superadmin-email-encryption" `
    -Subject "CN=Bryan Kore Email,EmailAddress=$SuperAdminEmail,O=KoreNet,OU=Communication,C=ZA" `
    -KeyUsage @("DigitalSignature", "KeyEncipherment", "DataEncipherment") `
    -EnhancedKeyUsage @("Secure Email", "Client Authentication")

# 5. Document Signing Certificate
Write-Host "`n5️⃣  Creating Document Signing Certificate" -ForegroundColor Blue
$docCert = New-KoreNetCertificate `
    -CertName "korenet-superadmin-document-signing" `
    -Subject "CN=KoreNet SuperAdmin Document Signing,EmailAddress=$SuperAdminEmail,O=KoreNet,OU=Legal,C=ZA" `
    -KeyUsage @("DigitalSignature", "NonRepudiation") `
    -EnhancedKeyUsage @("Code Signing", "Microsoft Trust List Signing")

# 6. Banking API Certificate
Write-Host "`n6️⃣  Creating Banking API Certificate" -ForegroundColor Blue
$bankingCert = New-KoreNetCertificate `
    -CertName "korenet-superadmin-banking-api" `
    -Subject "CN=KoreNet Banking SuperAdmin,EmailAddress=$SuperAdminEmail,O=KoreNet,OU=Banking,C=ZA" `
    -KeyUsage @("DigitalSignature", "KeyEncipherment") `
    -EnhancedKeyUsage @("Client Authentication", "Server Authentication") `
    -KeyLength 4096

# Generate API Keys
Write-Host "`n🔑 Generating API Keys" -ForegroundColor Blue

$apiKeys = @{
    "SuperAdmin-Master" = [System.Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes([System.Guid]::NewGuid().ToString() + ":" + (Get-Date).Ticks))
    "Banking-Access" = [System.Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes([System.Guid]::NewGuid().ToString() + ":banking:" + (Get-Date).Ticks))
    "System-Control" = [System.Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes([System.Guid]::NewGuid().ToString() + ":system:" + (Get-Date).Ticks))
    "Emergency-Override" = [System.Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes([System.Guid]::NewGuid().ToString() + ":emergency:" + (Get-Date).Ticks))
}

# Save API keys to file
$apiKeyFile = Join-Path $OutputPath "superadmin-api-keys.json"
$apiKeys | ConvertTo-Json -Depth 2 | Out-File -FilePath $apiKeyFile -Encoding UTF8

Write-Host "✅ API Keys generated and saved to: $apiKeyFile" -ForegroundColor Green

# Generate JWT Secret
Write-Host "`n🎟️  Generating JWT Secret" -ForegroundColor Blue
$jwtSecret = [System.Convert]::ToBase64String([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(64))
$jwtFile = Join-Path $OutputPath "jwt-secret.txt"
$jwtSecret | Out-File -FilePath $jwtFile -Encoding UTF8

Write-Host "✅ JWT Secret generated and saved to: $jwtFile" -ForegroundColor Green

# Generate MFA Secret
Write-Host "`n📱 Generating MFA/TOTP Secret" -ForegroundColor Blue
$mfaSecret = [System.Convert]::ToBase64String([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(20))
$mfaFile = Join-Path $OutputPath "mfa-secret.txt"
$mfaSecret | Out-File -FilePath $mfaFile -Encoding UTF8

Write-Host "✅ MFA Secret generated and saved to: $mfaFile" -ForegroundColor Green

# Create certificate summary
$summary = @{
    SuperAdminEmail = $SuperAdminEmail
    GeneratedAt = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss UTC")
    ValidityDays = $ValidityDays
    ExpiresAt = (Get-Date).AddDays($ValidityDays).ToString("yyyy-MM-dd HH:mm:ss UTC")
    Certificates = @(
        @{ Name = "Client Authentication"; File = "korenet-superadmin-client-auth"; Usage = "Login and API access" }
        @{ Name = "Code Signing"; File = "korenet-superadmin-code-signing"; Usage = "Software and script signing" }
        @{ Name = "SSL/TLS"; File = "korenet-superadmin-ssl-tls"; Usage = "Secure communications" }
        @{ Name = "Email Encryption"; File = "korenet-superadmin-email-encryption"; Usage = "Secure email" }
        @{ Name = "Document Signing"; File = "korenet-superadmin-document-signing"; Usage = "Legal document signing" }
        @{ Name = "Banking API"; File = "korenet-superadmin-banking-api"; Usage = "Banking system access" }
    )
    APIKeys = @{
        MasterKey = $apiKeys["SuperAdmin-Master"]
        BankingKey = $apiKeys["Banking-Access"]
        SystemKey = $apiKeys["System-Control"]
        EmergencyKey = $apiKeys["Emergency-Override"]
    }
    Secrets = @{
        JWTSecret = $jwtSecret
        MFASecret = $mfaSecret
    }
    Instructions = @(
        "1. Import PFX certificates to your certificate store"
        "2. Configure applications to use appropriate certificates"
        "3. Store API keys securely in Key Vault"
        "4. Set up MFA with the TOTP secret"
        "5. Configure JWT signing with the JWT secret"
    )
}

$summaryFile = Join-Path $OutputPath "superadmin-certificate-summary.json"
$summary | ConvertTo-Json -Depth 4 | Out-File -FilePath $summaryFile -Encoding UTF8

Write-Host "✅ Certificate summary saved to: $summaryFile" -ForegroundColor Green

# Upload to Azure Key Vault if requested
if ($UploadToKeyVault) {
    Write-Host "`n☁️  Uploading secrets to Azure Key Vault: $KeyVaultName" -ForegroundColor Blue
    
    try {
        # Upload API keys
        foreach ($keyName in $apiKeys.Keys) {
            $secretName = "superadmin-api-key-$($keyName.ToLower().Replace('-', ''))"
            az keyvault secret set --vault-name $KeyVaultName --name $secretName --value $apiKeys[$keyName]
            Write-Host "✅ Uploaded API key: $secretName" -ForegroundColor Green
        }
        
        # Upload JWT secret
        az keyvault secret set --vault-name $KeyVaultName --name "superadmin-jwt-secret" --value $jwtSecret
        Write-Host "✅ Uploaded JWT secret" -ForegroundColor Green
        
        # Upload MFA secret
        $mfaSecretName = "mfa-$($SuperAdminEmail.Replace('@', '-').Replace('.', '-'))"
        az keyvault secret set --vault-name $KeyVaultName --name $mfaSecretName --value $mfaSecret
        Write-Host "✅ Uploaded MFA secret: $mfaSecretName" -ForegroundColor Green
        
        # Upload certificates
        if ($clientCert) {
            az keyvault certificate import --vault-name $KeyVaultName --name "superadmin-client-auth" --file $clientCert.PfxPath --password $env:KORENET_SUPERADMIN_PFX_PASSWORD
            Write-Host "✅ Uploaded client auth certificate" -ForegroundColor Green
        }
        
        if ($bankingCert) {
            az keyvault certificate import --vault-name $KeyVaultName --name "superadmin-banking-api" --file $bankingCert.PfxPath --password $env:KORENET_SUPERADMIN_PFX_PASSWORD
            Write-Host "✅ Uploaded banking API certificate" -ForegroundColor Green
        }
        
    } catch {
        Write-Warning "⚠️  Failed to upload some secrets to Key Vault: $($_.Exception.Message)"
    }
}

# Final summary
Write-Host "`n🎉 SuperAdmin Authentication Setup Complete!" -ForegroundColor Green
Write-Host "📧 SuperAdmin Email: $SuperAdminEmail" -ForegroundColor Cyan
Write-Host "📁 All files saved to: $OutputPath" -ForegroundColor Cyan
Write-Host "🔐 Certificate Password: (from KORENET_SUPERADMIN_PFX_PASSWORD)" -ForegroundColor Yellow
Write-Host "`n📋 Next Steps:" -ForegroundColor Magenta
Write-Host "1. Import certificates to your local machine certificate store" -ForegroundColor White
Write-Host "2. Configure your applications to use the generated certificates" -ForegroundColor White
Write-Host "3. Set up MFA using the TOTP secret" -ForegroundColor White
Write-Host "4. Test authentication with all methods (JWT, OAuth, Certificate, API Key)" -ForegroundColor White
Write-Host "5. Deploy the SuperAdmin authentication service to your environment" -ForegroundColor White

Write-Host "`n🚨 Security Reminder:" -ForegroundColor Red
Write-Host "Keep all certificates and secrets secure. Never share private keys!" -ForegroundColor Yellow

# Display key information for immediate use
Write-Host "`n🔑 Quick Access Information:" -ForegroundColor Blue
Write-Host "Master API Key: $($apiKeys['SuperAdmin-Master'])" -ForegroundColor Cyan
Write-Host "Banking API Key: $($apiKeys['Banking-Access'])" -ForegroundColor Cyan
Write-Host "MFA Secret (Base32): $mfaSecret" -ForegroundColor Cyan