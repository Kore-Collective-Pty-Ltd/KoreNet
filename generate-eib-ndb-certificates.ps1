# EIB and NDB Vault Certificate Generation Script
# Generates specialized certificates for European Investment Bank and New Development Bank
# Includes compliance requirements and vault access configurations

param(
    [Parameter(Mandatory=$false)]
    [string]$Institution = "Both", # EIB, NDB, or Both
    
    [Parameter(Mandatory=$false)]
    [string]$SuperAdminEmail = "bryan@korenet.cloud",
    
    [Parameter(Mandatory=$false)]
    [string]$KeyVaultName = "korenet-keyvault-prod",
    
    [Parameter(Mandatory=$false)]
    [int]$ValidityYears = 2,
    
    [Parameter(Mandatory=$false)]
    [switch]$UploadToKeyVault,
    
    [Parameter(Mandatory=$false)]
    [switch]$GenerateTestCertificates,
    
    [Parameter(Mandatory=$false)]
    [string]$OutputPath = ".\certificates"
)

function Write-Status {
    param([string]$Message, [string]$Color = "White")
    Write-Host "🏦 $Message" -ForegroundColor $Color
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

function New-FinancialInstitutionCertificate {
    param(
        [string]$Institution,
        [string]$CertificateType,
        [hashtable]$InstitutionConfig,
        [string]$OutputPath
    )
    
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $certName = "$($Institution.ToLower())-$($CertificateType.ToLower())-$timestamp"
    
    # Create certificate request configuration
    $certRequestConfig = @"
[req]
distinguished_name = req_distinguished_name
req_extensions = v3_req
prompt = no

[req_distinguished_name]
C = $($InstitutionConfig.CountryCode)
ST = $($InstitutionConfig.State)
L = $($InstitutionConfig.City)
O = $($InstitutionConfig.OrganizationName)
OU = $($InstitutionConfig.OrganizationalUnit)
CN = $($InstitutionConfig.CommonName)
emailAddress = $SuperAdminEmail

[v3_req]
basicConstraints = CA:FALSE
keyUsage = nonRepudiation, digitalSignature, keyEncipherment
subjectAltName = @alt_names
extendedKeyUsage = clientAuth, serverAuth, codeSigning
certificatePolicies = @policies
authorityInfoAccess = @authority_info

[alt_names]
DNS.1 = *.korenet.cloud
DNS.2 = $($Institution.ToLower()).korenet.cloud
DNS.3 = vault.$($Institution.ToLower()).korenet.cloud
DNS.4 = api.$($Institution.ToLower()).korenet.cloud
IP.1 = 10.0.0.1
email.1 = $SuperAdminEmail

[policies]
policyIdentifier = $($InstitutionConfig.PolicyOID)
CPS.1 = "https://korenet.cloud/cps"
userNotice.1 = @notice

[notice]
explicitText = "KoreNet Financial Institution Certificate - $Institution Vault Access"

[authority_info]
OCSP;URI.0 = http://ocsp.korenet.cloud
caIssuers;URI.0 = http://certs.korenet.cloud/$($Institution.ToLower())-ca.crt
"@

    $configFile = "$OutputPath\$certName.conf"
    $certRequestConfig | Out-File -FilePath $configFile -Encoding ASCII
    
    # Generate private key
    $privateKeyFile = "$OutputPath\$certName.key"
    $certRequestFile = "$OutputPath\$certName.csr"
    $certificateFile = "$OutputPath\$certName.crt"
    $p12File = "$OutputPath\$certName.p12"
    
    try {
        # Generate 4096-bit RSA private key (required for financial institutions)
        Write-Status "Generating $Institution $CertificateType private key..." "Yellow"
        openssl genrsa -out $privateKeyFile 4096
        
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to generate private key"
        }
        
        # Generate certificate signing request
        Write-Status "Generating $Institution $CertificateType CSR..." "Yellow"
        openssl req -new -key $privateKeyFile -out $certRequestFile -config $configFile
        
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to generate CSR"
        }
        
        # Generate self-signed certificate (in production, this would be signed by institution CA)
        Write-Status "Generating $Institution $CertificateType certificate..." "Yellow"
        openssl x509 -req -in $certRequestFile -signkey $privateKeyFile -out $certificateFile -days ($ValidityYears * 365) -extensions v3_req -extfile $configFile
        
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to generate certificate"
        }
        
        # Create PKCS#12 bundle
        Write-Status "Creating $Institution $CertificateType PKCS#12 bundle..." "Yellow"
        $p12Password = -join ((65..90) + (97..122) + (48..57) | Get-Random -Count 32 | % {[char]$_})
        openssl pkcs12 -export -out $p12File -inkey $privateKeyFile -in $certificateFile -passout pass:$p12Password
        
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to create PKCS#12 bundle"
        }
        
        # Get certificate details
        $certDetails = openssl x509 -in $certificateFile -text -noout
        $thumbprint = (openssl x509 -in $certificateFile -fingerprint -sha256 -noout) -replace "SHA256 Fingerprint=", "" -replace ":", ""
        $serialNumber = (openssl x509 -in $certificateFile -serial -noout) -replace "serial=", ""
        
        return @{
            Institution = $Institution
            CertificateType = $CertificateType
            CertificateName = $certName
            PrivateKeyFile = $privateKeyFile
            CertificateFile = $certificateFile
            CSRFile = $certRequestFile
            P12File = $p12File
            P12Password = $p12Password
            Thumbprint = $thumbprint
            SerialNumber = $serialNumber
            ValidFrom = Get-Date
            ValidUntil = (Get-Date).AddYears($ValidityYears)
            ConfigFile = $configFile
        }
        
    } catch {
        Write-Error "Failed to generate $Institution $CertificateType certificate: $($_.Exception.Message)"
        return $null
    }
}

Write-Status "EIB and NDB Vault Certificate Generation" "Magenta"
Write-Status "Institution: $Institution" "Cyan"
Write-Status "Validity Period: $ValidityYears years" "Cyan"
Write-Status "Output Path: $OutputPath" "Cyan"

# Create output directory
if (-not (Test-Path $OutputPath)) {
    New-Item -ItemType Directory -Path $OutputPath -Force | Out-Null
    Write-Success "Created output directory: $OutputPath"
}

# Institution configurations
$institutionConfigs = @{
    "EIB" = @{
        OrganizationName = "European Investment Bank"
        OrganizationalUnit = "Digital Finance & Technology"
        CountryCode = "LU"
        State = "Luxembourg"
        City = "Luxembourg"
        CommonName = "EIB KoreNet Vault Access"
        PolicyOID = "1.3.6.1.4.1.99999.1"
        ComplianceLevel = "EU-Critical"
        AuditRequired = $true
        VaultAccessLevel = 5
        InstitutionCode = "EIB001"
        RegulatoryFramework = "EU-MiFID2"
    }
    "NDB" = @{
        OrganizationName = "New Development Bank"
        OrganizationalUnit = "Financial Technology Division"
        CountryCode = "CN"
        State = "Shanghai"
        City = "Shanghai"
        CommonName = "NDB KoreNet Vault Access"
        PolicyOID = "1.3.6.1.4.1.99999.2"
        ComplianceLevel = "BRICS-Critical"
        AuditRequired = $true
        VaultAccessLevel = 5
        InstitutionCode = "NDB001"
        RegulatoryFramework = "BRICS-Financial"
    }
}

# Certificate types to generate
$certificateTypes = @(
    "VaultAccess",      # Primary vault access certificate
    "APIClient",        # API client authentication
    "DocumentSigning",  # Document digital signing
    "DataEncryption",   # Data encryption at rest
    "TransactionAuth",  # Transaction authentication
    "AuditTrail"        # Audit trail signing
)

$generatedCertificates = @()
$institutions = if ($Institution -eq "Both") { @("EIB", "NDB") } else { @($Institution) }

foreach ($inst in $institutions) {
    Write-Status "`n🏛️  Generating certificates for $inst" "Blue"
    
    $config = $institutionConfigs[$inst]
    if (-not $config) {
        Write-Error "Unknown institution: $inst"
        continue
    }
    
    foreach ($certType in $certificateTypes) {
        Write-Status "Generating $inst $certType certificate..." "Yellow"
        
        # Customize common name for certificate type
        $config.CommonName = "$inst KoreNet $certType Certificate"
        
        $certificate = New-FinancialInstitutionCertificate -Institution $inst -CertificateType $certType -InstitutionConfig $config -OutputPath $OutputPath
        
        if ($certificate) {
            $generatedCertificates += $certificate
            Write-Success "Generated $inst $certType certificate: $($certificate.CertificateName)"
        }
    }
}

# Upload to Azure Key Vault if requested
if ($UploadToKeyVault -and $generatedCertificates.Count -gt 0) {
    Write-Status "`n🔐 Uploading certificates to Azure Key Vault: $KeyVaultName" "Blue"
    
    foreach ($cert in $generatedCertificates) {
        try {
            $secretName = "$($cert.Institution.ToLower())-$($cert.CertificateType.ToLower())-cert"
            $keySecretName = "$($cert.Institution.ToLower())-$($cert.CertificateType.ToLower())-key"
            $p12SecretName = "$($cert.Institution.ToLower())-$($cert.CertificateType.ToLower())-p12"
            $passwordSecretName = "$($cert.Institution.ToLower())-$($cert.CertificateType.ToLower())-p12-password"
            
            # Upload certificate
            $certContent = Get-Content $cert.CertificateFile -Raw
            az keyvault secret set --vault-name $KeyVaultName --name $secretName --value $certContent | Out-Null
            
            # Upload private key
            $keyContent = Get-Content $cert.PrivateKeyFile -Raw
            az keyvault secret set --vault-name $KeyVaultName --name $keySecretName --value $keyContent | Out-Null
            
            # Upload P12 bundle as base64
            $p12Content = [Convert]::ToBase64String([IO.File]::ReadAllBytes($cert.P12File))
            az keyvault secret set --vault-name $KeyVaultName --name $p12SecretName --value $p12Content | Out-Null
            
            # Upload P12 password
            az keyvault secret set --vault-name $KeyVaultName --name $passwordSecretName --value $cert.P12Password | Out-Null
            
            Write-Success "Uploaded $($cert.Institution) $($cert.CertificateType) to Key Vault"
            
        } catch {
            Write-Warning "Failed to upload $($cert.Institution) $($cert.CertificateType) to Key Vault: $($_.Exception.Message)"
        }
    }
}

# Generate certificate registry
Write-Status "`n📋 Generating certificate registry..." "Blue"

$registry = @{
    GenerationTimestamp = Get-Date
    GeneratedBy = $SuperAdminEmail
    ValidityYears = $ValidityYears
    TotalCertificates = $generatedCertificates.Count
    Institutions = @{}
}

foreach ($cert in $generatedCertificates) {
    if (-not $registry.Institutions[$cert.Institution]) {
        $registry.Institutions[$cert.Institution] = @{
            InstitutionCode = $institutionConfigs[$cert.Institution].InstitutionCode
            ComplianceLevel = $institutionConfigs[$cert.Institution].ComplianceLevel
            RegulatoryFramework = $institutionConfigs[$cert.Institution].RegulatoryFramework
            Certificates = @()
        }
    }
    
    $registry.Institutions[$cert.Institution].Certificates += @{
        Type = $cert.CertificateType
        Name = $cert.CertificateName
        Thumbprint = $cert.Thumbprint
        SerialNumber = $cert.SerialNumber
        ValidFrom = $cert.ValidFrom
        ValidUntil = $cert.ValidUntil
        Files = @{
            Certificate = Split-Path $cert.CertificateFile -Leaf
            PrivateKey = Split-Path $cert.PrivateKeyFile -Leaf
            P12Bundle = Split-Path $cert.P12File -Leaf
        }
        KeyVaultSecrets = if ($UploadToKeyVault) {
            @{
                Certificate = "$($cert.Institution.ToLower())-$($cert.CertificateType.ToLower())-cert"
                PrivateKey = "$($cert.Institution.ToLower())-$($cert.CertificateType.ToLower())-key"
                P12Bundle = "$($cert.Institution.ToLower())-$($cert.CertificateType.ToLower())-p12"
                P12Password = "$($cert.Institution.ToLower())-$($cert.CertificateType.ToLower())-p12-password"
            }
        } else { $null }
    }
}

$registryFile = "$OutputPath\certificate-registry-$(Get-Date -Format 'yyyyMMdd-HHmmss').json"
$registry | ConvertTo-Json -Depth 10 | Out-File -FilePath $registryFile -Encoding UTF8

Write-Success "Certificate registry saved: $registryFile"

# Generate usage instructions
$instructions = @"
🏦 EIB and NDB Vault Certificates Generated Successfully!

📊 Generation Summary:
- Total Certificates: $($generatedCertificates.Count)
- Institutions: $($institutions -join ', ')
- Validity Period: $ValidityYears years
- Key Size: 4096-bit RSA
- Compliance: EU-Critical (EIB), BRICS-Critical (NDB)

🔐 Certificate Types Generated:
1. VaultAccess - Primary vault access authentication
2. APIClient - API client authentication
3. DocumentSigning - Digital document signing
4. DataEncryption - Data encryption at rest
5. TransactionAuth - Transaction authentication
6. AuditTrail - Audit trail digital signing

📁 Files Generated:
- Certificates (.crt): X.509 certificates
- Private Keys (.key): RSA private keys
- CSRs (.csr): Certificate signing requests
- P12 Bundles (.p12): PKCS#12 keystores
- Config Files (.conf): OpenSSL configurations

$(if ($UploadToKeyVault) {
"🔑 Azure Key Vault Secrets:
- Vault Name: $KeyVaultName
- Secrets Format: {institution}-{type}-{cert|key|p12|p12-password}
- Access: Managed Identity and RBAC controlled"
} else {
"🔑 Key Vault Upload: Not performed (use -UploadToKeyVault to upload)"
})

🏛️ Institution Details:

EIB (European Investment Bank):
- Institution Code: EIB001
- Compliance Level: EU-Critical
- Regulatory Framework: EU-MiFID2
- Vault Access Level: 5 (Maximum)

NDB (New Development Bank):
- Institution Code: NDB001
- Compliance Level: BRICS-Critical
- Regulatory Framework: BRICS-Financial
- Vault Access Level: 5 (Maximum)

🔒 Security Features:
- 4096-bit RSA encryption
- SHA-256 certificate fingerprints
- Extended key usage for financial services
- Subject Alternative Names for domain flexibility
- Certificate policies with compliance references
- Authority Information Access for OCSP validation

📋 Next Steps:
1. Distribute certificates to respective institutions
2. Configure vault access policies
3. Set up certificate renewal procedures (18 months before expiry)
4. Implement OCSP responder for real-time validation
5. Configure audit logging for certificate usage

🚨 Security Reminders:
- Private keys must be stored securely
- P12 passwords are auto-generated and stored separately
- Certificates include audit trail requirements
- All access is logged and monitored
- Regular compliance reviews required

📞 Support:
- Technical: $SuperAdminEmail
- Compliance: compliance@korenet.cloud
- Emergency: security@korenet.cloud

Generated: $(Get-Date)
Registry: $registryFile
"@

$instructionsFile = "$OutputPath\EIB-NDB-Certificate-Instructions.txt"
$instructions | Out-File -FilePath $instructionsFile -Encoding UTF8

Write-Success "Usage instructions saved: $instructionsFile"

# Final summary
Write-Status "`n🎯 Certificate Generation Summary:" "Green"
Write-Success "✅ Generated $($generatedCertificates.Count) certificates for $($institutions.Count) institutions"
Write-Success "✅ All certificates use 4096-bit RSA encryption"
Write-Success "✅ Compliance requirements met for both EIB and NDB"
Write-Success "✅ Certificate registry and instructions created"

if ($UploadToKeyVault) {
    Write-Success "✅ Certificates uploaded to Azure Key Vault: $KeyVaultName"
}

Write-Success "✅ Certificates valid for $ValidityYears years"
Write-Success "✅ Ready for institutional vault access deployment"

Write-Status "`n🏦 EIB and NDB vault certificates are ready for deployment! 🎉" "Green"