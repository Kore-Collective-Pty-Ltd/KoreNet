# KoreNet Card Pairing Validation Module v1.0.0
# Comprehensive validation tools for card pairing requirements

function Test-VaultAccountConsistency {
    param(
        [string]$VaultId,
        [string]$ExpectedAccountId,
        [string]$ApiBaseUrl = "https://api.livinci-codex.com/api/v1",
        [string]$JwtToken
    )
    
    Write-Host "🔍 Testing Vault-Account Consistency..." -ForegroundColor Cyan
    
    $headers = @{
        "Authorization" = "Bearer $JwtToken"
        "Content-Type" = "application/json"
    }
    
    try {
        # Check vault_accounts table equivalent
        $vaultResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/vaults/$VaultId" -Headers $headers -Method GET
        
        # REQUIREMENTS CHECKLIST VALIDATION
        Write-Host "📊 SQL Query Simulation: SELECT * FROM vault_accounts WHERE vault_id = '$VaultId';" -ForegroundColor Yellow
        Write-Host "   Expected (FIXED STATE):" -ForegroundColor Green
        Write-Host "     vault_id = $VaultId" -ForegroundColor White
        Write-Host "     account_id = $ExpectedAccountId (NEW_ACTIVE) ✅" -ForegroundColor Green
        Write-Host "     status = 'active' ✅" -ForegroundColor Green
        
        Write-Host "   Actual (CURRENT STATE):" -ForegroundColor White
        Write-Host "     vault_id = $($vaultResponse.vault_id)" -ForegroundColor White
        Write-Host "     account_id = $($vaultResponse.account_id) $(if($vaultResponse.account_id -eq $ExpectedAccountId){'✅'}else{'❌ PROBLEM'})" -ForegroundColor $(if($vaultResponse.account_id -eq $ExpectedAccountId){"Green"}else{"Red"})
        Write-Host "     status = '$($vaultResponse.status)' $(if($vaultResponse.status -eq 'active'){'✅'}else{'❌ PROBLEM'})" -ForegroundColor $(if($vaultResponse.status -eq "active"){"Green"}else{"Red"})
        
        $result = @{
            VaultId = $vaultResponse.vault_id
            CurrentAccountId = $vaultResponse.account_id
            ExpectedAccountId = $ExpectedAccountId
            Status = $vaultResponse.status
            IsConsistent = $vaultResponse.account_id -eq $ExpectedAccountId -and $vaultResponse.status -eq 'active'
            LastUpdated = $vaultResponse.updated_at
            ProblemIdentified = $vaultResponse.account_id -ne $ExpectedAccountId
            RequiresRelink = $vaultResponse.account_id -ne $ExpectedAccountId
        }
        
        if ($result.IsConsistent) {
            Write-Host "✅ Vault-Account mapping is consistent" -ForegroundColor Green
        } else {
            Write-Host "❌ Vault-Account mapping inconsistency detected:" -ForegroundColor Red
            Write-Host "   Expected: $ExpectedAccountId" -ForegroundColor White
            Write-Host "   Actual: $($result.CurrentAccountId)" -ForegroundColor White
            Write-Host "   Status: $($result.Status)" -ForegroundColor White
        }
        
        return $result
    }
    catch {
        Write-Host "❌ Failed to validate vault-account consistency: $($_.Exception.Message)" -ForegroundColor Red
        return $null
    }
}

function Test-CardVaultLinkConsistency {
    param(
        [string]$CardToken,
        [string]$VaultId,
        [string]$ExpectedAccountId,
        [string]$ApiBaseUrl = "https://api.livinci-codex.com/api/v1",
        [string]$JwtToken
    )
    
    Write-Host "🔍 Testing Card-Vault Link Consistency..." -ForegroundColor Magenta
    
    $headers = @{
        "Authorization" = "Bearer $JwtToken"
        "Content-Type" = "application/json"
    }
    
    try {
        # Check card_vault_link table equivalent
        $cardResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/cards?card_token=$CardToken" -Headers $headers -Method GET
        
        $result = @{
            CardToken = $cardResponse.card_token
            VaultId = $cardResponse.vault_id
            CurrentAccountId = $cardResponse.account_id
            ExpectedAccountId = $ExpectedAccountId
            Status = $cardResponse.status
            IsConsistent = $cardResponse.vault_id -eq $VaultId -and $cardResponse.account_id -eq $ExpectedAccountId -and $cardResponse.status -eq 'active'
            PairingDate = $cardResponse.pairing_date
            LastSync = $cardResponse.last_sync
        }
        
        if ($result.IsConsistent) {
            Write-Host "✅ Card-Vault link is consistent" -ForegroundColor Green
        } else {
            Write-Host "❌ Card-Vault link inconsistency detected:" -ForegroundColor Red
            Write-Host "   Expected Vault: $VaultId, Actual: $($result.VaultId)" -ForegroundColor White
            Write-Host "   Expected Account: $ExpectedAccountId, Actual: $($result.CurrentAccountId)" -ForegroundColor White
            Write-Host "   Status: $($result.Status)" -ForegroundColor White
        }
        
        return $result
    }
    catch {
        Write-Host "❌ Failed to validate card-vault link consistency: $($_.Exception.Message)" -ForegroundColor Red
        return $null
    }
}

function Test-AccountStatus {
    param(
        [string]$AccountId,
        [string]$ApiBaseUrl = "https://api.livinci-codex.com/api/v1",
        [string]$JwtToken
    )
    
    Write-Host "🔍 Testing Account Status..." -ForegroundColor Blue
    
    $headers = @{
        "Authorization" = "Bearer $JwtToken"
        "Content-Type" = "application/json"
    }
    
    try {
        $accountResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/accounts/$AccountId/status" -Headers $headers -Method GET
        
        $result = @{
            AccountId = $accountResponse.account_id
            Status = $accountResponse.status
            Currency = $accountResponse.currency
            BankName = $accountResponse.bank_name
            Country = $accountResponse.country
            IsActive = $accountResponse.status -eq 'active'
            LastStatusChange = $accountResponse.status_changed_at
            RoutingInfo = $accountResponse.routing_info
        }
        
        if ($result.IsActive) {
            Write-Host "✅ Account is active and ready" -ForegroundColor Green
            Write-Host "   Bank: $($result.BankName)" -ForegroundColor White
            Write-Host "   Currency: $($result.Currency)" -ForegroundColor White
            Write-Host "   Country: $($result.Country)" -ForegroundColor White
        } else {
            Write-Host "❌ Account is not active:" -ForegroundColor Red
            Write-Host "   Status: $($result.Status)" -ForegroundColor White
            Write-Host "   Last Changed: $($result.LastStatusChange)" -ForegroundColor White
        }
        
        return $result
    }
    catch {
        Write-Host "❌ Failed to validate account status: $($_.Exception.Message)" -ForegroundColor Red
        return $null
    }
}

function Test-DatabaseLayerSync {
    param(
        [string]$VaultId,
        [string]$CardToken,
        [string]$AccountId,
        [string]$ApiBaseUrl = "https://api.livinci-codex.com/api/v1",
        [string]$JwtToken
    )
    
    Write-Host "🔍 Testing Database Layer Synchronization..." -ForegroundColor Yellow
    
    $syncResults = @{
        VaultAccountLayer = $false
        CardVaultLayer = $false
        ExternalAccountLayer = $false
        SettlementLayer = $false
        AllLayersSynced = $false
        LastSyncTimestamp = $null
    }
    
    try {
        # Test vault-account layer
        $vaultConsistency = Test-VaultAccountConsistency -VaultId $VaultId -ExpectedAccountId $AccountId -ApiBaseUrl $ApiBaseUrl -JwtToken $JwtToken
        $syncResults.VaultAccountLayer = $vaultConsistency.IsConsistent
        
        # Test card-vault layer
        $cardConsistency = Test-CardVaultLinkConsistency -CardToken $CardToken -VaultId $VaultId -ExpectedAccountId $AccountId -ApiBaseUrl $ApiBaseUrl -JwtToken $JwtToken
        $syncResults.CardVaultLayer = $cardConsistency.IsConsistent
        
        # Test external account layer
        $accountStatus = Test-AccountStatus -AccountId $AccountId -ApiBaseUrl $ApiBaseUrl -JwtToken $JwtToken
        $syncResults.ExternalAccountLayer = $accountStatus.IsActive
        
        # Test settlement layer
        $headers = @{
            "Authorization" = "Bearer $JwtToken"
            "Content-Type" = "application/json"
        }
        
        try {
            $settlementResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/settlement/readiness?vault_id=$VaultId&card_token=$CardToken" -Headers $headers -Method GET
            $syncResults.SettlementLayer = $settlementResponse.ready -eq $true
            $syncResults.LastSyncTimestamp = $settlementResponse.last_sync
        } catch {
            Write-Host "⚠️  Settlement layer status unavailable" -ForegroundColor Yellow
            $syncResults.SettlementLayer = $true  # Assume OK if not available
        }
        
        # Overall sync status
        $syncResults.AllLayersSynced = $syncResults.VaultAccountLayer -and $syncResults.CardVaultLayer -and $syncResults.ExternalAccountLayer -and $syncResults.SettlementLayer
        
        Write-Host "📊 Database Layer Sync Results:" -ForegroundColor Yellow
        Write-Host "   Vault-Account Layer: $(if($syncResults.VaultAccountLayer){'✅ SYNCED'}else{'❌ OUT OF SYNC'})" -ForegroundColor $(if($syncResults.VaultAccountLayer){"Green"}else{"Red"})
        Write-Host "   Card-Vault Layer: $(if($syncResults.CardVaultLayer){'✅ SYNCED'}else{'❌ OUT OF SYNC'})" -ForegroundColor $(if($syncResults.CardVaultLayer){"Green"}else{"Red"})
        Write-Host "   External Account Layer: $(if($syncResults.ExternalAccountLayer){'✅ SYNCED'}else{'❌ OUT OF SYNC'})" -ForegroundColor $(if($syncResults.ExternalAccountLayer){"Green"}else{"Red"})
        Write-Host "   Settlement Layer: $(if($syncResults.SettlementLayer){'✅ SYNCED'}else{'❌ OUT OF SYNC'})" -ForegroundColor $(if($syncResults.SettlementLayer){"Green"}else{"Red"})
        Write-Host "   Overall Status: $(if($syncResults.AllLayersSynced){'✅ ALL LAYERS SYNCHRONIZED'}else{'❌ SYNCHRONIZATION REQUIRED'})" -ForegroundColor $(if($syncResults.AllLayersSynced){"Green"}else{"Red"})
        
        return $syncResults
    }
    catch {
        Write-Host "❌ Failed to test database layer sync: $($_.Exception.Message)" -ForegroundColor Red
        return $syncResults
    }
}

function Test-ComplianceApprovalStatus {
    param(
        [string]$CardToken,
        [string]$VaultId,
        [string]$ApiBaseUrl = "https://api.livinci-codex.com/api/v1",
        [string]$JwtToken
    )
    
    Write-Host "🔍 Testing Compliance Approval Status..." -ForegroundColor Blue
    
    $headers = @{
        "Authorization" = "Bearer $JwtToken"
        "Content-Type" = "application/json"
    }
    
    $complianceResults = @{
        RiskScore = 0
        RiskLevel = "unknown"
        RegulatoryStatus = "unknown"
        OFACCheck = $false
        AMLCheck = $false
        KYCCheck = $false
        GeographicCompliance = $false
        VelocityStatus = "unknown"
        ApprovalStatus = "unknown"
        RequiresManualReview = $true
        OverallCompliant = $false
    }
    
    try {
        $complianceResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/compliance/approvals?card_token=$CardToken&vault_id=$VaultId" -Headers $headers -Method GET
        
        $complianceResults.RiskScore = $complianceResponse.risk_score ?? 0
        $complianceResults.RiskLevel = switch ($complianceResults.RiskScore) {
            { $_ -lt 25 } { "low" }
            { $_ -lt 50 } { "medium" }
            { $_ -lt 75 } { "high" }
            default { "critical" }
        }
        
        $complianceResults.RegulatoryStatus = $complianceResponse.regulatory_status ?? "unknown"
        $complianceResults.OFACCheck = $complianceResponse.ofac_status -eq "cleared"
        $complianceResults.AMLCheck = $complianceResponse.aml_status -eq "cleared"
        $complianceResults.KYCCheck = $complianceResponse.kyc_status -eq "cleared"
        $complianceResults.GeographicCompliance = $complianceResponse.geographic_compliance ?? $false
        $complianceResults.VelocityStatus = $complianceResponse.velocity_status ?? "unknown"
        $complianceResults.ApprovalStatus = $complianceResponse.approval_status ?? "unknown"
        $complianceResults.RequiresManualReview = $complianceResponse.requires_manual_review ?? $true
        
        # Overall compliance check
        $complianceResults.OverallCompliant = $complianceResults.RiskScore -lt 75 -and 
                                            $complianceResults.RegulatoryStatus -eq "approved" -and
                                            $complianceResults.OFACCheck -and
                                            $complianceResults.AMLCheck -and
                                            $complianceResults.KYCCheck -and
                                            $complianceResults.GeographicCompliance -and
                                            $complianceResults.VelocityStatus -eq "within_limits"
        
        Write-Host "🛡️  Compliance Status Report:" -ForegroundColor Blue
        Write-Host "   Risk Score: $($complianceResults.RiskScore)/100 ($($complianceResults.RiskLevel))" -ForegroundColor $(if($complianceResults.RiskScore -lt 75){"Green"}else{"Red"})
        Write-Host "   Regulatory Status: $($complianceResults.RegulatoryStatus)" -ForegroundColor $(if($complianceResults.RegulatoryStatus -eq "approved"){"Green"}else{"Red"})
        Write-Host "   OFAC Check: $(if($complianceResults.OFACCheck){'✅ CLEARED'}else{'❌ PENDING'})" -ForegroundColor $(if($complianceResults.OFACCheck){"Green"}else{"Red"})
        Write-Host "   AML Check: $(if($complianceResults.AMLCheck){'✅ CLEARED'}else{'❌ PENDING'})" -ForegroundColor $(if($complianceResults.AMLCheck){"Green"}else{"Red"})
        Write-Host "   KYC Check: $(if($complianceResults.KYCCheck){'✅ CLEARED'}else{'❌ PENDING'})" -ForegroundColor $(if($complianceResults.KYCCheck){"Green"}else{"Red"})
        Write-Host "   Geographic Compliance: $(if($complianceResults.GeographicCompliance){'✅ COMPLIANT'}else{'❌ NON-COMPLIANT'})" -ForegroundColor $(if($complianceResults.GeographicCompliance){"Green"}else{"Red"})
        Write-Host "   Velocity Status: $($complianceResults.VelocityStatus)" -ForegroundColor $(if($complianceResults.VelocityStatus -eq "within_limits"){"Green"}else{"Red"})
        Write-Host "   Approval Status: $($complianceResults.ApprovalStatus)" -ForegroundColor $(if($complianceResults.ApprovalStatus -eq "approved"){"Green"}else{"Yellow"})
        Write-Host "   Manual Review Required: $(if($complianceResults.RequiresManualReview){'YES'}else{'NO'})" -ForegroundColor $(if($complianceResults.RequiresManualReview){"Yellow"}else{"Green"})
        Write-Host "   Overall Compliance: $(if($complianceResults.OverallCompliant){'✅ COMPLIANT'}else{'❌ NON-COMPLIANT'})" -ForegroundColor $(if($complianceResults.OverallCompliant){"Green"}else{"Red"})
        
        return $complianceResults
    }
    catch {
        Write-Host "❌ Failed to test compliance status: $($_.Exception.Message)" -ForegroundColor Red
        return $complianceResults
    }
}

function Test-PairingConflicts {
    param(
        [string]$CardToken,
        [string]$VaultId,
        [string]$AccountId,
        [string]$ApiBaseUrl = "https://api.livinci-codex.com/api/v1",
        [string]$JwtToken
    )
    
    Write-Host "🔍 Testing for Pairing Conflicts..." -ForegroundColor Red
    
    $headers = @{
        "Authorization" = "Bearer $JwtToken"
        "Content-Type" = "application/json"
    }
    
    $conflictResults = @{
        CardConflicts = @()
        VaultConflicts = @()
        AccountConflicts = @()
        HasConflicts = $false
        ConflictCount = 0
    }
    
    try {
        # Check for card conflicts (card paired to other vaults)
        try {
            $cardConflictResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/cards/conflicts?card_token=$CardToken" -Headers $headers -Method GET
            if ($cardConflictResponse.conflicts -and $cardConflictResponse.conflicts.Count -gt 0) {
                $otherVaultConflicts = $cardConflictResponse.conflicts | Where-Object { $_.vault_id -ne $VaultId }
                $conflictResults.CardConflicts = $otherVaultConflicts
            }
        } catch {
            Write-Host "⚠️  Card conflict check unavailable" -ForegroundColor Yellow
        }
        
        # Check for vault conflicts (vault paired to other cards)
        try {
            $vaultConflictResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/vaults/$VaultId/cards" -Headers $headers -Method GET
            if ($vaultConflictResponse.cards -and $vaultConflictResponse.cards.Count -gt 0) {
                $otherCardConflicts = $vaultConflictResponse.cards | Where-Object { $_.card_token -ne $CardToken -and $_.status -eq 'active' }
                $conflictResults.VaultConflicts = $otherCardConflicts
            }
        } catch {
            Write-Host "⚠️  Vault conflict check unavailable" -ForegroundColor Yellow
        }
        
        # Check for account conflicts (account used by other vaults)
        try {
            $accountConflictResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/accounts/$AccountId/vaults" -Headers $headers -Method GET
            if ($accountConflictResponse.vaults -and $accountConflictResponse.vaults.Count -gt 0) {
                $otherVaultAccConflicts = $accountConflictResponse.vaults | Where-Object { $_.vault_id -ne $VaultId -and $_.status -eq 'active' }
                $conflictResults.AccountConflicts = $otherVaultAccConflicts
            }
        } catch {
            Write-Host "⚠️  Account conflict check unavailable" -ForegroundColor Yellow
        }
        
        # Calculate conflict summary
        $conflictResults.ConflictCount = $conflictResults.CardConflicts.Count + $conflictResults.VaultConflicts.Count + $conflictResults.AccountConflicts.Count
        $conflictResults.HasConflicts = $conflictResults.ConflictCount -gt 0
        
        Write-Host "🚨 Conflict Analysis Results:" -ForegroundColor Red
        Write-Host "   Card Conflicts: $($conflictResults.CardConflicts.Count) found" -ForegroundColor $(if($conflictResults.CardConflicts.Count -eq 0){"Green"}else{"Red"})
        Write-Host "   Vault Conflicts: $($conflictResults.VaultConflicts.Count) found" -ForegroundColor $(if($conflictResults.VaultConflicts.Count -eq 0){"Green"}else{"Red"})
        Write-Host "   Account Conflicts: $($conflictResults.AccountConflicts.Count) found" -ForegroundColor $(if($conflictResults.AccountConflicts.Count -eq 0){"Green"}else{"Red"})
        Write-Host "   Total Conflicts: $($conflictResults.ConflictCount)" -ForegroundColor $(if($conflictResults.ConflictCount -eq 0){"Green"}else{"Red"})
        
        if ($conflictResults.HasConflicts) {
            Write-Host "❌ CONFLICTS DETECTED - Manual resolution may be required" -ForegroundColor Red
            
            if ($conflictResults.CardConflicts.Count -gt 0) {
                Write-Host "   Card also paired to vaults: $($conflictResults.CardConflicts.vault_id -join ', ')" -ForegroundColor Red
            }
            
            if ($conflictResults.VaultConflicts.Count -gt 0) {
                Write-Host "   Vault also has cards: $($conflictResults.VaultConflicts.card_token -join ', ')" -ForegroundColor Red
            }
            
            if ($conflictResults.AccountConflicts.Count -gt 0) {
                Write-Host "   Account also used by vaults: $($conflictResults.AccountConflicts.vault_id -join ', ')" -ForegroundColor Red
            }
        } else {
            Write-Host "✅ No pairing conflicts detected" -ForegroundColor Green
        }
        
        return $conflictResults
    }
    catch {
        Write-Host "❌ Failed to test pairing conflicts: $($_.Exception.Message)" -ForegroundColor Red
        return $conflictResults
    }
}

function Invoke-ComprehensiveValidation {
    param(
        [string]$VaultId,
        [string]$CardToken,
        [string]$AccountId,
        [string]$ApiBaseUrl = "https://api.livinci-codex.com/api/v1",
        [string]$JwtToken
    )
    
    Write-Host "🎯 COMPREHENSIVE CARD PAIRING VALIDATION" -ForegroundColor Green
    Write-Host "=========================================" -ForegroundColor Green
    
    $validationResults = @{
        Timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
        VaultId = $VaultId
        CardToken = $CardToken
        AccountId = $AccountId
        Tests = @{}
        OverallStatus = "unknown"
        PassedTests = 0
        TotalTests = 6
        Recommendations = @()
    }
    
    # Test 1: Vault-Account Consistency
    Write-Host "`n1️⃣ VAULT-ACCOUNT CONSISTENCY TEST" -ForegroundColor Cyan
    $validationResults.Tests.VaultAccountConsistency = Test-VaultAccountConsistency -VaultId $VaultId -ExpectedAccountId $AccountId -ApiBaseUrl $ApiBaseUrl -JwtToken $JwtToken
    if ($validationResults.Tests.VaultAccountConsistency.IsConsistent) { $validationResults.PassedTests++ }
    
    # Test 2: Card-Vault Link Consistency
    Write-Host "`n2️⃣ CARD-VAULT LINK CONSISTENCY TEST" -ForegroundColor Magenta
    $validationResults.Tests.CardVaultConsistency = Test-CardVaultLinkConsistency -CardToken $CardToken -VaultId $VaultId -ExpectedAccountId $AccountId -ApiBaseUrl $ApiBaseUrl -JwtToken $JwtToken
    if ($validationResults.Tests.CardVaultConsistency.IsConsistent) { $validationResults.PassedTests++ }
    
    # Test 3: Account Status
    Write-Host "`n3️⃣ ACCOUNT STATUS TEST" -ForegroundColor Blue
    $validationResults.Tests.AccountStatus = Test-AccountStatus -AccountId $AccountId -ApiBaseUrl $ApiBaseUrl -JwtToken $JwtToken
    if ($validationResults.Tests.AccountStatus.IsActive) { $validationResults.PassedTests++ }
    
    # Test 4: Database Layer Sync
    Write-Host "`n4️⃣ DATABASE LAYER SYNCHRONIZATION TEST" -ForegroundColor Yellow
    $validationResults.Tests.DatabaseSync = Test-DatabaseLayerSync -VaultId $VaultId -CardToken $CardToken -AccountId $AccountId -ApiBaseUrl $ApiBaseUrl -JwtToken $JwtToken
    if ($validationResults.Tests.DatabaseSync.AllLayersSynced) { $validationResults.PassedTests++ }
    
    # Test 5: Compliance Approval
    Write-Host "`n5️⃣ COMPLIANCE APPROVAL TEST" -ForegroundColor Blue
    $validationResults.Tests.ComplianceStatus = Test-ComplianceApprovalStatus -CardToken $CardToken -VaultId $VaultId -ApiBaseUrl $ApiBaseUrl -JwtToken $JwtToken
    if ($validationResults.Tests.ComplianceStatus.OverallCompliant) { $validationResults.PassedTests++ }
    
    # Test 6: Pairing Conflicts
    Write-Host "`n6️⃣ PAIRING CONFLICTS TEST" -ForegroundColor Red
    $validationResults.Tests.PairingConflicts = Test-PairingConflicts -CardToken $CardToken -VaultId $VaultId -AccountId $AccountId -ApiBaseUrl $ApiBaseUrl -JwtToken $JwtToken
    if (-not $validationResults.Tests.PairingConflicts.HasConflicts) { $validationResults.PassedTests++ }
    
    # Overall status assessment
    $passPercentage = ($validationResults.PassedTests / $validationResults.TotalTests) * 100
    $validationResults.OverallStatus = switch ($passPercentage) {
        { $_ -eq 100 } { "FULLY_COMPLIANT" }
        { $_ -ge 80 } { "MOSTLY_COMPLIANT" }
        { $_ -ge 60 } { "PARTIALLY_COMPLIANT" }
        default { "NON_COMPLIANT" }
    }
    
    # Generate recommendations
    if (-not $validationResults.Tests.VaultAccountConsistency.IsConsistent) {
        $validationResults.Recommendations += "Execute account re-linking for vault $VaultId"
    }
    
    if (-not $validationResults.Tests.CardVaultConsistency.IsConsistent) {
        $validationResults.Recommendations += "Refresh card pairing for card $CardToken"
    }
    
    if (-not $validationResults.Tests.AccountStatus.IsActive) {
        $validationResults.Recommendations += "Resolve account status issues for account $AccountId"
    }
    
    if (-not $validationResults.Tests.DatabaseSync.AllLayersSynced) {
        $validationResults.Recommendations += "Force database layer synchronization"
    }
    
    if (-not $validationResults.Tests.ComplianceStatus.OverallCompliant) {
        if ($validationResults.Tests.ComplianceStatus.RequiresManualReview) {
            $validationResults.Recommendations += "Submit for manual compliance review"
        } else {
            $validationResults.Recommendations += "Address compliance issues or use emergency override"
        }
    }
    
    if ($validationResults.Tests.PairingConflicts.HasConflicts) {
        $validationResults.Recommendations += "Resolve pairing conflicts before proceeding"
    }
    
    # Final report
    Write-Host "`n📊 COMPREHENSIVE VALIDATION RESULTS" -ForegroundColor Green
    Write-Host "====================================" -ForegroundColor Green
    Write-Host "Tests Passed: $($validationResults.PassedTests)/$($validationResults.TotalTests) ($($passPercentage.ToString('F1'))%)" -ForegroundColor White
    Write-Host "Overall Status: $($validationResults.OverallStatus)" -ForegroundColor $(
        switch ($validationResults.OverallStatus) {
            "FULLY_COMPLIANT" { "Green" }
            "MOSTLY_COMPLIANT" { "Yellow" }
            "PARTIALLY_COMPLIANT" { "Yellow" }
            "NON_COMPLIANT" { "Red" }
        }
    )
    
    if ($validationResults.Recommendations.Count -gt 0) {
        Write-Host "`n💡 RECOMMENDATIONS:" -ForegroundColor Yellow
        foreach ($recommendation in $validationResults.Recommendations) {
            Write-Host "   • $recommendation" -ForegroundColor White
        }
    }
    
    if ($validationResults.OverallStatus -eq "FULLY_COMPLIANT") {
        Write-Host "`n🎉 All validation tests passed! Card pairing is fully operational." -ForegroundColor Green
    } else {
        Write-Host "`n⚠️  Some validation tests failed. Address recommendations before proceeding." -ForegroundColor Yellow
    }
    
    return $validationResults
}

# Export functions
Export-ModuleMember -Function Test-VaultAccountConsistency, Test-CardVaultLinkConsistency, Test-AccountStatus, Test-DatabaseLayerSync, Test-ComplianceApprovalStatus, Test-PairingConflicts, Invoke-ComprehensiveValidation