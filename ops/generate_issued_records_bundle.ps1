param(
    [string]$BundleDate = '2026-04-28',
    [switch]$VerifyOnly,
    [switch]$ShowDrift,
    [switch]$RefreshThenVerify,
    [switch]$Strict,
    [string]$DriftOutputPath = '',
    [switch]$WhatIf,
    [switch]$Lint,
    [switch]$Summary,
    [switch]$ValidateSources,
    [switch]$PreFlight
)

$ErrorActionPreference = 'Stop'

function Get-WorkspaceRoot {
    $scriptRoot = Split-Path -Parent $PSScriptRoot
    return $scriptRoot
}

function Get-RequiredFile {
    param(
        [Parameter(Mandatory = $true)]
        [string]$WorkspaceRoot,

        [Parameter(Mandatory = $true)]
        [string]$RelativePath
    )

    $fullPath = Join-Path $WorkspaceRoot $RelativePath
    if (-not (Test-Path -LiteralPath $fullPath)) {
        throw "Required file not found: $RelativePath"
    }

    return Get-Item -LiteralPath $fullPath
}

function Get-HashRows {
    param(
        [Parameter(Mandatory = $true)]
        [string]$WorkspaceRoot,

        [Parameter(Mandatory = $true)]
        [string[]]$RelativePaths
    )

    foreach ($relativePath in $RelativePaths) {
        $fullPath = Join-Path $WorkspaceRoot $relativePath
        $hash = Get-FileHash -Algorithm SHA256 -LiteralPath $fullPath
        [pscustomobject]@{
            Path = $relativePath.Replace('\\', '/')
            Hash = $hash.Hash
        }
    }
}

function ConvertTo-MarkdownTable {
    param(
        [Parameter(Mandatory = $true)]
        [object[]]$Rows
    )

    $lines = @(
        '| File | SHA-256 |',
        '| --- | --- |'
    )

    foreach ($row in $Rows) {
        $lines += "| ``$($row.Path)`` | ``$($row.Hash)`` |"
    }

    return $lines -join [Environment]::NewLine
}

function Get-NormalizedFileContent {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    $content = Get-Content -LiteralPath $Path -Raw
    return Get-NormalizedText -Content $content
}

function Get-NormalizedText {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Content
    )

    return ($Content -replace "`r`n", "`n").TrimEnd()
}

function New-DriftReport {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Label,

        [Parameter(Mandatory = $true)]
        [string]$Actual,

        [Parameter(Mandatory = $true)]
        [string]$Expected
    )

    $actualLines = $Actual -split "`n"
    $expectedLines = $Expected -split "`n"
    $maxLines = [Math]::Max($actualLines.Count, $expectedLines.Count)
    $mismatchIndexes = @()

    for ($index = 0; $index -lt $maxLines; $index++) {
        $actualLine = if ($index -lt $actualLines.Count) { $actualLines[$index] } else { '' }
        $expectedLine = if ($index -lt $expectedLines.Count) { $expectedLines[$index] } else { '' }

        if ($actualLine -ne $expectedLine) {
            $mismatchIndexes += $index
        }
    }

    if ($mismatchIndexes.Count -gt 0) {
        $firstMismatchIndex = $mismatchIndexes[0]
        $contextStart = [Math]::Max(0, $firstMismatchIndex - 1)
        $contextEnd = [Math]::Min($maxLines - 1, $firstMismatchIndex + 1)
        $actualContext = @()
        $expectedContext = @()

        for ($contextIndex = $contextStart; $contextIndex -le $contextEnd; $contextIndex++) {
            $actualContext += [pscustomobject]@{
                Line = $contextIndex + 1
                Text = if ($contextIndex -lt $actualLines.Count) { $actualLines[$contextIndex] } else { '' }
            }

            $expectedContext += [pscustomobject]@{
                Line = $contextIndex + 1
                Text = if ($contextIndex -lt $expectedLines.Count) { $expectedLines[$contextIndex] } else { '' }
            }
        }

        return [pscustomobject]@{
            Label = $Label
            FirstMismatchLine = $firstMismatchIndex + 1
            MismatchCount = $mismatchIndexes.Count
            ActualContext = $actualContext
            ExpectedContext = $expectedContext
        }
    }

    return [pscustomobject]@{
        Label = $Label
        FirstMismatchLine = 0
        MismatchCount = 0
        ActualContext = @()
        ExpectedContext = @()
    }
}

function New-VerifyResult {
    param(
        [Parameter(Mandatory = $true)]
        [string]$BundleDate,

        [Parameter(Mandatory = $true)]
        [bool]$BundleIndexMatches,

        [Parameter(Mandatory = $true)]
        [bool]$HashRegistryMatches,

        [Parameter(Mandatory = $true)]
        [int]$SourceCount,

        [Parameter(Mandatory = $true)]
        [int]$ReportCount,

        [AllowEmptyCollection()]
        [object[]]$Drift = @()
    )

    return [pscustomobject]@{
        BundleDate = $BundleDate
        Verified = ($BundleIndexMatches -and $HashRegistryMatches)
        BundleIndexMatches = $BundleIndexMatches
        HashRegistryMatches = $HashRegistryMatches
        SourceCount = $SourceCount
        ReportCount = $ReportCount
        Drift = $Drift
    }
}

$workspaceRoot = Get-WorkspaceRoot
$reportsRoot = Join-Path $workspaceRoot 'docs\reports'

$sourceAnchors = @(
    'all_vaults.json',
    'activate_capitec_business_credit_line_omniversal.py',
    '5b_dtc_comprehensive_release_results.json',
    'run_grant_packs.py',
    'src\KoreNet.TreasuryGrant\Models\TreasuryGrantModels.cs',
    'src\KoreNet.TreasuryGrant\Engines\DevelopmentGrantEngine.cs',
    '_seed_sync_tables.py'
)

$requiredReports = @(
    "docs\reports\issued_records_redacted_inventory_$BundleDate.md",
    "docs\reports\issued_records_compliance_checklist_$BundleDate.md",
    "docs\reports\mock_pack_templates_$BundleDate.json",
    "docs\reports\issued_records_registry_summary_$BundleDate.md",
    "docs\reports\issued_records_bundle_wrapper_$BundleDate.rtf",
    "docs\reports\issued_records_extension_playbook_$BundleDate.md",
    "docs\reports\issued_records_bundle_changelog_$BundleDate.md"
)

if ($Strict) {
    $strictPaths = @(
        ($sourceAnchors | ForEach-Object { $_ })
        ($requiredReports | ForEach-Object { $_ })
        "docs\reports\issued_records_hash_registry_$BundleDate.md"
        "docs\reports\issued_records_bundle_index_$BundleDate.md"
        "docs\reports\issued_record_group_scaffold_$BundleDate.md"
        "docs\reports\issued_records_bundle_changelog_$BundleDate.md"
    )
    $missingFiles = @()
    foreach ($p in $strictPaths) {
        $fullP = Join-Path $workspaceRoot $p
        if (-not (Test-Path -LiteralPath $fullP)) {
            $missingFiles += $p
        }
    }
    if ($missingFiles.Count -gt 0) {
        [pscustomobject]@{
            Strict = $true
            AllPresent = $false
            MissingCount = $missingFiles.Count
            MissingFiles = $missingFiles
        } | ConvertTo-Json -Depth 3 -Compress | Write-Output
        exit 1
    }
    [pscustomobject]@{
        Strict = $true
        AllPresent = $true
        MissingCount = 0
        MissingFiles = @()
    } | ConvertTo-Json -Depth 3 -Compress | Write-Output
}

if ($WhatIf) {
    $wouldWrite = @(
        "docs\reports\issued_records_hash_registry_$BundleDate.md",
        "docs\reports\issued_records_bundle_index_$BundleDate.md"
    )
    $sourcesFound = @()
    $sourcesMissing = @()
    foreach ($sa in $sourceAnchors) {
        $fullSa = Join-Path $workspaceRoot $sa
        if (Test-Path -LiteralPath $fullSa) { $sourcesFound += $sa } else { $sourcesMissing += $sa }
    }
    [pscustomobject]@{
        WhatIf        = $true
        WouldWrite    = $wouldWrite
        SourcesFound  = $sourcesFound
        SourcesMissing = $sourcesMissing
    } | ConvertTo-Json -Depth 4 -Compress | Write-Output
    exit 0
}

foreach ($path in $sourceAnchors + $requiredReports) {
    $null = Get-RequiredFile -WorkspaceRoot $workspaceRoot -RelativePath $path
}

$hashRegistryPath = Join-Path $reportsRoot "issued_records_hash_registry_$BundleDate.md"
$bundleIndexPath = Join-Path $reportsRoot "issued_records_bundle_index_$BundleDate.md"

if ($Lint) {
    $lintFiles = @(
        "docs\reports\issued_records_redacted_inventory_$BundleDate.md",
        "docs\reports\issued_records_compliance_checklist_$BundleDate.md",
        "docs\reports\issued_records_registry_summary_$BundleDate.md",
        "docs\reports\issued_records_bundle_index_$BundleDate.md",
        "docs\reports\issued_records_extension_playbook_$BundleDate.md",
        "docs\reports\issued_records_bundle_changelog_$BundleDate.md"
    )
    $jsonFiles = @(
        "docs\reports\mock_pack_templates_$BundleDate.json"
    )
    $placeholderPattern = '<[A-Za-z0-9][A-Za-z0-9 _-]*>'
    $placeholderHits = @()
    foreach ($lf in $lintFiles) {
        $fullLf = Join-Path $workspaceRoot $lf
        if (Test-Path -LiteralPath $fullLf) {
            $lineNumber = 0
            foreach ($line in (Get-Content -LiteralPath $fullLf)) {
                $lineNumber++
                if ($line -match $placeholderPattern) {
                    $placeholderHits += [pscustomobject]@{ File = $lf; Line = $lineNumber; Text = $line.Trim() }
                }
            }
        }
    }
    $jsonErrors = @()
    foreach ($jf in $jsonFiles) {
        $fullJf = Join-Path $workspaceRoot $jf
        if (Test-Path -LiteralPath $fullJf) {
            try {
                $null = Get-Content -LiteralPath $fullJf -Raw | ConvertFrom-Json
            } catch {
                $jsonErrors += [pscustomobject]@{ File = $jf; Error = $_.Exception.Message }
            }
        }
    }
    $clean = ($placeholderHits.Count -eq 0 -and $jsonErrors.Count -eq 0)
    [pscustomobject]@{
        Lint           = $true
        PlaceholderHits = $placeholderHits
        JsonErrors     = $jsonErrors
        Clean          = $clean
    } | ConvertTo-Json -Depth 4 -Compress | Write-Output
    if (-not $clean) { exit 1 }
    exit 0
}

if ($Summary) {
    $allBundleRelPaths = @(
        "docs\reports\issued_records_redacted_inventory_$BundleDate.md",
        "docs\reports\issued_records_compliance_checklist_$BundleDate.md",
        "docs\reports\mock_pack_templates_$BundleDate.json",
        "docs\reports\issued_records_registry_summary_$BundleDate.md",
        "docs\reports\issued_records_hash_registry_$BundleDate.md",
        "docs\reports\issued_records_bundle_index_$BundleDate.md",
        "docs\reports\issued_records_bundle_wrapper_$BundleDate.rtf",
        "docs\reports\issued_records_extension_playbook_$BundleDate.md",
        "docs\reports\issued_record_group_scaffold_$BundleDate.md",
        "docs\reports\issued_records_bundle_changelog_$BundleDate.md"
    )
    $fileStatuses = @()
    foreach ($rel in $allBundleRelPaths) {
        $full = Join-Path $workspaceRoot $rel
        $exists = Test-Path -LiteralPath $full
        $sizeBytes = if ($exists) { (Get-Item -LiteralPath $full).Length } else { $null }
        $lastModified = if ($exists) { (Get-Item -LiteralPath $full).LastWriteTime.ToString('yyyy-MM-ddTHH:mm:ss') } else { $null }
        $fileStatuses += [pscustomobject]@{
            File         = $rel
            Present      = $exists
            SizeBytes    = $sizeBytes
            LastModified = $lastModified
        }
    }
    $sourceStatuses = @()
    foreach ($sa in $sourceAnchors) {
        $full = Join-Path $workspaceRoot $sa
        $exists = Test-Path -LiteralPath $full
        $sourceStatuses += [pscustomobject]@{ File = $sa; Present = $exists }
    }
    [pscustomobject]@{
        Summary         = $true
        BundleDate      = $BundleDate
        BundleFileCount = $allBundleRelPaths.Count
        SourceCount     = $sourceAnchors.Count
        CoverageGroups  = 4
        Files           = $fileStatuses
        Sources         = $sourceStatuses
    } | ConvertTo-Json -Depth 5 -Compress | Write-Output
    exit 0
}

if ($ValidateSources) {
    $checks = @()
    foreach ($sa in $sourceAnchors) {
        $full = Join-Path $workspaceRoot $sa
        $exists = Test-Path -LiteralPath $full
        if (-not $exists) {
            $checks += [pscustomobject]@{ File = $sa; Type = 'missing'; Valid = $false; Error = 'File not found' }
            continue
        }
        $ext = [System.IO.Path]::GetExtension($sa).ToLower()
        if ($ext -eq '.json') {
            try {
                $null = Get-Content -LiteralPath $full -Raw | ConvertFrom-Json
                $checks += [pscustomobject]@{ File = $sa; Type = 'json'; Valid = $true; Error = $null }
            } catch {
                $checks += [pscustomobject]@{ File = $sa; Type = 'json'; Valid = $false; Error = $_.Exception.Message }
            }
        } elseif ($ext -in @('.py', '.cs')) {
            $content = Get-Content -LiteralPath $full -Raw
            $nonEmpty = ($null -ne $content -and $content.Trim().Length -gt 0)
            $checks += [pscustomobject]@{ File = $sa; Type = $ext.TrimStart('.'); Valid = $nonEmpty; Error = if ($nonEmpty) { $null } else { 'File is empty' } }
        } else {
            $checks += [pscustomobject]@{ File = $sa; Type = $ext.TrimStart('.'); Valid = $true; Error = $null }
        }
    }
    $allValid = ($checks | Where-Object { -not $_.Valid }).Count -eq 0
    [pscustomobject]@{
        ValidateSources = $true
        Checks          = $checks
        AllValid        = $allValid
    } | ConvertTo-Json -Depth 4 -Compress | Write-Output
    if (-not $allValid) { exit 1 }
    exit 0
}

if ($PreFlight) {
    # --- Stage 1: Strict presence check ---
    $pfStrictPaths = @(
        ($sourceAnchors | ForEach-Object { $_ })
        ($requiredReports | ForEach-Object { $_ })
        "docs\reports\issued_records_hash_registry_$BundleDate.md"
        "docs\reports\issued_records_bundle_index_$BundleDate.md"
        "docs\reports\issued_record_group_scaffold_$BundleDate.md"
        "docs\reports\issued_records_bundle_changelog_$BundleDate.md"
    )
    $pfMissing = @()
    foreach ($p in $pfStrictPaths) {
        if (-not (Test-Path -LiteralPath (Join-Path $workspaceRoot $p))) { $pfMissing += $p }
    }
    $strictResult = [pscustomobject]@{
        AllPresent  = ($pfMissing.Count -eq 0)
        MissingCount = $pfMissing.Count
        MissingFiles = $pfMissing
    }

    # --- Stage 2: Source anchor validity ---
    $pfChecks = @()
    foreach ($sa in $sourceAnchors) {
        $full = Join-Path $workspaceRoot $sa
        $exists = Test-Path -LiteralPath $full
        if (-not $exists) {
            $pfChecks += [pscustomobject]@{ File = $sa; Type = 'missing'; Valid = $false; Error = 'File not found' }
            continue
        }
        $ext = [System.IO.Path]::GetExtension($sa).ToLower()
        if ($ext -eq '.json') {
            try {
                $null = Get-Content -LiteralPath $full -Raw | ConvertFrom-Json
                $pfChecks += [pscustomobject]@{ File = $sa; Type = 'json'; Valid = $true; Error = $null }
            } catch {
                $pfChecks += [pscustomobject]@{ File = $sa; Type = 'json'; Valid = $false; Error = $_.Exception.Message }
            }
        } elseif ($ext -in @('.py', '.cs')) {
            $content = Get-Content -LiteralPath $full -Raw
            $nonEmpty = ($null -ne $content -and $content.Trim().Length -gt 0)
            $pfChecks += [pscustomobject]@{ File = $sa; Type = $ext.TrimStart('.'); Valid = $nonEmpty; Error = if ($nonEmpty) { $null } else { 'File is empty' } }
        } else {
            $pfChecks += [pscustomobject]@{ File = $sa; Type = $ext.TrimStart('.'); Valid = $true; Error = $null }
        }
    }
    $sourcesResult = [pscustomobject]@{
        AllValid = (($pfChecks | Where-Object { -not $_.Valid }).Count -eq 0)
        Checks   = $pfChecks
    }

    # --- Stage 3: Lint ---
    $pfLintFiles = @(
        "docs\reports\issued_records_redacted_inventory_$BundleDate.md",
        "docs\reports\issued_records_compliance_checklist_$BundleDate.md",
        "docs\reports\issued_records_registry_summary_$BundleDate.md",
        "docs\reports\issued_records_bundle_index_$BundleDate.md",
        "docs\reports\issued_records_extension_playbook_$BundleDate.md",
        "docs\reports\issued_records_bundle_changelog_$BundleDate.md"
    )
    $pfPlaceholderPattern = '<[A-Za-z0-9][A-Za-z0-9 _-]*>'
    $pfHits = @()
    foreach ($lf in $pfLintFiles) {
        $fullLf = Join-Path $workspaceRoot $lf
        if (Test-Path -LiteralPath $fullLf) {
            $lineNumber = 0
            foreach ($line in (Get-Content -LiteralPath $fullLf)) {
                $lineNumber++
                if ($line -match $pfPlaceholderPattern) {
                    $pfHits += [pscustomobject]@{ File = $lf; Line = $lineNumber; Text = $line.Trim() }
                }
            }
        }
    }
    $pfJsonErrors = @()
    $fullJf = Join-Path $workspaceRoot "docs\reports\mock_pack_templates_$BundleDate.json"
    if (Test-Path -LiteralPath $fullJf) {
        try { $null = Get-Content -LiteralPath $fullJf -Raw | ConvertFrom-Json }
        catch { $pfJsonErrors += [pscustomobject]@{ File = "docs\reports\mock_pack_templates_$BundleDate.json"; Error = $_.Exception.Message } }
    }
    $lintResult = [pscustomobject]@{
        Clean           = ($pfHits.Count -eq 0 -and $pfJsonErrors.Count -eq 0)
        PlaceholderHits = $pfHits
        JsonErrors      = $pfJsonErrors
    }

    $allPassed = ($strictResult.AllPresent -and $sourcesResult.AllValid -and $lintResult.Clean)
    [pscustomobject]@{
        PreFlight       = $true
        AllPassed       = $allPassed
        Strict          = $strictResult
        ValidateSources = $sourcesResult
        Lint            = $lintResult
    } | ConvertTo-Json -Depth 6 -Compress | Write-Output
    if (-not $allPassed) { exit 1 }
    exit 0
}

$bundleFiles = @(
    "docs/reports/issued_records_redacted_inventory_$BundleDate.md",
    "docs/reports/issued_records_compliance_checklist_$BundleDate.md",
    "docs/reports/mock_pack_templates_$BundleDate.json",
    "docs/reports/issued_records_registry_summary_$BundleDate.md",
    "docs/reports/issued_records_hash_registry_$BundleDate.md",
    "docs/reports/issued_records_bundle_index_$BundleDate.md",
    "docs/reports/issued_records_bundle_wrapper_$BundleDate.rtf",
    "docs/reports/issued_records_extension_playbook_$BundleDate.md",
    "docs/reports/issued_record_group_scaffold_$BundleDate.md",
    "docs/reports/issued_records_bundle_changelog_$BundleDate.md"
)

$bundleIndexContent = @(
    '# Issued Records Bundle Index',
    '',
    "Generated: $BundleDate",
    '',
    'This index lists the safe reporting bundle produced for the requested record groups.',
    '',
    '## Bundle Contents',
    '',
    '| File | Role |',
    '| --- | --- |',
    "| ``$($bundleFiles[0])`` | Redacted operational inventory |",
    "| ``$($bundleFiles[1])`` | Review and release checklist |",
    "| ``$($bundleFiles[2])`` | Non-production validation templates |",
    "| ``$($bundleFiles[3])`` | Scope and source summary |",
    "| ``$($bundleFiles[4])`` | SHA-256 integrity registry |",
    "| ``$($bundleFiles[5])`` | Bundle index and coverage map |",
    "| ``$($bundleFiles[6])`` | RTF handoff wrapper |",
    "| ``$($bundleFiles[7])`` | Safe extension procedure |",
    "| ``$($bundleFiles[8])`` | Reusable record-group scaffold |",
    "| ``$($bundleFiles[9])`` | Running audit log of bundle changes |",
    '',
    '## Coverage Map',
    '',
    '| Record Group | Included In Inventory | Included In Checklist | Included In Summary | Included In Hash Registry |',
    '| --- | --- | --- | --- | --- |',
    '| Citibank | Yes | Yes | Yes | Yes |',
    '| JPMorgan | Yes | Yes | Yes | Yes |',
    '| Australia grant/vault-only | Yes | Yes | Yes | Yes |',
    '| KoreNet Internal Ledger | Yes | Yes | Yes | Yes |',
    '| All Central Banks Grants | Yes | Yes | Yes | Yes |',
    '| Africa - SARB & ACB | Yes | Yes | Yes | Yes |',
    '| Europe - ECB | Yes | Yes | Yes | Yes |',
    '| Americas - Federal Reserve | Yes | Yes | Yes | Yes |',
    '| Asia-Pacific - BOC Hong Kong | Yes | Yes | Yes | Yes |',
    '',
    '## Handling Notes',
    '',
    '- Treat this bundle as reporting-only output.',
    '- Use the hash registry to detect post-generation drift.',
    '- Keep any underlying source artifacts under separate controlled custody.',
    '- Refresh the registry files after any bundle edit.'
) -join [Environment]::NewLine

$sourceRows = Get-HashRows -WorkspaceRoot $workspaceRoot -RelativePaths $sourceAnchors

if (-not $VerifyOnly) {
    Set-Content -LiteralPath $bundleIndexPath -Value $bundleIndexContent -Encoding UTF8
}

$hashedReports = @(
    "docs\reports\issued_records_redacted_inventory_$BundleDate.md",
    "docs\reports\issued_records_compliance_checklist_$BundleDate.md",
    "docs\reports\mock_pack_templates_$BundleDate.json",
    "docs\reports\issued_records_registry_summary_$BundleDate.md",
    "docs\reports\issued_records_bundle_index_$BundleDate.md",
    "docs\reports\issued_records_bundle_wrapper_$BundleDate.rtf",
    "docs\reports\issued_records_extension_playbook_$BundleDate.md",
    "docs\reports\issued_record_group_scaffold_$BundleDate.md",
    "docs\reports\issued_records_bundle_changelog_$BundleDate.md"
)
$reportRows = Get-HashRows -WorkspaceRoot $workspaceRoot -RelativePaths $hashedReports

$hashRegistryContent = @(
    '# Issued Records Hash Registry',
    '',
    "Generated: $BundleDate",
    '',
    'Purpose: record SHA-256 hashes for the source anchors and generated safe-report artifacts used in the issued-records reporting bundle.',
    '',
    '## Source Anchors',
    '',
    (ConvertTo-MarkdownTable -Rows $sourceRows),
    '',
    '## Generated Safe Artifacts',
    '',
    (ConvertTo-MarkdownTable -Rows $reportRows),
    '',
    '## Notes',
    '',
    '- Hashes were computed from workspace files as they existed at generation time.',
    '- Any subsequent edit to a listed file invalidates the recorded hash for audit comparison.',
    '- This registry does not assert legal validity; it records file integrity only.',
    '- The registry excludes its own final file hash by design, because writing the hash would change the file content.'
) -join [Environment]::NewLine

if ($RefreshThenVerify) {
    Set-Content -LiteralPath $bundleIndexPath -Value $bundleIndexContent -Encoding UTF8
    Set-Content -LiteralPath $hashRegistryPath -Value $hashRegistryContent -Encoding UTF8

    $normalizedBundleIndexActual = Get-NormalizedFileContent -Path $bundleIndexPath
    $normalizedBundleIndexExpected = Get-NormalizedText -Content $bundleIndexContent
    $normalizedHashRegistryActual = Get-NormalizedFileContent -Path $hashRegistryPath
    $normalizedHashRegistryExpected = Get-NormalizedText -Content $hashRegistryContent

    $bundleIndexMatches = $normalizedBundleIndexActual -eq $normalizedBundleIndexExpected
    $hashRegistryMatches = $normalizedHashRegistryActual -eq $normalizedHashRegistryExpected
    $drift = @()

    if (($ShowDrift -or $DriftOutputPath) -and -not $bundleIndexMatches) {
        $drift += New-DriftReport -Label 'BundleIndex' -Actual $normalizedBundleIndexActual -Expected $normalizedBundleIndexExpected
    }

    if (($ShowDrift -or $DriftOutputPath) -and -not $hashRegistryMatches) {
        $drift += New-DriftReport -Label 'HashRegistry' -Actual $normalizedHashRegistryActual -Expected $normalizedHashRegistryExpected
    }

    if ($drift.Count -gt 0) {
        $driftTarget = if ($DriftOutputPath) { $DriftOutputPath } else { Join-Path $reportsRoot "issued_records_drift_report_$BundleDate.json" }
        $drift | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $driftTarget -Encoding UTF8
    }

    [pscustomobject]@{
        Refresh = [pscustomobject]@{
            BundleDate = $BundleDate
            HashRegistry = $hashRegistryPath
            BundleIndex = $bundleIndexPath
            SourceCount = $sourceRows.Count
            ReportCount = $reportRows.Count
        }
        Verify = (New-VerifyResult -BundleDate $BundleDate -BundleIndexMatches $bundleIndexMatches -HashRegistryMatches $hashRegistryMatches -SourceCount $sourceRows.Count -ReportCount $reportRows.Count -Drift $drift)
    } | ConvertTo-Json -Depth 6 -Compress | Write-Output

    if (-not ($bundleIndexMatches -and $hashRegistryMatches)) {
        exit 1
    }

    exit 0
}

if ($VerifyOnly) {
    $normalizedBundleIndexActual = Get-NormalizedFileContent -Path $bundleIndexPath
    $normalizedBundleIndexExpected = Get-NormalizedText -Content $bundleIndexContent
    $normalizedHashRegistryActual = Get-NormalizedFileContent -Path $hashRegistryPath
    $normalizedHashRegistryExpected = Get-NormalizedText -Content $hashRegistryContent

    $bundleIndexMatches = $normalizedBundleIndexActual -eq $normalizedBundleIndexExpected
    $hashRegistryMatches = $normalizedHashRegistryActual -eq $normalizedHashRegistryExpected

    $drift = @()
    if (($ShowDrift -or $DriftOutputPath) -and -not $bundleIndexMatches) {
        $drift += New-DriftReport -Label 'BundleIndex' -Actual $normalizedBundleIndexActual -Expected $normalizedBundleIndexExpected
    }

    if (($ShowDrift -or $DriftOutputPath) -and -not $hashRegistryMatches) {
        $drift += New-DriftReport -Label 'HashRegistry' -Actual $normalizedHashRegistryActual -Expected $normalizedHashRegistryExpected
    }

    if ($drift.Count -gt 0) {
        $driftTarget = if ($DriftOutputPath) { $DriftOutputPath } else { Join-Path $reportsRoot "issued_records_drift_report_$BundleDate.json" }
        $drift | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $driftTarget -Encoding UTF8
    }

    (New-VerifyResult -BundleDate $BundleDate -BundleIndexMatches $bundleIndexMatches -HashRegistryMatches $hashRegistryMatches -SourceCount $sourceRows.Count -ReportCount $reportRows.Count -Drift $drift) | ConvertTo-Json -Depth 6 -Compress | Write-Output

    if (-not ($bundleIndexMatches -and $hashRegistryMatches)) {
        exit 1
    }

    exit 0
}

Set-Content -LiteralPath $hashRegistryPath -Value $hashRegistryContent -Encoding UTF8

[pscustomobject]@{
    BundleDate = $BundleDate
    HashRegistry = $hashRegistryPath
    BundleIndex = $bundleIndexPath
    SourceCount = $sourceRows.Count
    ReportCount = $reportRows.Count
} | ConvertTo-Json -Depth 6 -Compress | Write-Output