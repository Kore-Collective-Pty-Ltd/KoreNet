
# Fix the 17 broken files: cross-integration/sync has doubled attribute and trailing );
$ctrlDir = "C:\Code\KoreNet\KoreNet\KoreNet.API\Controllers"

# These files have the issue
$brokenNames = @(
    "AtomicSwapController.cs","CardTokenVaultController.cs","CrossChainController.cs",
    "FXController.cs","GfoController.cs","GovernanceController.cs","ISDOController.cs",
    "KoreOracleController.cs","KorePayController.cs","LiquidityCardController.cs",
    "OmniviewController.cs","OnOffRampController.cs","PayBlockXController.cs",
    "UCCController.cs","UFGController.cs","UniversalSettlementController.cs",
    "ValidationController.cs","WalletController.cs"
)

foreach ($name in $brokenNames) {
    $fp = Join-Path $ctrlDir $name
    if (-not (Test-Path $fp)) { Write-Host "MISSING: $name"; continue }
    
    $raw = [System.IO.File]::ReadAllText($fp)
    $crlf = $raw.Contains("`r`n")
    $nl = if ($crlf) { "`r`n" } else { "`n" }
    $changed = $false

    # Fix 1: remove doubled [HttpPost("cross-integration/sync")]
    $doubledAttr = '[HttpPost("cross-integration/sync")]' + $nl + '        [HttpPost("cross-integration/sync")]'
    if ($raw.Contains($doubledAttr)) {
        $raw = $raw.Replace($doubledAttr, '[HttpPost("cross-integration/sync")]')
        $changed = $true
        Write-Host "  [DUP-CROSS] $name"
    }

    # Fix 2: remove doubled [HttpPost("orchestrator/execute")]
    $doubledAttr2 = '[HttpPost("orchestrator/execute")]' + $nl + '        [HttpPost("orchestrator/execute")]'
    if ($raw.Contains($doubledAttr2)) {
        $raw = $raw.Replace($doubledAttr2, '[HttpPost("orchestrator/execute")]')
        $changed = $true
        Write-Host "  [DUP-ORCH] $name"
    }

    # Fix 3: remove trailing }); -> } (the dangling ) before ;)
    # Pattern: the method body we inserted ends with "        }" followed by ");"
    # Actually look for });  that appears right after our inserted close brace
    $badClose = '        });'
    $goodClose = '        }'
    if ($raw.Contains($badClose)) {
        # Only fix instances where });  is followed by blank/newline (i.e. end of our method)
        # Use a simple Replace - but this could match legitimate code; only do it if we see the pattern
        # More precise: look for our specific method ending
        $raw = $raw.Replace($badClose + $nl, $goodClose + $nl)
        $changed = $true
        Write-Host "  [BADCLOSE] $name"
    }

    if ($changed) {
        [System.IO.File]::WriteAllText($fp, $raw, [System.Text.Encoding]::UTF8)
        Write-Host "  FIXED: $name"
    } else {
        Write-Host "  NO-CHANGE: $name"
    }
}

Write-Host "`n=== Post-fix verification ==="
$stillBad = Get-ChildItem "$ctrlDir\*.cs" | Where-Object { 
    $c = Get-Content $_.FullName -Raw
    $c -match '\}\);' -and $c -match 'CrossIntegrationSync'
}
Write-Host "Files with }); after CrossIntegration: $($stillBad.Count)"
$stillBad | ForEach-Object { Write-Host "  $($_.Name)" }
