param(
    [Parameter(Mandatory)] [string]$Sql,
    [string]$BaseUrl = 'http://127.0.0.1:18172/mcp'
)
$ErrorActionPreference = 'Stop'
$h = @{ 'Accept' = 'application/json, text/event-stream'; 'Content-Type' = 'application/json' }
$init = '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"probe","version":"1.0"}}}'
$r = Invoke-WebRequest -Uri $BaseUrl -Method POST -Headers $h -Body $init -TimeoutSec 20 -UseBasicParsing -SkipHttpErrorCheck
$sid = [string]$r.Headers['mcp-session-id']
$h2 = $h.Clone(); $h2['mcp-session-id'] = $sid
Invoke-WebRequest -Uri $BaseUrl -Method POST -Headers $h2 -Body '{"jsonrpc":"2.0","method":"notifications/initialized"}' -TimeoutSec 10 -UseBasicParsing -SkipHttpErrorCheck | Out-Null
$payload = @{ jsonrpc='2.0'; id=2; method='tools/call'; params=@{ name='postgres.query'; arguments=@{ sql=$Sql } } } | ConvertTo-Json -Depth 6 -Compress
$r2 = Invoke-WebRequest -Uri $BaseUrl -Method POST -Headers $h2 -Body $payload -TimeoutSec 30 -UseBasicParsing -SkipHttpErrorCheck
$body = [string]$r2.Content
$m = [regex]::Match($body, 'data: (.+)')
if (-not $m.Success) { Write-Host "RAW: $($body.Substring(0,[Math]::Min(300,$body.Length)))"; exit 1 }
$res = $m.Groups[1].Value | ConvertFrom-Json
if ($res.error) { Write-Host "ERROR: $($res.error.message)"; exit 1 }
$data = $res.result.content[0].text | ConvertFrom-Json
$data.rows | ConvertTo-Json -Depth 5
