#Requires -Version 7
<#
.SYNOPSIS
    KoreNet Ensure Orchestrator — read-only conformance verifier for "all the above".

.DESCRIPTION
    An AI-oriented orchestrator that ENSURES the fleet + platform surface described in
    orchestration/ensure/ensure-manifest.yaml is present and uniform. It composes the
    existing read-only KoreNet Verification Suite (Scripts/Invoke-KoreNetVerificationSuite.ps1)
    with local repo-state conformance checks.

    Design contract (identical safety posture to the Verification Suite):
      * READ-ONLY. Only reads files and (optionally) runs the read-only Verification Suite.
        It NEVER writes, deploys, triggers runbooks, moves funds, or mutates any state.
      * FAIL EXPLICIT. Conformance gaps are reported with evidence; nothing is silently
        auto-corrected.
      * GATED TWIN. Digital-twin activation is NEVER performed here. When -ProposeTwin is
        set (or a twin gap is found) the orchestrator emits a runbook PROPOSAL only; live
        activation requires the operator to run the gated runbook with the exact phrase
        "CONFIRM RUNBOOK EXECUTION: RB-TWIN-ACTIVATE-001".
      * STRUCTURED LOGS. Every line is structured JSON with correlationId/severity/
        timestamp/source, per KoreNet doctrine. Caught errors route to the audit topic.

.PARAMETER ManifestPath
    Path to the conformance manifest. Defaults to the sibling ensure-manifest.yaml.

.PARAMETER RunVerificationSuite
    Also invoke the read-only KoreNet Verification Suite for live platform probing.

.PARAMETER ProposeTwin
    Emit the digital-twin activation runbook PROPOSAL (does not execute anything).

.PARAMETER ReportDir
    Where to write the JSON conformance report + receipt. Defaults to repo receipts/.

.EXAMPLE
    pwsh -File orchestration/ensure/Invoke-KoreNetEnsureOrchestrator.ps1

.EXAMPLE
    pwsh -File orchestration/ensure/Invoke-KoreNetEnsureOrchestrator.ps1 -RunVerificationSuite -ProposeTwin
#>
[CmdletBinding()]
param(
    [string] $ManifestPath        = (Join-Path $PSScriptRoot 'ensure-manifest.yaml'),
    [string] $RepoRoot            = (Resolve-Path (Join-Path $PSScriptRoot '..' '..')).Path,
    [switch] $RunVerificationSuite,
    [switch] $ProposeTwin,
    [string] $ReportDir           = (Join-Path (Resolve-Path (Join-Path $PSScriptRoot '..' '..')).Path 'receipts')
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$script:CorrelationId = [guid]::NewGuid().ToString()
$script:Source        = 'ensure-orchestrator'
$script:AuditTopic    = 'korenet-infrastructure-errors'
$script:Findings      = [System.Collections.Generic.List[object]]::new()

# ---------------------------------------------------------------------------
# Structured JSON logging (doctrine §8): correlationId/severity/timestamp/source
# ---------------------------------------------------------------------------
function Write-Log {
    param(
        [ValidateSet('LOW','MEDIUM','HIGH','CRITICAL')][string]$Severity = 'LOW',
        [Parameter(Mandatory)][string]$Message,
        [hashtable]$Data = @{}
    )
    $entry = [ordered]@{
        timestamp     = ([datetime]::UtcNow).ToString('o')
        source        = $script:Source
        correlationId = $script:CorrelationId
        severity      = $Severity
        message       = $Message
        data          = $Data
    }
    Write-Host ($entry | ConvertTo-Json -Compress -Depth 8)
}

function Add-Finding {
    param(
        [Parameter(Mandatory)][string]$Domain,
        [Parameter(Mandatory)][string]$Check,
        [Parameter(Mandatory)][ValidateSet('PASS','GAP','ADVISORY','ERROR')][string]$Status,
        [ValidateSet('LOW','MEDIUM','HIGH','CRITICAL')][string]$Severity = 'LOW',
        [hashtable]$Evidence = @{}
    )
    $script:Findings.Add([pscustomobject]@{
        domain = $Domain; check = $Check; status = $Status
        severity = $Severity; evidence = $Evidence
        correlationId = $script:CorrelationId; atUtc = ([datetime]::UtcNow).ToString('o')
    })
    $sev = if ($Status -eq 'GAP') { $Severity } elseif ($Status -eq 'ERROR') { 'HIGH' } else { 'LOW' }
    Write-Log -Severity $sev -Message "$Domain/$Check = $Status" -Data $Evidence
}

# ---------------------------------------------------------------------------
# Minimal YAML reader (targeted): we only need scalar values from the manifest.
# Avoids a hard dependency on powershell-yaml. Reads the specific keys we use.
# ---------------------------------------------------------------------------
function Get-ManifestModel {
    param([string]$Path)
    $raw = Get-Content -LiteralPath $Path -Raw
    $val = {
        param($key)
        if ($raw -match "(?m)^\s*$([regex]::Escape($key))\s*:\s*(.+?)\s*$") {
            $v = $matches[1]
            $v = ($v -replace '\s+#.*$', '').Trim()   # strip trailing inline comment
            $v.Trim('"').Trim("'")                      # strip surrounding quotes
        }
        else { $null }
    }
    return @{
        modelUniform    = (& $val 'modelUniform')
        manifestVersion = (& $val 'manifestVersion')
        versionUniform  = (& $val 'versionUniform')
        staticTabToken  = (& $val 'staticTabToken')
        raw             = $raw
    }
}

Write-Log -Message 'Ensure Orchestrator starting (read-only conformance run)' -Data @{ repoRoot = $RepoRoot; manifest = $ManifestPath }

if (-not (Test-Path -LiteralPath $ManifestPath)) {
    Write-Log -Severity 'HIGH' -Message 'Conformance manifest not found — cannot proceed' -Data @{ path = $ManifestPath; auditTopic = $script:AuditTopic }
    exit 2
}
$M = Get-ManifestModel -Path $ManifestPath

# ===========================================================================
# 1) Agent fleet conformance (.github/agents/*.agent.md)
# ===========================================================================
try {
    $agentsDir = Join-Path $RepoRoot '.github/agents'
    $agentFiles = @(Get-ChildItem -LiteralPath $agentsDir -Filter '*.agent.md' -ErrorAction Stop)
    $wantModel = $M.modelUniform
    if ([string]::IsNullOrWhiteSpace($wantModel)) {
        Add-Finding -Domain 'agents' -Check 'model-uniform' -Status ERROR -Severity HIGH -Evidence @{ reason = 'modelUniform missing from manifest'; auditTopic = $script:AuditTopic }
    }
    $offModel = @()
    foreach ($f in $agentFiles) {
        $t = Get-Content -LiteralPath $f.FullName -Raw
        $mline = ($t -split "`n" | Where-Object { $_ -match '^\s*model\s*:' } | Select-Object -First 1)
        if ($mline -notmatch [regex]::Escape($wantModel)) { $offModel += $f.Name }
    }
    if ($offModel.Count -eq 0) {
        Add-Finding -Domain 'agents' -Check "model-uniform:$wantModel" -Status PASS -Evidence @{ total = $agentFiles.Count }
    } else {
        Add-Finding -Domain 'agents' -Check "model-uniform:$wantModel" -Status GAP -Severity MEDIUM -Evidence @{ total = $agentFiles.Count; offModel = $offModel }
    }

    # benjii-prime maximal grant
    $bp = Join-Path $agentsDir 'benjii-prime.agent.md'
    if (Test-Path $bp) {
        $bpt = Get-Content -LiteralPath $bp -Raw
        # Representative high-authority markers that constitute the maximal grant.
        $needed = @('bank-mcp/*','runbook-mcp/*','control-plane-mcp/*','settlement-mcp/*')
        $missing = @($needed | Where-Object { $bpt -notmatch [regex]::Escape($_) })
        if ($missing.Count -eq 0) { Add-Finding -Domain 'agents' -Check 'benjii-prime-maximal-grant' -Status PASS -Evidence @{ markers = $needed } }
        else { Add-Finding -Domain 'agents' -Check 'benjii-prime-maximal-grant' -Status GAP -Severity HIGH -Evidence @{ missing = $missing } }
    }
    # bob-the-builder must NOT hold bank rails
    $bob = Join-Path $agentsDir 'bob-the-builder.agent.md'
    if (Test-Path $bob) {
        $bobt = Get-Content -LiteralPath $bob -Raw
        if ($bobt -match 'bank-mcp/\*') { Add-Finding -Domain 'agents' -Check 'bob-curated-no-bank' -Status GAP -Severity HIGH -Evidence @{ found = 'bank-mcp/*' } }
        else { Add-Finding -Domain 'agents' -Check 'bob-curated-no-bank' -Status PASS }
    }
} catch {
    Add-Finding -Domain 'agents' -Check 'scan' -Status ERROR -Severity HIGH -Evidence @{ error = $_.Exception.Message; auditTopic = $script:AuditTopic }
}

# ===========================================================================
# 2) Teams manifest conformance
# ===========================================================================
try {
    $tmDir = Join-Path $RepoRoot 'MSTeamsNotification.Module/TeamsAgentManifests'
    $manFiles = @(Get-ChildItem -LiteralPath $tmDir -Recurse -Filter 'manifest.json' -ErrorAction Stop |
        Where-Object { $_.Directory.Name -notin @('production_zips','_packages','_sigil_masters') })
    $wantVer = $M.versionUniform
    $tab = $M.staticTabToken
    if ([string]::IsNullOrWhiteSpace($wantVer)) {
        Add-Finding -Domain 'teamsManifests' -Check 'version-uniform' -Status ERROR -Severity HIGH -Evidence @{ reason = 'versionUniform missing from manifest'; auditTopic = $script:AuditTopic }
    }
    $offVer = @(); $noTab = @()
    foreach ($f in $manFiles) {
        $c = Get-Content -LiteralPath $f.FullName -Raw
        # BOM-safe: read the version scalar directly from raw text rather than
        # depending on ConvertFrom-Json (BOM/encoding can break the parse).
        $ver = if ($c -match '"version"\s*:\s*"([^"]+)"') { $matches[1] } else { $null }
        if ($ver -ne $wantVer) { $offVer += $f.Directory.Name }
        if ($c -notmatch [regex]::Escape($tab)) { $noTab += $f.Directory.Name }
    }
    if ($offVer.Count -eq 0) { Add-Finding -Domain 'teamsManifests' -Check "version-uniform:$wantVer" -Status PASS -Evidence @{ total = $manFiles.Count } }
    else { Add-Finding -Domain 'teamsManifests' -Check "version-uniform:$wantVer" -Status GAP -Severity MEDIUM -Evidence @{ total = $manFiles.Count; offVersion = $offVer } }
    # staticTab is advisory per manifest (staticTabSeverity: LOW)
    if ($noTab.Count -eq 0) { Add-Finding -Domain 'teamsManifests' -Check "staticTab:$tab" -Status PASS }
    else { Add-Finding -Domain 'teamsManifests' -Check "staticTab:$tab" -Status ADVISORY -Severity LOW -Evidence @{ missing = $noTab.Count; agents = $noTab } }
} catch {
    Add-Finding -Domain 'teamsManifests' -Check 'scan' -Status ERROR -Severity HIGH -Evidence @{ error = $_.Exception.Message; auditTopic = $script:AuditTopic }
}

# ===========================================================================
# 3) MCP coverage drift (watchdog ⊆ hub)
# ===========================================================================
try {
    $hubPath = Join-Path $RepoRoot '.vscode/mcp.json'
    $wdPath  = Join-Path $RepoRoot 'infra/mcp-watchdog/mcp-servers.json'
    if ((Test-Path $hubPath) -and (Test-Path $wdPath)) {
        $hub = (Get-Content $hubPath -Raw | ConvertFrom-Json)
        $wd  = (Get-Content $wdPath  -Raw | ConvertFrom-Json)
        $hubServers = @()
        if ($hub.PSObject.Properties.Name -contains 'servers') { $hubServers = @($hub.servers.PSObject.Properties.Name) }
        elseif ($hub.PSObject.Properties.Name -contains 'mcpServers') { $hubServers = @($hub.mcpServers.PSObject.Properties.Name) }
        $wdServers = @()
        if ($wd -is [System.Array]) { $wdServers = @($wd | ForEach-Object { $_.name } | Where-Object { $_ }) }
        elseif ($wd.PSObject.Properties.Name -contains 'servers') { $wdServers = @($wd.servers | ForEach-Object { $_.name } | Where-Object { $_ }) }
        $orphans = @($wdServers | Where-Object { $_ -and ($hubServers -notcontains $_) })
        if ($orphans.Count -eq 0) { Add-Finding -Domain 'mcp' -Check 'watchdog-subset-of-hub' -Status PASS -Evidence @{ hub = $hubServers.Count; watchdog = $wdServers.Count } }
        else { Add-Finding -Domain 'mcp' -Check 'watchdog-subset-of-hub' -Status GAP -Severity MEDIUM -Evidence @{ hub = $hubServers.Count; watchdog = $wdServers.Count; orphans = $orphans } }
    } else {
        Add-Finding -Domain 'mcp' -Check 'configs-present' -Status ADVISORY -Severity LOW -Evidence @{ hubExists = (Test-Path $hubPath); watchdogExists = (Test-Path $wdPath) }
    }
} catch {
    Add-Finding -Domain 'mcp' -Check 'scan' -Status ERROR -Severity MEDIUM -Evidence @{ error = $_.Exception.Message; auditTopic = $script:AuditTopic }
}

# ===========================================================================
# 4) Digital twin scaffold presence (NEVER activates)
# ===========================================================================
try {
    $rb   = Join-Path $RepoRoot 'orchestration/twin/RB-TWIN-ACTIVATE-001.runbook.yaml'
    $iso  = Join-Path $RepoRoot 'orchestration/twin/twin-namespace.template.yaml'
    $prov = Join-Path $RepoRoot 'orchestration/twin/twin-provision.bicep'
    $present = @{ runbook = (Test-Path $rb); isolationTemplate = (Test-Path $iso); provisionTemplate = (Test-Path $prov) }
    if ($present.Values -notcontains $false) { Add-Finding -Domain 'digitalTwin' -Check 'scaffold-present' -Status PASS -Evidence $present }
    else { Add-Finding -Domain 'digitalTwin' -Check 'scaffold-present' -Status GAP -Severity MEDIUM -Evidence $present }
} catch {
    Add-Finding -Domain 'digitalTwin' -Check 'scan' -Status ERROR -Severity MEDIUM -Evidence @{ error = $_.Exception.Message }
}

# ===========================================================================
# 5) Optional: run the read-only Verification Suite (live platform probe)
# ===========================================================================
if ($RunVerificationSuite) {
    $vs = Join-Path $RepoRoot 'Scripts/Invoke-KoreNetVerificationSuite.ps1'
    if (Test-Path $vs) {
        Write-Log -Message 'Invoking read-only KoreNet Verification Suite' -Data @{ script = $vs }
        try { & $vs; Add-Finding -Domain 'platform' -Check 'verification-suite' -Status PASS -Evidence @{ script = 'Invoke-KoreNetVerificationSuite.ps1' } }
        catch { Add-Finding -Domain 'platform' -Check 'verification-suite' -Status ERROR -Severity HIGH -Evidence @{ error = $_.Exception.Message; auditTopic = $script:AuditTopic } }
    } else {
        Add-Finding -Domain 'platform' -Check 'verification-suite' -Status ADVISORY -Severity LOW -Evidence @{ reason = 'script not found'; expected = $vs }
    }
}

# ===========================================================================
# 6) Digital-twin activation PROPOSAL (never executes)
# ===========================================================================
$twinProposal = $null
if ($ProposeTwin) {
    $twinProposal = [ordered]@{
        runbookId          = 'RB-TWIN-ACTIVATE-001'
        title              = 'Activate KoreNet Digital Twin (isolated, synthetic-data)'
        state              = 'PROPOSED'
        requiresPhrase     = 'CONFIRM RUNBOOK EXECUTION: RB-TWIN-ACTIVATE-001'
        definition         = 'orchestration/twin/RB-TWIN-ACTIVATE-001.runbook.yaml'
        isolationInvariants= @('no prod credentials','no prod network peering','synthetic data only','no real money rails')
        note               = 'The orchestrator does NOT execute this. Live activation is operator-gated.'
    }
    Write-Log -Severity 'MEDIUM' -Message 'Digital-twin activation PROPOSED (gated — not executed)' -Data @{ runbookId = 'RB-TWIN-ACTIVATE-001' }
}

# ===========================================================================
# Summary + report + receipt
# ===========================================================================
$summary = [ordered]@{
    correlationId = $script:CorrelationId
    generatedUtc  = ([datetime]::UtcNow).ToString('o')
    source        = $script:Source
    counts        = [ordered]@{
        pass     = @($script:Findings | Where-Object status -eq 'PASS').Count
        gap      = @($script:Findings | Where-Object status -eq 'GAP').Count
        advisory = @($script:Findings | Where-Object status -eq 'ADVISORY').Count
        error    = @($script:Findings | Where-Object status -eq 'ERROR').Count
    }
    findings      = $script:Findings
    twinProposal  = $twinProposal
}

if (-not (Test-Path $ReportDir)) { New-Item -ItemType Directory -Path $ReportDir -Force | Out-Null }
$stamp     = (Get-Date -Format 'yyyyMMdd-HHmmss')
$reportPath = Join-Path $ReportDir "ensure-conformance-$stamp.json"
$summary | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $reportPath -Encoding UTF8
Write-Log -Message 'Conformance report written' -Data @{ report = $reportPath; counts = $summary.counts }

# Exit non-zero if any GAP or ERROR (fail explicit). Advisories do not fail.
$exit = if (($summary.counts.gap + $summary.counts.error) -gt 0) { 1 } else { 0 }
Write-Log -Severity ($(if($exit){'MEDIUM'}else{'LOW'})) -Message "Ensure Orchestrator complete (exit=$exit)" -Data $summary.counts
exit $exit
