# KoreNet Certificate Connectivity Repair Tool

Write-Host "KoreNet Certificate Connectivity Repair" -ForegroundColor Green
Write-Host "======================================" -ForegroundColor Gray

# The 4 sites identified as failing certificate testing
$FailingSites = @(
    @{Name="Production API"; Url="https://api.korenet.cloud"},
    @{Name="VIP API"; Url="https://api.korenet.vip"},
    @{Name="Veterinary API"; Url="https://api.kore.vet"},
    @{Name="Azure Web App"; Url="https://korenet-api.azurewebsites.net"}
)

$FailedSites = @()
$WorkingSites = @()

Write-Host "Testing the 4 sites that failed certificate testing:"
Write-Host ""

foreach ($site in $FailingSites) {
    Write-Host "Testing: $($site.Name)" -ForegroundColor Yellow
    Write-Host "   URL: $($site.Url)" -ForegroundColor Cyan
    
    try {
        $response = Invoke-WebRequest -Uri $site.Url -TimeoutSec 15 -ErrorAction Stop
        Write-Host "   Status: $($response.StatusCode) - WORKING" -ForegroundColor Green
        $WorkingSites += $site
    }
    catch {
        Write-Host "   FAILED: $($_.Exception.Message)" -ForegroundColor Red
        
        $issue = "Unknown"
        if ($_.Exception.Message -match "SSL|certificate|TLS") {
            $issue = "SSL Certificate Error"
        }
        elseif ($_.Exception.Message -match "timeout|unreachable") {
            $issue = "Network Connectivity"
        }
        elseif ($_.Exception.Message -match "404|not found") {
            $issue = "Service Not Deployed"
        }
        
        $FailedSites += @{
            Name = $site.Name
            Url = $site.Url
            Issue = $issue
            Error = $_.Exception.Message
        }
    }
    Write-Host ""
}

# Generate summary
Write-Host "CONNECTIVITY SUMMARY:" -ForegroundColor White
Write-Host "===================" -ForegroundColor Gray
Write-Host "Working Sites: $($WorkingSites.Count)" -ForegroundColor Green
Write-Host "Failed Sites: $($FailedSites.Count)" -ForegroundColor Red
Write-Host ""

if ($WorkingSites.Count -gt 0) {
    Write-Host "WORKING SITES:" -ForegroundColor Green
    foreach ($working in $WorkingSites) {
        Write-Host "   $($working.Name): $($working.Url)" -ForegroundColor Green
    }
    Write-Host ""
}

if ($FailedSites.Count -gt 0) {
    Write-Host "FAILED SITES REQUIRING REPAIR:" -ForegroundColor Red
    $repairNumber = 1
    foreach ($failed in $FailedSites) {
        Write-Host "$repairNumber. $($failed.Name)" -ForegroundColor White
        Write-Host "   URL: $($failed.Url)" -ForegroundColor Cyan
        Write-Host "   Issue: $($failed.Issue)" -ForegroundColor Red
        Write-Host "   Error: $($failed.Error)" -ForegroundColor Yellow
        Write-Host ""
        $repairNumber++
    }
    
    Write-Host "CERTIFICATE REPAIR COMMANDS:" -ForegroundColor Magenta
    Write-Host "===========================" -ForegroundColor Gray
    
    Write-Host "1. Check Azure authentication:" -ForegroundColor Cyan
    Write-Host "   az login" -ForegroundColor White
    Write-Host "   az account show" -ForegroundColor White
    Write-Host ""
    
    Write-Host "2. Check certificate status in Key Vault:" -ForegroundColor Cyan
    Write-Host '   az keyvault certificate list --vault-name "korenet-certificates"' -ForegroundColor White
    Write-Host ""
    
    Write-Host "3. Renew certificates for failed sites:" -ForegroundColor Cyan
    foreach ($failed in $FailedSites) {
        $uri = [System.Uri]$failed.Url
        $domain = $uri.Host
        $certName = $domain -replace '\.', '-'
        Write-Host "   # For $domain" -ForegroundColor Yellow
        Write-Host "   az keyvault certificate create --vault-name `"korenet-certificates`" --name `"$certName`" --policy `"@cert-policy.json`"" -ForegroundColor White
    }
    Write-Host ""
    
    Write-Host "4. Update application services:" -ForegroundColor Cyan
    Write-Host '   az webapp restart --name "korenet-api" --resource-group "korenet-rg"' -ForegroundColor White
    Write-Host '   az containerapp restart --name "korenet-production-api" --resource-group "korenet-rg"' -ForegroundColor White
    Write-Host ""
}

# Generate repair report
$repairReport = @{
    timestamp = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ss.fffZ")
    total_sites_tested = $FailingSites.Count
    working_sites = $WorkingSites.Count
    failed_sites = $FailedSites.Count
    failed_site_details = $FailedSites
    working_site_details = $WorkingSites
}

$reportFile = "certificate_repair_report_$((Get-Date).ToString('yyyyMMdd_HHmmss')).json"
$repairReport | ConvertTo-Json -Depth 10 | Out-File -FilePath $reportFile -Encoding UTF8

Write-Host "Report saved: $reportFile" -ForegroundColor Cyan

if ($FailedSites.Count -gt 0) {
    Write-Host "NEXT STEPS:" -ForegroundColor Magenta
    Write-Host "1. Run Azure CLI commands above to renew certificates" -ForegroundColor White
    Write-Host "2. Restart affected services" -ForegroundColor White
    Write-Host "3. Re-test connectivity" -ForegroundColor White
} else {
    Write-Host "All sites are working! No repairs needed." -ForegroundColor Green
}