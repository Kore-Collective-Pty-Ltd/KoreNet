# RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001 execution — evidence only, no secrets in output
$ErrorActionPreference = 'Continue'
$correlationId = 'SOV-USDT-DB-ULL-KRAKEN-20260521'
$runbookId = 'RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001'
$base = if ($env:KORENET_API_URL) { $env:KORENET_API_URL } else { 'https://api.korenet.cloud' }
$sourceVault = 'KORE-USDT-VAULT-20B-DEUTSCHE'
$krakenDeposit = '0x365a49ce18f1aea1e883c8b50695589211055787'
$koreSafeRoute = '0xCA753bF4A5a5354F1dd0872E1e15785637Bb2a4B'
$paymentId = "$runbookId-$correlationId"
$koreId = "KORE-TXN-$($correlationId.Replace('-','').Substring(0,16).ToUpper())"
$evidenceDir = $PSScriptRoot
$phases = [ordered]@{}

function Save-Phase($name, $status, $detail) {
    $phases[$name] = @{ status = $status; detail = $detail; at = (Get-Date).ToString('o') }
}

function Invoke-Api($method, $path, $body) {
    $headers = @{ 'Content-Type' = 'application/json' }
    if ($env:JWT_BEARER) { $headers['Authorization'] = "Bearer $($env:JWT_BEARER)" }
    $uri = "$base$path"
    try {
        if ($body) {
            $json = $body | ConvertTo-Json -Depth 10 -Compress
            $r = Invoke-WebRequest -Uri $uri -Method $method -Headers $headers -Body $json -UseBasicParsing -TimeoutSec 120
        } else {
            $r = Invoke-WebRequest -Uri $uri -Method $method -Headers $headers -UseBasicParsing -TimeoutSec 120
        }
        return @{ ok = $true; status = $r.StatusCode; body = ($r.Content | ConvertFrom-Json -ErrorAction SilentlyContinue); raw = $r.Content }
    } catch {
        $resp = $_.Exception.Response
        $code = if ($resp) { [int]$resp.StatusCode } else { 0 }
        $txt = ''
        if ($resp) { $reader = New-Object System.IO.StreamReader($resp.GetResponseStream()); $txt = $reader.ReadToEnd() }
        return @{ ok = $false; status = $code; body = $null; raw = $txt }
    }
}

# MCP runbooks.execute
try {
    $mcpBody = @{
        jsonrpc = '2.0'; id = 1; method = 'tools/call'
        params = @{
            name = 'runbooks.execute'
            arguments = @{
                runbookId = $runbookId
                confirmationPhrase = "CONFIRM RUNBOOK EXECUTION: $runbookId"
                correlationId = $correlationId
                operatorId = 'bryan@korenet.cloud'
                parameters = @{
                    amount = 10000; asset = 'USDT'; network = 'ERC20'
                    sourceVaultId = $sourceVault; destWalletId = 'KRAKEN-INST-WALLET'
                    approvedExecution = $true; dryRun = $false
                }
            }
        }
    } | ConvertTo-Json -Depth 8
    $mcp = Invoke-WebRequest -Uri 'http://127.0.0.1:9094/mcp' -Method POST -Body $mcpBody -ContentType 'application/json' -UseBasicParsing
    $mcpResult = ($mcp.Content | ConvertFrom-Json).result.content[0].text | ConvertFrom-Json
    Save-Phase 'mcp_runbooks_execute' $(if ($mcpResult.success) { 'success' } else { 'fail' }) @{ execId = $mcpResult.execId; status = $mcpResult.status }
} catch {
    Save-Phase 'mcp_runbooks_execute' 'fail' $_.Exception.Message
}

# Phase 1 evidence
$ev1 = Test-Path 'c:\Code\KoreNetFinal\KoreNet\deployments\sovereign_evidence\full_bank_onboarding\board_signoffs\deutsche-bank-SOV-RESUME-ALL-20260521.json'
$ev2 = Test-Path 'c:\Code\KoreNetFinal\KoreNet\deployments\sovereign_evidence\global_activations\global-SOV-RESUME-ALL-20260521.json'
Save-Phase 'phase1_evidence' $(if ($ev1 -and $ev2) { 'success' } else { 'fail' }) @{ boardSignoff = $ev1; globalActivation = $ev2 }

# Phase 2 ULL preflight
$h = Invoke-Api GET '/api/v1/universal-ledger/blockchain-bridge/health' $null
$rd = Invoke-Api GET '/api/v1/universal-ledger/blockchain-bridge/readiness' $null
$ticker = Invoke-Api GET '/api/v1/exchange/kraken/ticker/USDTUSD' $null
Save-Phase 'phase2_ull_preflight' $(if ($h.ok -and $rd.ok) { 'success' } else { 'fail' }) @{ health = $h.status; readiness = $rd.status; ticker = $ticker.status }

# Phase 3 vault balance
$balBefore = Invoke-Api GET "/api/vault/$sourceVault/aggregated-balance" $null
$paired = Invoke-Api GET "/api/vault/$sourceVault/paired-wallet-balances" $null
Save-Phase 'phase3_vault_balance' $(if ($balBefore.ok) { 'success' } else { 'fail' }) @{ aggregatedStatus = $balBefore.status; pairedStatus = $paired.status }

# Phase 4 Kraken connectivity (baseline)
$krakenBefore = Invoke-Api GET '/api/v1/exchange/kraken/balance' $null
Save-Phase 'phase4_kraken_baseline' $(if ($krakenBefore.ok) { 'success' } else { 'fail' }) @{ httpStatus = $krakenBefore.status }

# Phase 5 shadow seed
$seedBody = @{ correlationId = $correlationId; vaultId = $sourceVault; koreId = $koreId; paymentId = $paymentId }
$seed = Invoke-Api POST '/api/v1/universal-ledger/blockchain-bridge/seed-shadow' $seedBody
Save-Phase 'phase5_seed_shadow' $(if ($seed.ok) { 'success' } else { 'skipped' }) @{ httpStatus = $seed.status }

# Phase 7 vault draw
$drawBody = @{
    amount = 10000
    toAddress = $koreSafeRoute
    signers = @('bryan-maiden', 'general-benjii')
}
$draw = Invoke-Api POST "/api/vault/$sourceVault/transfer-usdt" $drawBody
$transferId = $null
if ($draw.body.transferId) { $transferId = $draw.body.transferId }
Save-Phase 'phase7_vault_draw' $(if ($draw.ok) { 'success' } else { 'fail' }) @{ httpStatus = $draw.status; transferId = $transferId }

# Phase 8 ULL run-all
$bridgeBody = @{
    correlationId = $correlationId
    vaultId = $sourceVault
    koreId = $koreId
    ledgerId = 'ULL'
    chainId = 'ethereum-mainnet'
    paymentId = $paymentId
}
$runAll = Invoke-Api POST '/api/v1/universal-ledger/blockchain-bridge/run-all' $bridgeBody
Save-Phase 'phase8_ull_run_all' $(if ($runAll.ok) { 'success' } else { 'fail' }) @{ httpStatus = $runAll.status; phases = $runAll.body.phases; status = $runAll.body.status }

# Phase 9 liquidity bridge to Kraken deposit
$lbBody = @{
    SourceBridge = 'vale'
    Currency = 'USDT'
    Network = 'ERC20'
    Amount = 10000
    ToAddress = $krakenDeposit
    ApprovedExecution = $true
    Signers = @('bryan-maiden', 'general-benjii')
}
$lb = Invoke-Api POST '/api/transfer/liquidity-bridge-crypto-transfer' $lbBody
Save-Phase 'phase9_liquidity_bridge' $(if ($lb.ok) { 'success' } else { 'fail' }) @{ httpStatus = $lb.status; transferId = $lb.body.transferId }

# Phase 10 Kraken postflight
Start-Sleep -Seconds 3
$krakenAfter = Invoke-Api GET '/api/v1/exchange/kraken/balance' $null
Save-Phase 'phase10_kraken_postflight' $(if ($krakenAfter.ok) { 'success' } else { 'fail' }) @{ httpStatus = $krakenAfter.status }

# Write evidence (redacted)
$summary = @{
    correlationId = $correlationId
    runbookId = $runbookId
    paymentId = $paymentId
    koreId = $koreId
    transferId = $transferId
    executedAt = (Get-Date).ToString('o')
    phases = $phases
    krakenBaseline = if ($krakenBefore.body) { $krakenBefore.body.balances } else { $null }
    krakenAfter = if ($krakenAfter.body) { $krakenAfter.body.balances } else { $null }
    vaultBalance = if ($balBefore.body) { $balBefore.body } else { $null }
    commands = @(
        "POST $base/api/vault/$sourceVault/transfer-usdt [Bearer REDACTED]"
        "POST $base/api/v1/universal-ledger/blockchain-bridge/run-all"
        "POST $base/api/transfer/liquidity-bridge-crypto-transfer"
        "GET $base/api/v1/exchange/kraken/balance"
        "POST http://127.0.0.1:9094/mcp runbooks.execute"
    )
}
$summary | ConvertTo-Json -Depth 8 | Set-Content -Path (Join-Path $evidenceDir 'execution-summary.json') -Encoding utf8
$summary | ConvertTo-Json -Depth 8
