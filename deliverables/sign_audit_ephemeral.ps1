Param(
    [string]$AuditPath = 'deliverables/settlement_audit_20250926.md',
    [string]$SigPath = 'deliverables/settlement_audit_20250926.sig',
    [string]$PubPath = 'deliverables/settlement_audit_20250926_pub.json'
)

if (-not (Test-Path $AuditPath)) {
    Write-Error "Audit file not found: $AuditPath"
    exit 2
}

$text = Get-Content -Raw -Path $AuditPath
$bytes = [System.Text.Encoding]::UTF8.GetBytes($text)

# Create ephemeral RSA key (3072 bits)
$rsa = [System.Security.Cryptography.RSA]::Create(3072)

# Sign using RSASSA-PSS + SHA256
$signature = $rsa.SignData($bytes, [System.Security.Cryptography.HashAlgorithmName]::SHA256, [System.Security.Cryptography.RSASignaturePadding]::Pss)
$signatureBase64 = [Convert]::ToBase64String($signature)

# Export public key parameters (Modulus + Exponent) as base64 JSON
$params = $rsa.ExportParameters($false)
$pub = @{ Modulus = [Convert]::ToBase64String($params.Modulus); Exponent = [Convert]::ToBase64String($params.Exponent); KeySize = $rsa.KeySize }
$pubJson = $pub | ConvertTo-Json -Depth 3

# Write outputs
$signatureBase64 | Out-File -FilePath $SigPath -Encoding ascii
$pubJson | Out-File -FilePath $PubPath -Encoding utf8

Write-Output "OK: signature and public key created"
Write-Output "Signature: $SigPath"
Write-Output "Public key: $PubPath"
