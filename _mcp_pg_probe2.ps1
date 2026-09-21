$ErrorActionPreference = 'Stop'

$port = 18099
$job = Start-Job -ScriptBlock {
    kubectl --context akskoreneet -n korenet-copilot port-forward svc/mcp-postgres 18099:8080 2>&1
}

function Invoke-Mcp {
    param($Headers, $Port, $Sql, $Params, $Id)
    $body = @{
        jsonrpc = '2.0'
        id      = $Id
        method  = 'tools/call'
        params  = @{
            name      = 'postgres_query'
            arguments = @{
                sql           = $Sql
                params        = $Params
                maxRows       = 50
                correlationId = '9f1c2f7a-3c4d-4a1e-8b2f-6d5e4c3b2a19'
            }
        }
    } | ConvertTo-Json -Depth 10 -Compress
    $r = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/mcp" -Method Post -Headers $Headers -Body $body -TimeoutSec 45 -SkipHttpErrorCheck
    return $r.Content
}

try {
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Milliseconds 500
        try {
            $probe = Invoke-WebRequest -Uri "http://127.0.0.1:$port/health" -TimeoutSec 3 -SkipHttpErrorCheck
            if ($probe.StatusCode -ge 200) { break }
        } catch { }
    }

    $headers = @{ 'Content-Type' = 'application/json'; 'Accept' = 'application/json, text/event-stream' }
    $init = @{ jsonrpc='2.0'; id=1; method='initialize'; params=@{ protocolVersion='2024-11-05'; capabilities=@{}; clientInfo=@{ name='korenet-verify'; version='1.0.0' } } } | ConvertTo-Json -Depth 8 -Compress
    $initResp = Invoke-WebRequest -Uri "http://127.0.0.1:$port/mcp" -Method Post -Headers $headers -Body $init -TimeoutSec 30 -SkipHttpErrorCheck
    $sessionId = $initResp.Headers['mcp-session-id']
    if ($sessionId -is [array]) { $sessionId = $sessionId[0] }
    if ($sessionId) { $headers['mcp-session-id'] = $sessionId }
    Invoke-WebRequest -Uri "http://127.0.0.1:$port/mcp" -Method Post -Headers $headers -Body (@{jsonrpc='2.0';method='notifications/initialized'}|ConvertTo-Json -Compress) -TimeoutSec 15 -SkipHttpErrorCheck | Out-Null

    Write-Output '--- CANDIDATE TABLES ---'
    Write-Output (Invoke-Mcp $headers $port "SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND (table_name ILIKE '%nostro%' OR table_name ILIKE '%reconcil%' OR table_name ILIKE '%linked%') ORDER BY table_name" @() 11)

    Write-Output '--- ALL LINKED ROWS ---'
    Write-Output (Invoke-Mcp $headers $port 'SELECT vault_id, account_number, currency, is_reconciled, available_balance IS NOT NULL AS has_available, pending_balance IS NOT NULL AS has_pending, linked_at FROM linked_bank_accounts ORDER BY linked_at' @() 12)
}
finally {
    Stop-Job $job -ErrorAction SilentlyContinue
    Remove-Job $job -Force -ErrorAction SilentlyContinue
}
