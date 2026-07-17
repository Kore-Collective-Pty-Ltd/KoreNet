
# Fix remaining files that have variant stub but also already have some GenerateLick calls (partial fixes)
$ctrlDir = "C:\Code\KoreNet\KoreNet\KoreNet.API\Controllers"

$files = Get-ChildItem "$ctrlDir\*.cs" | Where-Object {
    $c = Get-Content $_.FullName -Raw
    ($c -match 'IUniversalLickService') -and ($c -match 'var variants = new\[\] \{')
}

Write-Host "Files to process: $($files.Count)"

function Get-ServiceName($content) {
    if ($content -match 'service = "([A-Za-z0-9]+)",\s*timestamp') { return $Matches[1] }
    if ($content -match 'service = "([A-Za-z0-9]+)"') { return $Matches[1] }
    return "Unknown"
}

function Replace-MethodBySignatureKeyword {
    param($raw, $sigKeyword, $newBody, $nl)
    $idx = $raw.IndexOf($sigKeyword)
    if ($idx -lt 0) { return $null }
    $lineStart = $raw.LastIndexOf("`n", $idx)
    if ($lineStart -lt 0) { $lineStart = 0 } else { $lineStart++ }
    $searchFrom = $idx
    $depth = 0; $inMethod = $false; $methodEnd = -1
    for ($i = $searchFrom; $i -lt $raw.Length; $i++) {
        if ($raw[$i] -eq '{') { $depth++; $inMethod = $true }
        elseif ($raw[$i] -eq '}') {
            $depth--
            if ($inMethod -and $depth -eq 0) { $methodEnd = $i; break }
        }
        elseif ($raw[$i] -eq ';' -and -not $inMethod) { $methodEnd = $i; break }
    }
    if ($methodEnd -lt 0) { return $null }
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
    $key = 'public IActionResult LickAuthenticate([FromBody] object request)'
    if ($raw.Contains($key)) {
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
        $result = Replace-MethodBySignatureKeyword $raw $key $newM $nl
        if ($result) { $raw = $result; $changed = $true }
    }

    # ── 2) UvVisibility ─────────────────────────────────────────────────────
    $key = 'public IActionResult UvVisibility([FromBody] object request)'
    if ($raw.Contains($key)) {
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
        $result = Replace-MethodBySignatureKeyword $raw $key $newM $nl
        if ($result) { $raw = $result; $changed = $true }
    }

    # ── 3) GfoExecute ───────────────────────────────────────────────────────
    $key = 'public IActionResult GfoExecute([FromBody] object request)'
    if ($raw.Contains($key)) {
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
        $result = Replace-MethodBySignatureKeyword $raw $key $newM $nl
        if ($result) { $raw = $result; $changed = $true }
    }

    # ── 4) CrossIntegrationSync single-line ─────────────────────────────────
    $key = 'public IActionResult CrossIntegrationSync([FromBody] object request) =>'
    if ($raw.Contains($key)) {
        $newM = @"
        [HttpPost("cross-integration/sync")]
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            var targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" };
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "$svc", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "$svc", timestamp = DateTime.UtcNow });
        }
"@
        $result = Replace-MethodBySignatureKeyword $raw $key $newM $nl
        if ($result) { $raw = $result; $changed = $true }
    }

    # ── 5) OrchestratorExecute single-line ──────────────────────────────────
    $key = 'public IActionResult OrchestratorExecute([FromBody] object request) =>'
    if ($raw.Contains($key)) {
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
        $result = Replace-MethodBySignatureKeyword $raw $key $newM $nl
        if ($result) { $raw = $result; $changed = $true }
    }

    if ($changed) {
        [System.IO.File]::WriteAllText($file.FullName, $raw, [System.Text.Encoding]::UTF8)
        Write-Host " [DONE]"
    } else {
        Write-Host " [NO CHANGE]"
    }
}

Write-Host "`n=== Final Verification ==="
$withReal = (Get-ChildItem "$ctrlDir\*.cs" | Where-Object { $c = Get-Content $_.FullName -Raw; ($c -match 'IUniversalLickService') -and ($c -match 'GenerateLickSignatureAsync') }).Count
$stillStub = Get-ChildItem "$ctrlDir\*.cs" | Where-Object { $c = Get-Content $_.FullName -Raw; ($c -match 'IUniversalLickService') -and ($c -match 'var variants = new\[\] \{') }
Write-Host "Files with real LICK calls: $withReal"
Write-Host "Files still with variant stub: $($stillStub.Count)"
$stillStub | ForEach-Object { Write-Host "  STILL: $($_.Name)" }
