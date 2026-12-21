
# Fix sovereign stack stub methods - replace hardcoded bodies with real service calls
# Runs across all controllers that have IUniversalLickService injected

$ctrlDir = "C:\Code\KoreNet\KoreNet\KoreNet.API\Controllers"

$files = Get-ChildItem "$ctrlDir\*.cs" | Where-Object {
    $c = Get-Content $_.FullName -Raw
    ($c -match 'IUniversalLickService') -and
    ($c -match 'var variants = new\[\] \{') -and
    ($c -notmatch 'GenerateLickSignatureAsync')
}

Write-Host "Processing $($files.Count) files..."

function Get-ServiceName($content) {
    # Try to extract service name from stub return: service = "XXX"
    if ($content -match 'service = "([A-Za-z0-9]+)"') {
        return $Matches[1]
    }
    return "Unknown"
}

foreach ($file in $files) {
    $content = Get-Content $file.FullName -Raw
    $svc = Get-ServiceName $content
    Write-Host "  [$svc] $($file.Name)"

    # 1) Replace LickAuthenticate body (multi-line with variants array)
    $content = $content -replace `
        '(\[HttpPost\("lick/authenticate"\)\]\s+public IActionResult LickAuthenticate\(\[FromBody\] object request\)\s*\{)\s*var variants = new\[\] \{[^;]+\};\s*return Ok\(new \{ authenticated = true, variants = variants\.Length,[^;]+\};\s*\}', `
        "[HttpPost(`"lick/authenticate`")]`n        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)`n        {`n            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });`n            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, `"$svc-sovereign`", ct);`n            var keyRotation = await _lickService.RotateLickKeysAsync(`"$svc`", ct);`n            return Ok(new`n            {`n                authenticated = true,`n                variants = Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,`n                signature = lickResult.Signature,`n                signerId = lickResult.SignerId,`n                algorithm = lickResult.SignatureAlgorithm,`n                keyRotated = keyRotation.Success,`n                service = `"$svc`",`n                timestamp = DateTime.UtcNow`n            });`n        }"

    # 2) Replace UvVisibility body
    $content = $content -replace `
        '\[HttpPost\("uv/visibility"\)\]\s+public IActionResult UvVisibility\(\[FromBody\] object request\)\s*\{\s*var modes = new\[\] \{[^;]+\};\s*return Ok\(new \{ visible = true, modes = modes\.Length,[^;]+\};\s*\}', `
        "[HttpPost(`"uv/visibility`")]`n        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)`n        {`n            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);`n            return Ok(new`n            {`n                visible = true,`n                modes = Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,`n                apoState = `"SPENDABLE`",`n                pipeline = `"VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE`",`n                systemHealth = dashboard.SystemHealth.OverallHealth,`n                activeAlerts = dashboard.ActiveAlerts.Count,`n                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,`n                service = `"$svc`",`n                timestamp = DateTime.UtcNow`n            });`n        }"

    # 3) Replace GfoExecute body
    $content = $content -replace `
        '\[HttpPost\("gfo/execute"\)\]\s+public IActionResult GfoExecute\(\[FromBody\] object request\)\s*\{\s*var ops = new\[\] \{[^;]+\};\s*return Ok\(new \{ executed = true, operations = ops\.Length,[^;]+\};\s*\}', `
        "[HttpPost(`"gfo/execute`")]`n        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)`n        {`n            _logger.LogInformation(`"[{Service}] GFO Execute`", `"$svc`");`n            var ops = new[] { `"FORCED_VISIBILITY_OVERRIDE`",`"FORCED_SETTLEMENT_PUSH`",`"FORCED_LEDGER_COMMIT`",`"FORCED_BALANCE_RECALC`",`"FORCED_FX_RATE_LOCK`",`"FORCED_COMPLIANCE_OVERRIDE`",`"FORCED_ROUTING_OVERRIDE`",`"FORCED_QUEUE_FLUSH`",`"FORCED_CACHE_INVALIDATION`",`"FORCED_WEBHOOK_REPLAY`",`"FORCED_NOTIFICATION_PUSH`",`"FORCED_AUDIT_SEAL`",`"FORCED_RECONCILIATION`",`"FORCED_INDEX_RESET`",`"FORCED_NODE_RECALIBRATE`",`"FORCED_FINALIZE`" };`n            await _visibilityService.BroadcastOperationAsync(`"gfo-execute`", new System.Collections.Generic.Dictionary<string, object> { [`"service`"] = `"$svc`", [`"operations`"] = ops, [`"timestamp`"] = DateTime.UtcNow });`n            return Ok(new { executed = true, operations = ops.Length, service = `"$svc`", timestamp = DateTime.UtcNow });`n        }"

    # 4) Replace CrossIntegrationSync single-line stub
    $content = $content -replace `
        '\[HttpPost\("cross-integration/sync"\)\]\s+public IActionResult CrossIntegrationSync\(\[FromBody\] object request\) => Ok\(new \{ synced = true, targets = new\[\] \{[^;]+\};\s*', `
        "[HttpPost(`"cross-integration/sync`")]`n        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)`n        {`n            var targets = new[] { `"KoreNetwork`",`"KorePulse`",`"KoreGuard`",`"KoreRouter`",`"KoreSettlement`",`"ULL`",`"MasterVault`" };`n            await _visibilityService.BroadcastOperationAsync(`"cross-integration-sync`", new System.Collections.Generic.Dictionary<string, object> { [`"targets`"] = targets, [`"service`"] = `"$svc`", [`"timestamp`"] = DateTime.UtcNow });`n            return Ok(new { synced = true, targets, service = `"$svc`", timestamp = DateTime.UtcNow });`n        }`n"

    # 5) Replace OrchestratorExecute single-line stub
    $content = $content -replace `
        '\[HttpPost\("orchestrator/execute"\)\]\s+public IActionResult OrchestratorExecute\(\[FromBody\] object request\) => Ok\(new \{ executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "[^"]+", timestamp = DateTime\.UtcNow \}\);', `
        "[HttpPost(`"orchestrator/execute`")]`n        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)`n        {`n            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });`n            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, `"$svc-orchestrator`", ct);`n            await _visibilityService.BroadcastOperationAsync(`"orchestrator-execute`", new System.Collections.Generic.Dictionary<string, object> { [`"lickSignature`"] = lickResult.Signature, [`"service`"] = `"$svc`", [`"timestamp`"] = DateTime.UtcNow });`n            return Ok(new { executed = true, workflow = `"complete`", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = `"$svc`", timestamp = DateTime.UtcNow });`n        }"

    Set-Content -Path $file.FullName -Value $content -NoNewline
}

# Verify
Write-Host "`n=== Verification ==="
$after = Get-ChildItem "$ctrlDir\*.cs" | Where-Object {
    $c = Get-Content $_.FullName -Raw
    ($c -match 'IUniversalLickService') -and ($c -match 'GenerateLickSignatureAsync')
}
Write-Host "Files with real LICK service calls: $($after.Count)"

$still = Get-ChildItem "$ctrlDir\*.cs" | Where-Object {
    $c = Get-Content $_.FullName -Raw
    ($c -match 'IUniversalLickService') -and ($c -match 'var variants = new\[\] \{')
}
Write-Host "Files still with variant stub: $($still.Count)"
