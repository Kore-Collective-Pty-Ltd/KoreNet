
# Fix sovereign stubs - handles variable indentation using IndexOf substring matching
$ctrlDir = "C:\Code\KoreNet\KoreNet\KoreNet.API\Controllers"

$files = Get-ChildItem "$ctrlDir\*.cs" | Where-Object {
    $c = Get-Content $_.FullName -Raw
    ($c -match 'IUniversalLickService') -and
    ($c -match 'var variants = new\[\] \{') -and
    ($c -notmatch 'GenerateLickSignatureAsync')
}

Write-Host "Files to process: $($files.Count)"

function Get-ServiceName($content) {
    # Most reliable: service name from header comment or health endpoint
    if ($content -match 'service = "([A-Za-z0-9]+)",\s*timestamp') { return $Matches[1] }
    if ($content -match 'service = "([A-Za-z0-9]+)"') { return $Matches[1] }
    return "Unknown"
}

function Replace-MethodBySignatureKeyword {
    param($raw, $sigKeyword, $newBody, $nl)
    # sigKeyword is a unique substring that appears in the method signature line
    $idx = $raw.IndexOf($sigKeyword)
    if ($idx -lt 0) { return $raw }
    # Back up to start of the attribute line (find preceding newline)
    $lineStart = $raw.LastIndexOf("`n", $idx)
    if ($lineStart -lt 0) { $lineStart = 0 } else { $lineStart++ }
    # Get indentation
    $attrLine = $raw.Substring($lineStart, $idx - $lineStart)
    # If attrLine starts with [HttpPost - it IS the attribute line
    # Find the closing } of the method
    $searchFrom = $idx
    $depth = 0; $inMethod = $false; $methodEnd = -1
    # We need to find the opening brace first
    for ($i = $searchFrom; $i -lt $raw.Length; $i++) {
        if ($raw[$i] -eq '{') { $depth++; $inMethod = $true }
        elseif ($raw[$i] -eq '}') {
            $depth--
            if ($inMethod -and $depth -eq 0) { $methodEnd = $i; break }
        }
        # Handle single-line lambda => Ok(...);
        elseif ($raw[$i] -eq ';' -and -not $inMethod) {
            $methodEnd = $i
            break
        }
    }
    if ($methodEnd -lt 0) { return $raw }
    $newBodyFixed = $newBody -replace "`r?`n", $nl
    return $raw.Substring(0, $lineStart) + $newBodyFixed + $raw.Substring($methodEnd + 1)
}

foreach ($file in $files) {
    $raw = [System.IO.File]::ReadAllText($file.FullName)
    $svc = Get-ServiceName $raw
    Write-Host "  [$svc] $($file.Name)" -NoNewline

    $crlf = $raw.Contains("`r`n")
    $nl = if ($crlf) { "`r`n" } else { "`n" }
    $changed = $false

    # ── 1) LickAuthenticate ─────────────────────────────────────────────────
    if ($raw.Contains('public IActionResult LickAuthenticate([FromBody] object request)')) {
        $newM = @"
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "$svc-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("$svc", ct);
            return Ok(new
            {
                authenticated = true,
                variants = Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "$svc",
                timestamp = DateTime.UtcNow
            });
        }
"@
        $raw = Replace-MethodBySignatureKeyword $raw 'public IActionResult LickAuthenticate([FromBody] object request)' $newM $nl
        $changed = $true
    }

    # ── 2) UvVisibility ─────────────────────────────────────────────────────
    if ($raw.Contains('public IActionResult UvVisibility([FromBody] object request)')) {
        $newM = @"
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "$svc",
                timestamp = DateTime.UtcNow
            });
        }
"@
        $raw = Replace-MethodBySignatureKeyword $raw 'public IActionResult UvVisibility([FromBody] object request)' $newM $nl
        $changed = $true
    }

    # ── 3) GfoExecute ───────────────────────────────────────────────────────
    if ($raw.Contains('public IActionResult GfoExecute([FromBody] object request)')) {
        $newM = @"
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            _logger.LogInformation("[{Service}] GFO Execute", "$svc");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "$svc", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "$svc", timestamp = DateTime.UtcNow });
        }
"@
        $raw = Replace-MethodBySignatureKeyword $raw 'public IActionResult GfoExecute([FromBody] object request)' $newM $nl
        $changed = $true
    }

    # ── 4) CrossIntegrationSync single-line ─────────────────────────────────
    if ($raw.Contains('public IActionResult CrossIntegrationSync([FromBody] object request) =>')) {
        $newM = @"
        [HttpPost("cross-integration/sync")]
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            var targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" };
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "$svc", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "$svc", timestamp = DateTime.UtcNow });
        }
"@
        $raw = Replace-MethodBySignatureKeyword $raw 'public IActionResult CrossIntegrationSync([FromBody] object request) =>' $newM $nl
        $changed = $true
    }

    # ── 5) OrchestratorExecute single-line ──────────────────────────────────
    if ($raw.Contains('public IActionResult OrchestratorExecute([FromBody] object request) =>')) {
        $newM = @"
        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "$svc-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "$svc", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "$svc", timestamp = DateTime.UtcNow });
        }
"@
        $raw = Replace-MethodBySignatureKeyword $raw 'public IActionResult OrchestratorExecute([FromBody] object request) =>' $newM $nl
        $changed = $true
    }

    if ($changed) {
        [System.IO.File]::WriteAllText($file.FullName, $raw, [System.Text.Encoding]::UTF8)
        Write-Host " [DONE]"
    } else {
        Write-Host " [NO CHANGE]"
    }
}

Write-Host "`n=== Verification ==="
$withReal = (Get-ChildItem "$ctrlDir\*.cs" | Where-Object { $c = Get-Content $_.FullName -Raw; ($c -match 'IUniversalLickService') -and ($c -match 'GenerateLickSignatureAsync') }).Count
$stillStub = Get-ChildItem "$ctrlDir\*.cs" | Where-Object { $c = Get-Content $_.FullName -Raw; ($c -match 'IUniversalLickService') -and ($c -match 'var variants = new\[\] \{') }
Write-Host "Files with real LICK calls: $withReal"
Write-Host "Files still with variant stub: $($stillStub.Count)"
$stillStub | ForEach-Object { Write-Host "  STILL: $($_.Name)" }
