function New-CorrelationId {
    return [System.Guid]::NewGuid().ToString()
}

function Get-Timestamp {
    return [System.DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ")
}

function Write-StructuredLog {
    param(
        [string]$CorrelationId,
        [string]$Severity,
        [string]$Source,
        [string]$ErrorCode,
        [string]$Message,
        [hashtable]$Context = @{},
        [string]$LogPath
    )

    $timestamp = Get-Timestamp
    $entry = [ordered]@{
        correlationId = $CorrelationId
        causationId   = $CorrelationId
        severity      = $Severity
        timestamp     = $timestamp
        timestampUtc  = $timestamp
        eventType     = "watchdog.error"
        tenantId      = [Environment]::GetEnvironmentVariable("AZURE_TENANT_ID", "Process")
        source        = $Source
        error         = [ordered]@{
            code     = $ErrorCode
            message  = $Message
            category = "infrastructure"
        }
        context = $Context
    }

    $json = $entry | ConvertTo-Json -Depth 5 -Compress
    $color = switch ($Severity) {
        "CRITICAL" { "Red" }
        "HIGH"     { "Yellow" }
        "MEDIUM"   { "Cyan" }
        "LOW"      { "Gray" }
        default    { "White" }
    }
    Write-Host "[$Severity] $timestamp | $Source | $ErrorCode | $Message" -ForegroundColor $color
    if ($LogPath) {
        if (-not (Test-Path -LiteralPath $LogPath -PathType Container)) {
            Write-Error "Structured log directory is unavailable: $LogPath"
        }
        else {
            $logFile = Join-Path $LogPath "mcp-watchdog-$(Get-Date -Format 'yyyyMMdd').jsonl"
            Add-Content -Path $logFile -Value $json -Encoding UTF8 -ErrorAction Stop
        }
    }
    return $json
}

function Resolve-KoreNetMcpJwt {
    if ($env:KORENET_MCP_JWT) { return $env:KORENET_MCP_JWT }
    return $null
}

function Test-WatchdogHttpsEndpoint {
    param([string]$Endpoint)

    $uri = $null
    return [Uri]::TryCreate($Endpoint, [UriKind]::Absolute, [ref]$uri) -and
        $uri.Scheme -eq "https" -and -not $uri.UserInfo
}

function Get-WatchdogTransportParameters {
    $parameters = @{}
    $thumbprint = [Environment]::GetEnvironmentVariable("KORENET_MCP_CLIENT_CERT_THUMBPRINT", "Process")
    if ($thumbprint) {
        if ($thumbprint -notmatch '^[0-9a-fA-F]{40}$') {
            throw "KORENET_MCP_CLIENT_CERT_THUMBPRINT must be a certificate-store SHA-1 thumbprint."
        }
        $parameters.CertificateThumbprint = $thumbprint
    }
    return $parameters
}

function Publish-ErrorEvent {
    param(
        [string]$Endpoint,
        [string]$CorrelationId,
        [string]$Severity,
        [string]$Topic,
        [string]$ErrorCode,
        [string]$Message,
        [hashtable]$Context,
        [bool]$DryRun,
        [string]$Source = "mcp-watchdog"
    )

    if (-not $Endpoint) {
        Write-StructuredLog -CorrelationId $CorrelationId -Severity "HIGH" -Source $Source `
            -ErrorCode "MCP_WATCHDOG_EVENT_PUBLISH_FAILED" -Message "EventBus endpoint is not configured" `
            -Context @{ topic = $Topic; reason = "MISSING_ENDPOINT" } -LogPath $logPath | Out-Null
        return "UNCONFIRMED"
    }
    if (-not (Test-WatchdogHttpsEndpoint -Endpoint $Endpoint)) {
        Write-StructuredLog -CorrelationId $CorrelationId -Severity "HIGH" -Source $Source `
            -ErrorCode "MCP_WATCHDOG_EVENT_PUBLISH_FAILED" -Message "EventBus endpoint must use HTTPS" `
            -Context @{ topic = $Topic; reason = "INVALID_ENDPOINT" } -LogPath $logPath | Out-Null
        return "UNCONFIRMED"
    }

    $payload = @{
        correlationId = $CorrelationId
        causationId   = $CorrelationId
        eventType     = "watchdog.error"
        severity      = $Severity
        topic         = $Topic
        source        = $Source
        timestampUtc  = Get-Timestamp
        tenantId      = [Environment]::GetEnvironmentVariable("AZURE_TENANT_ID", "Process")
        agentId       = $Source
        component     = $Source
        errorCode     = $ErrorCode
        message       = $Message
        details       = $Context
    } | ConvertTo-Json -Depth 5

    if ($DryRun) {
        Write-Host "  [DryRun] Would publish to EventBus topic: $Topic" -ForegroundColor DarkGray
        return "DRY_RUN"
    }

    $jwt = Resolve-KoreNetMcpJwt
    if (-not $jwt) {
        Write-StructuredLog -CorrelationId $CorrelationId -Severity "HIGH" -Source $Source `
            -ErrorCode "MCP_WATCHDOG_EVENT_PUBLISH_FAILED" -Message "EventBus credential is not configured" `
            -Context @{ topic = $Topic; reason = "MISSING_CREDENTIAL" } -LogPath $logPath | Out-Null
        return "UNCONFIRMED"
    }

    try {
        $headers = @{ Authorization = "Bearer $jwt" }
        $transport = Get-WatchdogTransportParameters
        $receipt = Invoke-RestMethod -Uri $Endpoint -Method POST -Body $payload -ContentType "application/json" -Headers $headers -TimeoutSec 10 -ErrorAction Stop @transport
        $properties = if ($null -ne $receipt) { $receipt.PSObject.Properties.Name } else { @() }
        if ("publisher" -notin $properties -or "topic" -notin $properties -or "messageId" -notin $properties -or
            $receipt.publisher -ne "azure-service-bus-eventbus" -or $receipt.topic -ne $Topic -or -not $receipt.messageId) {
            Write-StructuredLog -CorrelationId $CorrelationId -Severity "HIGH" -Source $Source `
                -ErrorCode "MCP_WATCHDOG_EVENT_PUBLISH_FAILED" -Message "Service Bus delivery was not confirmed" `
                -Context @{ topic = $Topic; reason = "UNCONFIRMED_RECEIPT" } -LogPath $logPath | Out-Null
            return "UNCONFIRMED"
        }
        Write-Host "  OK Error event published to $Topic" -ForegroundColor DarkGreen
        return "SERVICE_BUS"
    }
    catch {
        Write-StructuredLog -CorrelationId $CorrelationId -Severity "HIGH" -Source $Source `
            -ErrorCode "MCP_WATCHDOG_EVENT_PUBLISH_FAILED" -Message "EventBus publish failed" `
            -Context @{ topic = $Topic; reason = "TRANSPORT_OR_AUTH_FAILURE" } -LogPath $logPath | Out-Null
        return "UNCONFIRMED"
    }
}

function Send-TeamsAlert {
    param(
        [string]$Endpoint,
        [string]$Channel,
        [string]$CorrelationId,
        [string]$Severity,
        [string]$ErrorCode,
        [string]$Message,
        [string]$BusStatus,
        [bool]$DryRun,
        [string]$Source = "mcp-watchdog"
    )

    $failureReason = $null
    if (-not $Endpoint -or -not $Channel) {
        $failureReason = "MISSING_CONFIGURATION"
    }
    elseif (-not (Test-WatchdogHttpsEndpoint -Endpoint $Endpoint)) {
        $failureReason = "INVALID_ENDPOINT"
    }
    elseif ($DryRun) {
        Write-Host "  [DryRun] Would notify Teams channel: $Channel" -ForegroundColor DarkGray
        return
    }
    elseif (-not (Resolve-KoreNetMcpJwt)) {
        $failureReason = "MISSING_CREDENTIAL"
    }
    else {
        $payload = @{
            channel_name = $Channel
            message = "$Severity $ErrorCode - $Message. correlationId=$CorrelationId; eventBus=$BusStatus"
        } | ConvertTo-Json -Compress
        try {
            $headers = @{ Authorization = "Bearer $(Resolve-KoreNetMcpJwt)" }
            $transport = Get-WatchdogTransportParameters
            $receipt = Invoke-RestMethod -Uri $Endpoint -Method POST -Body $payload -ContentType "application/json" -Headers $headers -TimeoutSec 10 -ErrorAction Stop @transport
            $properties = if ($null -ne $receipt) { $receipt.PSObject.Properties.Name } else { @() }
            if ("status" -notin $properties -or "message" -notin $properties -or
                $receipt.status -ne "SENT" -or $null -eq $receipt.message -or
                "delivered" -notin $receipt.message.PSObject.Properties.Name -or $receipt.message.delivered -ne $true) {
                $failureReason = "UNCONFIRMED_RECEIPT"
            }
            else {
                Write-Host "  OK Teams alert delivered to $Channel" -ForegroundColor DarkGreen
                return
            }
        }
        catch {
            $failureReason = "TRANSPORT_OR_AUTH_FAILURE"
        }
    }

    Write-StructuredLog -CorrelationId $CorrelationId -Severity "HIGH" -Source $Source `
        -ErrorCode "MCP_WATCHDOG_TEAMS_DELIVERY_FAILED" -Message "Teams alert delivery was not confirmed" `
        -Context @{ reason = $failureReason; originalErrorCode = $ErrorCode } -LogPath $logPath | Out-Null
    if ($wdCfg.publishToEventBus) {
        $null = Publish-ErrorEvent -Endpoint $wdCfg.eventBusEndpoint -CorrelationId $CorrelationId `
            -Severity "HIGH" -Topic "korenet-infrastructure-errors" -ErrorCode "MCP_WATCHDOG_TEAMS_DELIVERY_FAILED" `
            -Message "Teams alert delivery was not confirmed" -Source $Source `
            -Context @{ reason = $failureReason; originalErrorCode = $ErrorCode } -DryRun $DryRun
    }
}
