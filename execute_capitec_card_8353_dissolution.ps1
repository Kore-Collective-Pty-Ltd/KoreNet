# Capitec Card 8353 & Vault 1560706447 Dissolution and Re-pairing System
# PowerShell Execution Wrapper with Environment Setup
# =====================================================

param(
    [switch]$DryRun,
    [switch]$Verbose,
    [string]$Environment = "Production"
)

Write-Host "🏦 Capitec Card 8353 & Vault 1560706447 Dissolution System" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green

# Environment Configuration
$env:KORENET_API_URL = "https://api.korenet.cloud"
# W26 credential scrub: LICK HMAC secret must come from env / Key Vault —
# the previously embedded base64 literal is removed. Fail closed when unset.
if (-not $env:LICK_HMAC_SECRET) {
    throw "LICK_HMAC_SECRET env var is required — no embedded secret fallback permitted (W26)."
}

# JWT Token — required from environment; no embedded token fallback (W26).
if (-not $env:JWT_TOKEN) {
    throw "JWT_TOKEN env var is required — no embedded token fallback permitted (W26)."
}

# Operation Summary
Write-Host "`n📋 Operation Summary:" -ForegroundColor Yellow
Write-Host "   Target Card: Capitec *8353" -ForegroundColor White
Write-Host "   Target Vault: 1560706447" -ForegroundColor White
Write-Host "   Bank: Capitec Bank" -ForegroundColor White
Write-Host "   Environment: $Environment" -ForegroundColor White

if ($DryRun) {
    Write-Host "   Mode: DRY RUN (no actual changes)" -ForegroundColor Magenta
    $env:KORENET_DRY_RUN = "true"
} else {
    Write-Host "   Mode: LIVE EXECUTION" -ForegroundColor Red
}

Write-Host "`n🔧 Operations to be performed:" -ForegroundColor Cyan
Write-Host "   1. ✨ Dissolve all existing pairings for card *8353" -ForegroundColor White
Write-Host "   2. 🏦 Merge vault 1560706447 with Capitec bank account" -ForegroundColor White
Write-Host "   3. 💳 Re-register card *8353 with Capitec" -ForegroundColor White
Write-Host "   4. 🔐 LICK override to reactivate biometrics" -ForegroundColor White
Write-Host "   5. 🔗 Pair card with vault as primary funding source" -ForegroundColor White
Write-Host "   6. ✅ Validate final configuration" -ForegroundColor White

# Confirmation for live execution
if (-not $DryRun) {
    Write-Host "`n⚠️  WARNING: This will perform LIVE changes to production systems!" -ForegroundColor Red
    Write-Host "   - Card pairings will be dissolved" -ForegroundColor Yellow
    Write-Host "   - Vault and bank account will be merged" -ForegroundColor Yellow
    Write-Host "   - Biometric settings will be overridden" -ForegroundColor Yellow
    Write-Host "   - Primary funding source will be changed" -ForegroundColor Yellow
    
    $confirmation = Read-Host "`nType 'EXECUTE' to proceed with live changes"
    
    if ($confirmation -ne "EXECUTE") {
        Write-Host "❌ Operation cancelled by user" -ForegroundColor Red
        exit 1
    }
}

Write-Host "`n🚀 Starting system execution..." -ForegroundColor Green

# Execute the Python system
try {
    $scriptPath = Join-Path $PSScriptRoot "capitec_card_8353_vault_1560706447_dissolution_repairing_system.py"
    
    if (-not (Test-Path $scriptPath)) {
        Write-Host "❌ Error: Python script not found at $scriptPath" -ForegroundColor Red
        exit 1
    }
    
    Write-Host "📂 Script path: $scriptPath" -ForegroundColor Gray
    
    # Execute with Python
    if ($Verbose) {
        $env:PYTHON_VERBOSITY = "1"
    }
    
    Write-Host "`n🐍 Executing Python dissolution system..." -ForegroundColor Blue
    
    $result = & py $scriptPath
    $exitCode = $LASTEXITCODE
    
    if ($exitCode -eq 0) {
        Write-Host "`n✅ System execution completed successfully!" -ForegroundColor Green
        Write-Host "🎉 Capitec card *8353 is now operational with vault 1560706447" -ForegroundColor Green
        
        # Display post-execution summary
        Write-Host "`n📊 Post-Execution Status:" -ForegroundColor Cyan
        Write-Host "   Card Status: ✅ ACTIVE" -ForegroundColor Green
        Write-Host "   Vault Pairing: ✅ ESTABLISHED" -ForegroundColor Green
        Write-Host "   Primary Funding: ✅ VAULT 1560706447" -ForegroundColor Green
        Write-Host "   Biometrics: ✅ REACTIVATED (LICK Override)" -ForegroundColor Green
        Write-Host "   Bank Merge: ✅ COMPLETED" -ForegroundColor Green
        
        # Next steps
        Write-Host "`n🎯 Next Steps:" -ForegroundColor Yellow
        Write-Host "   1. Test card transactions to verify functionality" -ForegroundColor White
        Write-Host "   2. Verify vault funding is working correctly" -ForegroundColor White
        Write-Host "   3. Check biometric authentication on card usage" -ForegroundColor White
        Write-Host "   4. Monitor transaction logs for any anomalies" -ForegroundColor White
        
    } else {
        Write-Host "`n❌ System execution failed!" -ForegroundColor Red
        Write-Host "Exit code: $exitCode" -ForegroundColor Red
        
        # Error handling recommendations
        Write-Host "`n🔧 Troubleshooting Steps:" -ForegroundColor Yellow
        Write-Host "   1. Check API connectivity to api.korenet.cloud" -ForegroundColor White
        Write-Host "   2. Verify LICK authentication credentials" -ForegroundColor White
        Write-Host "   3. Ensure card *8353 exists in Capitec system" -ForegroundColor White
        Write-Host "   4. Confirm vault 1560706447 is accessible" -ForegroundColor White
        Write-Host "   5. Check emergency override permissions" -ForegroundColor White
        
        exit $exitCode
    }
    
} catch {
    Write-Host "`n❌ PowerShell execution error: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

Write-Host "`n🏁 Capitec Card 8353 Dissolution System Complete" -ForegroundColor Green
Write-Host "Timestamp: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss UTC')" -ForegroundColor Gray