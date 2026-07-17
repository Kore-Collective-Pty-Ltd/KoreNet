# KoreNet Real Bank Submission Executor v7.7.7
# Runs real bank submission against all current transactions
param(
    [switch]$DryRun = $false,
    [string]$ProcessingId = "",
    [int]$BatchSize = 10,
    [switch]$Force = $false
)

Write-Host "🚀 KoreNet Real Bank Submission v7.7.7" -ForegroundColor Green
Write-Host "======================================="

# Configuration
$ApiEndpoint = "https://processor.korenet.cloud/api/transactionprocessor"
$Headers = @{
    "Content-Type" = "application/json"
    "Authorization" = "Bearer $env:JWT_SECRET_KEY"
    "X-API-Key" = "$env:JWT_SECRET_KEY"
}

function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $color = switch ($Level) {
        "ERROR" { "Red" }
        "WARNING" { "Yellow" }
        "SUCCESS" { "Green" }
        default { "White" }
    }
    Write-Host "[$timestamp] [$Level] $Message" -ForegroundColor $color
}

function Get-PendingTransactions {
    try {
        Write-Log "Fetching pending transactions..."
        
        # Get all transaction files from workspace
        $transactionFiles = Get-ChildItem -Path $PWD -Filter "*.json" | 
            Where-Object { $_.Name -match "(payment|transfer|settlement|movement)" }
        
        $allTransactions = @()
        
        foreach ($file in $transactionFiles) {
            try {
                $content = Get-Content $file.FullName -Raw | ConvertFrom-Json
                
                # Extract transaction data based on file structure
                if ($content.transactions) {
                    $allTransactions += $content.transactions
                } elseif ($content.vault_movements) {
                    $allTransactions += $content.vault_movements
                } elseif ($content.amount -and $content.currency) {
                    $allTransactions += $content
                }
                
                Write-Log "Loaded $($content.PSObject.Properties.Count) properties from $($file.Name)" "SUCCESS"
            }
            catch {
                Write-Log "Failed to parse $($file.Name): $($_.Exception.Message)" "WARNING"
            }
        }
        
        Write-Log "Found $($allTransactions.Count) total transactions to process" "SUCCESS"
        return $allTransactions
    }
    catch {
        Write-Log "Error fetching transactions: $($_.Exception.Message)" "ERROR"
        return @()
    }
}

function Submit-TransactionToBank {
    param([object]$Transaction)
    
    try {
        $payload = @{
            transactionId = $Transaction.id ?? $Transaction.transaction_id ?? (New-Guid).ToString()
            amount = $Transaction.amount ?? $Transaction.value ?? 0
            currency = $Transaction.currency ?? "USD"
            bankAccount = $Transaction.account ?? $Transaction.destination_account ?? "DEFAULT"
            reference = "KORENET-REAL-BANK-$(Get-Date -Format 'yyyyMMddHHmmss')"
            realBankSubmission = $true
            forceProduction = $true
        } | ConvertTo-Json -Depth 10
        
        if ($DryRun) {
            Write-Log "DRY RUN: Would submit transaction $($payload | ConvertFrom-Json | Select-Object -ExpandProperty transactionId)" "WARNING"
            return @{ success = $true; reference = "DRY-RUN-$(Get-Random)" }
        }
        
        Write-Log "Submitting transaction to real bank APIs..."
        $response = Invoke-RestMethod -Uri "$ApiEndpoint/submit" -Method POST -Body $payload -Headers $Headers -TimeoutSec 120
        
        Write-Log "Bank submission successful: $($response.reference)" "SUCCESS"
        return $response
    }
    catch {
        Write-Log "Bank submission failed: $($_.Exception.Message)" "ERROR"
        return @{ success = $false; error = $_.Exception.Message }
    }
}

function Confirm-BankTransaction {
    param([string]$Reference, [string]$TransactionId)
    
    try {
        $payload = @{
            reference = $Reference
            transactionId = $TransactionId
            checkRealBankStatus = $true
        } | ConvertTo-Json
        
        Write-Log "Confirming transaction $TransactionId with bank..."
        $response = Invoke-RestMethod -Uri "$ApiEndpoint/confirm" -Method POST -Body $payload -Headers $Headers -TimeoutSec 60
        
        return $response.confirmed -eq $true
    }
    catch {
        Write-Log "Bank confirmation failed for $TransactionId: $($_.Exception.Message)" "WARNING"
        return $false
    }
}

function Process-TransactionBatch {
    param([array]$Transactions)
    
    $results = @{
        Successful = @()
        Failed = @()
        Confirmed = @()
        Pending = @()
    }
    
    Write-Log "Processing batch of $($Transactions.Count) transactions..."
    
    foreach ($transaction in $Transactions) {
        try {
            Write-Log "Processing transaction: $($transaction.id ?? $transaction.transaction_id ?? 'Unknown')"
            
            # Submit to bank
            $submitResult = Submit-TransactionToBank -Transaction $transaction
            
            if ($submitResult.success) {
                $results.Successful += @{
                    Transaction = $transaction
                    Reference = $submitResult.reference
                    SubmissionTime = Get-Date
                }
                
                # Wait a moment then confirm
                Start-Sleep -Seconds 2
                
                $confirmed = Confirm-BankTransaction -Reference $submitResult.reference -TransactionId ($transaction.id ?? $transaction.transaction_id)
                
                if ($confirmed) {
                    $results.Confirmed += $submitResult.reference
                    Write-Log "Transaction confirmed by bank: $($submitResult.reference)" "SUCCESS"
                } else {
                    $results.Pending += $submitResult.reference
                    Write-Log "Transaction pending bank confirmation: $($submitResult.reference)" "WARNING"
                }
            } else {
                $results.Failed += @{
                    Transaction = $transaction
                    Error = $submitResult.error
                    FailureTime = Get-Date
                }
                Write-Log "Transaction submission failed: $($submitResult.error)" "ERROR"
            }
            
            # Rate limiting to avoid overwhelming bank APIs
            Start-Sleep -Milliseconds 500
        }
        catch {
            Write-Log "Error processing transaction: $($_.Exception.Message)" "ERROR"
            $results.Failed += @{
                Transaction = $transaction
                Error = $_.Exception.Message
                FailureTime = Get-Date
            }
        }
    }
    
    return $results
}

# Main execution
try {
    Write-Log "Starting real bank submission process..."
    
    if (-not $Force -and -not $DryRun) {
        $confirmation = Read-Host "⚠️  This will submit ALL transactions to REAL BANK APIs. Continue? (yes/no)"
        if ($confirmation -ne "yes") {
            Write-Log "Operation cancelled by user" "WARNING"
            exit 0
        }
    }
    
    # Get all pending transactions
    $transactions = Get-PendingTransactions
    
    if ($transactions.Count -eq 0) {
        Write-Log "No transactions found to process" "WARNING"
        exit 0
    }
    
    # Process in batches
    $totalProcessed = 0
    $allResults = @{
        Successful = @()
        Failed = @()
        Confirmed = @()
        Pending = @()
    }
    
    for ($i = 0; $i -lt $transactions.Count; $i += $BatchSize) {
        $batch = $transactions[$i..([Math]::Min($i + $BatchSize - 1, $transactions.Count - 1))]
        
        Write-Log "Processing batch $([Math]::Floor($i / $BatchSize) + 1) of $([Math]::Ceiling($transactions.Count / $BatchSize))" "INFO"
        
        $batchResults = Process-TransactionBatch -Transactions $batch
        
        # Aggregate results
        $allResults.Successful += $batchResults.Successful
        $allResults.Failed += $batchResults.Failed
        $allResults.Confirmed += $batchResults.Confirmed
        $allResults.Pending += $batchResults.Pending
        
        $totalProcessed += $batch.Count
        
        Write-Log "Batch completed. Total processed: $totalProcessed / $($transactions.Count)" "INFO"
        
        # Brief pause between batches
        if ($i + $BatchSize -lt $transactions.Count) {
            Write-Log "Pausing 5 seconds before next batch..." "INFO"
            Start-Sleep -Seconds 5
        }
    }
    
    # Generate summary report
    Write-Log "=== REAL BANK SUBMISSION SUMMARY ===" "SUCCESS"
    Write-Log "Total Transactions: $($transactions.Count)" "INFO"
    Write-Log "Successfully Submitted: $($allResults.Successful.Count)" "SUCCESS"
    Write-Log "Bank Confirmed: $($allResults.Confirmed.Count)" "SUCCESS"
    Write-Log "Pending Confirmation: $($allResults.Pending.Count)" "WARNING"
    Write-Log "Failed Submissions: $($allResults.Failed.Count)" "ERROR"
    
    # Save detailed results
    $reportPath = "real-bank-submission-report-$(Get-Date -Format 'yyyyMMdd_HHmmss').json"
    $allResults | ConvertTo-Json -Depth 10 | Out-File -FilePath $reportPath -Encoding UTF8
    Write-Log "Detailed report saved to: $reportPath" "SUCCESS"
    
    if ($allResults.Failed.Count -gt 0) {
        Write-Log "❌ Some transactions failed. Check the report for details." "ERROR"
        exit 1
    } else {
        Write-Log "✅ All transactions processed successfully!" "SUCCESS"
        exit 0
    }
}
catch {
    Write-Log "Fatal error: $($_.Exception.Message)" "ERROR"
    Write-Log "Stack trace: $($_.Exception.StackTrace)" "ERROR"
    exit 1
}