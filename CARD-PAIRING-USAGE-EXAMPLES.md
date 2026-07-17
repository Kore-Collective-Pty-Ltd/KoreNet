# KoreNet Card Pairing Requirements - Usage Examples & Documentation

## 🚀 Quick Start Guide

### Prerequisites Checklist
Before running card pairing automation, ensure you have:

✅ **Required Information:**
- Vault ID that needs account re-linking
- Card Token that needs pairing update  
- New Account ID (must be active)
- Valid JWT tokens (regular + emergency)

✅ **System Requirements:**
- PowerShell 5.1 or higher
- Network access to Livinci Codex APIs
- Appropriate permissions and API keys

✅ **API Endpoints Available:**
- https://api.livinci-codex.com/api/v1 (Primary)
- https://api.livinci-codex.com/api/v1/emergency (Emergency)
- https://api.livinci-codex.com/api/v1/compliance (Compliance)

## 📋 Complete Usage Examples

### Example 1: Basic Card Pairing Automation (Production)
```powershell
# Run complete card pairing automation
.\card-pairing-automation.ps1 `
    -VaultId "vault_7f2e9a1b-4c8d-4e5f-9a0b-1c2d3e4f5a6b" `
    -CardToken "card_3k9j2h5g-8f7e-4a2b-9c8d-7e6f5a4b3c2d" `
    -NewAccountId "acc_5m8n7b4c-2d1e-4f5a-8b9c-6d7e8f9a0b1c" `
    -Force

# Expected output:
# 🔗 KoreNet Card Pairing Requirements Automation v1.0.0
# ==========================================================
# 🔍 STEP 1: Validating Prerequisites
# ✅ Required parameters provided
# ✅ API connectivity confirmed
# ✅ JWT token has all required scopes
# ...
# 🎉 CARD PAIRING AUTOMATION COMPLETED SUCCESSFULLY
# ✅ Card successfully paired to new account: acc_5m8n7b4c-2d1e-4f5a-8b9c-6d7e8f9a0b1c
```

### Example 2: Dry Run Testing
```powershell
# Test the automation without making changes
.\card-pairing-automation.ps1 `
    -VaultId "vault_7f2e9a1b-4c8d-4e5f-9a0b-1c2d3e4f5a6b" `
    -CardToken "card_3k9j2h5g-8f7e-4a2b-9c8d-7e6f5a4b3c2d" `
    -NewAccountId "acc_5m8n7b4c-2d1e-4f5a-8b9c-6d7e8f9a0b1c" `
    -DryRun

# Expected output:
# 🧪 DRY RUN: Would execute account re-linking
# 🧪 DRY RUN: Would refresh card pairing
# 🧪 DRY RUN COMPLETED - No changes were made
```

### Example 3: Emergency Override (Critical Issues)
```powershell
# Use emergency override for critical production issues
.\card-pairing-automation.ps1 `
    -VaultId "vault_7f2e9a1b-4c8d-4e5f-9a0b-1c2d3e4f5a6b" `
    -CardToken "card_3k9j2h5g-8f7e-4a2b-9c8d-7e6f5a4b3c2d" `
    -NewAccountId "acc_5m8n7b4c-2d1e-4f5a-8b9c-6d7e8f9a0b1c" `
    -EmergencyOverride `
    -Force

# This bypasses:
# - Compliance checks
# - Risk assessments  
# - Velocity limits
# - Manual approval workflows
```

## 🔧 Advanced Validation and Troubleshooting

### Example 4: Comprehensive Validation Only
```powershell
# Import validation module
Import-Module .\card-pairing-validation.psm1

# Run comprehensive validation
$validationResults = Invoke-ComprehensiveValidation `
    -VaultId "vault_7f2e9a1b-4c8d-4e5f-9a0b-1c2d3e4f5a6b" `
    -CardToken "card_3k9j2h5g-8f7e-4a2b-9c8d-7e6f5a4b3c2d" `
    -AccountId "acc_5m8n7b4c-2d1e-4f5a-8b9c-6d7e8f9a0b1c" `
    -JwtToken $env:JWT_TOKEN

# Check results
if ($validationResults.OverallStatus -eq "FULLY_COMPLIANT") {
    Write-Host "✅ All validation tests passed!" -ForegroundColor Green
} else {
    Write-Host "⚠️  Issues found: $($validationResults.Recommendations -join '; ')" -ForegroundColor Yellow
}
```

### Example 5: Individual Component Testing
```powershell
# Import validation module
Import-Module .\card-pairing-validation.psm1

# Test specific components
$vaultTest = Test-VaultAccountConsistency `
    -VaultId "vault_7f2e9a1b-4c8d-4e5f-9a0b-1c2d3e4f5a6b" `
    -ExpectedAccountId "acc_5m8n7b4c-2d1e-4f5a-8b9c-6d7e8f9a0b1c" `
    -JwtToken $env:JWT_TOKEN

$cardTest = Test-CardVaultLinkConsistency `
    -CardToken "card_3k9j2h5g-8f7e-4a2b-9c8d-7e6f5a4b3c2d" `
    -VaultId "vault_7f2e9a1b-4c8d-4e5f-9a0b-1c2d3e4f5a6b" `
    -ExpectedAccountId "acc_5m8n7b4c-2d1e-4f5a-8b9c-6d7e8f9a0b1c" `
    -JwtToken $env:JWT_TOKEN

$accountTest = Test-AccountStatus `
    -AccountId "acc_5m8n7b4c-2d1e-4f5a-8b9c-6d7e8f9a0b1c" `
    -JwtToken $env:JWT_TOKEN

Write-Host "Vault Consistent: $($vaultTest.IsConsistent)"
Write-Host "Card Consistent: $($cardTest.IsConsistent)"  
Write-Host "Account Active: $($accountTest.IsActive)"
```

## 🚨 Emergency Procedures

### Example 6: Emergency Card Repair
```powershell
# Import emergency module
Import-Module .\card-pairing-emergency.psm1

# Execute emergency repair (requires emergency JWT)
$emergencyResult = Invoke-EmergencyCardRepair `
    -VaultId "vault_7f2e9a1b-4c8d-4e5f-9a0b-1c2d3e4f5a6b" `
    -CardToken "card_3k9j2h5g-8f7e-4a2b-9c8d-7e6f5a4b3c2d" `
    -NewAccountId "acc_5m8n7b4c-2d1e-4f5a-8b9c-6d7e8f9a0b1c" `
    -EmergencyReason "Production outage - card payments failing" `
    -EmergencyJwtToken $env:EMERGENCY_JWT_TOKEN `
    -Force

if ($emergencyResult.Success) {
    Write-Host "🆘 Emergency repair successful: $($emergencyResult.EmergencyReference)" -ForegroundColor Green
} else {
    Write-Host "💥 Emergency repair failed: $($emergencyResult.Error)" -ForegroundColor Red
}
```

### Example 7: System Diagnostics
```powershell
# Import emergency module
Import-Module .\card-pairing-emergency.psm1

# Run comprehensive diagnostics
$diagnostics = Invoke-DiagnosticHealthCheck `
    -VaultId "vault_7f2e9a1b-4c8d-4e5f-9a0b-1c2d3e4f5a6b" `
    -CardToken "card_3k9j2h5g-8f7e-4a2b-9c8d-7e6f5a4b3c2d" `
    -AccountId "acc_5m8n7b4c-2d1e-4f5a-8b9c-6d7e8f9a0b1c" `
    -JwtToken $env:JWT_TOKEN

# Review recommendations
foreach ($action in $diagnostics.RecommendedActions) {
    Write-Host "💡 $action" -ForegroundColor Yellow
}
```

### Example 8: Automated Issue Resolution
```powershell
# Import emergency module
Import-Module .\card-pairing-emergency.psm1

# Try to resolve common issues automatically
$resolutionResults = Resolve-CommonIssues `
    -VaultId "vault_7f2e9a1b-4c8d-4e5f-9a0b-1c2d3e4f5a6b" `
    -CardToken "card_3k9j2h5g-8f7e-4a2b-9c8d-7e6f5a4b3c2d" `
    -NewAccountId "acc_5m8n7b4c-2d1e-4f5a-8b9c-6d7e8f9a0b1c" `
    -JwtToken $env:JWT_TOKEN

Write-Host "Resolved: $($resolutionResults.ResolvedIssues.Count) issues"
Write-Host "Failed: $($resolutionResults.FailedResolutions.Count) resolutions"
```

### Example 9: Get Troubleshooting Guidance
```powershell
# Import emergency module
Import-Module .\card-pairing-emergency.psm1

# Get guidance for specific issues
$guidance = Get-TroubleshootingGuidance -IssueType "card-pairing-failure"

Write-Host "Issue: $($guidance.Description)"
Write-Host "Causes: $($guidance.CommonCauses -join ', ')"
Write-Host "Emergency: $($guidance.EmergencyProcedure)"
```

## 🔄 Real-World Scenarios

### Scenario 1: Bank Account Closure
```powershell
# Customer's bank account was closed unexpectedly
# Need to update vault and card pairing to new account

# Step 1: Validate new account is ready
Import-Module .\card-pairing-validation.psm1
$newAccountTest = Test-AccountStatus -AccountId "acc_new_active_account" -JwtToken $env:JWT_TOKEN

if (-not $newAccountTest.IsActive) {
    Write-Host "❌ New account is not active: $($newAccountTest.Status)" -ForegroundColor Red
    exit 1
}

# Step 2: Run full automation
.\card-pairing-automation.ps1 `
    -VaultId "vault_customer_123" `
    -CardToken "card_customer_123" `
    -NewAccountId "acc_new_active_account" `
    -ClosedAccountId "acc_old_closed_account" `
    -Force

# Step 3: Verify success
$finalValidation = Invoke-ComprehensiveValidation `
    -VaultId "vault_customer_123" `
    -CardToken "card_customer_123" `
    -AccountId "acc_new_active_account" `
    -JwtToken $env:JWT_TOKEN

if ($finalValidation.OverallStatus -eq "FULLY_COMPLIANT") {
    Write-Host "✅ Bank account migration completed successfully" -ForegroundColor Green
} else {
    Write-Host "⚠️  Migration completed with issues: $($finalValidation.Recommendations -join '; ')" -ForegroundColor Yellow
}
```

### Scenario 2: Compliance Failure Recovery
```powershell
# Card pairing failed due to compliance issues
# Need to address compliance or use emergency override

# Step 1: Check compliance status
Import-Module .\card-pairing-validation.psm1
$complianceStatus = Test-ComplianceApprovalStatus `
    -CardToken "card_high_risk_123" `
    -VaultId "vault_high_risk_123" `
    -JwtToken $env:JWT_TOKEN

if (-not $complianceStatus.OverallCompliant) {
    Write-Host "❌ Compliance issues found:" -ForegroundColor Red
    Write-Host "   Risk Score: $($complianceStatus.RiskScore)/100" -ForegroundColor Red
    Write-Host "   Regulatory Status: $($complianceStatus.RegulatoryStatus)" -ForegroundColor Red
    
    # Option 1: Wait for manual review
    if ($complianceStatus.RequiresManualReview) {
        Write-Host "⏳ Waiting for manual compliance review..." -ForegroundColor Yellow
        # Monitor compliance status until approved
    }
    
    # Option 2: Emergency override (if justified)
    $emergencyJustification = "Critical customer payment - urgent business need"
    Write-Host "🚨 Using emergency override: $emergencyJustification" -ForegroundColor Yellow
    
    .\card-pairing-automation.ps1 `
        -VaultId "vault_high_risk_123" `
        -CardToken "card_high_risk_123" `
        -NewAccountId "acc_verified_account" `
        -EmergencyOverride `
        -Force
}
```

### Scenario 3: Production Outage Recovery
```powershell
# Multiple card pairings broken during system outage
# Need to restore service quickly

# Step 1: System diagnostics
Import-Module .\card-pairing-emergency.psm1
$systemHealth = Invoke-DiagnosticHealthCheck `
    -VaultId "vault_any" `
    -CardToken "card_any" `
    -AccountId "acc_any" `
    -JwtToken $env:JWT_TOKEN

if ($systemHealth.RecommendedActions.Count -gt 0) {
    Write-Host "🔧 System issues detected, attempting resolution..." -ForegroundColor Yellow
    $commonIssuesFixed = Resolve-CommonIssues `
        -VaultId "vault_any" `
        -CardToken "card_any" `  
        -NewAccountId "acc_any" `
        -JwtToken $env:JWT_TOKEN
    
    Write-Host "Resolved $($commonIssuesFixed.ResolvedIssues.Count) system issues" -ForegroundColor Green
}

# Step 2: Batch repair affected cards
$affectedCards = @(
    @{ VaultId = "vault_1"; CardToken = "card_1"; AccountId = "acc_1" },
    @{ VaultId = "vault_2"; CardToken = "card_2"; AccountId = "acc_2" },
    @{ VaultId = "vault_3"; CardToken = "card_3"; AccountId = "acc_3" }
)

foreach ($cardInfo in $affectedCards) {
    Write-Host "🔄 Repairing card: $($cardInfo.CardToken)" -ForegroundColor Cyan
    
    # Emergency repair for speed
    $repairResult = Invoke-EmergencyCardRepair `
        -VaultId $cardInfo.VaultId `
        -CardToken $cardInfo.CardToken `
        -NewAccountId $cardInfo.AccountId `
        -EmergencyReason "Production outage recovery" `
        -EmergencyJwtToken $env:EMERGENCY_JWT_TOKEN `
        -Force
    
    if ($repairResult.Success) {
        Write-Host "✅ Card $($cardInfo.CardToken) repaired" -ForegroundColor Green
    } else {
        Write-Host "❌ Card $($cardInfo.CardToken) repair failed: $($repairResult.Error)" -ForegroundColor Red
    }
}

Write-Host "🎉 Production outage recovery completed" -ForegroundColor Green
```

## 📊 Monitoring and Reporting

### Example 10: Automated Monitoring Script
```powershell
# Create monitoring script for ongoing card pairing health
# Run this periodically to catch issues early

param(
    [string[]]$VaultIds = @(),
    [string[]]$CardTokens = @(),
    [string]$ReportPath = "card-pairing-health-report.html"
)

Import-Module .\card-pairing-validation.psm1

$healthReport = @{
    Timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    TotalChecked = 0
    HealthyPairings = 0
    IssuesFound = 0
    CriticalIssues = 0
    Details = @()
}

for ($i = 0; $i -lt $VaultIds.Count; $i++) {
    $vaultId = $VaultIds[$i]
    $cardToken = $CardTokens[$i]
    
    # Get current account from vault
    $vaultResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/vaults/$vaultId" -Headers @{"Authorization" = "Bearer $env:JWT_TOKEN"}
    $currentAccountId = $vaultResponse.account_id
    
    # Run validation
    $validation = Invoke-ComprehensiveValidation `
        -VaultId $vaultId `
        -CardToken $cardToken `
        -AccountId $currentAccountId `
        -JwtToken $env:JWT_TOKEN
    
    $healthReport.TotalChecked++
    
    if ($validation.OverallStatus -eq "FULLY_COMPLIANT") {
        $healthReport.HealthyPairings++
    } else {
        $healthReport.IssuesFound++
        if ($validation.OverallStatus -eq "NON_COMPLIANT") {
            $healthReport.CriticalIssues++
        }
    }
    
    $healthReport.Details += @{
        VaultId = $vaultId
        CardToken = $cardToken
        AccountId = $currentAccountId
        Status = $validation.OverallStatus
        PassedTests = $validation.PassedTests
        TotalTests = $validation.TotalTests
        Recommendations = $validation.Recommendations
    }
}

# Generate HTML report
$htmlReport = @"
<!DOCTYPE html>
<html>
<head>
    <title>KoreNet Card Pairing Health Report</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; }
        .header { background-color: #2c5aa0; color: white; padding: 15px; border-radius: 5px; }
        .summary { background-color: #f5f5f5; padding: 15px; margin: 20px 0; border-radius: 5px; }
        .healthy { color: #28a745; }
        .warning { color: #ffc107; }
        .critical { color: #dc3545; }
        .detail { border: 1px solid #ddd; margin: 10px 0; padding: 10px; border-radius: 5px; }
    </style>
</head>
<body>
    <div class="header">
        <h1>🔗 KoreNet Card Pairing Health Report</h1>
        <p>Generated: $($healthReport.Timestamp)</p>
    </div>
    
    <div class="summary">
        <h2>📊 Summary</h2>
        <p><strong>Total Checked:</strong> $($healthReport.TotalChecked)</p>
        <p><strong class="healthy">Healthy Pairings:</strong> $($healthReport.HealthyPairings)</p>
        <p><strong class="warning">Issues Found:</strong> $($healthReport.IssuesFound)</p>
        <p><strong class="critical">Critical Issues:</strong> $($healthReport.CriticalIssues)</p>
    </div>
    
    <h2>📋 Detailed Results</h2>
"@

foreach ($detail in $healthReport.Details) {
    $statusClass = switch ($detail.Status) {
        "FULLY_COMPLIANT" { "healthy" }
        "MOSTLY_COMPLIANT" { "warning" }
        "PARTIALLY_COMPLIANT" { "warning" }
        "NON_COMPLIANT" { "critical" }
    }
    
    $htmlReport += @"
    <div class="detail">
        <h3>Vault: $($detail.VaultId)</h3>
        <p><strong>Card:</strong> $($detail.CardToken)</p>
        <p><strong>Account:</strong> $($detail.AccountId)</p>
        <p><strong>Status:</strong> <span class="$statusClass">$($detail.Status)</span></p>
        <p><strong>Tests:</strong> $($detail.PassedTests)/$($detail.TotalTests)</p>
"@
    
    if ($detail.Recommendations.Count -gt 0) {
        $htmlReport += "<p><strong>Recommendations:</strong></p><ul>"
        foreach ($rec in $detail.Recommendations) {
            $htmlReport += "<li>$rec</li>"
        }
        $htmlReport += "</ul>"
    }
    
    $htmlReport += "</div>"
}

$htmlReport += @"
</body>
</html>
"@

$htmlReport | Out-File -FilePath $ReportPath -Encoding UTF8
Write-Host "📋 Health report generated: $ReportPath" -ForegroundColor Green

# Return summary for automated processing
return $healthReport
```

## 🔑 Environment Variables

Set these environment variables for seamless operation:

```powershell
# Authentication tokens
$env:JWT_TOKEN = "your_regular_jwt_token_here"
$env:EMERGENCY_JWT_TOKEN = "your_emergency_jwt_token_here"

# API endpoints (optional - defaults provided)
$env:API_BASE_URL = "https://api.livinci-codex.com/api/v1"
$env:EMERGENCY_API_URL = "https://api.livinci-codex.com/api/v1/emergency"

# Bank API keys (for transaction processing)
$env:DEUTSCHEBANK_API_KEY = "your_deutschebank_api_key"
$env:CITIBANK_API_KEY = "your_citibank_api_key"
$env:STANDARDBANK_API_KEY = "your_standardbank_api_key"
# ... (other bank API keys)
```

## 📞 Support and Escalation

### When to Use Emergency Override
- ✅ Production outage affecting customer payments
- ✅ Bank account closure requiring immediate migration  
- ✅ System failure during business-critical operations
- ❌ Routine maintenance or testing
- ❌ Convenience to bypass normal processes

### Escalation Matrix
1. **Level 1 - Standard Process**: Use regular automation with validation
2. **Level 2 - Force Override**: Use -Force flag to skip non-critical validations
3. **Level 3 - Emergency Override**: Use -EmergencyOverride for critical issues
4. **Level 4 - Manual Intervention**: Contact system administrators

### Getting Help
```powershell
# Get help for main automation script
Get-Help .\card-pairing-automation.ps1 -Full

# Get help for validation functions
Import-Module .\card-pairing-validation.psm1
Get-Command -Module card-pairing-validation

# Get help for emergency functions  
Import-Module .\card-pairing-emergency.psm1
Get-Command -Module card-pairing-emergency

# Get troubleshooting guidance
Get-TroubleshootingGuidance -IssueType "card-pairing-failure"
```

---

## 🎯 Summary

This comprehensive card pairing automation system provides:

1. **🔗 Main Automation** (`card-pairing-automation.ps1`) - Complete end-to-end process
2. **🔍 Validation Module** (`card-pairing-validation.psm1`) - Comprehensive testing and verification
3. **🚨 Emergency Module** (`card-pairing-emergency.psm1`) - Emergency repair and troubleshooting
4. **📖 Documentation** (this file) - Complete usage examples and guidance

Use this system to handle any card pairing scenario from routine account updates to emergency production recovery. The modular design allows you to use individual components as needed while the main automation script provides a complete solution for most scenarios.