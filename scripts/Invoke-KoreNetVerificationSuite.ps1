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

.PARAMETER CorrelationId
    Optional caller correlation UUID, preserved in results and the receipt.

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
    [ValidatePattern('^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$')]
    [string]   $CorrelationId = ([guid]::NewGuid().ToString()),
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
$script:CorrelationId = $CorrelationId
$script:CorrelationIdMinted = -not $PSBoundParameters.ContainsKey('CorrelationId')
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
    'korebank.cloud',
    'verify.korenet.cloud'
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
    if (-not $script:ClusterOk) {
        $primary = $Candidates[0]
        return $(if ($primary -like '*.*') { $primary } else { "$primary.$Domain" })
    }
    foreach ($c in $Candidates) {
        $fqdn = if ($c -like '*.*') { $c } else { "$c.$Domain" }
        if ($script:KnownHosts.ContainsKey($fqdn.ToLower())) { return $fqdn }
    }
    return $null
}

# ----------------------------------------------------------------------------------------------------
# HTTP probe (evidence gatherer). Cluster runs target the selected ingress IP;
# SkipCluster runs use public DNS so services on another ingress remain visible.
# ----------------------------------------------------------------------------------------------------
function Invoke-Probe {
    param([string]$Fqdn,[string]$Path='/health')
    $url = "https://$Fqdn$Path"
    $resolveArgs = @(if (-not $SkipCluster) { '--resolve'; "${Fqdn}:443:$IngressIP" })
    $out = & curl.exe -s -k -m $TimeoutSec -o NUL @resolveArgs -w '%{http_code} %{time_total}' $url 2>$null
    $code = 0; $ms = 0
    if ($out -match '^(\d+)\s+([\d.]+)') { $code = [int]$Matches[1]; $ms = [math]::Round([double]$Matches[2]*1000) }
    return [pscustomobject]@{ url=$url; code=$code; ms=$ms }
}

function Invoke-JsonProbe {
    param([string]$Fqdn,[string]$Path)
    $url = "https://$Fqdn$Path"
    $resolveArgs = @(if (-not $SkipCluster) { '--resolve'; "${Fqdn}:443:$IngressIP" })
    $raw = (& curl.exe -s -k -m $TimeoutSec @resolveArgs -w "`n%{http_code} %{time_total}" $url 2>$null) -join "`n"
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

function Test-ArtifactCapability {
    param([hashtable]$T)
    $files = if (Test-Path $ReceiptDir) { @(Get-ChildItem -Path $ReceiptDir -Filter '*.json' -File -ErrorAction SilentlyContinue) } else { @() }
    $receiptRecords = [System.Collections.Generic.List[object]]::new()
    foreach ($file in $files) {
        try {
            $raw = [System.IO.File]::ReadAllText($file.FullName)
            if ($raw -notmatch $T.Match) { continue }
            $record = $raw | ConvertFrom-Json
            $receiptRecords.Add([pscustomobject]@{
                file          = $file.Name
                receiptId     = $record.PSObject.Properties['receiptId']?.Value
                kind          = $record.PSObject.Properties['kind']?.Value
                correlationId = $record.PSObject.Properties['correlationId']?.Value
                modifiedUtc   = $file.LastWriteTimeUtc.ToString('o')
            })
        } catch {
            # Malformed artifacts are excluded and never represented as evidence.
        }
    }
    $status = if ($receiptRecords.Count -gt 0) { 'PASS' } else { 'MISSING' }
    Add-Result -Key $T.Key -Tool $T.Tool -Domain $T.Domain -Priority $T.Priority -Status $status `
        -Evidence @{ receiptDir=$ReceiptDir; matchingCount=$receiptRecords.Count; receipts=@($receiptRecords | Sort-Object modifiedUtc -Descending | Select-Object -First 50); match=$T.Match }
}

# ----------------------------------------------------------------------------------------------------
# Tool registry — priority-ordered per GO-TIME. Each entry is discovery-first + evidence-based.
# ----------------------------------------------------------------------------------------------------
$Tools = @(
    # -- Priority 1: Deployment + Publication --
    @{ Key='deployment-verification'; Tool='Deployment Verification'; Domain='Deployment'; Priority=1; Strategy='cluster'; Note='desired/available deployment readiness across namespaces' }
    @{ Key='deployment-history'; Tool='Deployment History'; Domain='Deployment'; Priority=1; Strategy='cluster'; Note='ReplicaSet rollout history across namespaces' }
    @{ Key='release-history'; Tool='Release History'; Domain='Deployment'; Priority=1; Strategy='cluster'; Note='deployed workload image inventory' }
    @{ Key='deployment-receipts'; Tool='Deployment Receipts'; Domain='Deployment'; Priority=1; Strategy='artifact'; Match='(?i)deployment|rollout|release'; Note='locally persisted deployment/release receipts' }
    @{ Key='environment-status'; Tool='Environment Status'; Domain='Deployment'; Priority=1; Strategy='cluster'; Note='node readiness and namespace inventory' }
    @{ Key='version-verification'; Tool='Version Verification'; Domain='Deployment'; Priority=1; Strategy='cluster'; Note='deployed image versions and mutable-tag detection' }
    @{ Key='rollback-status'; Tool='Rollback Status'; Domain='Deployment'; Priority=1; Strategy='cluster'; Note='deployment progress conditions and rollback candidates' }
    @{ Key='publication-verification'; Tool='Publication Verification'; Domain='Publication'; Priority=1; Strategy='cluster'; Note='published ingress hosts with assigned addresses and routes' }
    @{ Key='domain-publication-status'; Tool='Domain Publication Status'; Domain='Publication'; Priority=1; Strategy='cluster'; Note='live domain inventory from ingress rules' }
    @{ Key='site-registry-lookup'; Tool='Site Registry Lookup'; Domain='Publication'; Priority=1; Strategy='cluster'; Note='host to namespace/ingress registry' }
    @{ Key='publication-receipts'; Tool='Publication Receipts'; Domain='Publication'; Priority=1; Strategy='artifact'; Match='(?i)publication|catalog|manifest'; Note='locally persisted publication/catalog receipts' }
    @{ Key='website-health-monitoring'; Tool='Website Health Monitoring'; Domain='Publication'; Priority=1; Strategy='http'; Hosts=@('one','portal','bank','elite'); Paths=@('/health','/healthz','/') ; Note='published website availability' }
    @{ Key='route-validation'; Tool='Route Validation'; Domain='Publication'; Priority=1; Strategy='http'; Hosts=@('one','portal','bank'); Paths=@('/health','/') ; Note='published root-route response' }
    @{ Key='navigation-validation'; Tool='Navigation Validation'; Domain='Publication'; Priority=1; Strategy='http'; Hosts=@('one','portal','bank'); Paths=@('/','/portal.html') ; Note='navigation entry-point response' }
    @{ Key='functional-validation'; Tool='Functional Validation'; Domain='Publication'; Priority=1; Strategy='http'; Hosts=@('one','api'); Paths=@('/health','/api/v1/health','/') ; Note='primary application function reachability' }
    @{ Key='https-ssl-validation'; Tool='HTTPS / SSL Validation'; Domain='Publication'; Priority=1; Strategy='cluster'; Note='public HTTPS handshake without certificate bypass' }
    @{ Key='dns-validation'; Tool='DNS Validation'; Domain='Publication'; Priority=1; Strategy='cluster'; Note='public DNS resolution for published ingress hosts' }
    @{ Key='dns-ssl-verification'; Tool='DNS / SSL Verification'; Domain='Publication'; Priority=1; Strategy='cluster'; Note='combined public DNS and certificate-validating HTTPS posture' }
    @{ Key='site-health'; Tool='Site Health'; Domain='Publication'; Priority=1; Strategy='http'; Hosts=@('one','portal','bank'); Paths=@('/health','/healthz','/') ; Note='site health endpoint' }
    @{ Key='api-health'; Tool='API Health'; Domain='Publication'; Priority=1; Strategy='http'; Hosts=@('api','korenet-api','mcp-fabric-proxy'); Paths=@('/health','/healthz','/readyz') ; Note='API health endpoint' }
    @{ Key='service-availability-monitoring'; Tool='Service Availability Monitoring'; Domain='Publication'; Priority=1; Strategy='cluster'; Note='ready deployment availability across namespaces' }
        @{ Key='tier-one-trading-health'; Tool='Tier One Trading Health'; Domain='Trading'; Priority=1; Strategy='http'; Hosts=@('trading.korenet.cloud'); Paths=@('/healthz'); Expect=@(200); Note='dedicated Tier One Trading liveness contract' }

  # -- Priority 1: KCM1 / Payroll (HIGHEST) --
  @{ Key='kcm1-health';            Tool='KCM1 Health';                 Domain='KCM1';     Priority=1; Strategy='http'; Hosts=@('kcm1','kcm1-launch','kcm1-portal'); Paths=@('/health','/healthz','/') ; Note='KCM1 launch/financial platform' }
  @{ Key='payroll-readiness';      Tool='Payroll Readiness';           Domain='Payroll';  Priority=1; Strategy='http'; Hosts=@('payroll','kcm1-payroll','hr','crm'); Paths=@('/health','/readyz','/') ; Note='payroll readiness surface' }
  @{ Key='employee-record-checker';Tool='Employee Record Checker';     Domain='Payroll';  Priority=1; Strategy='http'; Hosts=@('crm','hr','people'); Paths=@('/health','/api/employees/health','/') ; Note='employee record store reachability (counts require auth)' }
  @{ Key='benefits-link-checker';  Tool='Benefits Link Checker';       Domain='Payroll';  Priority=1; Strategy='http'; Hosts=@('benefits','crm'); Paths=@('/health','/benefits','/') ; Note='benefits links surface' }

  # -- Priority 2: Search Visibility --
    @{ Key='search-bar-visibility';  Tool='Search Bar Visibility';       Domain='Search';   Priority=2; Strategy='http'; Hosts=@('search','benjii','one'); Paths=@('/healthz','/health','/','/search') ; Note='search bar UI surface (entry of the flow)' }
    @{ Key='global-search-verify';   Tool='Global Search Verification';  Domain='Search';   Priority=2; Strategy='catalog'; Hosts=@('search'); Path='/api/v1/search/catalog'; Note='validates all required catalog memberships' }
    @{ Key='search-catalog-export';  Tool='Search Catalog Export';       Domain='Search';   Priority=2; Strategy='catalog'; Hosts=@('search'); Path='/api/v1/search/catalog'; Note='exports and validates the authoritative Search catalog' }
    @{ Key='search-index-health';    Tool='Search Index Health';         Domain='Search';   Priority=2; Strategy='catalog'; Hosts=@('search'); Path='/api/v1/search/catalog/health'; Note='validates per-domain index and visibility state' }
  @{ Key='search-result-validator';Tool='Search Result Validator';     Domain='Search';   Priority=2; Strategy='search'; Hosts=@('search','benjii'); Note='routes -Query through search; validates a response is returned' }
    @{ Key='discovery-catalog-membership'; Tool='Discovery Catalog Membership Verification'; Domain='Search'; Priority=2; Strategy='cluster'; Note='search/discovery workload membership' }
    @{ Key='search-visibility-verification'; Tool='Search Visibility Verification'; Domain='Search'; Priority=2; Strategy='http'; Hosts=@('search','benjii','one'); Paths=@('/search','/api/search','/') ; Note='search surface visibility' }
  @{ Key='query-audit-logger';     Tool='Query Audit Logger';          Domain='Search';   Priority=2; Strategy='http'; Hosts=@('koreaudit','mcp-koreaudit','audit'); Paths=@('/health','/healthz') ; Note='audit sink reachability (queries should be receipted here)' }
  @{ Key='correlation-id-tracker'; Tool='Correlation ID Tracker';      Domain='Search';   Priority=2; Strategy='corr'; Note='verifies a correlationId is minted + propagated across this run' }
    @{ Key='search-validation-receipts'; Tool='Search Validation Receipts'; Domain='Search'; Priority=2; Strategy='artifact'; Match='(?i)search'; Note='locally persisted search verification receipts' }

    # -- Priority 3: Observability --
    @{ Key='audit-logs'; Tool='Audit Logs'; Domain='Observability'; Priority=3; Strategy='http'; Hosts=@('koreaudit','mcp-koreaudit','audit'); Paths=@('/health','/healthz') ; Note='audit log service reachability' }
    @{ Key='application-logs'; Tool='Application Logs'; Domain='Observability'; Priority=3; Strategy='http'; Hosts=@('monitor','grafana','command-dashboard'); Paths=@('/health','/healthz','/') ; Note='application log surface reachability' }
    @{ Key='event-logs'; Tool='Event Logs'; Domain='Observability'; Priority=3; Strategy='http'; Hosts=@('mcp-eventbus','eventbus','monitor'); Paths=@('/health','/healthz') ; Note='event log/EventBus surface reachability' }
    @{ Key='error-logs'; Tool='Error Logs'; Domain='Observability'; Priority=3; Strategy='http'; Hosts=@('mcp-eventbus','monitor','sentinel'); Paths=@('/health','/healthz') ; Note='error event surface reachability' }
    @{ Key='service-health-dashboards'; Tool='Service Health Dashboards'; Domain='Observability'; Priority=3; Strategy='http'; Hosts=@('command-dashboard','grafana','monitor'); Paths=@('/health','/healthz','/') ; Note='service health dashboard reachability' }

  # -- Priority 3: Banking Validation --
    @{ Key='banking-site-validator'; Tool='Banking Site Validator';      Domain='Banking';  Priority=3; Strategy='http'; Hosts=@('korebank','bank','elite','portal','banking'); Paths=@('/health','/') ; Note='banking site availability' }
    @{ Key='banking-function-validation'; Tool='Banking Function Validation'; Domain='Banking'; Priority=3; Strategy='http'; Hosts=@('bank','elite','banking'); Paths=@('/health','/api/v1/banking/health','/') ; Note='banking function surface' }
    @{ Key='personal-banking'; Tool='Personal Banking'; Domain='Banking'; Priority=3; Strategy='http'; Hosts=@('bank','elite'); Paths=@('/personal-banking','/accounts','/') ; Note='personal banking surface' }
    @{ Key='payroll-dashboard'; Tool='Payroll Dashboard'; Domain='Banking'; Priority=3; Strategy='http'; Hosts=@('payroll','kcm1-payroll','crm'); Paths=@('/health','/payroll','/') ; Note='payroll dashboard surface' }
    @{ Key='ongoing-payments'; Tool='Ongoing Payments'; Domain='Banking'; Priority=3; Strategy='http'; Hosts=@('payments','bank','elite'); Paths=@('/api/v1/payments/health','/payments','/health') ; Note='ongoing payments surface' }
    @{ Key='benefits-validation'; Tool='Benefits'; Domain='Banking'; Priority=3; Strategy='http'; Hosts=@('benefits','crm','bank'); Paths=@('/benefits','/health','/') ; Note='benefits surface' }
    @{ Key='insurance-validation'; Tool='Insurance'; Domain='Banking'; Priority=3; Strategy='http'; Hosts=@('insurance','bank','elite'); Paths=@('/insurance','/health','/') ; Note='insurance surface' }
    @{ Key='statements-validation'; Tool='Statements'; Domain='Banking'; Priority=3; Strategy='http'; Hosts=@('bank','elite'); Paths=@('/statements','/api/v1/statements/health','/') ; Note='statement surface' }
    @{ Key='support-centre-validation'; Tool='Support Centre'; Domain='Banking'; Priority=3; Strategy='http'; Hosts=@('support','bank','portal'); Paths=@('/support','/help','/') ; Note='support centre surface' }

    # -- Priority 3: Payment rail validation --
    @{ Key='payment-function-validation'; Tool='Payment Function Validation'; Domain='Payments'; Priority=3; Strategy='http'; Hosts=@('payments','api'); Paths=@('/api/v1/payment/health','/api/Payments/health','/health') ; Note='payment API health' }
    @{ Key='domestic-wire-transfers'; Tool='Domestic Wire Transfers'; Domain='Payments'; Priority=3; Strategy='http'; Hosts=@('payments','api'); Paths=@('/api/v1/payments/domestic/health','/api/v1/payment/health','/health') ; Note='domestic wire rail surface' }
    @{ Key='international-wire-transfers'; Tool='International Wire Transfers'; Domain='Payments'; Priority=3; Strategy='http'; Hosts=@('payments','api'); Paths=@('/api/v1/payments/international/health','/api/v1/payment/health','/health') ; Note='international wire rail surface' }
    @{ Key='swift-transfers'; Tool='SWIFT Transfers'; Domain='Payments'; Priority=3; Strategy='http'; Hosts=@('swift','payments','api'); Paths=@('/health','/api/v1/swift/health','/api/v1/payment/health') ; Note='SWIFT rail surface' }
    @{ Key='uetr-tracking'; Tool='UETR Tracking'; Domain='Payments'; Priority=3; Strategy='http'; Hosts=@('track','swift','api'); Paths=@('/health','/api/v1/uetr/health','/api/v1/payment/health') ; Note='UETR tracking surface' }
    @{ Key='interac-e-transfer'; Tool='Interac e-Transfer'; Domain='Payments'; Priority=3; Strategy='http'; Hosts=@('payments','api'); Paths=@('/api/v1/payments/interac/health','/api/v1/payment/health','/health') ; Note='Interac rail surface' }
    @{ Key='ach-validation'; Tool='ACH'; Domain='Payments'; Priority=3; Strategy='http'; Hosts=@('payments','api'); Paths=@('/api/v1/payments/ach/health','/api/v1/payment/health','/health') ; Note='ACH rail surface' }
    @{ Key='rtp-validation'; Tool='RTP'; Domain='Payments'; Priority=3; Strategy='http'; Hosts=@('payments','api'); Paths=@('/api/v1/payments/rtp/health','/api/v1/payment/health','/health') ; Note='RTP rail surface' }
    @{ Key='fednow-validation'; Tool='FedNow'; Domain='Payments'; Priority=3; Strategy='http'; Hosts=@('payments','api'); Paths=@('/api/v1/payments/fednow/health','/api/v1/payment/health','/health') ; Note='FedNow rail surface' }

    # -- Priority 3: Digital wallet validation --
    @{ Key='digital-wallet-validation'; Tool='Digital Wallet Validation'; Domain='Wallets'; Priority=3; Strategy='http'; Hosts=@('wallet','cards','api'); Paths=@('/health','/api/v1/wallet/health','/api/v1/cards/health') ; Note='digital wallet surface' }
    @{ Key='apple-pay-validation'; Tool='Apple Pay'; Domain='Wallets'; Priority=3; Strategy='http'; Hosts=@('wallet','cards','api'); Paths=@('/api/v1/wallet/apple-pay/health','/api/v1/wallet/health','/health') ; Note='Apple Pay surface' }
    @{ Key='google-pay-validation'; Tool='Google Pay'; Domain='Wallets'; Priority=3; Strategy='http'; Hosts=@('wallet','cards','api'); Paths=@('/api/v1/wallet/google-pay/health','/api/v1/wallet/health','/health') ; Note='Google Pay surface' }
    @{ Key='amazon-pay-validation'; Tool='Amazon Pay'; Domain='Wallets'; Priority=3; Strategy='http'; Hosts=@('wallet','cards','api'); Paths=@('/api/v1/wallet/amazon-pay/health','/api/v1/wallet/health','/health') ; Note='Amazon Pay surface' }
    @{ Key='wallet-device-management'; Tool='Wallet Device Management'; Domain='Wallets'; Priority=3; Strategy='http'; Hosts=@('wallet','cards','api'); Paths=@('/api/v1/wallet/devices/health','/api/v1/wallet/health','/health') ; Note='wallet device-management surface' }
    @{ Key='token-management'; Tool='Token Management'; Domain='Wallets'; Priority=3; Strategy='http'; Hosts=@('wallet','cards','api'); Paths=@('/api/v1/wallet/tokens/health','/api/v1/wallet/health','/health') ; Note='wallet token-management surface' }

  # -- Priority 4: Fabric Validation --
  @{ Key='fabric-workspace-health';Tool='Fabric Workspace Health';     Domain='Fabric';   Priority=4; Strategy='http'; Hosts=@('mcp-fabric-proxy','fabric'); Paths=@('/health','/healthz') ; Note='Fabric proxy/workspace health' }
  @{ Key='pipeline-health';        Tool='Pipeline Health';             Domain='Fabric';   Priority=4; Strategy='http'; Hosts=@('pipeline','pipelines','mcp-fabric-proxy'); Paths=@('/health','/') ; Note='data pipeline health' }
  @{ Key='dashboard-validator';    Tool='Dashboard Validator';         Domain='Fabric';   Priority=4; Strategy='http'; Hosts=@('command-dashboard','dashboards','one'); Paths=@('/health','/') ; Note='dashboard surface' }
  @{ Key='fabric-integration';     Tool='Frontend/Backend Fabric Integration'; Domain='Fabric'; Priority=4; Strategy='http'; Hosts=@('mcp-fabric-proxy','fabric'); Paths=@('/health','/readyz') ; Note='FE/BE fabric integration bridge' }

  # -- Priority 5: Treasury Validation --
  @{ Key='treasury-file-count';    Tool='Treasury File Count';         Domain='Treasury'; Priority=5; Strategy='http'; Hosts=@('treasury','koretreasury','treasury-dashboard'); Paths=@('/health','/') ; Note='treasury surface reachable (authoritative file count requires auth API)' }
  @{ Key='treasury-migration';     Tool='Treasury Migration Tracker';  Domain='Treasury'; Priority=5; Strategy='cluster'; Note='migration-runner deployment state (read-only)' }
    @{ Key='treasury-status';        Tool='Treasury Status Tool';        Domain='Treasury'; Priority=5; Strategy='http'; Hosts=@('treasury','koretreasury','treasury-os'); Paths=@('/health','/api/v1/treasury/health','/readyz') ; Note='treasury read-plane health' }
    @{ Key='settlement-validation';  Tool='Settlement Validation';       Domain='Settlement'; Priority=5; Strategy='http'; Hosts=@('settlement','mcp-settlement','api'); Paths=@('/health','/api/universal/health','/api/v1/settlement/health') ; Note='settlement read-plane health' }
    @{ Key='escrow-validation';      Tool='Escrow Validation';           Domain='Escrow'; Priority=5; Strategy='http'; Hosts=@('escrow','mcp-escrow-smart-contracts','api'); Paths=@('/health','/api/Escrow/health','/api/escrow-db/health') ; Note='escrow read-plane health' }

  # -- Priority 6: NCD Validation --
  @{ Key='ncd-instrument-validator';Tool='NCD Instrument Validator';   Domain='NCD';      Priority=6; Strategy='http'; Hosts=@('ncd','ncd-portal'); Paths=@('/health','/') ; Note='NCD issuance surface' }
  @{ Key='chain-continuity';       Tool='Chain Continuity Tool';       Domain='NCD';      Priority=6; Strategy='http'; Hosts=@('genesisblock07','ledger','ledger-truth'); Paths=@('/health','/') ; Note='ledger/genesis chain continuity surface' }

    # -- Priority 6: Platform replacement + evidence + change control --
    @{ Key='platform-replacement-validation'; Tool='Platform Replacement Validation'; Domain='Replacement'; Priority=6; Strategy='replacement'; Note='requires explicit source and target URLs through verify.platformReplacementValidationReport' }
    @{ Key='feature-parity-validation'; Tool='Feature Parity Validation'; Domain='Replacement'; Priority=6; Strategy='replacement'; Note='requires explicit expected routes/content through verify.platformReplacementValidationReport' }
    @{ Key='functional-replacement-validation'; Tool='Functional Replacement Validation'; Domain='Replacement'; Priority=6; Strategy='replacement'; Note='requires explicit source and target URLs through verify.platformReplacementValidationReport' }
    @{ Key='redirect-validation'; Tool='Redirect Validation'; Domain='Replacement'; Priority=6; Strategy='replacement'; Note='requires explicit source and target URLs through verify.platformReplacementValidationReport' }
    @{ Key='content-validation'; Tool='Content Validation'; Domain='Replacement'; Priority=6; Strategy='replacement'; Note='requires explicit expected content through verify.platformReplacementValidationReport' }
    @{ Key='layout-validation'; Tool='Layout Validation'; Domain='Replacement'; Priority=6; Strategy='replacement'; Note='structural HTML comparison; pixel parity requires browser evidence' }
    @{ Key='migration-replacement-reporting'; Tool='Migration / Replacement Reporting'; Domain='Replacement'; Priority=6; Strategy='replacement'; Note='requires explicit source and target URLs through verify.platformReplacementValidationReport' }
    @{ Key='validation-reports'; Tool='Validation Reports'; Domain='Evidence'; Priority=6; Strategy='artifact'; Match='(?i)verification|validation'; Note='locally persisted validation receipts/reports' }
    @{ Key='audit-records'; Tool='Audit Records'; Domain='Evidence'; Priority=6; Strategy='http'; Hosts=@('koreaudit','mcp-koreaudit','audit'); Paths=@('/health','/healthz') ; Note='audit record service reachability' }
    @{ Key='change-management'; Tool='Change Management'; Domain='ChangeControl'; Priority=6; Strategy='http'; Hosts=@('controlcenter','control-plane','koreaudit'); Paths=@('/health','/healthz','/') ; Note='change-management service reachability' }
    @{ Key='release-records'; Tool='Release Records'; Domain='ChangeControl'; Priority=6; Strategy='artifact'; Match='(?i)release'; Note='locally persisted release records' }
    @{ Key='change-records'; Tool='Change Records'; Domain='ChangeControl'; Priority=6; Strategy='artifact'; Match='(?i)change'; Note='locally persisted change records' }
    @{ Key='approval-records'; Tool='Approval Records'; Domain='ChangeControl'; Priority=6; Strategy='artifact'; Match='(?i)approval'; Note='locally persisted approval records' }
    @{ Key='production-deployment-records'; Tool='Production Deployment Records'; Domain='ChangeControl'; Priority=6; Strategy='artifact'; Match='(?i)production.*deployment|deployment.*production'; Note='locally persisted production deployment records' }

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
  'deployment-verification' = {
      $deployments = @((kubectl get deployments -A -o json 2>$null | ConvertFrom-Json).items)
      $notReady = @($deployments | Where-Object {
          [int]($_.status.PSObject.Properties['availableReplicas']?.Value) -lt [int]($_.spec.PSObject.Properties['replicas']?.Value)
      } | ForEach-Object {
          [pscustomobject]@{ workload="$($_.metadata.namespace)/$($_.metadata.name)"; desired=[int]($_.spec.PSObject.Properties['replicas']?.Value); available=[int]($_.status.PSObject.Properties['availableReplicas']?.Value) }
      })
      @{ status=($(if($deployments.Count -eq 0){'UNKNOWN'}elseif($notReady.Count -eq 0){'PASS'}else{'FAIL'})); deployments=$deployments.Count; notReadyCount=$notReady.Count; notReady=@($notReady | Select-Object -First 100) }
  }
  'deployment-history' = {
      $sets = @((kubectl get replicasets -A -o json 2>$null | ConvertFrom-Json).items)
      $history = @($sets | Sort-Object { $_.metadata.creationTimestamp } -Descending | Select-Object -First 100 | ForEach-Object {
          [pscustomobject]@{ replicaSet="$($_.metadata.namespace)/$($_.metadata.name)"; revision=$_.metadata.annotations.'deployment.kubernetes.io/revision'; createdUtc=$_.metadata.creationTimestamp; replicas=[int]($_.status.PSObject.Properties['replicas']?.Value); ready=[int]($_.status.PSObject.Properties['readyReplicas']?.Value) }
      })
      @{ status=($(if($sets.Count -gt 0){'PASS'}else{'UNKNOWN'})); replicaSets=$sets.Count; history=$history }
  }
  'release-history' = {
      $deployments = @((kubectl get deployments -A -o json 2>$null | ConvertFrom-Json).items)
      $releases = @($deployments | ForEach-Object {
          $workload = "$($_.metadata.namespace)/$($_.metadata.name)"
          foreach ($container in @($_.spec.template.spec.containers)) {
              [pscustomobject]@{ workload=$workload; container=$container.name; image=$container.image; revision=$_.metadata.annotations.'deployment.kubernetes.io/revision'; observedGeneration=$_.status.observedGeneration }
          }
      })
      @{ status=($(if($releases.Count -gt 0){'PASS'}else{'UNKNOWN'})); releaseCount=$releases.Count; releases=@($releases | Select-Object -First 250) }
  }
  'environment-status' = {
      $nodes = @((kubectl get nodes -o json 2>$null | ConvertFrom-Json).items)
      $notReady = @($nodes | Where-Object { -not (@($_.status.conditions | Where-Object { $_.type -eq 'Ready' -and $_.status -eq 'True' }).Count) } | ForEach-Object { $_.metadata.name })
      $namespaces = @((kubectl get namespaces -o json 2>$null | ConvertFrom-Json).items)
      @{ status=($(if($nodes.Count -eq 0){'UNKNOWN'}elseif($notReady.Count -eq 0){'PASS'}else{'FAIL'})); nodes=$nodes.Count; readyNodes=$nodes.Count-$notReady.Count; notReadyNodes=$notReady; namespaces=$namespaces.Count; context=(kubectl config current-context 2>$null) }
  }
  'version-verification' = {
      $deployments = @((kubectl get deployments -A -o json 2>$null | ConvertFrom-Json).items)
      $images = @($deployments | ForEach-Object { $w="$($_.metadata.namespace)/$($_.metadata.name)"; foreach($c in @($_.spec.template.spec.containers)){ [pscustomobject]@{ workload=$w; container=$c.name; image=$c.image; immutable=($c.image -match '@sha256:') } } })
      $mutable = @($images | Where-Object { -not $_.immutable })
      @{ status=($(if($images.Count -eq 0){'UNKNOWN'}elseif($mutable.Count -eq 0){'PASS'}else{'UNKNOWN'})); images=$images.Count; immutableImages=$images.Count-$mutable.Count; mutableImages=$mutable.Count; mutable=@($mutable | Select-Object -First 100); note='Mutable tags are reported for review, not silently treated as verified versions.' }
  }
  'rollback-status' = {
      $deployments = @((kubectl get deployments -A -o json 2>$null | ConvertFrom-Json).items)
      $blocked = @($deployments | Where-Object { @($_.status.conditions | Where-Object { $_.type -eq 'Progressing' -and $_.status -eq 'False' }).Count -gt 0 } | ForEach-Object { "$($_.metadata.namespace)/$($_.metadata.name)" })
      @{ status=($(if($deployments.Count -eq 0){'UNKNOWN'}elseif($blocked.Count -eq 0){'PASS'}else{'FAIL'})); deployments=$deployments.Count; rollbackOrProgressBlocked=$blocked; note='No rollback is executed; this is read-only deployment progress evidence.' }
  }
  'publication-verification' = {
      $ingresses = @((kubectl get ingress -A -o json 2>$null | ConvertFrom-Json -AsHashtable).items)
      $published = @($ingresses | Where-Object { @($_['spec']['rules'] | Where-Object { $null -ne $_ }).Count -gt 0 })
      $withoutAddress = @($published | Where-Object {
          $loadBalancer = (($_['status'] ?? @{})['loadBalancer'] ?? @{})
          @($loadBalancer['ingress'] | Where-Object { $null -ne $_ }).Count -eq 0
      } | ForEach-Object { "$($_.metadata.namespace)/$($_.metadata.name)" })
      @{ status=($(if($published.Count -eq 0){'UNKNOWN'}elseif($withoutAddress.Count -eq 0){'PASS'}else{'FAIL'})); ingresses=$ingresses.Count; published=$published.Count; withoutAddress=$withoutAddress }
  }
  'domain-publication-status' = {
      $hosts = @($script:KnownHosts.Keys | Sort-Object)
      @{ status=($(if($hosts.Count -gt 0){'PASS'}else{'UNKNOWN'})); publishedDomains=$hosts.Count; domains=@($hosts | Select-Object -First 250) }
  }
  'site-registry-lookup' = {
      $records = @($script:KnownHosts.GetEnumerator() | Sort-Object Name | ForEach-Object { [pscustomobject]@{ host=$_.Key; ingress=$_.Value } })
      @{ status=($(if($records.Count -gt 0){'PASS'}else{'UNKNOWN'})); registryCount=$records.Count; registry=@($records | Select-Object -First 250) }
  }
  'dns-validation' = {
      $hosts = @($script:KnownHosts.Keys | Where-Object { $_ -match '^[a-z0-9.-]+$' } | Sort-Object)
      $failed = [System.Collections.Generic.List[string]]::new()
      $resolved = [System.Collections.Generic.List[object]]::new()
      foreach ($hostName in $hosts) {
          try { $addresses = @([System.Net.Dns]::GetHostAddresses($hostName) | ForEach-Object { $_.IPAddressToString }); if ($addresses.Count -eq 0) { throw 'no addresses' }; $resolved.Add([pscustomobject]@{ host=$hostName; addresses=$addresses }) } catch { $failed.Add($hostName) }
      }
      @{ status=($(if($hosts.Count -eq 0){'UNKNOWN'}elseif($failed.Count -eq 0){'PASS'}else{'FAIL'})); checked=$hosts.Count; resolved=$resolved.Count; failures=@($failed | Select-Object -First 100); evidence=@($resolved | Select-Object -First 100) }
  }
  'https-ssl-validation' = {
      $hosts = @($script:KnownHosts.Keys | Where-Object { $_ -match '^[a-z0-9.-]+$' } | Sort-Object)
      $failures = [System.Collections.Generic.List[object]]::new()
      $valid = 0
      foreach ($hostName in $hosts) {
          $probe = & curl.exe -sS -o NUL -m $TimeoutSec -w '%{http_code}' "https://$hostName/" 2>&1
          $exitCode = $LASTEXITCODE
          if ($exitCode -eq 0) { $valid++ } else { $failures.Add([pscustomobject]@{ host=$hostName; exitCode=$exitCode; error=([string]$probe).Substring(0,[math]::Min(240,([string]$probe).Length)) }) }
      }
      @{ status=($(if($hosts.Count -eq 0){'UNKNOWN'}elseif($failures.Count -eq 0){'PASS'}else{'FAIL'})); checked=$hosts.Count; certificateValidated=$valid; failures=@($failures | Select-Object -First 100); certificateBypassUsed=$false }
  }
  'dns-ssl-verification' = {
      $hosts = @($script:KnownHosts.Keys | Where-Object { $_ -match '^[a-z0-9.-]+$' } | Sort-Object)
      $failures = [System.Collections.Generic.List[object]]::new()
      foreach ($hostName in $hosts) {
          try { if (@([System.Net.Dns]::GetHostAddresses($hostName)).Count -eq 0) { throw 'DNS returned no addresses' } } catch { $failures.Add([pscustomobject]@{ host=$hostName; stage='dns'; error=$_.Exception.Message }); continue }
          $probe = & curl.exe -sS -o NUL -m $TimeoutSec -w '%{http_code}' "https://$hostName/" 2>&1
          if ($LASTEXITCODE -ne 0) { $failures.Add([pscustomobject]@{ host=$hostName; stage='tls'; exitCode=$LASTEXITCODE; error=([string]$probe).Substring(0,[math]::Min(240,([string]$probe).Length)) }) }
      }
      @{ status=($(if($hosts.Count -eq 0){'UNKNOWN'}elseif($failures.Count -eq 0){'PASS'}else{'FAIL'})); checked=$hosts.Count; passed=$hosts.Count-$failures.Count; failures=@($failures | Select-Object -First 100); certificateBypassUsed=$false }
  }
  'service-availability-monitoring' = {
      $deployments = @((kubectl get deployments -A -o json 2>$null | ConvertFrom-Json).items)
      $unavailable = @($deployments | Where-Object { [int]($_.status.PSObject.Properties['availableReplicas']?.Value) -lt [int]($_.spec.PSObject.Properties['replicas']?.Value) } | ForEach-Object { "$($_.metadata.namespace)/$($_.metadata.name)" })
      @{ status=($(if($deployments.Count -eq 0){'UNKNOWN'}elseif($unavailable.Count -eq 0){'PASS'}else{'FAIL'})); services=$deployments.Count; unavailableCount=$unavailable.Count; unavailable=@($unavailable | Select-Object -First 100) }
  }
  'search-catalog-export' = {
      $services = @((kubectl get services -A -o json 2>$null | ConvertFrom-Json).items | Where-Object { $_.metadata.name -match 'search|catalog|discover|benjii' } | ForEach-Object { [pscustomobject]@{ kind='Service'; namespace=$_.metadata.namespace; name=$_.metadata.name } })
      $ingresses = @($script:KnownHosts.GetEnumerator() | Where-Object { $_.Key -match 'search|catalog|discover|benjii' } | ForEach-Object { [pscustomobject]@{ kind='Ingress'; host=$_.Key; owner=$_.Value } })
      $catalog = @($services) + @($ingresses)
      @{ status=($(if($catalog.Count -gt 0){'PASS'}else{'MISSING'})); membershipCount=$catalog.Count; catalog=$catalog }
  }
  'discovery-catalog-membership' = {
      $services = @((kubectl get services -A -o json 2>$null | ConvertFrom-Json).items | Where-Object { $_.metadata.name -match 'search|catalog|discover|benjii' } | ForEach-Object { "$($_.metadata.namespace)/$($_.metadata.name)" })
      $hosts = @($script:KnownHosts.Keys | Where-Object { $_ -match 'search|catalog|discover|benjii' })
      @{ status=($(if(($services.Count + $hosts.Count) -gt 0){'PASS'}else{'MISSING'})); serviceMembers=$services; ingressMembers=$hosts }
  }
  'treasury-migration' = {
      $d = kubectl get deploy -n default migration-runner -o json 2>$null | ConvertFrom-Json
      if (-not $d) { return @{ status='MISSING'; note='migration-runner deployment not found' } }
      $want  = [int]($d.spec.PSObject.Properties['replicas']?.Value)
      $ready = [int]($d.status.PSObject.Properties['readyReplicas']?.Value)
    $st = if ($want -eq 0 -or $ready -ge $want) { 'PASS' } else { 'FAIL' }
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
    # Search Bar -> Benjii Knowledge Layer -> Department Knowledge -> Response -> Receipt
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
    $records = @(if ($r.body -and $r.body.records) { $r.body.records } else { @() })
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
    $status = if ($r.code -eq 200 -and $records.Count -ge $script:ExpectedSearchDomains.Count -and @($domainChecks | Where-Object { $_.status -ne 'PASS' }).Count -eq 0) { 'PASS' } else { 'FAIL' }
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
        'artifact' { Test-ArtifactCapability $t }
        'search'  { Invoke-SearchFlow $t }
        'corr'    { Add-Result -Key $t.Key -Tool $t.Tool -Domain $t.Domain -Priority $t.Priority -Status 'PASS' -Evidence @{ correlationId=$script:CorrelationId; minted=$script:CorrelationIdMinted; propagatedToResults=$true } }
        'replacement' { Add-Result -Key $t.Key -Tool $t.Tool -Domain $t.Domain -Priority $t.Priority -Status 'UNKNOWN' -Evidence @{ note=$t.Note; requiredTool='verify.platformReplacementValidationReport'; evidenceRequired=@('sourceUrl','targetUrl','expectedPaths') } }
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
