
# Inject IUniversalLickService + IUniversalVisibilityService into controllers
# that have stub sovereign endpoints but NO service injection yet
$ctrlDir = "C:\Code\KoreNet\KoreNet\KoreNet.API\Controllers"

$files = Get-ChildItem "$ctrlDir\*.cs" | Where-Object {
    $c = Get-Content $_.FullName -Raw
    ($c -match 'lick/authenticate') -and
    ($c -notmatch 'IUniversalLickService') -and
    ($c -match 'public IActionResult LickAuthenticate')
}

Write-Host "Files to process: $($files.Count)"

function Get-ServiceName($content, $filename) {
    if ($content -match 'service = "([A-Za-z0-9]+)",\s*timestamp') { return $Matches[1] }
    if ($content -match 'service = "([A-Za-z0-9]+)"') { return $Matches[1] }
    # Derive from filename
    $n = [System.IO.Path]::GetFileNameWithoutExtension($filename) -replace 'Controller$',''
    return $n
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
        elseif ($raw[$i] -eq '}') { $depth--; if ($inMethod -and $depth -eq 0) { $methodEnd = $i; break } }
        elseif ($raw[$i] -eq ';' -and -not $inMethod) { $methodEnd = $i; break }
    }
    if ($methodEnd -lt 0) { return $null }
    $newBodyFixed = $newBody -replace "`r?`n", $nl
    return $raw.Substring(0, $lineStart) + $newBodyFixed + $raw.Substring($methodEnd + 1)
}

foreach ($file in $files) {
    $raw = [System.IO.File]::ReadAllText($file.FullName)
    $svc = Get-ServiceName $raw $file.Name
    Write-Host "  [$svc] $($file.Name)" -NoNewline

    $crlf = $raw.Contains("`r`n")
    $nl = if ($crlf) { "`r`n" } else { "`n" }
    $changed = $false

    # ── Step 1: Add using for Common.Fabric.Services if missing ──────────────
    if (-not $raw.Contains('using Common.Fabric.Services')) {
        # Add after last using line
        $lastUsing = [regex]::Match($raw, '^using [^;]+;', [System.Text.RegularExpressions.RegexOptions]::Multiline -bor [System.Text.RegularExpressions.RegexOptions]::RightToLeft)
        if ($lastUsing.Success) {
            $insertAt = $lastUsing.Index + $lastUsing.Length
            $raw = $raw.Substring(0, $insertAt) + $nl + 'using Common.Fabric.Services;' + $raw.Substring($insertAt)
        }
    }

    # ── Step 2: Add field declarations after class opening brace ─────────────
    if (-not $raw.Contains('IUniversalLickService _lickService')) {
        # Find the first private readonly field line or constructor
        # Strategy: find "private readonly ILogger" line and insert before it
        $loggerFieldIdx = $raw.IndexOf('private readonly ILogger')
        if ($loggerFieldIdx -lt 0) {
            $loggerFieldIdx = $raw.IndexOf('private readonly')
        }
        if ($loggerFieldIdx -ge 0) {
            $lineStart = $raw.LastIndexOf("`n", $loggerFieldIdx)
            if ($lineStart -ge 0) { $lineStart++ }
            # Get indentation
            $indent = ''
            $i = $lineStart
            while ($i -lt $raw.Length -and ($raw[$i] -eq ' ' -or $raw[$i] -eq "`t")) { $indent += $raw[$i]; $i++ }
            $insertText = "${indent}private readonly Common.Fabric.Services.IUniversalLickService _lickService;" + $nl +
                          "${indent}private readonly Common.Fabric.Services.IUniversalVisibilityService _visibilityService;" + $nl
            $raw = $raw.Substring(0, $lineStart) + $insertText + $raw.Substring($lineStart)
            $changed = $true
        }
    }

    # ── Step 3: Add constructor params ────────────────────────────────────────
    if (-not $raw.Contains('IUniversalLickService lickService')) {
        # Find constructor: look for ": ControllerBase)" or last param before ")" + "{"
        # Strategy: find the constructor closing paren before "{"
        # Look for a pattern like: existing_param)\r\n        {
        # or: existing_param,\r\n            ...\r\n        {
        # Find the constructor signature end - look for class name + "(" to find constructor
        $className = [System.IO.Path]::GetFileNameWithoutExtension($file.Name) -replace 'Controller$',''
        # Find constructor by looking for "public <ClassName>Controller("
        $ctorSearchPat = 'public ' + [System.IO.Path]::GetFileNameWithoutExtension($file.Name) + '('
        $ctorIdx = $raw.IndexOf($ctorSearchPat)
        if ($ctorIdx -lt 0) {
            # Try partial - maybe it's partial class; find any constructor
            # look for "public <PartialName>" pattern  
            $ctorIdx = $raw.IndexOf('public ' + $className + 'Controller(')
        }
        if ($ctorIdx -ge 0) {
            # Find the closing paren of the constructor params
            $depth = 0; $ctorParenEnd = -1
            for ($i = $ctorIdx; $i -lt $raw.Length; $i++) {
                if ($raw[$i] -eq '(') { $depth++ }
                elseif ($raw[$i] -eq ')') { $depth--; if ($depth -eq 0) { $ctorParenEnd = $i; break } }
            }
            if ($ctorParenEnd -ge 0) {
                # Insert new params before the closing paren
                $insertParams = ',' + $nl + '            Common.Fabric.Services.IUniversalLickService lickService,' + $nl + '            Common.Fabric.Services.IUniversalVisibilityService visibilityService'
                $raw = $raw.Substring(0, $ctorParenEnd) + $insertParams + $raw.Substring($ctorParenEnd)
                $changed = $true
            }
        }
    }

    # ── Step 4: Add assignments in constructor body ───────────────────────────
    if (-not $raw.Contains('_lickService = lickService')) {
        # Find constructor body opening brace (after param closing paren we just modified)
        $ctorSearchPat = 'IUniversalVisibilityService visibilityService'
        $idx = $raw.IndexOf($ctorSearchPat)
        if ($idx -ge 0) {
            # Find the { that opens the constructor body
            $braceIdx = $raw.IndexOf('{', $idx)
            if ($braceIdx -ge 0) {
                # Insert assignments after the opening brace
                $raw = $raw.Substring(0, $braceIdx + 1) + $nl + '            _lickService = lickService;' + $nl + '            _visibilityService = visibilityService;' + $raw.Substring($braceIdx + 1)
                $changed = $true
            }
        }
    }

    # ── Step 5: Replace LickAuthenticate stub ────────────────────────────────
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

    # ── Step 6: Replace UvVisibility stub ────────────────────────────────────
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

    # ── Step 7: Replace GfoExecute stub ──────────────────────────────────────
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

    # ── Step 8: Replace CrossIntegrationSync single-line ─────────────────────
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

    # ── Step 9: Replace OrchestratorExecute single-line ──────────────────────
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

Write-Host "`n=== Verification ==="
$noService = (Get-ChildItem "$ctrlDir\*.cs" | Where-Object {
    $c = Get-Content $_.FullName -Raw
    ($c -match 'lick/authenticate') -and ($c -notmatch 'IUniversalLickService') -and ($c -match 'public IActionResult LickAuthenticate')
}).Count
$withStub = (Get-ChildItem "$ctrlDir\*.cs" | Where-Object {
    $c = Get-Content $_.FullName -Raw
    ($c -match 'var variants = new\[\] \{')
}).Count
Write-Host "Controllers still missing service: $noService"
Write-Host "Files still with variant stub: $withStub"
