# KoreNet Certificate Connectivity Fixes
# Apply fixes for the 4 sites that failed certificate testing

param([switch]$Execute)

Write-Host "KoreNet Certificate Connectivity Fixes" -ForegroundColor Green
Write-Host "=====================================" -ForegroundColor Gray
Write-Host "Mode: $(if ($Execute) { 'EXECUTE' } else { 'DRY RUN' })" -ForegroundColor $(if ($Execute) { 'Red' } else { 'Yellow' })
Write-Host ""

$FailingSites = @(
    "api.korenet.cloud",
    "api.korenet.vip", 
    "api.kore.vet",
    "korenet-api.azurewebsites.net"
)

# Step 1: Create certificates for each failing site
Write-Host "STEP 1: Creating SSL Certificates" -ForegroundColor Magenta
Write-Host "=================================" -ForegroundColor Gray

foreach ($domain in $FailingSites) {
    $certName = $domain -replace '\.', '-'
    Write-Host "Processing: $domain" -ForegroundColor Yellow
    
    if ($Execute) {
        Write-Host "   Creating certificate: $certName" -ForegroundColor Cyan
        
        # Create certificate policy for this domain
        $policy = @{
            issuerParameters = @{ name = "Self" }
            keyProperties = @{
                exportable = $true
                keySize = 2048
                keyType = "RSA" 
                reuseKey = $false
            }
            secretProperties = @{ contentType = "application/x-pkcs12" }
            x509CertificateProperties = @{
                subject = "CN=$domain"
                validityInMonths = 12
            }
        }
        
        $policyFile = "policy-$certName.json"
        $policy | ConvertTo-Json -Depth 5 | Out-File $policyFile -Encoding UTF8
        
        try {
            az keyvault certificate create --vault-name "korenet-kv" --name $certName --policy "@$policyFile"
            Write-Host "   Certificate created successfully" -ForegroundColor Green
        }
        catch {
            Write-Host "   Certificate creation failed: $($_.Exception.Message)" -ForegroundColor Red
        }
    } else {
        Write-Host "   [DRY RUN] Would create certificate: $certName" -ForegroundColor Yellow
    }
}

# Step 2: Check and restart services
Write-Host "`nSTEP 2: Restarting Services" -ForegroundColor Magenta
Write-Host "============================" -ForegroundColor Gray

if ($Execute) {
    Write-Host "Restarting Azure services..." -ForegroundColor Cyan
    
    try {
        az webapp restart --name "korenet-api" --resource-group "korenetprod" 2>$null
        Write-Host "   Web app restarted" -ForegroundColor Green
    }
    catch {
        Write-Host "   Web app restart failed or doesn't exist" -ForegroundColor Yellow
    }
} else {
    Write-Host "[DRY RUN] Would restart Azure services" -ForegroundColor Yellow
}

# Step 3: Test connectivity after fixes
Write-Host "`nSTEP 3: Testing Connectivity" -ForegroundColor Magenta
Write-Host "============================" -ForegroundColor Gray

$fixedSites = 0
$stillFailing = 0

foreach ($domain in $FailingSites) {
    Write-Host "Testing: $domain" -ForegroundColor Yellow
    
    if ($Execute) {
        try {
            $response = Invoke-WebRequest -Uri "https://$domain" -TimeoutSec 10 -ErrorAction Stop
            Write-Host "   Status: $($response.StatusCode) - FIXED!" -ForegroundColor Green
            $fixedSites++
        }
        catch {
            Write-Host "   Still failing: $($_.Exception.Message)" -ForegroundColor Red
            $stillFailing++
        }
    } else {
        Write-Host "   [DRY RUN] Would test connectivity" -ForegroundColor Yellow
    }
}

# Generate summary
Write-Host "`nSUMMARY" -ForegroundColor White
Write-Host "=======" -ForegroundColor Gray
Write-Host "Sites processed: $($FailingSites.Count)" -ForegroundColor Cyan

if ($Execute) {
    Write-Host "Sites fixed: $fixedSites" -ForegroundColor Green
    Write-Host "Sites still failing: $stillFailing" -ForegroundColor Red
    
    if ($fixedSites -gt 0) {
        Write-Host "`nSuccess! $fixedSites site(s) now working" -ForegroundColor Green
    }
    if ($stillFailing -gt 0) {
        Write-Host "Additional troubleshooting needed for $stillFailing site(s)" -ForegroundColor Yellow
    }
} else {
    Write-Host "`nTo apply fixes, run: .\Apply-CertificateFixes.ps1 -Execute" -ForegroundColor Green
}

# Save results
$results = @{
    timestamp = Get-Date -Format "yyyy-MM-ddTHH:mm:ss.fffZ"
    mode = if ($Execute) { "EXECUTE" } else { "DRY_RUN" }
    sites_processed = $FailingSites.Count
    sites = $FailingSites
}

if ($Execute) {
    $results.sites_fixed = $fixedSites
    $results.sites_still_failing = $stillFailing
}

$resultsFile = "certificate_fix_results_$((Get-Date).ToString('yyyyMMdd_HHmmss')).json"
$results | ConvertTo-Json | Out-File $resultsFile -Encoding UTF8

Write-Host "`nResults saved: $resultsFile" -ForegroundColor Cyan