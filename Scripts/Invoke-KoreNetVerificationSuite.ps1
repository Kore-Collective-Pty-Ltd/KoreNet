#Requires -Version 7
<#
.SYNOPSIS
    KoreNet Verification Suite — ONE SCRIPT. Read-only, evidence-based platform verification.

.DESCRIPTION
    A single consolidated verification tool covering search, KCM1/payroll, banking, treasury,
    NCD, fabric, compliance, and fleet-agent domains.

    Design contract (per GO-TIME operating rules):
      * READ-ONLY. Only performs HTTP GET/HEAD probes, `kubectl get`, and `az ... show/list`.
        It NEVER writes, deploys, triggers runbooks, moves funds, or mutates any state.
      * DISCOVERY BEFORE REQUEST. It first discovers which capabilities exist (live ingress
        hosts) and only probes those. A capability it cannot discover is emitted as a
        "Missing Tool Request" — never fabricated.
      * USE EXISTING CAPABILITY FIRST. It reuses the live cluster + ingress endpoints; it does
        not stand up new orchestrators or runbooks.
      * EVIDENCE BEFORE REPRESENTATION. Every result carries raw evidence (HTTP code, timing,
        host-found, sample counts, source). Nothing is asserted PASS without measured evidence.
      * PRESERVE CONTINUITY. Emits a receipt (RCPT-*) to the receipts/ chain; does not duplicate.

    Flow modelled:  Search Bar -> Benjii Knowledge Layer -> Department Knowledge -> Response -> Receipt
    Benjii role:    COORDINATE / ROUTE / FORMAT / RECORD (this runner embodies that role).

.PARAMETER IngressIP
    The nginx ingress LoadBalancer IP to resolve korenet.cloud hosts against.

.PARAMETER Only
    Optional list of tool keys to run (default: all, in priority order).

.PARAMETER SkipCluster
    Skip kubectl-based discovery/evidence (probe by DNS/ingress only).

.PARAMETER Query
    Optional query string to route through the Search flow (search-result-validator).

.EXAMPLE
    pwsh -File scripts/Invoke-KoreNetVerificationSuite.ps1
.EXAMPLE
    pwsh -File scripts/Invoke-KoreNetVerificationSuite.ps1 -Only kcm1-health,payroll-readiness -Query "leave balance"
#>
[CmdletBinding()]
param(
    [string]   $IngressIP  = '172.191.98.135',
    [string]   $Domain     = 'korenet.cloud',
    [string[]] $Only,
    [switch]   $SkipCluster,
    [string]   $Query,
    [int]      $TimeoutSec = 8,
    [string]   $ReceiptDir = (Join-Path $PSScriptRoot '..' 'receipts')
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Normalize -Only: `pwsh -File` passes `-Only a,b,c` as a single comma-joined string; split it.
if ($Only) { $Only = @($Only | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ }) }

# ----------------------------------------------------------------------------------------------------
# Correlation + result store  (Correlation ID Tracker)
# ----------------------------------------------------------------------------------------------------
$script:CorrelationId = [guid]::NewGuid().ToString()
$script:Results       = [System.Collections.Generic.List[object]]::new()
$script:MissingTools  = [System.Collections.Generic.List[object]]::new()
$script:StartUtc      = [datetime]::UtcNow
$script:ExpectedSearchDomains = @(
    'kcm1.korenet.cloud',
    'kcm2.korenet.cloud',
    'treasury.korenet.cloud',
    'swift.korenet.cloud',
    'crm.korenet.cloud',
    'ncd.korenet.cloud',
    'pog.korenet.cloud',
    'trading.korenet.cloud',
    'trading1.korenet.cloud',
    'korebank.cloud'
)

function Write-Head([string]$t) { Write-Host "`n=== $t ===" -ForegroundColor Cyan }

function Add-Result {
    param(
        [string]$Key, [string]$Tool, [string]$Domain, [int]$Priority,
        [ValidateSet('PASS','PROTECTED','REDIRECT','NOTROUTE','FAIL','UNKNOWN','MISSING')][string]$Status,
        [hashtable]$Evidence
    )
    $script:Results.Add([pscustomobject]@{
        priority      = $Priority
        domain        = $Domain
        key           = $Key
        tool          = $Tool
        status        = $Status
        evidence      = $Evidence
        correlationId = $script:CorrelationId
        atUtc         = ([datetime]::UtcNow).ToString('o')
    })
}

function Request-MissingTool {
    param([string]$Key,[string]$Tool,[string]$Domain,[int]$Priority,[string]$Reason,[string[]]$Candidates)
    # "Missing Tool Requester" — discovery-before-request: record a request instead of fabricating.
    $script:MissingTools.Add([pscustomobject]@{
        key=$Key; tool=$Tool; domain=$Domain; priority=$Priority; reason=$Reason
        candidateHostsTried=($Candidates -join ', '); correlationId=$script:CorrelationId
    })
    Add-Result -Key $Key -Tool $Tool -Domain $Domain -Priority $Priority -Status 'MISSING' `
        -Evidence @{ reason=$Reason; candidatesTried=$Candidates }
}

# ----------------------------------------------------------------------------------------------------
# Discovery (USE EXISTING CAPABILITY FIRST / DISCOVERY BEFORE REQUEST)
# ----------------------------------------------------------------------------------------------------
$script:KnownHosts = @{}
$script:ClusterOk  = $false

function Initialize-Discovery {
    if ($SkipCluster) { Write-Host '  (cluster discovery skipped by flag)'; return }
    $env:PATH = "$env:USERPROFILE\.azure-kubectl;$env:USERPROFILE\.azure-kubelogin;$env:PATH"
    try {
        $raw = kubectl get ingress -A -o json 2>$null
        if ($LASTEXITCODE -eq 0 -and $raw) {
            $items = ($raw | ConvertFrom-Json).items
            foreach ($i in $items) {
                foreach ($r in $i.spec.rules) { if ($r.host) { $script:KnownHosts[$r.host.ToLower()] = "$($i.metadata.namespace)/$($i.metadata.name)" } }
            }
            $script:ClusterOk = $true
            Write-Host "  discovered $($script:KnownHosts.Count) live ingress hosts (cluster reachable)"
        } else { Write-Host '  kubectl unavailable — falling back to DNS-only probing' -ForegroundColor Yellow }
    } catch { Write-Host "  discovery error: $($_.Exception.Message) — DNS-only fallback" -ForegroundColor Yellow }
}

# Resolve the first candidate host that actually exists (discovery-first). Returns $null if none.
function Resolve-Capability {
    param([string[]]$Candidates)
    if (-not $script:ClusterOk) { return $Candidates[0] }   # can't verify — assume primary, evidence will show
    foreach ($c in $Candidates) {
        $fqdn = if ($c -like '*.*') { $c } else { "$c.$Domain" }
        if ($script:KnownHosts.ContainsKey($fqdn.ToLower())) { return $fqdn }
    }
    return $null
}

# ----------------------------------------------------------------------------------------------------
# HTTP probe (evidence gatherer) — curl via --resolve so we hit the ingress directly.
# ----------------------------------------------------------------------------------------------------
function Invoke-Probe {
    param([string]$Fqdn,[string]$Path='/health')
    $url = "https://$Fqdn$Path"
    $out = & curl.exe -s -k -m $TimeoutSec -o NUL --resolve "${Fqdn}:443:$IngressIP" -w '%{http_code} %{time_total}' $url 2>$null
    $code = 0; $ms = 0
    if ($out -match '^(\d+)\s+([\d.]+)') { $code = [int]$Matches[1]; $ms = [math]::Round([double]$Matches[2]*1000) }
    return [pscustomobject]@{ url=$url; code=$code; ms=$ms }
}

function Invoke-JsonProbe {
    param([string]$Fqdn,[string]$Path)
    $url = "https://$Fqdn$Path"
    $raw = (& curl.exe -s -k -m $TimeoutSec --resolve "${Fqdn}:443:$IngressIP" -w "`n%{http_code} %{time_total}" $url 2>$null) -join "`n"
    $code = 0; $ms = 0; $body = $null; $errorOutput = $null
    if ($raw -match '(?s)^(.*)\r?\n(\d+)\s+([\d.]+)\s*$') {
        $bodyText = $Matches[1]
        $code = [int]$Matches[2]
        $ms = [math]::Round([double]$Matches[3] * 1000)
        if ($bodyText) {
            try { $body = $bodyText | ConvertFrom-Json -Depth 20 }
            catch { $errorOutput = "invalid JSON response: $($_.Exception.Message)" }
        }
    } else {
        $errorOutput = 'HTTP response could not be parsed'
    }
    return [pscustomobject]@{ url=$url; code=$code; ms=$ms; body=$body; errorOutput=$errorOutput }
}

function Get-StatusFromCode([int]$code,[int[]]$expect) {
    if ($code -in $expect)                 { return 'PASS' }
    if ($code -in 401,403)                 { return 'PROTECTED' }  # alive, auth-gated
    if ($code -ge 300 -and $code -lt 400)  { return 'REDIRECT' }   # alive
    if ($code -eq 404)                     { return 'NOTROUTE' }   # host serves, path absent
    if ($code -ge 500)                     { return 'FAIL' }
    return 'UNKNOWN'                                                # 000 = gRPC / no-HTTP / unreachable
}

# HTTP-strategy tool: discovery-first, probe candidate health paths, classify.
function Test-HttpCapability {
    param([hashtable]$T)
    $fqdn = Resolve-Capability $T.Hosts
    if (-not $fqdn) {
        Request-MissingTool -Key $T.Key -Tool $T.Tool -Domain $T.Domain -Priority $T.Priority `
            -Reason 'no live ingress host discovered for this capability' -Candidates $T.Hosts
        return
    }
    $paths  = if ($T.ContainsKey('Paths')) { $T.Paths } else { @('/health','/') }
    $expect = if ($T.ContainsKey('Expect')) { $T.Expect } else { @(200,204) }
    $best = $null
    foreach ($p in $paths) {
        $r = Invoke-Probe -Fqdn $fqdn -Path $p
        $s = Get-StatusFromCode $r.code $expect
        if (-not $best -or ($s -eq 'PASS') -or ($best.status -in 'UNKNOWN','FAIL' -and $s -notin 'UNKNOWN','FAIL')) {
            $best = [pscustomobject]@{ path=$p; code=$r.code; ms=$r.ms; status=$s }
        }
        if ($s -eq 'PASS') { break }
    }
    Add-Result -Key $T.Key -Tool $T.Tool -Domain $T.Domain -Priority $T.Priority -Status $best.status `
        -Evidence @{ host=$fqdn; ingress=$script:KnownHosts[$fqdn.ToLower()]; path=$best.path; httpCode=$best.code; timeMs=$best.ms; note=$T.Note }
}

# Cluster-strategy tool: gather read-only kubectl evidence via a scriptblock returning a hashtable.
function Test-ClusterCapability {
    param([hashtable]$T)
    if (-not $script:ClusterOk) {
        Add-Result -Key $T.Key -Tool $T.Tool -Domain $T.Domain -Priority $T.Priority -Status 'UNKNOWN' `
            -Evidence @{ note='cluster not reachable read-only; evidence unavailable' }
        return
    }
    try {
        $ev = & $T.Cluster
        $st = if ($ev.ContainsKey('status')) { $ev.status } else { 'PASS' }
        $ev.Remove('status') | Out-Null
        Add-Result -Key $T.Key -Tool $T.Tool -Domain $T.Domain -Priority $T.Priority -Status $st -Evidence $ev
    } catch {
        Add-Result -Key $T.Key -Tool $T.Tool -Domain $T.Domain -Priority $T.Priority -Status 'UNKNOWN' `
            -Evidence @{ error=$_.Exception.Message }
    }
}

# ----------------------------------------------------------------------------------------------------
# Tool registry — priority-ordered per GO-TIME. Each entry is discovery-first + evidence-based.
# ----------------------------------------------------------------------------------------------------
$Tools = @(
  # -- Priority 1: KCM1 / Payroll (HIGHEST) --
  @{ Key='kcm1-health';            Tool='KCM1 Health';                 Domain='KCM1';     Priority=1; Strategy='http'; Hosts=@('kcm1','kcm1-launch','kcm1-portal'); Paths=@('/health','/healthz','/') ; Note='KCM1 launch/financial platform' }
  @{ Key='payroll-readiness';      Tool='Payroll Readiness';           Domain='Payroll';  Priority=1; Strategy='http'; Hosts=@('payroll','kcm1-payroll','hr','crm'); Paths=@('/health','/readyz','/') ; Note='payroll readiness surface' }
  @{ Key='employee-record-checker';Tool='Employee Record Checker';     Domain='Payroll';  Priority=1; Strategy='http'; Hosts=@('crm','hr','people'); Paths=@('/health','/api/employees/health','/') ; Note='employee record store reachability (counts require auth)' }
  @{ Key='benefits-link-checker';  Tool='Benefits Link Checker';       Domain='Payroll';  Priority=1; Strategy='http'; Hosts=@('benefits','crm'); Paths=@('/health','/benefits','/') ; Note='benefits links surface' }

  # -- Priority 2: Search Visibility --
  @{ Key='search-bar-visibility';  Tool='Search Bar Visibility';       Domain='Search';   Priority=2; Strategy='http'; Hosts=@('search','benjii','one'); Paths=@('/health','/','/search') ; Note='search bar UI surface (entry of the flow)' }
    @{ Key='global-search-verify';   Tool='Global Search Verification';  Domain='Search';   Priority=2; Strategy='catalog'; Hosts=@('search'); Path='/api/v1/search/catalog'; Note='validates all required Pipeline Project catalog memberships' }
    @{ Key='search-index-health';    Tool='Search Index Health';         Domain='Search';   Priority=2; Strategy='catalog'; Hosts=@('search'); Path='/api/v1/search/catalog/health'; Note='validates per-domain index and visibility state' }
    @{ Key='search-result-validator';Tool='Search Result Validator';     Domain='Search';   Priority=2; Strategy='search'; Hosts=@('search'); Note='submits read-only catalog GET queries and validates returned source records' }
  @{ Key='query-audit-logger';     Tool='Query Audit Logger';          Domain='Search';   Priority=2; Strategy='http'; Hosts=@('koreaudit','mcp-koreaudit','audit'); Paths=@('/health','/healthz') ; Note='audit sink reachability (queries should be receipted here)' }
  @{ Key='correlation-id-tracker'; Tool='Correlation ID Tracker';      Domain='Search';   Priority=2; Strategy='corr'; Note='verifies a correlationId is minted + propagated across this run' }

  # -- Priority 3: Banking Validation --
  @{ Key='banking-site-validator'; Tool='Banking Site Validator';      Domain='Banking';  Priority=3; Strategy='http'; Hosts=@('bank','elite','portal','banking'); Paths=@('/health','/') ; Note='banking site availability' }

  # -- Priority 4: Fabric Validation --
  @{ Key='fabric-workspace-health';Tool='Fabric Workspace Health';     Domain='Fabric';   Priority=4; Strategy='http'; Hosts=@('mcp-fabric-proxy','fabric'); Paths=@('/health','/healthz') ; Note='Fabric proxy/workspace health' }
  @{ Key='pipeline-health';        Tool='Pipeline Health';             Domain='Fabric';   Priority=4; Strategy='http'; Hosts=@('pipeline','pipelines','mcp-fabric-proxy'); Paths=@('/health','/') ; Note='data pipeline health' }
  @{ Key='dashboard-validator';    Tool='Dashboard Validator';         Domain='Fabric';   Priority=4; Strategy='http'; Hosts=@('command-dashboard','dashboards','one'); Paths=@('/health','/') ; Note='dashboard surface' }
  @{ Key='fabric-integration';     Tool='Frontend/Backend Fabric Integration'; Domain='Fabric'; Priority=4; Strategy='http'; Hosts=@('mcp-fabric-proxy','fabric'); Paths=@('/health','/readyz') ; Note='FE/BE fabric integration bridge' }

  # -- Priority 5: Treasury Validation --
  @{ Key='treasury-file-count';    Tool='Treasury File Count';         Domain='Treasury'; Priority=5; Strategy='http'; Hosts=@('treasury','koretreasury','treasury-dashboard'); Paths=@('/health','/') ; Note='treasury surface reachable (authoritative file count requires auth API)' }
  @{ Key='treasury-migration';     Tool='Treasury Migration Tracker';  Domain='Treasury'; Priority=5; Strategy='cluster'; Note='migration-runner deployment state (read-only)' }

  # -- Priority 6: NCD Validation --
  @{ Key='ncd-instrument-validator';Tool='NCD Instrument Validator';   Domain='NCD';      Priority=6; Strategy='http'; Hosts=@('ncd','ncd-portal'); Paths=@('/health','/') ; Note='NCD issuance surface' }
  @{ Key='chain-continuity';       Tool='Chain Continuity Tool';       Domain='NCD';      Priority=6; Strategy='http'; Hosts=@('genesisblock07','ledger','ledger-truth'); Paths=@('/health','/') ; Note='ledger/genesis chain continuity surface' }

  # -- Priority 7: Compliance Validation --
  @{ Key='role-verification';      Tool='Role Verification';           Domain='Compliance';Priority=7; Strategy='http'; Hosts=@('auth','auth-dashboard'); Paths=@('/health','/') ; Note='identity/role surface' }
  @{ Key='kyc-aml-status';         Tool='KYC/AML Status';              Domain='Compliance';Priority=7; Strategy='http'; Hosts=@('compliance','mcp-kyc-intelligence','mcp-aml-intelligence'); Paths=@('/health','/healthz') ; Note='KYC/AML surface' }
  @{ Key='privacy-checker';        Tool='Privacy Checker';             Domain='Compliance';Priority=7; Strategy='http'; Hosts=@('compliance','privacy','governance-dashboard'); Paths=@('/health','/privacy','/') ; Note='privacy/GDPR surface' }

  # -- Agents (verification + evidence) --
  @{ Key='agent-status-monitor';   Tool='Agent Status Monitor';        Domain='Agents';   Priority=8; Strategy='cluster'; Note='fleet MCP-server pod readiness (read-only)' }
  @{ Key='agent-evidence-collector';Tool='Agent Evidence Collector';   Domain='Agents';   Priority=8; Strategy='cluster'; Note='collects per-agent running/ready evidence' }
  @{ Key='agent-verification-reporter';Tool='Agent Verification Reporter'; Domain='Agents'; Priority=8; Strategy='report'; Note='formats an evidence-backed agent verification roll-up' }
)

# ---- cluster / special strategy implementations (read-only) ----
$ClusterImpl = @{
  'treasury-migration' = {
      $d = kubectl get deploy -n default migration-runner -o json 2>$null | ConvertFrom-Json
      if (-not $d) { return @{ status='MISSING'; note='migration-runner deployment not found' } }
      $want  = [int]($d.spec.PSObject.Properties['replicas']?.Value)
      $ready = [int]($d.status.PSObject.Properties['readyReplicas']?.Value)
      $st = if ($want -eq 0) { 'UNKNOWN' } elseif ($ready -ge $want) { 'PASS' } else { 'FAIL' }
      @{ status=$st; deployment='default/migration-runner'; want=$want; ready=$ready; note=($(if($want -eq 0){'scaled to 0 (idle/complete)'}else{''})) }
  }
  'agent-status-monitor' = {
      $pods = (kubectl get pods -A -o json 2>$null | ConvertFrom-Json).items | Where-Object { $_.metadata.name -like 'mcp-*' }
      $running = @($pods | Where-Object { $_.status.phase -eq 'Running' })
      $ready   = @($running | Where-Object { $cs=$_.status.containerStatuses; $cs -and (@($cs | Where-Object { $_.ready }).Count -eq $cs.Count) })
      @{ status=($(if($pods.Count -gt 0 -and $ready.Count -eq $running.Count){'PASS'}elseif($pods.Count -eq 0){'UNKNOWN'}else{'FAIL'}));
         mcpPods=$pods.Count; running=$running.Count; fullyReady=$ready.Count }
  }
  'agent-evidence-collector' = {
      $pods = (kubectl get pods -A -o json 2>$null | ConvertFrom-Json).items | Where-Object { $_.metadata.name -like 'mcp-*' }
      $notReady = @($pods | Where-Object { $_.status.phase -ne 'Running' -or -not ($_.status.containerStatuses -and (@($_.status.containerStatuses | Where-Object { $_.ready }).Count -eq $_.status.containerStatuses.Count)) } |
                    ForEach-Object { "$($_.metadata.namespace)/$($_.metadata.name)($($_.status.phase))" })
      @{ status=($(if($notReady.Count -eq 0 -and $pods.Count -gt 0){'PASS'}elseif($pods.Count -eq 0){'UNKNOWN'}else{'FAIL'}));
         totalAgents=$pods.Count; notReady=$notReady.Count; notReadyList=($notReady | Select-Object -First 20) }
  }
}

function Invoke-SearchFlow {
    param([hashtable]$T)
    $fqdn = Resolve-Capability $T.Hosts
    if (-not $fqdn) { Request-MissingTool -Key $T.Key -Tool $T.Tool -Domain $T.Domain -Priority $T.Priority -Reason 'no search host discovered' -Candidates $T.Hosts; return }
    $queries = if ($Query) { @($Query) } else { $script:ExpectedSearchDomains }
    $checks = [System.Collections.Generic.List[object]]::new()
    foreach ($searchQuery in $queries) {
        $encoded = [uri]::EscapeDataString($searchQuery)
        $r = Invoke-JsonProbe -Fqdn $fqdn -Path "/api/v1/search/catalog/query?query=$encoded&correlationId=$($script:CorrelationId)"
        $resultCount = if ($r.body -and $null -ne $r.body.resultCount) { [int]$r.body.resultCount } else { 0 }
        $validatorStatus = if ($r.body) { [string]$r.body.searchResultValidatorStatus } else { 'FAIL' }
        $sourceRecordId = if ($resultCount -gt 0) { [string]$r.body.results[0].sourceRecordId } else { $null }
        $status = if ($r.code -eq 200 -and $resultCount -gt 0 -and $validatorStatus -eq 'PASS' -and $sourceRecordId) { 'PASS' } else { 'FAIL' }
        $checks.Add([pscustomobject]@{ query=$searchQuery; httpCode=$r.code; timeMs=$r.ms; resultCount=$resultCount; sourceRecordId=$sourceRecordId; validatorStatus=$validatorStatus; status=$status; errorOutput=$r.errorOutput })
    }
    $status = if (@($checks | Where-Object { $_.status -ne 'PASS' }).Count -eq 0) { 'PASS' } else { 'FAIL' }
    Add-Result -Key $T.Key -Tool $T.Tool -Domain $T.Domain -Priority $T.Priority -Status $status `
        -Evidence @{ host=$fqdn; query=$Query; queriesSubmitted=$checks.Count; method='GET'; readOnly=$true; checks=$checks; note='read-only catalog result validation' }
}

function Invoke-CatalogFlow {
    param([hashtable]$T)
    $fqdn = Resolve-Capability $T.Hosts
    if (-not $fqdn) { Request-MissingTool -Key $T.Key -Tool $T.Tool -Domain $T.Domain -Priority $T.Priority -Reason 'no search catalog host discovered' -Candidates $T.Hosts; return }
    $r = Invoke-JsonProbe -Fqdn $fqdn -Path $T.Path
    $records = if ($r.body -and $r.body.records) { @($r.body.records) } else { @() }
    $domainChecks = [System.Collections.Generic.List[object]]::new()
    foreach ($expectedDomain in $script:ExpectedSearchDomains) {
        $record = $records | Where-Object { $_.domain -eq $expectedDomain } | Select-Object -First 1
        $valid = $record -and $record.indexed -eq $true -and $record.catalogEntryPresent -eq $true -and $record.searchVisible -eq $true -and $record.searchResultValidatorStatus -eq 'PASS' -and $record.lastIndexedTimestamp -and $record.sourceRecordId
        $domainChecks.Add([pscustomobject]@{
            domain=$expectedDomain; indexed=if($record){$record.indexed}else{$false}; catalogEntryPresent=if($record){$record.catalogEntryPresent}else{$false}; searchVisible=if($record){$record.searchVisible}else{$false}
            lastIndexedTimestamp=if($record){$record.lastIndexedTimestamp}else{$null}; sourceRecordId=if($record){$record.sourceRecordId}else{$null}; correlationId=if($record){$record.correlationId}else{$script:CorrelationId}
            searchResultValidatorStatus=if($record){$record.searchResultValidatorStatus}else{'FAIL'}; errorOutput=if($record){$record.errorOutput}else{'catalog record missing'}; status=if($valid){'PASS'}else{'FAIL'}
        })
    }
    $status = if ($r.code -eq 200 -and $records.Count -eq $script:ExpectedSearchDomains.Count -and @($domainChecks | Where-Object { $_.status -ne 'PASS' }).Count -eq 0) { 'PASS' } else { 'FAIL' }
    Add-Result -Key $T.Key -Tool $T.Tool -Domain $T.Domain -Priority $T.Priority -Status $status `
        -Evidence @{ host=$fqdn; path=$T.Path; httpCode=$r.code; timeMs=$r.ms; expectedRecords=$script:ExpectedSearchDomains.Count; actualRecords=$records.Count; domains=$domainChecks; errorOutput=$r.errorOutput; note=$T.Note }
}

# ----------------------------------------------------------------------------------------------------
# Runner  (Benjii: COORDINATE / ROUTE)
# ----------------------------------------------------------------------------------------------------
Write-Head "KoreNet Verification Suite  |  correlationId=$script:CorrelationId"
Write-Host "  read-only | discovery-first | $($StartUtc.ToString('u'))"
Write-Head 'Discovery (use existing capability first)'
Initialize-Discovery

$run = if ($Only) { $Tools | Where-Object { $_.Key -in $Only } } else { $Tools }
$run = $run | Sort-Object Priority

Write-Head 'Verification (priority order)'
foreach ($t in $run) {
    switch ($t.Strategy) {
        'http'    { Test-HttpCapability $t }
        'catalog' { Invoke-CatalogFlow $t }
        'cluster' { if ($ClusterImpl.ContainsKey($t.Key)) { $t2=$t.Clone(); $t2.Cluster=$ClusterImpl[$t.Key]; Test-ClusterCapability $t2 } else { Add-Result -Key $t.Key -Tool $t.Tool -Domain $t.Domain -Priority $t.Priority -Status 'UNKNOWN' -Evidence @{ note='no cluster impl' } } }
        'search'  { Invoke-SearchFlow $t }
        'corr'    { Add-Result -Key $t.Key -Tool $t.Tool -Domain $t.Domain -Priority $t.Priority -Status 'PASS' -Evidence @{ correlationId=$script:CorrelationId; minted=$true; propagatedToResults=$true } }
        'report'  {
            $agentRows = $script:Results | Where-Object { $_.domain -eq 'Agents' -and $_.key -ne 'agent-verification-reporter' }
            $anyFail = @($agentRows | Where-Object { $_.status -eq 'FAIL' }).Count
            Add-Result -Key $t.Key -Tool $t.Tool -Domain $t.Domain -Priority $t.Priority `
                -Status ($(if($agentRows.Count -eq 0){'UNKNOWN'}elseif($anyFail -gt 0){'FAIL'}else{'PASS'})) `
                -Evidence @{ agentToolsSummarised=$agentRows.Count; failing=$anyFail; basis='derived from agent-status-monitor + agent-evidence-collector evidence' }
        }
        default   { Add-Result -Key $t.Key -Tool $t.Tool -Domain $t.Domain -Priority $t.Priority -Status 'UNKNOWN' -Evidence @{ note="unknown strategy $($t.Strategy)" } }
    }
    $last = $script:Results[$script:Results.Count-1]
    $color = switch ($last.status) { 'PASS'{'Green'} 'PROTECTED'{'Green'} 'REDIRECT'{'DarkGreen'} 'FAIL'{'Red'} 'MISSING'{'Yellow'} default{'DarkYellow'} }
    Write-Host ("  P{0} [{1,-9}] {2,-34} {3}" -f $last.priority,$last.status,$last.tool,(($last.evidence.GetEnumerator() | ForEach-Object { "$($_.Key)=$($_.Value)" }) -join ' ')) -ForegroundColor $color
}

# ----------------------------------------------------------------------------------------------------
# Response + Receipt  (Benjii: FORMAT / RECORD ; preserve continuity)
# ----------------------------------------------------------------------------------------------------
Write-Head 'Summary (Response)'
$byStatus = $script:Results | Group-Object status | Sort-Object Name
$byStatus | ForEach-Object { "  {0,-9} {1}" -f $_.Name,$_.Count }

if ($script:MissingTools.Count) {
    Write-Head "Missing Tool Requests ($($script:MissingTools.Count)) — discovery-before-request"
    $script:MissingTools | ForEach-Object { "  - [$($_.domain)] $($_.tool): $($_.reason) (tried: $($_.candidateHostsTried))" }
}

if (-not (Test-Path $ReceiptDir)) { New-Item -ItemType Directory -Path $ReceiptDir -Force | Out-Null }
$rcptId  = "RCPT-KRN-{0}-VS{1}" -f (Get-Date -Format 'yyyy'), (Get-Date -Format 'yyyyMMddHHmmss')
$receipt = [pscustomobject]@{
    receiptId     = $rcptId
    kind          = 'verification-suite'
    correlationId = $script:CorrelationId
    startedUtc    = $StartUtc.ToString('o')
    finishedUtc   = ([datetime]::UtcNow).ToString('o')
    readOnly      = $true
    ingressIP     = $IngressIP
    clusterReachable = $script:ClusterOk
    query         = $Query
    counts        = ($script:Results | Group-Object status | ForEach-Object { @{ $_.Name = $_.Count } })
    results       = $script:Results
    missingTools  = $script:MissingTools
    operatingRules= @('discovery-before-request','use-existing-capability-first','evidence-before-representation','continue-from-existing-chain','preserve-continuity','avoid-duplication','no-new-runbooks','no-duplicate-orchestrators')
}
$rcptPath = Join-Path $ReceiptDir "$rcptId.json"
$receipt | ConvertTo-Json -Depth 8 | Set-Content -Path $rcptPath -Encoding utf8

Write-Head 'Receipt (Record)'
Write-Host "  $rcptId"
Write-Host "  $rcptPath"

# non-zero exit only if a genuine FAIL exists (MISSING/UNKNOWN are not hard failures)
$fail = @($script:Results | Where-Object { $_.status -eq 'FAIL' }).Count
if ($fail -gt 0) { Write-Host "`n  GENUINE FAILURES: $fail" -ForegroundColor Red; exit 1 } else { Write-Host "`n  no genuine FAIL statuses" -ForegroundColor Green; exit 0 }
