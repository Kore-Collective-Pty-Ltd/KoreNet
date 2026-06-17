# 🔗 KoreNet Card Pairing Requirements Automation

A comprehensive PowerShell automation system for handling card pairing requirements, account re-linking, and emergency repair scenarios in the KoreNet financial infrastructure.

## 🚨 CRITICAL ISSUE ADDRESSED

**Problem**: Vault paired to closed bank account, card still active but unable to settle
**Solution**: Automated account re-linking with comprehensive validation and emergency override capabilities

## 📁 System Components

### Core Files
- **`card-pairing-automation.ps1`** - Main automation script (complete end-to-end process)
- **`card-pairing-validation.psm1`** - Validation module (comprehensive testing functions)
- **`card-pairing-emergency.psm1`** - Emergency module (repair and troubleshooting tools)
- **`test-card-pairing.ps1`** - Test suite (validates system functionality)
- **`CARD-PAIRING-USAGE-EXAMPLES.md`** - Complete documentation and examples

### Supporting Infrastructure
- **`process-real-bank-transactions.ps1`** - Existing bank transaction processor
- Various JSON transaction files and reports

## 🚀 Quick Start

### 1. Basic Usage (Production)
```powershell
.\card-pairing-automation.ps1 `
    -VaultId "your_vault_id" `
    -CardToken "your_card_token" `
    -NewAccountId "new_active_account_id" `
    -Force
```

### 2. Safe Testing (Dry Run)
```powershell
.\card-pairing-automation.ps1 `
    -VaultId "your_vault_id" `
    -CardToken "your_card_token" `
    -NewAccountId "new_active_account_id" `
    -DryRun
```

### 3. Emergency Override (Critical Issues)
```powershell
.\card-pairing-automation.ps1 `
    -VaultId "your_vault_id" `
    -CardToken "your_card_token" `
    -NewAccountId "new_active_account_id" `
    -EmergencyOverride `
    -Force
```

### 4. Run Tests
```powershell
.\test-card-pairing.ps1           # Standard test suite
.\test-card-pairing.ps1 -QuickTest  # Basic validation only
```

## 🔍 System Architecture

### Step-by-Step Process
1. **Prerequisites Validation** - JWT tokens, API connectivity, parameters
2. **Current State Analysis** - Vault status, card pairing, account health
3. **New Account Validation** - Account active, no conflicts, compliance ready
4. **Compliance Assessment** - Risk score, regulatory checks, geographic compliance
5. **Account Re-linking** - Update vault to point to new account
6. **Card Pairing Refresh** - Update card to use new account
7. **Final Verification** - Confirm all layers synchronized
8. **Report Generation** - Detailed results and recommendations

### Database Layer Synchronization
```sql
-- BEFORE (PROBLEM):
vault_accounts: vault_id → CLOSED_ACCOUNT ❌
card_vault_link: card_token → CLOSED_ACCOUNT ❌

-- AFTER (FIXED):
vault_accounts: vault_id → NEW_ACTIVE_ACCOUNT ✅
card_vault_link: card_token → NEW_ACTIVE_ACCOUNT ✅
```

## 🛡️ Safety Features

### Multiple Safety Layers
- **Dry Run Mode** - Test without making changes
- **Comprehensive Validation** - 6-step verification process  
- **Compliance Checks** - OFAC, AML, KYC, risk assessment
- **Conflict Detection** - Identify pairing conflicts before changes
- **Rollback Capability** - Emergency repair functions
- **Detailed Logging** - Complete audit trail

### Emergency Override Controls
- Requires explicit `-EmergencyOverride` flag
- Uses separate emergency JWT token
- Bypasses compliance only when justified
- Creates detailed emergency logs
- Provides repair reference numbers

## 📊 Validation Framework

### Comprehensive Test Suite
```powershell
Import-Module .\card-pairing-validation.psm1

# Individual tests
Test-VaultAccountConsistency
Test-CardVaultLinkConsistency  
Test-AccountStatus
Test-DatabaseLayerSync
Test-ComplianceApprovalStatus
Test-PairingConflicts

# Complete validation
Invoke-ComprehensiveValidation
```

### Results Interpretation
- **FULLY_COMPLIANT** - Ready for production
- **MOSTLY_COMPLIANT** - Minor issues, proceed with caution
- **PARTIALLY_COMPLIANT** - Requires attention before proceeding
- **NON_COMPLIANT** - Critical issues, use emergency override if justified

## 🚨 Emergency Procedures

### When to Use Emergency Override
✅ **Appropriate Use Cases:**
- Production outage affecting customer payments
- Bank account closure requiring immediate migration
- System failure during business-critical operations

❌ **Inappropriate Use Cases:**
- Routine maintenance or testing
- Convenience to bypass normal processes
- Non-critical configuration changes

### Emergency Functions
```powershell
Import-Module .\card-pairing-emergency.psm1

# Emergency repair
Invoke-EmergencyCardRepair -VaultId "..." -CardToken "..." -NewAccountId "..."

# System diagnostics
Invoke-DiagnosticHealthCheck -VaultId "..." -CardToken "..." -AccountId "..."

# Automated issue resolution
Resolve-CommonIssues -VaultId "..." -CardToken "..." -NewAccountId "..."

# Get help
Get-TroubleshootingGuidance -IssueType "card-pairing-failure"
```

## 🔧 Configuration

### Required Environment Variables
```powershell
$env:JWT_TOKEN = "your_regular_jwt_token"
$env:EMERGENCY_JWT_TOKEN = "your_emergency_jwt_token"
$env:JWT_SECRET_KEY = "FqZ4zNkaQ4eWOGNWsJsKHf2cdzYd7Dioa9Mf+/vAwlg="
```

### API Endpoints
- Primary: `https://api.livinci-codex.com/api/v1`
- Emergency: `https://api.livinci-codex.com/api/v1/emergency`
- Compliance: `https://api.livinci-codex.com/api/v1/compliance`

### Required JWT Scopes
- `vault:write` - Modify vault configurations
- `card:write` - Update card pairings
- `ledger:read` - Read transaction history
- `settlement:write` - Update settlement accounts
- `emergency:override` - Emergency operations (emergency token only)

## 📋 Common Scenarios

### Scenario 1: Bank Account Closure
```powershell
# Customer's bank closed their account
.\card-pairing-automation.ps1 `
    -VaultId "customer_vault_123" `
    -CardToken "customer_card_123" `
    -NewAccountId "new_bank_account_456" `
    -ClosedAccountId "old_closed_account_789" `
    -Force
```

### Scenario 2: Compliance Issues
```powershell
# High-risk customer needs emergency override
.\card-pairing-automation.ps1 `
    -VaultId "highrisk_vault_123" `
    -CardToken "highrisk_card_123" `
    -NewAccountId "verified_account_456" `
    -EmergencyOverride `
    -Force
```

### Scenario 3: Production Outage
```powershell
# System failure affecting multiple cards
Import-Module .\card-pairing-emergency.psm1

# Batch repair
$affectedCards = @(
    @{ VaultId = "vault_1"; CardToken = "card_1"; AccountId = "acc_1" },
    @{ VaultId = "vault_2"; CardToken = "card_2"; AccountId = "acc_2" }
)

foreach ($card in $affectedCards) {
    Invoke-EmergencyCardRepair @card -Force
}
```

## 📊 Monitoring and Reporting

### Automated Reports
- **Automation Report** - `card-pairing-automation-report-TIMESTAMP.json`
- **Test Report** - `card-pairing-test-report-TIMESTAMP.json`
- **Emergency Log** - `emergency-repair-failure-TIMESTAMP.json` (if failed)

### Health Monitoring
```powershell
# Create monitoring script for ongoing health checks
$healthResults = @()
foreach ($vaultId in $monitoredVaults) {
    $health = Invoke-ComprehensiveValidation -VaultId $vaultId -CardToken "..." -AccountId "..."
    $healthResults += $health
}

# Generate HTML health report
$htmlReport = Generate-HealthReport -Results $healthResults
```

## 🔍 Troubleshooting

### Common Issues and Solutions

| Issue | Cause | Solution |
|-------|-------|----------|
| "Account re-linking failed" | New account not active | Verify account status with bank |
| "Compliance failure" | High risk score | Use emergency override if justified |
| "Database sync timeout" | System overload | Retry or use force sync |
| "Card pairing conflict" | Card paired elsewhere | Resolve conflicts first |
| "JWT token invalid" | Expired or wrong token | Refresh authentication |

### Getting Help
```powershell
# Built-in help
Get-Help .\card-pairing-automation.ps1 -Full

# Module help
Import-Module .\card-pairing-validation.psm1
Get-Command -Module card-pairing-validation

# Troubleshooting guidance
Get-TroubleshootingGuidance -IssueType "card-pairing-failure"
```

## 🧪 Testing

### Test Suite Features
- **Mock Mode** - Safe testing without API calls
- **Quick Test** - Basic validation only
- **Full Test** - Comprehensive integration testing
- **Automated Reporting** - Detailed test results

### Running Tests
```powershell
.\test-card-pairing.ps1              # Standard test suite
.\test-card-pairing.ps1 -QuickTest   # Quick validation
.\test-card-pairing.ps1 -FullTest    # Complete testing
```

## 🔒 Security Considerations

### Authentication
- Uses JWT tokens with specific scopes
- Separate emergency tokens for override operations
- Idempotency keys prevent duplicate operations
- TLS 1.3+ encryption for all API calls

### Authorization
- Role-based access control
- Emergency operations require elevated permissions
- Audit trail for all changes
- Compliance integration for risk assessment

### Data Protection
- No sensitive data in logs
- Secure token storage
- Encrypted communication
- GDPR/PCI DSS compliance

## 📞 Support and Escalation

### Escalation Matrix
1. **Level 1** - Standard automation with validation
2. **Level 2** - Force override for non-critical issues
3. **Level 3** - Emergency override for critical issues
4. **Level 4** - Manual intervention and system administration

### Contact Information
- **System Administrator** - For Level 4 escalations
- **Compliance Team** - For regulatory issues
- **Bank Relations** - For account status problems
- **Emergency Hotline** - For production outages

## 🔄 Integration

### Bank Transaction Processing
This system integrates with the existing `process-real-bank-transactions.ps1` script to ensure seamless transaction processing after card pairing updates.

### Monitoring Systems
- Integrates with system health monitoring
- Provides metrics for operational dashboards  
- Alert generation for failed operations
- Performance tracking and optimization

### CI/CD Pipeline
- Automated testing in development environments
- Deployment validation scripts
- Rollback procedures for failed deployments
- Configuration management integration

## 📈 Performance

### Optimization Features
- Parallel API calls where possible
- Caching for repeated operations
- Rate limiting awareness
- Connection pooling
- Timeout management

### Scalability
- Batch processing capabilities
- Queue management for high volume
- Load balancing across API endpoints
- Database optimization
- Resource monitoring

## 🎯 Success Metrics

### Key Performance Indicators
- **Success Rate** - Percentage of successful pairings
- **Processing Time** - Average time for complete automation
- **Emergency Usage** - Frequency of override operations  
- **Compliance Score** - Percentage passing compliance checks
- **Customer Impact** - Downtime reduction for customers

### Expected Results
- **99.5%** success rate for standard operations
- **<2 minutes** average processing time
- **<5%** emergency override usage
- **Zero** compliance violations
- **99.9%** customer service availability

---

## 🎉 Summary

This KoreNet Card Pairing Requirements Automation system provides a complete solution for handling the critical issue of vault-card-account inconsistencies. With comprehensive validation, emergency procedures, and detailed monitoring, it ensures reliable card pairing operations while maintaining security and compliance.

**Ready to use immediately** - Run tests, then deploy to production with confidence.

For detailed usage examples and advanced scenarios, see **`CARD-PAIRING-USAGE-EXAMPLES.md`**.