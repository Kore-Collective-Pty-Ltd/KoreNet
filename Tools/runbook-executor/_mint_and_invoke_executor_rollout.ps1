$ErrorActionPreference = 'Stop'
Set-Location C:\Code\korenetnew\Tools\runbook-executor

$runbookId = 'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03'
$parametersJson = '{"image":"korenetsacr.azurecr.io/mcp/runbook-executor@sha256:68a6c276def52fe9cd2824d74137386d2ec5d9f6fe09e22ac3debf79f859e35f","dryRun":false}'

# Capture the script's full output (both Write-Host and pipeline lines land in
# stdout for a non-interactive child process). Find the JSON object precisely
# via string-literal-aware brace-depth counting, so any trailing text after the
# envelope (which may itself contain a stray '}') cannot corrupt the extraction.
$mintOutput = & pwsh -File ..\..\Scripts\mint-golive-arm-approval.ps1 `
  -SigningKeyName 'rb-approval-bryan-maiden' `
  -RunbookId $runbookId `
  -ParametersJson $parametersJson

$joined = ($mintOutput -join "`n")
$openIdx = $joined.IndexOf('{')
if ($openIdx -lt 0) {
  Write-Output $joined
  throw "could not locate the start of a JSON object in mint script output (see full output above)"
}

$depth = 0
$inString = $false
$escaped = $false
$closeIdx = -1
for ($i = $openIdx; $i -lt $joined.Length; $i++) {
  $ch = $joined[$i]
  if ($inString) {
    if ($escaped) { $escaped = $false }
    elseif ($ch -eq '\') { $escaped = $true }
    elseif ($ch -eq '"') { $inString = $false }
    continue
  }
  if ($ch -eq '"') { $inString = $true; continue }
  if ($ch -eq '{') { $depth++ }
  elseif ($ch -eq '}') {
    $depth--
    if ($depth -eq 0) { $closeIdx = $i; break }
  }
}
if ($closeIdx -lt 0) {
  Write-Output $joined
  throw "could not find a balanced closing brace for the JSON object (see full output above)"
}
$envelopeJsonText = $joined.Substring($openIdx, $closeIdx - $openIdx + 1).Trim()

# Sanity-check it's actually parseable JSON before writing the file.
$envelopeObj = $envelopeJsonText | ConvertFrom-Json
if ($envelopeObj.runbookId -ne $runbookId) { throw "minted envelope runbookId mismatch: $($envelopeObj.runbookId)" }
Write-Output "minted envelope OK. correlationId=$($envelopeObj.correlationId) expiresAt=$($envelopeObj.expiresAt)"

[IO.File]::WriteAllText("$PWD\envelope.json", $envelopeJsonText, [Text.UTF8Encoding]::new($false))

npx ts-node src/invokeRunbook.ts `
  --runbook-id $runbookId `
  --approval-envelope-file envelope.json `
  --parameters-json $parametersJson `
  --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: $runbookId"
