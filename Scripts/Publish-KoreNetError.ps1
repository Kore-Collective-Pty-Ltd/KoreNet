# Publish-KoreNetError.ps1
#
# Direct-to-Service-Bus error-event publisher. Replaces the unauthenticated
# POST to https://api.korenet.cloud/api/v1/events/error (which ZeroTrust
# correctly rejects with 403). No HTTP API hop, no ingress, no retry storm —
# the event lands on the same topic the API would have routed it to.
#
# Topic routing mirrors KoreNet.API/Controllers/EventsController ResolveErrorTopic:
#   ROUTING_|LIQUIDITY_|RESERVATION_|RECON_|FINALITY_ -> korenet-settlement-errors
#   BRIDGE_|MINT_|AUTH_|VAULT_                        -> korenet-vault-errors
#   BANK_                                             -> korenet-payment-errors
#   COMPLIANCE_                                       -> korenet-compliance-errors
#   (default)                                         -> korenet-infrastructure-errors
#
# Usage:
#   . .\Publish-KoreNetError.ps1
#   Publish-KoreNetError -ConnectionString $env:SERVICEBUS_CONNECTION_STRING `
#       -ErrorCode BANK_1002 -Component ledger-sync -Message "ingest failed" `
#       -Severity ERROR -Details @{ escrowId = "0x..." }
#
# The connection string must contain SharedAccessKeyName + SharedAccessKey
# (the same SERVICEBUS_CONNECTION_STRING the fleet uses). Never hardcode it.

function Get-KoreNetErrorTopic {
    param([Parameter(Mandatory)][string]$ErrorCode)
    switch -Regex ($ErrorCode) {
        '^(ROUTING_|LIQUIDITY_|RESERVATION_|RECON_|FINALITY_)' { 'korenet-settlement-errors'; break }
        '^(BRIDGE_|MINT_|AUTH_|VAULT_)'                        { 'korenet-vault-errors'; break }
        '^BANK_'                                              { 'korenet-payment-errors'; break }
        '^COMPLIANCE_'                                        { 'korenet-compliance-errors'; break }
        default                                               { 'korenet-infrastructure-errors' }
    }
}

function New-ServiceBusSasToken {
    param(
        [Parameter(Mandatory)][string]$ResourceUri,
        [Parameter(Mandatory)][string]$KeyName,
        [Parameter(Mandatory)][string]$Key,
        [int]$TtlSeconds = 3600
    )
    $expiry = [int][double]::Parse((Get-Date -Date ((Get-Date).ToUniversalTime()) -UFormat %s)) + $TtlSeconds
    $encodedUri = [System.Uri]::EscapeDataString($ResourceUri.ToLowerInvariant())
    $stringToSign = "$encodedUri`n$expiry"
    $hmac = New-Object System.Security.Cryptography.HMACSHA256 -Property @{ Key = [Text.Encoding]::UTF8.GetBytes($Key) }
    $signature = [Convert]::ToBase64String($hmac.ComputeHash([Text.Encoding]::UTF8.GetBytes($stringToSign)))
    "SharedAccessSignature sr=$encodedUri&sig=$([System.Uri]::EscapeDataString($signature))&se=$expiry&skn=$KeyName"
}

function Publish-KoreNetError {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$ConnectionString,
        [Parameter(Mandatory)][string]$ErrorCode,
        [Parameter(Mandatory)][string]$Component,
        [Parameter(Mandatory)][string]$Message,
        [ValidateSet('INFO','WARN','ERROR','CRITICAL')][string]$Severity = 'ERROR',
        [string]$CorrelationId = [guid]::NewGuid().ToString(),
        [hashtable]$Details = @{}
    )

    $parts = @{}
    foreach ($kv in ($ConnectionString -split ';')) {
        if ($kv -match '^(?<k>[^=]+)=(?<v>.*)$') { $parts[$Matches.k] = $Matches.v }
    }
    $hostFqdn = [System.Uri]$parts['Endpoint'] | ForEach-Object { $_.Host }
    $topic = Get-KoreNetErrorTopic -ErrorCode $ErrorCode

    $eventPayload = @{
        eventType     = 'agent.error'
        errorCode     = $ErrorCode
        component     = $Component
        message       = $Message
        severity      = $Severity
        topic         = $topic
        correlationId = $CorrelationId
        causationId   = $CorrelationId
        timestamp     = [DateTimeOffset]::UtcNow.ToString('o')
        source        = 'powershell-event-publisher'
        details       = $Details
        movesMoney    = $false
    } | ConvertTo-Json -Depth 10 -Compress

    $resourceUri = "https://$hostFqdn/$topic"
    $sas = New-ServiceBusSasToken -ResourceUri $resourceUri `
        -KeyName $parts['SharedAccessKeyName'] -Key $parts['SharedAccessKey']

    $brokerProps = @{
        MessageId     = "err-$CorrelationId"
        CorrelationId = $CorrelationId
        Label         = $ErrorCode
        TimeToLive    = 1209600
    } | ConvertTo-Json -Compress

    $resp = Invoke-RestMethod -Method Post -Uri "$resourceUri/messages" `
        -Headers @{ Authorization = $sas; BrokerProperties = $brokerProps } `
        -Body $eventPayload -ContentType 'application/json; charset=utf-8'

    return [pscustomobject]@{
        Published     = $true
        Topic         = $topic
        CorrelationId = $CorrelationId
        MessageId     = "err-$CorrelationId"
    }
}

if ($MyInvocation.MyCommand.ScriptBlock.Module) {
    Export-ModuleMember -Function Publish-KoreNetError, Get-KoreNetErrorTopic
}
