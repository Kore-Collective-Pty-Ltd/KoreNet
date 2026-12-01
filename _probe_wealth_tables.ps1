$ErrorActionPreference = 'Stop'
$base = 'https://mcp-postgres.korenet.cloud/mcp'
$h = @{ 'Accept' = 'application/json, text/event-stream'; 'Content-Type' = 'application/json' }

function Invoke-PgQuery([string]$sql) {
    $init = '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"probe","version":"1.0"}}}'
    $r = Invoke-WebRequest -Uri $base -Method POST -Headers $h -Body $init -TimeoutSec 20 -UseBasicParsing -SkipHttpErrorCheck
    $sid = [string]$r.Headers['mcp-session-id']
    $h2 = $h.Clone(); $h2['mcp-session-id'] = $sid
    Invoke-WebRequest -Uri $base -Method POST -Headers $h2 -Body '{"jsonrpc":"2.0","method":"notifications/initialized"}' -TimeoutSec 10 -UseBasicParsing -SkipHttpErrorCheck | Out-Null
    $payload = @{ jsonrpc='2.0'; id=2; method='tools/call'; params=@{ name='postgres.query'; arguments=@{ sql=$sql } } } | ConvertTo-Json -Depth 6 -Compress
    foreach ($try in 1..4) {
        $r2 = Invoke-WebRequest -Uri $base -Method POST -Headers $h2 -Body $payload -TimeoutSec 30 -UseBasicParsing -SkipHttpErrorCheck
        $body = [string]$r2.Content
        if ($body -notmatch 'Session not found') {
            $m = [regex]::Match($body, 'data: (.+)')
            if ($m.Success) { return ($m.Groups[1].Value | ConvertFrom-Json) }
        }
    }
    return $null
}

$sql = @"
SELECT 'ledger.account_balances' t, count(*) n FROM ledger.account_balances
UNION ALL SELECT 'ledger.ledger_accounts', count(*) FROM ledger.ledger_accounts
UNION ALL SELECT 'ledger.ledger_entries', count(*) FROM ledger.ledger_entries
UNION ALL SELECT 'card_issuance.issued_cards', count(*) FROM card_issuance.issued_cards
UNION ALL SELECT 'treasury_crypto.treasury_crypto_liquidity_credits', count(*) FROM treasury_crypto.treasury_crypto_liquidity_credits
UNION ALL SELECT 'settlement.payment', count(*) FROM settlement.payment
"@

$res = Invoke-PgQuery $sql
if ($res.result) {
    ($res.result.content[0].text | ConvertFrom-Json).rows | ForEach-Object { Write-Host ("{0}: {1}" -f $_.t, $_.n) }
} elseif ($res.error) {
    Write-Host "ERROR: $($res.error.message)"
} else {
    Write-Host "no response after retries"
}
