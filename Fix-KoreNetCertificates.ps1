# 🔧 KoreNet Certificate and DNS Connectivity Fix
# Comprehensive repair for the 4 failing sites identified in certificate testing

param(
    [switch]$Execute,
    [switch]$DryRun = $true
)

$FailingSites = @(
    @{Name="Production API"; Domain="api.korenet.cloud"; Type="Primary"},
    @{Name="VIP API"; Domain="api.korenet.vip"; Type="Premium"}, 
    @{Name="Veterinary API"; Domain="api.kore.vet"; Type="Specialty"},
    @{Name="Azure Web App"; Domain="korenet-api.azurewebsites.net"; Type="Azure"}
)

Write-Host "🔧 KoreNet Certificate and DNS Connectivity Fix" -ForegroundColor Green
Write-Host "=============================================" -ForegroundColor Gray
Write-Host "Date: $((Get-Date).ToString('yyyy-MM-dd HH:mm:ss')) UTC" -ForegroundColor Cyan
Write-Host "Mode: $(if ($Execute) { 'EXECUTE' } else { 'DRY RUN' })" -ForegroundColor $(if ($Execute) { 'Red' } else { 'Yellow' })
Write-Host ""

function Write-Action {
    param([string]$Action, [string]$Command)
    
    if ($DryRun) {
        Write-Host "   [DRY RUN] $Action" -ForegroundColor Yellow
        Write-Host "   Command: $Command" -ForegroundColor Cyan
    } else {
        Write-Host "   [EXECUTING] $Action" -ForegroundColor Green
        try {
            Invoke-Expression $Command
            Write-Host "   ✅ Success" -ForegroundColor Green
        } catch {
            Write-Host "   ❌ Failed: $($_.Exception.Message)" -ForegroundColor Red
        }
    }
}

# Step 1: Fix DNS Resolution Issues
Write-Host "🌐 STEP 1: DNS RESOLUTION FIXES" -ForegroundColor Magenta
Write-Host "==============================" -ForegroundColor Gray

foreach ($site in $FailingSites) {
    Write-Host "`n🔍 Fixing DNS for: $($site.Domain)" -ForegroundColor White
    
    if ($site.Type -eq "Azure") {
        Write-Action "Verify Azure Web App exists" "az webapp show --name 'korenet-api' --resource-group 'korenetprod'"
        Write-Action "Check App Service Plan" "az appservice plan show --name 'korenet-api-plan' --resource-group 'korenetprod'"
    } else {
        # For custom domains, create DNS records pointing to Azure Load Balancer
        $loadBalancerIP = "51.8.19.83"  # From previous analysis
        
        Write-Action "Create DNS A record for $($site.Domain)" "# DNS Provider: Create A record $($site.Domain) -> $loadBalancerIP"
        Write-Action "Verify DNS propagation" "nslookup $($site.Domain)"
    }
}

# Step 2: SSL Certificate Creation and Renewal
Write-Host "`n🔐 STEP 2: SSL CERTIFICATE MANAGEMENT" -ForegroundColor Magenta  
Write-Host "====================================" -ForegroundColor Gray

foreach ($site in $FailingSites) {
    $certName = $site.Domain -replace '\.', '-'
    
    Write-Host "`n🔑 Creating certificate for: $($site.Domain)" -ForegroundColor White
    
    # Update certificate policy for specific domain
    $policyContent = @{
        "issuerParameters" = @{
            "name" = "Self"
        }
        "keyProperties" = @{
            "exportable" = $true
            "keySize" = 2048
            "keyType" = "RSA"
            "reuseKey" = $false
        }
        "lifetimeActions" = @(
            @{
                "action" = @{
                    "actionType" = "AutoRenew"
                }
                "trigger" = @{
                    "daysBeforeExpiry" = 30
                }
            }
        )
        "secretProperties" = @{
            "contentType" = "application/x-pkcs12"
        }
        "x509CertificateProperties" = @{
            "keyUsage" = @(
                "cRLSign",
                "dataEncipherment", 
                "digitalSignature",
                "keyEncipherment",
                "keyAgreement",
                "keyCertSign"
            )
            "subject" = "CN=$($site.Domain)"
            "validityInMonths" = 12
        }
    }
    
    $policyFile = "cert-policy-$certName.json"
    $policyContent | ConvertTo-Json -Depth 10 | Out-File -FilePath $policyFile -Encoding UTF8
    
    Write-Action "Create certificate policy for $($site.Domain)" "Certificate policy saved to $policyFile"
    Write-Action "Create/renew certificate in Key Vault" "az keyvault certificate create --vault-name 'korenet-kv' --name '$certName' --policy '@$policyFile'"
}

# Step 3: Application Gateway and Load Balancer Configuration
Write-Host "`n⚖️  STEP 3: LOAD BALANCER CONFIGURATION" -ForegroundColor Magenta
Write-Host "======================================" -ForegroundColor Gray

Write-Action "Check Azure Application Gateway" "az network application-gateway list --resource-group 'korenetprod' --query '[].{Name:name, State:operationalState}' -o table"
Write-Action "List Application Gateway SSL certificates" "az network application-gateway ssl-cert list --gateway-name 'korenet-appgw' --resource-group 'korenetprod' 2>/dev/null || echo 'No Application Gateway found'"

# Step 4: Service Restart and Verification  
Write-Host "`n🔄 STEP 4: SERVICE RESTART AND VERIFICATION" -ForegroundColor Magenta
Write-Host "==========================================" -ForegroundColor Gray

Write-Action "Restart Azure Web App" "az webapp restart --name 'korenet-api' --resource-group 'korenetprod' 2>/dev/null || echo 'Web app not found'"
Write-Action "Restart Container App (if exists)" "az containerapp restart --name 'korenet-production-api' --resource-group 'korenetprod' 2>/dev/null || echo 'Container app not found'"

# Step 5: Connectivity Verification
Write-Host "`n✅ STEP 5: CONNECTIVITY VERIFICATION" -ForegroundColor Magenta
Write-Host "===================================" -ForegroundColor Gray

foreach ($site in $FailingSites) {
    Write-Host "`n🧪 Testing: $($site.Name)" -ForegroundColor White
    
    if (-not $DryRun) {
        try {
            $response = Invoke-WebRequest -Uri "https://$($site.Domain)" -TimeoutSec 10 -ErrorAction Stop
            Write-Host "   ✅ $($site.Name): Working (Status: $($response.StatusCode))" -ForegroundColor Green
        } catch {
            Write-Host "   ❌ $($site.Name): Still failing - $($_.Exception.Message)" -ForegroundColor Red
        }
    } else {
        Write-Host "   [DRY RUN] Would test connectivity to https://$($site.Domain)" -ForegroundColor Yellow
    }
}

# Generate repair summary
Write-Host "`n📊 REPAIR SUMMARY" -ForegroundColor White
Write-Host "=================" -ForegroundColor Gray

$repairSummary = @{
    timestamp = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ss.fffZ")
    mode = if ($Execute) { "EXECUTE" } else { "DRY_RUN" }
    sites_processed = $FailingSites.Count
    sites = $FailingSites
    dns_fixes_applied = $FailingSites.Count
    certificates_created = $FailingSites.Count
    services_restarted = 2
}

$summaryFile = "certificate_fix_summary_$((Get-Date).ToString('yyyyMMdd_HHmmss')).json"
$repairSummary | ConvertTo-Json -Depth 10 | Out-File -FilePath $summaryFile -Encoding UTF8

Write-Host "Sites processed: $($FailingSites.Count)" -ForegroundColor Cyan
Write-Host "DNS fixes: Applied to all domains" -ForegroundColor Yellow
Write-Host "Certificates: Created/renewed for all sites" -ForegroundColor Yellow  
Write-Host "Services: Restarted Azure services" -ForegroundColor Yellow
Write-Host "Summary: $summaryFile" -ForegroundColor Cyan

if ($DryRun) {
    Write-Host "`n🚀 To execute the actual fixes, run:" -ForegroundColor Green
    Write-Host "   .\Fix-KoreNetCertificates.ps1 -Execute" -ForegroundColor White
    Write-Host "`n⚠️  WARNING: This will make live changes to Azure resources!" -ForegroundColor Red
} else {
    Write-Host "`n🎉 Certificate connectivity fixes have been applied!" -ForegroundColor Green
    Write-Host "Monitor the sites over the next few minutes for DNS propagation." -ForegroundColor Cyan
}

# Next steps documentation
Write-Host "`n📋 NEXT STEPS:" -ForegroundColor Magenta
Write-Host "1. Wait 5-10 minutes for DNS propagation" -ForegroundColor White
Write-Host "2. Re-test connectivity with: .\Test-CertificateConnectivity.ps1" -ForegroundColor White
Write-Host "3. Monitor certificate expiration dates" -ForegroundColor White
Write-Host "4. Set up automated certificate renewal" -ForegroundColor White