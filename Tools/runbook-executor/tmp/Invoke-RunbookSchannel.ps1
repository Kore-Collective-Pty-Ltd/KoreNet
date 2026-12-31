#requires -Version 7
# MCP streamable-HTTP client for runbooks_execute that authenticates with a
# client certificate from the Windows store (non-exportable key) via curl/schannel.
# Mirrors the arguments sent by src/invokeRunbook.ts.
param(
  [Parameter(Mandatory)] [string]$RunbookId,
  [Parameter(Mandatory)] [string]$ParametersFile,
  [Parameter(Mandatory)] [string]$EnvelopeFile,
  [Parameter(Mandatory)] [string]$ConfirmationPhrase,
  [Parameter(Mandatory)] [string]$CertThumbprint,
  [ValidateSet('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')] [string]$Severity = 'HIGH',
  [string]$Endpoint = 'https://mcp-runbook-executor.korenet.cloud/mcp'
)
$ErrorActionPreference = 'Stop'
$work = Join-Path ([IO.Path]::GetTempPath()) "rb-invoke-$([guid]::NewGuid().ToString('N'))"
New-Item -ItemType Directory -Path $work | Out-Null
$jar = Join-Path $work 'cookies.txt'
$session = $null

function Invoke-Mcp([hashtable]$Message, [int]$TimeoutSeconds = 600) {
  $bodyFile = Join-Path $work "body-$([guid]::NewGuid().ToString('N')).json"
  $headerFile = Join-Path $work "headers-$([guid]::NewGuid().ToString('N')).txt"
  $Message | ConvertTo-Json -Depth 50 -Compress | Set-Content -Encoding utf8NoBOM $bodyFile
  $args = @('-s', '-m', "$TimeoutSeconds", '--cert', "CurrentUser\My\$CertThumbprint", '-c', $jar, '-b', $jar,
    '-D', $headerFile, '-H', 'Content-Type: application/json', '-H', 'Accept: application/json, text/event-stream',
    '--data-binary', "@$bodyFile")
  if ($script:session) { $args += @('-H', "Mcp-Session-Id: $script:session") }
  $raw = (& curl.exe @args $Endpoint) -join "`n"
  $headers = Get-Content -Raw $headerFile
  $status = [regex]::Matches($headers, 'HTTP/\S+\s+(\d{3})') | Select-Object -Last 1 | ForEach-Object { $_.Groups[1].Value }
  $sid = [regex]::Match($headers, '(?im)^mcp-session-id:\s*(\S+)').Groups[1].Value
  if ($sid) { $script:session = $sid }
  if (-not $Message.ContainsKey('id')) { return $null }
  if ($status -notmatch '^2') { throw "MCP HTTP $status for $($Message.method): $($raw.Substring(0, [Math]::Min(500, $raw.Length)))" }
  $payloads = if ($raw -match '(?m)^data:') {
    [regex]::Matches($raw, '(?m)^data:\s?(.*)$') | ForEach-Object { $_.Groups[1].Value }
  } else { @($raw) }
  foreach ($p in $payloads) {
    if (-not $p.Trim()) { continue }
    $obj = $p | ConvertFrom-Json -Depth 100
    if ($obj.id -eq $Message.id) { return $obj }
  }
  throw "No JSON-RPC response for id $($Message.id): $($raw.Substring(0, [Math]::Min(500, $raw.Length)))"
}

try {
  $init = Invoke-Mcp @{ jsonrpc = '2.0'; id = 1; method = 'initialize'; params = @{
      protocolVersion = '2025-03-26'; capabilities = @{}; clientInfo = @{ name = 'runbook-invoker-schannel'; version = '1.0.0' } } } 60
  if ($init.error) { throw "initialize failed: $($init.error | ConvertTo-Json -Compress)" }
  Invoke-Mcp @{ jsonrpc = '2.0'; method = 'notifications/initialized' } 30 | Out-Null
  $tools = Invoke-Mcp @{ jsonrpc = '2.0'; id = 2; method = 'tools/list'; params = @{} } 60
  if (-not ($tools.result.tools.name -contains 'runbooks_execute')) { throw 'runbooks_execute is not exposed by the endpoint' }

  $envelope = Get-Content -Raw $EnvelopeFile | ConvertFrom-Json -AsHashtable
  $parameters = Get-Content -Raw $ParametersFile | ConvertFrom-Json -AsHashtable
  if ($envelope.runbookId -ne $RunbookId) { throw 'approval envelope runbookId does not match' }
  $call = Invoke-Mcp @{ jsonrpc = '2.0'; id = 3; method = 'tools/call'; params = @{
      name = 'runbooks_execute'; arguments = @{
        runbookId = $RunbookId; parameters = $parameters; confirmationPhrase = $ConfirmationPhrase
        correlationId = $envelope.correlationId; severity = $Severity; approvalEnvelope = $envelope } } } 900
  [pscustomobject]@{ endpoint = $Endpoint; runbookId = $RunbookId; correlationId = $envelope.correlationId; result = $call } |
    ConvertTo-Json -Depth 100
}
finally { Remove-Item $work -Recurse -Force -ErrorAction SilentlyContinue }
