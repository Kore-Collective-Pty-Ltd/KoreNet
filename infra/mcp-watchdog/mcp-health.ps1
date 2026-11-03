function Get-McpClientCertificate {
    param([string]$Thumbprint)

    $store = [System.Security.Cryptography.X509Certificates.X509Store]::new(
        [System.Security.Cryptography.X509Certificates.StoreName]::My,
        [System.Security.Cryptography.X509Certificates.StoreLocation]::CurrentUser
    )
    try {
        $store.Open([System.Security.Cryptography.X509Certificates.OpenFlags]::ReadOnly)
        $certificates = @($store.Certificates.Find(
            [System.Security.Cryptography.X509Certificates.X509FindType]::FindByThumbprint,
            $Thumbprint,
            $true
        ) | Where-Object { $_.HasPrivateKey })
        if ($certificates.Count -ne 1) {
            throw "A unique valid client certificate with a private-key handle was not found."
        }
        return $certificates[0]
    }
    finally {
        $store.Close()
    }
}

function Test-McpHealth {
    param(
        [string]$Name,
        [string]$HealthUrl,
        [string]$McpUrl,
        [int]$TimeoutSeconds
    )

    $checks = @()
    if ($HealthUrl) { $checks += @{ Kind = "health"; Url = $HealthUrl } }
    if ($McpUrl) { $checks += @{ Kind = "mcp"; Url = $McpUrl } }
    if ($checks.Count -eq 0 -or $TimeoutSeconds -le 0) {
        return @{ Healthy = $false; StatusCode = 0; Url = ""; Reason = "INVALID_CONFIGURATION" }
    }

    foreach ($check in $checks) {
        $uri = $null
        if (-not [Uri]::TryCreate($check.Url, [UriKind]::Absolute, [ref]$uri) -or
            $uri.Scheme -notin @("http", "https")) {
            return @{ Healthy = $false; StatusCode = 0; Url = $check.Url; Reason = "INVALID_URL" }
        }

        $status = 0
        $response = $null
        $clientCertificate = $null
        $thumbprint = [Environment]::GetEnvironmentVariable("KORENET_MCP_CLIENT_CERT_THUMBPRINT", "Process")
        if ($uri.Scheme -eq "https" -and $thumbprint) {
            if ($thumbprint -notmatch '^[0-9a-fA-F]{40}$') {
                return @{ Healthy = $false; StatusCode = 0; Url = $check.Url; Reason = "INVALID_CLIENT_CERTIFICATE" }
            }
            try {
                $clientCertificate = Get-McpClientCertificate -Thumbprint $thumbprint
            }
            catch {
                return @{ Healthy = $false; StatusCode = 0; Url = $check.Url; Reason = "CLIENT_CERTIFICATE_UNAVAILABLE" }
            }
        }
        try {
            $request = [System.Net.WebRequest]::Create($uri)
            $request.Method = "GET"
            $request.Timeout = $TimeoutSeconds * 1000
            $request.ReadWriteTimeout = $TimeoutSeconds * 1000
            $request.AllowAutoRedirect = $false
            if ($clientCertificate) { $null = $request.ClientCertificates.Add($clientCertificate) }
            $response = $request.GetResponse()
            $status = [int]$response.StatusCode

            if ($status -ge 200 -and $status -lt 300) {
                $contentType = [string]$response.ContentType
                if ($check.Kind -eq "mcp" -and
                    $contentType -notmatch '^(?i:application/(?:[a-z0-9.+-]*\+)?json|text/event-stream)(?:;|$)') {
                    return @{ Healthy = $false; StatusCode = $status; Url = $check.Url; Reason = "INVALID_MCP_CONTENT_TYPE" }
                }
                if ($check.Kind -eq "health" -and
                    $contentType -match '^(?i:text/html|application/xhtml\+xml)(?:;|$)') {
                    return @{ Healthy = $false; StatusCode = $status; Url = $check.Url; Reason = "INVALID_HEALTH_CONTENT_TYPE" }
                }

                if ($check.Kind -eq "health" -and
                    $contentType -match '^(?i:application/(?:[a-z0-9.+-]*\+)?json)(?:;|$)') {
                    $reader = [System.IO.StreamReader]::new($response.GetResponseStream())
                    try {
                        $buffer = [char[]]::new(65537)
                        $length = $reader.ReadBlock($buffer, 0, $buffer.Length)
                        if ($length -gt 65536) {
                            return @{ Healthy = $false; StatusCode = $status; Url = $check.Url; Reason = "HEALTH_RESPONSE_TOO_LARGE" }
                        }
                        $body = [string]::new($buffer, 0, $length)
                    }
                    finally {
                        $reader.Dispose()
                    }
                    try {
                        $health = ConvertFrom-Json -InputObject $body -ErrorAction Stop
                    }
                    catch {
                        return @{ Healthy = $false; StatusCode = $status; Url = $check.Url; Reason = "INVALID_HEALTH_JSON" }
                    }
                    if (-not $body.TrimStart().StartsWith("{") -or $health -isnot [pscustomobject]) {
                        return @{ Healthy = $false; StatusCode = $status; Url = $check.Url; Reason = "INVALID_HEALTH_JSON" }
                    }
                    foreach ($field in @("status", "state")) {
                        $property = $health.PSObject.Properties[$field]
                        if ($property -and [string]$property.Value -and
                            ([string]$property.Value).Trim().ToLowerInvariant() -in
                            @("unhealthy", "degraded", "down", "fail", "failed", "error", "not_ready", "not-ready", "unavailable")) {
                            return @{ Healthy = $false; StatusCode = $status; Url = $check.Url; Reason = "DECLARED_UNHEALTHY" }
                        }
                    }
                    foreach ($field in @("healthy", "ready", "ok")) {
                        $property = $health.PSObject.Properties[$field]
                        if ($property -and $property.Value -is [bool] -and -not $property.Value) {
                            return @{ Healthy = $false; StatusCode = $status; Url = $check.Url; Reason = "DECLARED_UNHEALTHY" }
                        }
                    }
                }

                return @{ Healthy = $true; StatusCode = $status; Url = $check.Url; Reason = "OK" }
            }
        }
        catch {
            $failureResponse = $null
            $exception = $_.Exception
            while ($null -ne $exception) {
                $responseProperty = $exception.PSObject.Properties["Response"]
                if ($responseProperty -and $null -ne $responseProperty.Value) {
                    $failureResponse = $responseProperty.Value
                    break
                }
                $exception = $exception.InnerException
            }
            if ($null -ne $failureResponse) {
                try {
                    $status = [int]$failureResponse.StatusCode
                }
                finally {
                    $failureResponse.Close()
                }
            }
        }
        finally {
            if ($null -ne $response) { $response.Close() }
            if ($null -ne $clientCertificate) { $clientCertificate.Dispose() }
        }

        if ($check.Kind -eq "health" -and $status -eq 404 -and $McpUrl) {
            continue
        }
        $reason = if ($status -gt 0) { "HTTP_$status" } else { "CONNECTION_FAILED" }
        return @{ Healthy = $false; StatusCode = $status; Url = $check.Url; Reason = $reason }
    }
}

function Test-McpLocalEndpointSet {
    param([string[]]$Urls)

    $configured = @($Urls | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
    if ($configured.Count -eq 0) { return $false }
    foreach ($url in $configured) {
        $uri = $null
        if (-not [Uri]::TryCreate($url, [UriKind]::Absolute, [ref]$uri) -or
            $uri.Scheme -notin @("http", "https") -or -not $uri.IsLoopback) {
            return $false
        }
    }
    return $true
}

function Get-McpRestartDecision {
    param(
        [int]$Attempts,
        [int]$MaxAttempts,
        [datetime]$LastRestartUtc,
        [datetime]$NowUtc,
        [int]$CooldownSeconds,
        [bool]$Escalated
    )

    if ($Attempts -ge $MaxAttempts) {
        if ($Escalated) { return "exhausted" }
        return "escalate"
    }
    if ($Attempts -gt 0 -and $NowUtc -lt $LastRestartUtc.AddSeconds($CooldownSeconds)) {
        return "cooldown"
    }
    return "restart"
}
