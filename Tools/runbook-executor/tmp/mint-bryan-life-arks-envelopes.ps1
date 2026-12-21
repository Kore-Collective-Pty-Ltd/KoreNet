$ErrorActionPreference = 'Stop'

Set-Location (Split-Path $PSScriptRoot -Parent)
$env:AZURE_TOKEN_CREDENTIALS = 'AzureCliCredential'

$keyId = az keyvault key show `
  --vault-name koreconfigsa `
  --name rb-approval-bryan-maiden `
  --query key.kid `
  --output tsv
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($keyId)) {
  throw 'Unable to resolve the versioned Bryan approval key ID.'
}

$approvals = @(
  @{
    RunbookId = 'RB-BRYAN-FINAL-LAUNCH-COMPLETE-001'
    CorrelationId = '0dde06d7-41c7-4586-a5c8-72e772c6f07e'
    ParametersFile = 'tmp\rb-bryan-final-launch-complete-001-params.json'
    EnvelopeFile = 'tmp\rb-bryan-final-launch-complete-001-envelope.json'
    ExpectedHash = '7436d9acb3f5c4aaf0306262f0863d6d1d8600981013ba77ea5f36fa8a2b426c'
  },
  @{
    RunbookId = 'RB-LIFE-KORENET-KORENATIONS-LAUNCH-001'
    CorrelationId = '66e4ec7c-0443-470c-8ba1-662032372593'
    ParametersFile = 'tmp\rb-life-korenet-korenations-launch-001-params.json'
    EnvelopeFile = 'tmp\rb-life-korenet-korenations-launch-001-envelope.json'
    ExpectedHash = '19e9fb5a1c65aac0bdb147baa9f866f59d1660f6d586aaa23e7893562f940171'
  },
  @{
    RunbookId = 'RB-ARKS-MICROSOFT-LEDGER-ADDENDUM-001'
    CorrelationId = '6ab099ae-b312-476a-81a8-7d86d2bafed2'
    ParametersFile = 'tmp\rb-arks-microsoft-ledger-addendum-001-params.json'
    EnvelopeFile = 'tmp\rb-arks-microsoft-ledger-addendum-001-envelope.json'
    ExpectedHash = 'e7f387f6e3c35e51c3800bb19f1805cd1633bfe4d9de8a3588a021dbb4b19870'
  }
)

foreach ($approval in $approvals) {
  $envelopeJson = & node -r ts-node/register src/signApprovalEnvelope.ts `
    --key-id $keyId `
    --authority-id bryan-maiden `
    --authority-role sovereign-signer `
    --source-channel sovereign-quorum-approvals `
    --runbook-id $approval.RunbookId `
    --correlation-id $approval.CorrelationId `
    --parameters-file $approval.ParametersFile `
    --lifetime-seconds 300
  if ($LASTEXITCODE -ne 0) {
    throw "Envelope signing failed for $($approval.RunbookId)."
  }

  $envelopeJson | Set-Content -Encoding utf8NoBOM $approval.EnvelopeFile
  $envelope = $envelopeJson | ConvertFrom-Json
  if ($envelope.parametersSha256 -ne $approval.ExpectedHash) {
    Remove-Item $approval.EnvelopeFile -Force -ErrorAction SilentlyContinue
    throw "Parameter hash mismatch for $($approval.RunbookId)."
  }

  [pscustomobject]@{
    RunbookId = $approval.RunbookId
    CorrelationId = $approval.CorrelationId
    ParametersSha256 = $envelope.parametersSha256
    ExpiresAt = $envelope.expiresAt
    EnvelopeFile = $approval.EnvelopeFile
  }
}
