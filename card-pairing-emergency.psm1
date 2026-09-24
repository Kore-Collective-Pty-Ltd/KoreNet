# KoreNet Card Pairing Emergency Override Module v1.0.0
# Emergency repair and troubleshooting tools for critical card pairing issues

function Invoke-EmergencyCardRepair {
    param(
        [string]$VaultId,
        [string]$CardToken,
        [string]$NewAccountId,
        [string]$EmergencyReason = "Critical production issue - card pairing broken",
        [string]$ApiBaseUrl = "https://api.livinci-codex.com/api/v1",
        [string]$EmergencyApiUrl = "https://api.livinci-codex.com/api/v1/emergency",
        [string]$EmergencyJwtToken,
        [switch]$Force = $false
    )
    
    Write-Host "🚨 EMERGENCY CARD REPAIR ACTIVATION" -ForegroundColor Red
    Write-Host "====================================" -ForegroundColor Red
    
    if (-not $Force) {
        Write-Host "⚠️  WARNING: This is an emergency override that bypasses all safety checks!" -ForegroundColor Yellow
        Write-Host "   Vault ID: $VaultId" -ForegroundColor White
        Write-Host "   Card Token: $CardToken" -ForegroundColor White
        Write-Host "   New Account: $NewAccountId" -ForegroundColor White
        Write-Host "   Reason: $EmergencyReason" -ForegroundColor White
        Write-Host ""
        $confirmation = Read-Host "Type 'EMERGENCY OVERRIDE' to continue"
        if ($confirmation -ne "EMERGENCY OVERRIDE") {
            Write-Host "❌ Emergency override cancelled" -ForegroundColor Red
            return @{ Success = $false; Error = "User cancelled emergency override" }
        }
    }
    
    $headers = @{
        "Authorization" = "Bearer $EmergencyJwtToken"
        "Content-Type" = "application/json"
        "X-Emergency-Override" = "true"
        "X-KoreNet-Version" = "2.0.0"
        "Idempotency-Key" = "emergency-repair-$(Get-Date -Format 'yyyyMMddHHmmss')-$(Get-Random -Maximum 9999)"
    }
    
    $emergencyPayload = @{
        vault_id = $VaultId
        card_token = $CardToken
        new_account_id = $NewAccountId
        reason = $EmergencyReason
        override_approval = $true
        bypass_compliance = $true
        bypass_risk_assessment = $true
        bypass_velocity_checks = $true
        force_sync = $true
        metadata = @{
            emergency_timestamp = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ssZ")
            automation_source = "korenet-emergency-override-v1.0.0"
            emergency_justification = $EmergencyReason
            operator = $env:USERNAME ?? "system"
            severity = "critical"
        }
    } | ConvertTo-Json -Depth 10
    
    try {
        Write-Host "🆘 Executing emergency card repair..." -ForegroundColor Red
        Write-Host "   Endpoint: $EmergencyApiUrl/card-repair" -ForegroundColor White
        Write-Host "   Bypassing: Compliance, Risk Assessment, Velocity Checks" -ForegroundColor Yellow
        Write-Host "   Force Sync: All database layers" -ForegroundColor Yellow
        
        $response = Invoke-RestMethod -Uri "$EmergencyApiUrl/card-repair" -Method POST -Body $emergencyPayload -Headers $headers -TimeoutSec 60
        
        Write-Host "✅ EMERGENCY REPAIR SUCCESSFUL" -ForegroundColor Green
        Write-Host "   Emergency Reference: $($response.emergency_reference)" -ForegroundColor White
        Write-Host "   Repair Status: $($response.status)" -ForegroundColor Green
        Write-Host "   Database Sync: $($response.sync_status)" -ForegroundColor Green
        Write-Host "   Completion Time: $($response.completed_at)" -ForegroundColor White
        
        # Wait for emergency sync
        if ($response.sync_status -eq "in_progress") {
            Write-Host "⏳ Emergency sync in progress..." -ForegroundColor Yellow
            Start-Sleep -Seconds 10
            
            # Check emergency status
            $statusResponse = Invoke-RestMethod -Uri "$EmergencyApiUrl/status/$($response.emergency_reference)" -Headers $headers -Method GET
            Write-Host "✅ Emergency Sync Complete: $($statusResponse.final_status)" -ForegroundColor Green
        }
        
        return @{
            Success = $true
            EmergencyReference = $response.emergency_reference
            Status = $response.status
            SyncStatus = $response.sync_status
            CompletedAt = $response.completed_at
            EmergencyOverride = $true
        }
    }
    catch {
        $errorMessage = $_.Exception.Message
        Write-Host "💥 EMERGENCY REPAIR FAILED: $errorMessage" -ForegroundColor Red
        
        # Log emergency failure
        $failureLog = @{
            timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
            vault_id = $VaultId
            card_token = $CardToken
            new_account_id = $NewAccountId
            error = $errorMessage
            emergency_reason = $EmergencyReason
        } | ConvertTo-Json -Depth 5
        
        $logFile = "emergency-repair-failure-$(Get-Date -Format 'yyyyMMdd_HHmmss').json"
        $failureLog | Out-File -FilePath $logFile -Encoding UTF8
        Write-Host "📋 Emergency failure logged: $logFile" -ForegroundColor Red
        
        return @{
            Success = $false
            Error = $errorMessage
            EmergencyOverride = $true
            FailureLog = $logFile
        }
    }
}

function Invoke-DiagnosticHealthCheck {
    param(
        [string]$VaultId,
        [string]$CardToken,
        [string]$AccountId,
        [string]$ApiBaseUrl = "https://api.livinci-codex.com/api/v1",
        [string]$JwtToken
    )
    
    Write-Host "🔧 DIAGNOSTIC HEALTH CHECK" -ForegroundColor Cyan
    Write-Host "===========================" -ForegroundColor Cyan
    
    $diagnostics = @{
        Timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
        SystemHealth = @{}
        NetworkConnectivity = @{}
        DatabaseStatus = @{}
        ServiceAvailability = @{}
        ConfigurationIssues = @()
        RecommendedActions = @()
    }
    
    $headers = @{
        "Authorization" = "Bearer $JwtToken"
        "Content-Type" = "application/json"
    }
    
    # System Health Check
    Write-Host "🖥️  System Health Check..." -ForegroundColor Cyan
    try {
        $healthResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/health" -Headers $headers -Method GET -TimeoutSec 10
        $diagnostics.SystemHealth = @{
            Overall = $healthResponse.status
            Version = $healthResponse.version
            Uptime = $healthResponse.uptime
            LoadAverage = $healthResponse.load_average
            MemoryUsage = $healthResponse.memory_usage
            DatabaseConnections = $healthResponse.db_connections
        }
        Write-Host "   ✅ System health: $($healthResponse.status)" -ForegroundColor Green
    } catch {
        $diagnostics.SystemHealth.Error = $_.Exception.Message
        Write-Host "   ❌ System health check failed: $($_.Exception.Message)" -ForegroundColor Red
        $diagnostics.RecommendedActions += "Check system health and API availability"
    }
    
    # Network Connectivity Check
    Write-Host "🌐 Network Connectivity Check..." -ForegroundColor Cyan
    $networkTests = @{
        "Primary API" = $ApiBaseUrl
        "Emergency API" = "https://api.livinci-codex.com/api/v1/emergency"
        "Compliance API" = "https://api.livinci-codex.com/api/v1/compliance"
        "External DNS" = "https://8.8.8.8"
    }
    
    foreach ($testName in $networkTests.Keys) {
        $testUrl = $networkTests[$testName]
        try {
            $testResponse = Test-NetConnection -ComputerName ($testUrl -replace "https?://", "" -split "/")[0] -Port 443 -InformationLevel Quiet
            $diagnostics.NetworkConnectivity[$testName] = $testResponse
            Write-Host "   $(if($testResponse){'✅'}else{'❌'}) $testName : $(if($testResponse){'Connected'}else{'Failed'})" -ForegroundColor $(if($testResponse){"Green"}else{"Red"})
        } catch {
            $diagnostics.NetworkConnectivity[$testName] = $false
            Write-Host "   ❌ $testName : Connection failed" -ForegroundColor Red
        }
    }
    
    # Database Status Check
    Write-Host "🗄️  Database Status Check..." -ForegroundColor Cyan
    try {
        $dbStatusResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/database/status" -Headers $headers -Method GET -TimeoutSec 15
        $diagnostics.DatabaseStatus = @{
            Primary = $dbStatusResponse.primary_status
            Replica = $dbStatusResponse.replica_status
            ConnectionPool = $dbStatusResponse.connection_pool
            ActiveTransactions = $dbStatusResponse.active_transactions
            ReplicationLag = $dbStatusResponse.replication_lag_ms
        }
        Write-Host "   ✅ Primary DB: $($dbStatusResponse.primary_status)" -ForegroundColor $(if($dbStatusResponse.primary_status -eq "healthy"){"Green"}else{"Red"})
        Write-Host "   ✅ Replica DB: $($dbStatusResponse.replica_status)" -ForegroundColor $(if($dbStatusResponse.replica_status -eq "healthy"){"Green"}else{"Red"})
        Write-Host "   ✅ Replication Lag: $($dbStatusResponse.replication_lag_ms)ms" -ForegroundColor $(if($dbStatusResponse.replication_lag_ms -lt 1000){"Green"}else{"Yellow"})
    } catch {
        $diagnostics.DatabaseStatus.Error = $_.Exception.Message
        Write-Host "   ❌ Database status check failed: $($_.Exception.Message)" -ForegroundColor Red
        $diagnostics.RecommendedActions += "Check database cluster health and connectivity"
    }
    
    # Service Availability Check
    Write-Host "🔧 Service Availability Check..." -ForegroundColor Cyan
    $services = @("vaults", "cards", "accounts", "compliance", "settlement")
    foreach ($service in $services) {
        try {
            $serviceResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/$service/ping" -Headers $headers -Method GET -TimeoutSec 5
            $diagnostics.ServiceAvailability[$service] = $serviceResponse.status -eq "ok"
            Write-Host "   $(if($serviceResponse.status -eq 'ok'){'✅'}else{'❌'}) $service service: $($serviceResponse.status)" -ForegroundColor $(if($serviceResponse.status -eq "ok"){"Green"}else{"Red"})
        } catch {
            $diagnostics.ServiceAvailability[$service] = $false
            Write-Host "   ❌ $service service: Unavailable" -ForegroundColor Red
            $diagnostics.RecommendedActions += "Check $service service availability"
        }
    }
    
    # Configuration Issues Check
    Write-Host "⚙️  Configuration Issues Check..." -ForegroundColor Cyan
    
    # Check JWT token validity
    try {
        $tokenResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/auth/validate" -Method POST -Body (@{token = $JwtToken} | ConvertTo-Json) -Headers $headers
        if ($tokenResponse.valid) {
            Write-Host "   ✅ JWT token is valid" -ForegroundColor Green
            $expiresIn = $tokenResponse.expires_in ?? 0
            if ($expiresIn -lt 3600) {  # Less than 1 hour
                Write-Host "   ⚠️  JWT token expires in $($expiresIn)s" -ForegroundColor Yellow
                $diagnostics.ConfigurationIssues += "JWT token expires soon"
                $diagnostics.RecommendedActions += "Refresh JWT token"
            }
        } else {
            Write-Host "   ❌ JWT token is invalid" -ForegroundColor Red
            $diagnostics.ConfigurationIssues += "Invalid JWT token"
            $diagnostics.RecommendedActions += "Update JWT token with valid credentials"
        }
    } catch {
        Write-Host "   ❌ JWT token validation failed" -ForegroundColor Red
        $diagnostics.ConfigurationIssues += "JWT token validation failed"
        $diagnostics.RecommendedActions += "Check JWT token format and API connectivity"
    }
    
    # Check API rate limits
    try {
        $rateLimitResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/rate-limit/status" -Headers $headers -Method GET
        $remaining = $rateLimitResponse.remaining ?? 1000
        if ($remaining -lt 100) {
            Write-Host "   ⚠️  API rate limit low: $remaining remaining" -ForegroundColor Yellow
            $diagnostics.ConfigurationIssues += "API rate limit approaching"
            $diagnostics.RecommendedActions += "Wait for rate limit reset or upgrade API tier"
        } else {
            Write-Host "   ✅ API rate limit: $remaining remaining" -ForegroundColor Green
        }
    } catch {
        Write-Host "   ⚠️  Rate limit status unavailable" -ForegroundColor Yellow
    }
    
    # Overall diagnostic summary
    $healthyServices = ($diagnostics.ServiceAvailability.Values | Where-Object { $_ -eq $true }).Count
    $totalServices = $diagnostics.ServiceAvailability.Count
    $healthPercentage = if ($totalServices -gt 0) { ($healthyServices / $totalServices) * 100 } else { 0 }
    
    Write-Host "`n📊 DIAGNOSTIC SUMMARY" -ForegroundColor Cyan
    Write-Host "=====================" -ForegroundColor Cyan
    Write-Host "Service Health: $healthyServices/$totalServices services healthy ($($healthPercentage.ToString('F1'))%)" -ForegroundColor $(if($healthPercentage -ge 80){"Green"}elseif($healthPercentage -ge 60){"Yellow"}else{"Red"})
    Write-Host "Configuration Issues: $($diagnostics.ConfigurationIssues.Count) found" -ForegroundColor $(if($diagnostics.ConfigurationIssues.Count -eq 0){"Green"}else{"Red"})
    Write-Host "Recommended Actions: $($diagnostics.RecommendedActions.Count)" -ForegroundColor $(if($diagnostics.RecommendedActions.Count -eq 0){"Green"}else{"Yellow"})
    
    if ($diagnostics.RecommendedActions.Count -gt 0) {
        Write-Host "`n💡 RECOMMENDED ACTIONS:" -ForegroundColor Yellow
        foreach ($action in $diagnostics.RecommendedActions) {
            Write-Host "   • $action" -ForegroundColor White
        }
    }
    
    return $diagnostics
}

function Resolve-CommonIssues {
    param(
        [string]$VaultId,
        [string]$CardToken,
        [string]$NewAccountId,
        [string]$ApiBaseUrl = "https://api.livinci-codex.com/api/v1",
        [string]$JwtToken
    )
    
    Write-Host "🔧 COMMON ISSUES RESOLVER" -ForegroundColor Green
    Write-Host "=========================" -ForegroundColor Green
    
    $resolutionResults = @{
        ResolvedIssues = @()
        FailedResolutions = @()
        SkippedIssues = @()
    }
    
    $headers = @{
        "Authorization" = "Bearer $JwtToken"
        "Content-Type" = "application/json"
    }
    
    # Issue 1: Stale card pairing cache
    Write-Host "🔄 Resolving stale card pairing cache..." -ForegroundColor Yellow
    try {
        $cacheFlushResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/cache/flush/card-pairings?card_token=$CardToken" -Headers $headers -Method POST
        if ($cacheFlushResponse.success) {
            Write-Host "   ✅ Card pairing cache flushed" -ForegroundColor Green
            $resolutionResults.ResolvedIssues += "Stale card pairing cache"
        } else {
            Write-Host "   ❌ Failed to flush card pairing cache" -ForegroundColor Red
            $resolutionResults.FailedResolutions += "Stale card pairing cache"
        }
    } catch {
        Write-Host "   ⚠️  Cache flush unavailable, skipping" -ForegroundColor Yellow
        $resolutionResults.SkippedIssues += "Stale card pairing cache"
    }
    
    # Issue 2: Vault account mapping inconsistency
    Write-Host "🔄 Resolving vault account mapping..." -ForegroundColor Yellow
    try {
        $vaultSyncResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/vaults/$VaultId/force-sync" -Headers $headers -Method POST
        if ($vaultSyncResponse.success) {
            Write-Host "   ✅ Vault account mapping synchronized" -ForegroundColor Green
            $resolutionResults.ResolvedIssues += "Vault account mapping inconsistency"
        } else {
            Write-Host "   ❌ Failed to sync vault account mapping" -ForegroundColor Red
            $resolutionResults.FailedResolutions += "Vault account mapping inconsistency"
        }
    } catch {
        Write-Host "   ⚠️  Vault sync unavailable, skipping" -ForegroundColor Yellow
        $resolutionResults.SkippedIssues += "Vault account mapping inconsistency"
    }
    
    # Issue 3: Settlement layer desynchronization
    Write-Host "🔄 Resolving settlement layer sync..." -ForegroundColor Yellow
    try {
        $settlementSyncPayload = @{
            vault_id = $VaultId
            card_token = $CardToken
            account_id = $NewAccountId
            force_resync = $true
        } | ConvertTo-Json
        
        $settlementSyncResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/settlement/force-sync" -Method POST -Body $settlements -Headers $headers
        if ($settlementSyncResponse.success) {
            Write-Host "   ✅ Settlement layer synchronized" -ForegroundColor Green
            $resolutionResults.ResolvedIssues += "Settlement layer desynchronization"
        } else {
            Write-Host "   ❌ Failed to sync settlement layer" -ForegroundColor Red
            $resolutionResults.FailedResolutions += "Settlement layer desynchronization" 
        }
    } catch {
        Write-Host "   ⚠️  Settlement sync unavailable, skipping" -ForegroundColor Yellow
        $resolutionResults.SkippedIssues += "Settlement layer desynchronization"
    }
    
    # Issue 4: Compliance approval stuck
    Write-Host "🔄 Resolving compliance approval..." -ForegroundColor Yellow
    try {
        $complianceRetryResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/compliance/retry-approval?card_token=$CardToken&vault_id=$VaultId" -Headers $headers -Method POST
        if ($complianceRetryResponse.success) {
            Write-Host "   ✅ Compliance approval retried" -ForegroundColor Green
            $resolutionResults.ResolvedIssues += "Compliance approval stuck"
        } else {
            Write-Host "   ❌ Failed to retry compliance approval" -ForegroundColor Red
            $resolutionResults.FailedResolutions += "Compliance approval stuck"
        }
    } catch {
        Write-Host "   ⚠️  Compliance retry unavailable, skipping" -ForegroundColor Yellow
        $resolutionResults.SkippedIssues += "Compliance approval stuck"
    }
    
    # Issue 5: Database connection timeout
    Write-Host "🔄 Resolving database connections..." -ForegroundColor Yellow
    try {
        $dbResetResponse = Invoke-RestMethod -Uri "$ApiBaseUrl/database/reset-connections" -Headers $headers -Method POST
        if ($dbResetResponse.success) {
            Write-Host "   ✅ Database connections reset" -ForegroundColor Green
            $resolutionResults.ResolvedIssues += "Database connection timeout"
        } else {
            Write-Host "   ❌ Failed to reset database connections" -ForegroundColor Red
            $resolutionResults.FailedResolutions += "Database connection timeout"
        }
    } catch {
        Write-Host "   ⚠️  Database reset unavailable, skipping" -ForegroundColor Yellow
        $resolutionResults.SkippedIssues += "Database connection timeout"
    }
    
    # Summary
    Write-Host "`n📊 RESOLUTION SUMMARY" -ForegroundColor Green
    Write-Host "=====================" -ForegroundColor Green
    Write-Host "Resolved Issues: $($resolutionResults.ResolvedIssues.Count)" -ForegroundColor Green
    Write-Host "Failed Resolutions: $($resolutionResults.FailedResolutions.Count)" -ForegroundColor Red
    Write-Host "Skipped Issues: $($resolutionResults.SkippedIssues.Count)" -ForegroundColor Yellow
    
    if ($resolutionResults.ResolvedIssues.Count -gt 0) {
        Write-Host "`n✅ RESOLVED:" -ForegroundColor Green
        foreach ($issue in $resolutionResults.ResolvedIssues) {
            Write-Host "   • $issue" -ForegroundColor White
        }
    }
    
    if ($resolutionResults.FailedResolutions.Count -gt 0) {
        Write-Host "`n❌ FAILED TO RESOLVE:" -ForegroundColor Red
        foreach ($issue in $resolutionResults.FailedResolutions) {
            Write-Host "   • $issue" -ForegroundColor White
        }
    }
    
    if ($resolutionResults.SkippedIssues.Count -gt 0) {
        Write-Host "`n⚠️  SKIPPED:" -ForegroundColor Yellow
        foreach ($issue in $resolutionResults.SkippedIssues) {
            Write-Host "   • $issue" -ForegroundColor White
        }
    }
    
    return $resolutionResults
}

function Get-TroubleshootingGuidance {
    param(
        [string]$IssueType = "card-pairing-failure"
    )
    
    Write-Host "📖 TROUBLESHOOTING GUIDANCE" -ForegroundColor Blue
    Write-Host "============================" -ForegroundColor Blue
    
    $guidance = @{
        "card-pairing-failure" = @{
            Description = "Card cannot be paired to vault"
            CommonCauses = @(
                "Account status is not active",
                "Card already paired to another vault",
                "Compliance checks failed",
                "Database synchronization issues",
                "Network connectivity problems"
            )
            TroubleshootingSteps = @(
                "1. Verify account status with Test-AccountStatus",
                "2. Check for pairing conflicts with Test-PairingConflicts",
                "3. Run comprehensive validation with Invoke-ComprehensiveValidation",
                "4. Check system health with Invoke-DiagnosticHealthCheck",
                "5. Try resolving common issues with Resolve-CommonIssues",
                "6. If all fails, use Invoke-EmergencyCardRepair with override"
            )
            EmergencyProcedure = "Use -EmergencyOverride flag to bypass all checks"
        }
        
        "account-relinking-failure" = @{
            Description = "Vault cannot be relinked to new account"
            CommonCauses = @(
                "New account is not active or doesn't exist",
                "Account already linked to another vault",
                "Insufficient permissions",
                "Database constraints preventing update"
            )
            TroubleshootingSteps = @(
                "1. Verify new account exists and is active",
                "2. Check for account conflicts",
                "3. Validate JWT token has vault:write scope",
                "4. Try force flag to override non-critical validations",
                "5. Check database health and connectivity"
            )
            EmergencyProcedure = "Use emergency API with override_approval = true"
        }
        
        "compliance-failure" = @{
            Description = "Compliance checks preventing pairing"
            CommonCauses = @(
                "High risk score",
                "Failed regulatory checks (OFAC, AML, KYC)",  
                "Geographic compliance issues",
                "Velocity limits exceeded"
            )
            TroubleshootingSteps = @(
                "1. Review compliance status with Test-ComplianceApprovalStatus",
                "2. Address specific compliance failures",
                "3. Submit for manual review if required",
                "4. Wait for approval workflow completion",
                "5. Use emergency override only if justified"
            )
            EmergencyProcedure = "Use -EmergencyOverride to bypass compliance checks"
        }
        
        "database-sync-failure" = @{
            Description = "Database layers are not synchronized"
            CommonCauses = @(
                "Database replication lag",
                "Transaction conflicts",
                "Cache inconsistencies",
                "Service communication failures"
            )
            TroubleshootingSteps = @(
                "1. Check database health with diagnostic tools",
                "2. Force cache flush for affected entities",
                "3. Retry sync operations",
                "4. Check for active transactions blocking updates",
                "5. Verify all services are healthy"
            )
            EmergencyProcedure = "Use force_sync = true in emergency API"
        }
    }
    
    if ($guidance.ContainsKey($IssueType)) {
        $issue = $guidance[$IssueType]
        
        Write-Host "🔍 Issue: $($issue.Description)" -ForegroundColor Blue
        Write-Host ""
        
        Write-Host "🚨 Common Causes:" -ForegroundColor Red
        foreach ($cause in $issue.CommonCauses) {
            Write-Host "   • $cause" -ForegroundColor White
        }
        Write-Host ""
        
        Write-Host "🔧 Troubleshooting Steps:" -ForegroundColor Green
        foreach ($step in $issue.TroubleshootingSteps) {
            Write-Host "   $step" -ForegroundColor White
        }
        Write-Host ""
        
        Write-Host "🆘 Emergency Procedure:" -ForegroundColor Yellow
        Write-Host "   $($issue.EmergencyProcedure)" -ForegroundColor White
        Write-Host ""
        
        return $issue
    } else {
        Write-Host "❌ Unknown issue type: $IssueType" -ForegroundColor Red
        Write-Host "Available types: $($guidance.Keys -join ', ')" -ForegroundColor White
        return $null
    }
}

# Export functions
Export-ModuleMember -Function Invoke-EmergencyCardRepair, Invoke-DiagnosticHealthCheck, Resolve-CommonIssues, Get-TroubleshootingGuidance