function Test-McpOwnedListener {
    param(
        $Record,
        [int]$ListenerPid,
        [string]$ExpectedScript,
        [string]$ExpectedExecutable
    )

    if ($null -eq $Record) { return @{ Owned = $false; Reason = "NO_OWNERSHIP_RECORD" } }
    $properties = $Record.PSObject.Properties.Name
    if ("pid" -notin $properties -or "startedUtc" -notin $properties -or "scriptPath" -notin $properties) {
        return @{ Owned = $false; Reason = "INVALID_OWNERSHIP_RECORD" }
    }

    $recordedPid = 0
    if (-not [int]::TryParse([string]$Record.pid, [ref]$recordedPid) -or $recordedPid -ne $ListenerPid -or
        [string]$Record.scriptPath -ne $ExpectedScript) {
        return @{ Owned = $false; Reason = "OWNERSHIP_MISMATCH" }
    }

    if ($Record.startedUtc -is [DateTime]) {
        $startedUtc = $Record.startedUtc.ToUniversalTime()
    }
    else {
        $parsed = [DateTimeOffset]::MinValue
        if (-not [DateTimeOffset]::TryParse([string]$Record.startedUtc, [ref]$parsed)) {
            return @{ Owned = $false; Reason = "INVALID_OWNERSHIP_RECORD" }
        }
        $startedUtc = $parsed.UtcDateTime
    }

    try {
        $process = Get-Process -Id $ListenerPid -ErrorAction Stop
        if (-not $process.Path -or $process.Path -ne $ExpectedExecutable -or
            $process.StartTime.ToUniversalTime().Ticks -ne $startedUtc.Ticks) {
            return @{ Owned = $false; Reason = "PROCESS_IDENTITY_MISMATCH" }
        }
    }
    catch {
        return @{ Owned = $false; Reason = "PROCESS_IDENTITY_UNAVAILABLE" }
    }

    return @{ Owned = $true; Reason = "OWNED" }
}
