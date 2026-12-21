# Quick test of improved bank routing logic
$testTransactions = @(
    @{ currency = "USD"; amount = 1000; transaction_id = "test1" },
    @{ currency = "USD"; amount = 150000000; transaction_id = "test2" },
    @{ currency = "ZAR"; amount = 15000000; transaction_id = "test3" },
    @{ currency = "BTC"; amount = 100; transaction_id = "test4" },
    @{ currency = "EUR"; amount = 5000000; transaction_id = "test5" },
    @{ currency = "GBP"; amount = 1000000; transaction_id = "test6" }
)

function Test-BankRouting {
    param([object]$Transaction)
    
    $currency = $Transaction.currency ?? "USD"
    $amount = $Transaction.amount ?? 0
    $transactionId = $Transaction.transaction_id ?? "unknown"
    $beneficiaryBank = $Transaction.beneficiary?.bank ?? $Transaction.bank ?? ""
    $swift = $Transaction.beneficiary?.swift ?? $Transaction.swift ?? ""
    
    # Check for specific bank mentions first
    if ($beneficiaryBank -match "Nedbank|NEDSZAJJ" -or $swift -match "NEDSZAJJ") { return "NEDBANK" }
    if ($beneficiaryBank -match "Standard Bank|SBZAZAJJ" -or $swift -match "SBZAZAJJ|SBZAZA") { return "STANDARDBANK" }
    if ($beneficiaryBank -match "ABSA|ABSAZAJJ" -or $swift -match "ABSAZAJJ") { return "ABSA" }
    if ($beneficiaryBank -match "FNB|First National Bank|FIRNZAJJ" -or $swift -match "FIRNZAJJ|FIRNZA") { return "FNB" }
    if ($beneficiaryBank -match "Capitec|CABLZAJJ" -or $swift -match "CABLZAJJ|CABLZA") { return "CAPITEC" }
    
    # Fallback to currency-based routing
    switch -Regex ($currency.ToUpper()) {
        "ZAR" { 
            if ($amount -gt 50000000) { return "STANDARDBANK" }
            elseif ($amount -gt 10000000) { return "ABSA" }
            else { return "FNB" }
        }
        "USD" { 
            if ($amount -gt 100000000) { return "CITIBANK" }
            elseif ($amount -gt 50000000) { return "HSBC" }
            elseif ($amount -gt 10000000) { return "DEUTSCHEBANK" }
            else {
                $hash = ($transactionId + $amount + $currency).GetHashCode()
                $hashAbs = [Math]::Abs($hash)
                switch ($hashAbs % 5) {
                    0 { return "DEUTSCHEBANK" }
                    1 { return "HSBC" }
                    2 { return "CITIBANK" }
                    3 { return "STANDARDBANK" }
                    4 { return "BARCLAYS" }
                }
            }
        }
        "BTC|USDT|ETH" { return "CITIBANK" }
        "EUR" { return "DEUTSCHEBANK" }
        "GBP" { return "HSBC" }
        default { return "DEUTSCHEBANK" }
    }
}

Write-Host "Testing improved bank routing distribution:"
Write-Host "=" * 50

foreach ($tx in $testTransactions) {
    $bank = Test-BankRouting -Transaction $tx
    Write-Host "$($tx.currency) $($tx.amount) -> $bank"
}

Write-Host "`nTesting with actual transaction files:"
Write-Host "=" * 50

$sampleFiles = @("btc_100_transfer_trace.json", "Shela_Moyo_10M_ZAR_KoreNow_Payment_20250912_051808.json")
foreach ($file in $sampleFiles) {
    if (Test-Path $file) {
        try {
            $content = Get-Content $file -Raw | ConvertFrom-Json
            $testTx = @{
                currency = $content.currency ?? "USD"
                amount = $content.amount ?? 0
                transaction_id = $content.transaction_id ?? $content.id ?? $file
                beneficiary = $content.beneficiary
                bank = $content.bank
                swift = $content.swift
            }
            $bank = Test-BankRouting -Transaction $testTx
            Write-Host "$file -> $($testTx.currency) $($testTx.amount) -> $bank"
        } catch {
            Write-Host "$file -> ERROR: $($_.Exception.Message)"
        }
    }
}