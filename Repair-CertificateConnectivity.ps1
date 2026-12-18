# 🔧 KoreNet Certificate Connectivity Repair Tool
# Targeted fix for the 4 sites with certificate testing failures

Write-Host "🔧 KoreNet Certificate Connectivity Repair" -ForegroundColor Green
Write-Host "=========================================" -ForegroundColor Gray
Write-Host "Date: $((Get-Date).ToString('yyyy-MM-dd HH:mm:ss')) UTC" -ForegroundColor Cyan
Write-Host ""

# The 4 sites identified as failing certificate testing
$FailingSites = @{
    "Production API" = "https://api.korenet.cloud"
    "VIP API" = "https://api.korenet.vip" 
    "Veterinary API" = "https://api.kore.vet"
    "Azure Web App" = "https://korenet-api.azurewebsites.net"
}

$RepairActions = @()

function Test-SiteConnectivity {
    param([string]$Name, [string]$Url)
    
    Write-Host "🔍 Testing: $Name" -ForegroundColor Yellow
    Write-Host "   URL: $Url" -ForegroundColor Cyan
    
    $issues = @()
    $fixes = @()
    
    try {
        # Test basic connectivity
        $response = Invoke-WebRequest -Uri $Url -TimeoutSec 10 -ErrorAction Stop
        Write-Host "   ✅ HTTP Status: $($response.StatusCode)" -ForegroundColor Green
    }
    catch {
        $errorMsg = $_.Exception.Message
        Write-Host "   ❌ Connection Failed: $errorMsg" -ForegroundColor Red
        
        if ($errorMsg -match "SSL|certificate|TLS") {
            $issues += "SSL_CERTIFICATE_ERROR"
            $fixes += "Renew SSL certificates via Azure Key Vault or Let's Encrypt"
        }
        elseif ($errorMsg -match "timeout|unreachable") {
            $issues += "NETWORK_CONNECTIVITY"  
            $fixes += "Check DNS resolution and firewall settings"
        }
        elseif ($errorMsg -match "404|not found") {
            $issues += "SERVICE_NOT_DEPLOYED"
            $fixes += "Deploy KoreNet API service to this endpoint"
        }
        else {
            $issues += "UNKNOWN_ERROR"
            $fixes += "Generic connectivity troubleshooting required"
        }
    }
    
    # Test DNS resolution
    try {
        $uri = [System.Uri]$Url
        $dnsResult = Resolve-DnsName -Name $uri.Host -ErrorAction Stop
        $ip = $dnsResult | Where-Object {$_.Type -eq "A"} | Select-Object -First 1 -ExpandProperty IPAddress
        Write-Host "   ✅ DNS Resolution: $($uri.Host) → $ip" -ForegroundColor Green
    }
    catch {
        Write-Host "   ❌ DNS Resolution Failed: $($_.Exception.Message)" -ForegroundColor Red
        $issues += "DNS_RESOLUTION_FAILED"
        $fixes += "Update DNS records or check domain configuration"
    }
    
    return @{
        Name = $Name
        Url = $Url  
        Issues = $issues
        Fixes = $fixes
        Status = if ($issues.Count -eq 0) { "WORKING" } else { "NEEDS_REPAIR" }
    }
}

# Test each failing site
Write-Host "🚀 Testing the 4 sites that failed certificate testing:`n" -ForegroundColor Magenta

foreach ($site in $FailingSites.GetEnumerator()) {
    $result = Test-SiteConnectivity -Name $site.Key -Url $site.Value
    $RepairActions += $result
    
    if ($result.Status -eq "WORKING") {
        Write-Host "   ✅ $($site.Key): WORKING" -ForegroundColor Green
    } else {
        Write-Host "   ❌ $($site.Key): NEEDS REPAIR" -ForegroundColor Red
        foreach ($issue in $result.Issues) {
            Write-Host "      🔴 Issue: $issue" -ForegroundColor Yellow
        }
    }
    Write-Host ""
}

# Generate repair plan
Write-Host "🔧 CERTIFICATE CONNECTIVITY REPAIR PLAN" -ForegroundColor White
Write-Host "=======================================" -ForegroundColor Gray

$needsRepair = $RepairActions | Where-Object { $_.Status -eq "NEEDS_REPAIR" }

if ($needsRepair.Count -eq 0) {
    Write-Host "🎉 All sites are working! No repairs needed." -ForegroundColor Green
    exit 0
}

Write-Host "📋 Sites requiring repair: $($needsRepair.Count)" -ForegroundColor Yellow
Write-Host ""

$repairNumber = 1
foreach ($repair in $needsRepair) {
    Write-Host "$repairNumber. $($repair.Name)" -ForegroundColor White
    Write-Host "   URL: $($repair.Url)" -ForegroundColor Cyan
    
    foreach ($issue in $repair.Issues) {
        Write-Host "   🔴 Issue: $issue" -ForegroundColor Red
    }
    
    Write-Host "   🔧 Repair Actions:" -ForegroundColor Yellow
    foreach ($fix in $repair.Fixes) {
        Write-Host "      • $fix" -ForegroundColor White
    }
    Write-Host ""
    $repairNumber++
}

# Specific Azure certificate renewal commands
Write-Host "🔐 AZURE CERTIFICATE RENEWAL COMMANDS" -ForegroundColor Magenta
Write-Host "====================================" -ForegroundColor Gray

Write-Host "# 1. Check current certificate status" -ForegroundColor Cyan
Write-Host 'az keyvault certificate list --vault-name "korenet-certificates" --query "[].{Name:name, Enabled:attributes.enabled, Expires:attributes.expires}"' -ForegroundColor White

Write-Host "`n# 2. Renew certificates for failing sites" -ForegroundColor Cyan
foreach ($repair in $needsRepair) {
    $uri = [System.Uri]$repair.Url
    $domain = $uri.Host
    $certName = $domain -replace '\.', '-'
    
    Write-Host "# Renew certificate for $domain" -ForegroundColor Yellow
    Write-Host "az keyvault certificate create --vault-name `"korenet-certificates`" --name `"$certName`" --policy `"@cert-policy.json`"" -ForegroundColor White
}

Write-Host "`n# 3. Update application gateway SSL certificates" -ForegroundColor Cyan
Write-Host 'az network application-gateway ssl-cert update --gateway-name "korenet-appgw" --resource-group "korenet-rg" --name "korenet-ssl" --cert-file "certificate.pfx"' -ForegroundColor White

Write-Host "`n# 4. Restart services to apply new certificates" -ForegroundColor Cyan
Write-Host 'az webapp restart --name "korenet-api" --resource-group "korenet-rg"' -ForegroundColor White

# Generate PowerShell repair script
$repairScript = @"
# KoreNet Certificate Repair Script
# Generated: $((Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))

Write-Host "🔧 Starting KoreNet certificate repair..." -ForegroundColor Green

# Check Azure CLI authentication
try {
    `$account = az account show | ConvertFrom-Json
    Write-Host "✅ Authenticated as: `$(`$account.user.name)" -ForegroundColor Green
} catch {
    Write-Host "❌ Please login to Azure CLI: az login" -ForegroundColor Red
    exit 1
}

# Repair actions for each failing site
"@

foreach ($repair in $needsRepair) {
    $uri = [System.Uri]$repair.Url
    $domain = $uri.Host
    
    $repairScript += @"

Write-Host "`n🔧 Repairing: $($repair.Name) ($domain)" -ForegroundColor Yellow

# Check if certificate exists in Key Vault
`$cert = az keyvault certificate show --vault-name "korenet-certificates" --name "$($domain -replace '\.', '-')" 2>`$null
if (`$cert) {
    Write-Host "   📄 Certificate found in Key Vault" -ForegroundColor Green
    # Renew certificate
    az keyvault certificate create --vault-name "korenet-certificates" --name "$($domain -replace '\.', '-')" --policy "@cert-policy.json"
} else {
    Write-Host "   ❌ Certificate not found, creating new one..." -ForegroundColor Yellow
    # Create new certificate
    az keyvault certificate create --vault-name "korenet-certificates" --name "$($domain -replace '\.', '-')" --policy "@cert-policy.json"
}

# Test connectivity after repair
try {
    `$response = Invoke-WebRequest -Uri "$($repair.Url)" -TimeoutSec 10
    Write-Host "   ✅ $($repair.Name) repair successful (Status: `$(`$response.StatusCode))" -ForegroundColor Green
} catch {
    Write-Host "   ⚠️  $($repair.Name) still has issues: `$(`$_.Exception.Message)" -ForegroundColor Yellow
}
"@
}

$repairScript += @"

Write-Host "`n🎉 Certificate repair process complete!" -ForegroundColor Green
Write-Host "Run connectivity test again to verify all sites are working." -ForegroundColor Cyan
"@

# Save repair script
$scriptFile = "Repair-KoreNetCertificates_$((Get-Date).ToString('yyyyMMdd_HHmmss')).ps1"
$repairScript | Out-File -FilePath $scriptFile -Encoding UTF8

Write-Host "💾 Repair script saved: $scriptFile" -ForegroundColor Cyan
Write-Host "Run this script with elevated privileges to apply certificate fixes." -ForegroundColor Yellow

# Generate summary report
$summary = @{
    timestamp = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ss.fffZ")
    sites_tested = $FailingSites.Count
    sites_working = ($RepairActions | Where-Object { $_.Status -eq "WORKING" }).Count
    sites_needing_repair = $needsRepair.Count
    repair_actions = $RepairActions
    repair_script = $scriptFile
}

$summaryFile = "certificate_repair_summary_$((Get-Date).ToString('yyyyMMdd_HHmmss')).json"
$summary | ConvertTo-Json -Depth 10 | Out-File -FilePath $summaryFile -Encoding UTF8

Write-Host "`n📊 SUMMARY" -ForegroundColor White
Write-Host "============" -ForegroundColor Gray
Write-Host "Sites tested: $($FailingSites.Count)" -ForegroundColor Cyan
Write-Host "Sites working: $(($RepairActions | Where-Object { $_.Status -eq "WORKING" }).Count)" -ForegroundColor Green  
Write-Host "Sites needing repair: $($needsRepair.Count)" -ForegroundColor Red
Write-Host "Summary report: $summaryFile" -ForegroundColor Cyan
Write-Host "Repair script: $scriptFile" -ForegroundColor Yellow

if ($needsRepair.Count -gt 0) {
    Write-Host "`n🚀 Next Steps:" -ForegroundColor Magenta
    Write-Host "1. Run the generated repair script: .\$scriptFile" -ForegroundColor White
    Write-Host "2. Verify Azure CLI is authenticated: az login" -ForegroundColor White
    Write-Host "3. Test connectivity after repairs" -ForegroundColor White
    Write-Host "4. Monitor certificate expiration dates" -ForegroundColor White
}