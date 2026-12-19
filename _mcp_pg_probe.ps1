$ErrorActionPreference = 'Stop'

$port = 18099
$job = Start-Job -ScriptBlock {
    kubectl --context akskoreneet -n korenet-copilot port-forward svc/mcp-postgres 18099:8080 2>&1
}

try {
    $ready = $false
    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Milliseconds 500
        try {
            $probe = Invoke-WebRequest -Uri "http://127.0.0.1:$port/health" -TimeoutSec 3 -SkipHttpErrorCheck
            if ($probe.StatusCode -ge 200) { $ready = $true; Write-Output "HEALTH=$($probe.Content)"; break }
        } catch { }
    }
    if (-not $ready) { throw "port-forward to mcp-postgres did not become ready" }

    $headers = @{
        'Content-Type' = 'application/json'
        'Accept'       = 'application/json, text/event-stream'
    }

    $init = @{
        jsonrpc = '2.0'
        id      = 1
        method  = 'initialize'
        params  = @{
            protocolVersion = '2024-11-05'
            capabilities    = @{}
            clientInfo      = @{ name = 'korenet-verify'; version = '1.0.0' }
        }
    } | ConvertTo-Json -Depth 8 -Compress

    $initResp = Invoke-WebRequest -Uri "http://127.0.0.1:$port/mcp" -Method Post -Headers $headers -Body $init -TimeoutSec 30 -SkipHttpErrorCheck
    $sessionId = $initResp.Headers['mcp-session-id']
    if ($sessionId -is [array]) { $sessionId = $sessionId[0] }

    Write-Output "INIT_STATUS=$([int]$initResp.StatusCode)"
    Write-Output "SESSION=$sessionId"
    Write-Output "INIT_BODY=$($initResp.Content)"

    if ($sessionId) { $headers['mcp-session-id'] = $sessionId }

    $notify = @{ jsonrpc = '2.0'; method = 'notifications/initialized' } | ConvertTo-Json -Compress
    Invoke-WebRequest -Uri "http://127.0.0.1:$port/mcp" -Method Post -Headers $headers -Body $notify -TimeoutSec 15 -SkipHttpErrorCheck | Out-Null

    $listResp = Invoke-WebRequest -Uri "http://127.0.0.1:$port/mcp" -Method Post -Headers $headers -Body (@{jsonrpc='2.0';id=9;method='tools/list'} | ConvertTo-Json -Compress) -TimeoutSec 30 -SkipHttpErrorCheck
    Write-Output "TOOLS_BODY=$($listResp.Content)"

    $sql = 'SELECT vault_id, kore_id, role, account_name, bank_name, swift_code, account_number, currency, jurisdiction, is_reconciled, linked_at, linked_by FROM linked_bank_accounts WHERE account_number = $1 OR vault_id = $2'

    $call = @{
        jsonrpc = '2.0'
        id      = 2
        method  = 'tools/call'
        params  = @{
            name      = 'postgres_query'
            arguments = @{
                sql           = $sql
                params        = @('10277185279', 'STANDBANK_ZAR_CORRIDOR')
                correlationId = '9f1c2f7a-3c4d-4a1e-8b2f-6d5e4c3b2a19'
            }
        }
    } | ConvertTo-Json -Depth 10 -Compress

    $callResp = Invoke-WebRequest -Uri "http://127.0.0.1:$port/mcp" -Method Post -Headers $headers -Body $call -TimeoutSec 45 -SkipHttpErrorCheck
    Write-Output "QUERY_STATUS=$([int]$callResp.StatusCode)"
    Write-Output "QUERY_BODY=$($callResp.Content)"
}
finally {
    Stop-Job $job -ErrorAction SilentlyContinue
    Remove-Job $job -Force -ErrorAction SilentlyContinue
}
