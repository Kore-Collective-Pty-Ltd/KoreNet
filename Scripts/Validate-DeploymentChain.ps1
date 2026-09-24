#Requires -Version 7.0
<#
.SYNOPSIS
    Validate-DeploymentChain — read-only, fail-closed audit of the KoreNet
    production deployment chain, hop by hop:

        Azure subscription
          -> resource group
            -> deployment identity (Entra app + GitHub OIDC federated cred + RBAC)
              -> GitHub production environment (protection rules + secrets/vars)
                -> target host/service (AKS cluster + workload)
                  -> Azure DNS (zone + records)  [ RBAC + locks + logs ]
                    -> validation verdict

.DESCRIPTION
    Every hop emits PASS / WARN / FAIL. The script is READ-ONLY — it never
    creates, modifies, or deletes anything, and it NEVER prints secret values
    (only presence/names). It exits non-zero (fail-closed) if any hop FAILs, so
    it is safe to gate a deployment on it in CI.

    Requires: az CLI (logged in), gh CLI (logged in) for the GitHub hop.

.PARAMETER SubscriptionId
    Expected Azure subscription id. Default: the KoreNet Sponsorship sub.

.PARAMETER TenantId
    Expected Entra tenant id (korenet.cloud).

.PARAMETER ResourceGroup
    Production resource group. Default: korenetprod.

.PARAMETER DeployAppId
    AppId (client id) of the Entra app used by GitHub Actions OIDC to deploy.

.PARAMETER GitHubRepo
    owner/repo for the production deployment workflows.

.PARAMETER GitHubEnv
    The protected GitHub environment name. Default: production.

.PARAMETER AksCluster
    Target AKS cluster name. Default: akskoreneet.

.PARAMETER DnsZone
    Public DNS zone. Default: korenet.cloud.

.PARAMETER TargetHost
    A host that must resolve + (optionally) answer. Default: api.korenet.cloud.

.PARAMETER SkipGitHub
    Skip the GitHub environment hop (e.g. when gh is unavailable).

.PARAMETER Json
    Emit the full result set as a single JSON object to stdout (for CI capture).

.EXAMPLE
    pwsh ./Scripts/Validate-DeploymentChain.ps1

.EXAMPLE
    pwsh ./Scripts/Validate-DeploymentChain.ps1 -TargetHost sqga.korenet.cloud -Json
#>
[CmdletBinding()]
param(
    [string]$SubscriptionId = "5ebb02ce-71f3-409b-91d3-e33bd7352b03",
    [string]$TenantId       = "c44685be-fd01-4433-a3b6-c46d3e11b82c",
    [string]$ResourceGroup  = "korenetprod",
    [string]$DeployAppId    = "ce73af7e-2cb0-4c3e-9fbe-13c72b9d3288",  # KoreNet-Deploy
    [string]$GitHubRepo     = "Kore-Collective-Pty-Ltd/KoreNet",
    [string]$GitHubEnv      = "production",
    [string]$AksCluster     = "akskoreneet",
    [string]$DnsZone        = "korenet.cloud",
    [string]$TargetHost     = "api.korenet.cloud",
    [switch]$SkipGitHub,
    [switch]$Json,
    [switch]$Remediate
)

# Intentionally NOT StrictMode: this is a tolerant read-only audit — missing/optional
# properties on CLI JSON responses must degrade to $null, not throw.
Set-StrictMode -Off
$ErrorActionPreference = 'Continue'

$CorrelationId = [guid]::NewGuid().ToString()
$Results = [System.Collections.Generic.List[object]]::new()

function Add-Result {
    param(
        [Parameter(Mandatory)][string]$Hop,
        [Parameter(Mandatory)][string]$Check,
        [Parameter(Mandatory)][ValidateSet('PASS', 'WARN', 'FAIL')][string]$Status,
        [string]$Detail = "",
        [string]$Fix = ""
    )
    $Results.Add([pscustomobject]@{ hop = $Hop; check = $Check; status = $Status; detail = $Detail; fix = $Fix })
    if (-not $Json) {
        $glyph = switch ($Status) { 'PASS' { '  [PASS]' } 'WARN' { '  [WARN]' } 'FAIL' { '  [FAIL]' } }
        $line = "$glyph $Check"
        if ($Detail) { $line += "  -> $Detail" }
        Write-Host $line
    }
}

function Invoke-Az {
    # Runs an az CLI query, returns parsed JSON or $null on error (never throws).
    # NOTE: param is $AzArgs, not $Args — $Args collides with the automatic variable.
    param([string[]]$AzArgs)
    try {
        $text = (& az @AzArgs 2>$null | Out-String)
        if ([string]::IsNullOrWhiteSpace($text)) { return $null }
        return ($text | ConvertFrom-Json)
    }
    catch { return $null }
}

function Write-Section { param([string]$Title) if (-not $Json) { Write-Host "`n== $Title ==" } }

# ---------------------------------------------------------------------------
# HOP 1 — SUBSCRIPTION
# ---------------------------------------------------------------------------
Write-Section "[1] Azure subscription"
$acct = Invoke-Az @('account', 'show', '-o', 'json')
if (-not $acct) {
    Add-Result -Hop 'subscription' -Check 'az login / account context' -Status FAIL -Detail 'az account show failed — not logged in?'
}
else {
    Add-Result -Hop 'subscription' -Check 'authenticated' -Status PASS -Detail "$($acct.user.name)"
    if ($acct.id -eq $SubscriptionId) {
        Add-Result -Hop 'subscription' -Check 'subscription id matches expected' -Status PASS -Detail $acct.name
    }
    else {
        Add-Result -Hop 'subscription' -Check 'subscription id matches expected' -Status FAIL -Detail "active=$($acct.id) expected=$SubscriptionId"
    }
    if ($acct.tenantId -eq $TenantId) {
        Add-Result -Hop 'subscription' -Check 'tenant matches expected' -Status PASS
    }
    else {
        Add-Result -Hop 'subscription' -Check 'tenant matches expected' -Status FAIL -Detail "active=$($acct.tenantId)"
    }
    if ($acct.state -eq 'Enabled') { Add-Result -Hop 'subscription' -Check 'state Enabled' -Status PASS }
    else { Add-Result -Hop 'subscription' -Check 'state Enabled' -Status FAIL -Detail $acct.state }
}

# ---------------------------------------------------------------------------
# HOP 2 — RESOURCE GROUP
# ---------------------------------------------------------------------------
Write-Section "[2] Resource group ($ResourceGroup)"
$rg = Invoke-Az @('group', 'show', '-n', $ResourceGroup, '-o', 'json')
if (-not $rg) {
    Add-Result -Hop 'resource-group' -Check "$ResourceGroup exists" -Status FAIL -Detail 'not found or no access'
}
else {
    Add-Result -Hop 'resource-group' -Check "$ResourceGroup exists" -Status PASS -Detail "$($rg.location)"
    if ($rg.properties.provisioningState -eq 'Succeeded') {
        Add-Result -Hop 'resource-group' -Check 'provisioningState Succeeded' -Status PASS
    }
    else {
        Add-Result -Hop 'resource-group' -Check 'provisioningState Succeeded' -Status WARN -Detail $rg.properties.provisioningState
    }
    # Resource lock on the RG (delete protection)
    $rgLocks = Invoke-Az @('lock', 'list', '-g', $ResourceGroup, '-o', 'json')
    $rgDelLock = @($rgLocks | Where-Object { $_.level -eq 'CanNotDelete' -or $_.level -eq 'ReadOnly' })
    if ($rgDelLock.Count -gt 0) {
        Add-Result -Hop 'resource-group' -Check 'delete lock present (locks)' -Status PASS -Detail "$($rgDelLock.Count) lock(s)"
    }
    else {
        Add-Result -Hop 'resource-group' -Check 'delete lock present (locks)' -Status WARN -Detail 'no CanNotDelete/ReadOnly lock on RG'
    }
}

# ---------------------------------------------------------------------------
# HOP 3 — DEPLOYMENT IDENTITY (Entra app + GitHub OIDC federated cred + RBAC)
# ---------------------------------------------------------------------------
Write-Section "[3] Deployment identity ($DeployAppId)"
$app = Invoke-Az @('ad', 'app', 'show', '--id', $DeployAppId, '-o', 'json')
if (-not $app) {
    Add-Result -Hop 'deploy-identity' -Check 'Entra app exists' -Status FAIL -Detail "appId $DeployAppId not found"
}
else {
    Add-Result -Hop 'deploy-identity' -Check 'Entra app exists' -Status PASS -Detail $app.displayName
    # Federated credentials — must be GitHub OIDC (issuer = token.actions.githubusercontent.com)
    $fics = Invoke-Az @('ad', 'app', 'federated-credential', 'list', '--id', $DeployAppId, '-o', 'json')
    $ghFics = @($fics | Where-Object { $_.issuer -like '*token.actions.githubusercontent.com*' })
    if ($ghFics.Count -gt 0) {
        Add-Result -Hop 'deploy-identity' -Check 'GitHub OIDC federated credential' -Status PASS -Detail "$($ghFics.Count) cred(s)"
        # Prefer a subject scoped to the protected environment (least privilege).
        $envSubject = @($ghFics | Where-Object { $_.subject -like "*:environment:$GitHubEnv" })
        if ($envSubject.Count -gt 0) {
            Add-Result -Hop 'deploy-identity' -Check "federated subject bound to environment:$GitHubEnv" -Status PASS -Detail $envSubject[0].subject
        }
        else {
            $subjects = ($ghFics | ForEach-Object { $_.subject }) -join '; '
            Add-Result -Hop 'deploy-identity' -Check "federated subject bound to environment:$GitHubEnv" -Status WARN -Detail "no environment-scoped subject; have: $subjects"
        }
        # Confirm each federated subject targets the expected repo.
        $wrongRepo = @($ghFics | Where-Object { $_.subject -notlike "*repo:$GitHubRepo*" })
        if ($wrongRepo.Count -eq 0) {
            Add-Result -Hop 'deploy-identity' -Check "federated creds scoped to $GitHubRepo" -Status PASS
        }
        else {
            Add-Result -Hop 'deploy-identity' -Check "federated creds scoped to $GitHubRepo" -Status WARN -Detail "$($wrongRepo.Count) cred(s) target a different repo"
        }
    }
    else {
        Add-Result -Hop 'deploy-identity' -Check 'GitHub OIDC federated credential' -Status FAIL -Detail 'no token.actions.githubusercontent.com issuer'
    }
    # RBAC — the app's service principal must hold a role, and NOT Owner at subscription scope.
    $sp = Invoke-Az @('ad', 'sp', 'show', '--id', $DeployAppId, '-o', 'json')
    if ($sp) {
        $ra = Invoke-Az @('role', 'assignment', 'list', '--assignee', $DeployAppId, '--all', '-o', 'json')
        $ra = @($ra)
        if ($ra.Count -gt 0) {
            Add-Result -Hop 'deploy-identity' -Check 'has RBAC role assignment(s)' -Status PASS -Detail "$($ra.Count) assignment(s)"
            $subOwner = @($ra | Where-Object { $_.roleDefinitionName -eq 'Owner' -and $_.scope -eq "/subscriptions/$SubscriptionId" })
            if ($subOwner.Count -eq 0) {
                Add-Result -Hop 'deploy-identity' -Check 'least-privilege (no Owner at subscription scope)' -Status PASS
            }
            else {
                Add-Result -Hop 'deploy-identity' -Check 'least-privilege (no Owner at subscription scope)' -Status WARN -Detail 'SP is Owner at subscription scope' `
                    -Fix "# REVIEW CAREFULLY (can break deploys): grant scoped roles on the RG, then remove sub-Owner`n  az role assignment create --assignee $DeployAppId --role 'Contributor' --scope /subscriptions/$SubscriptionId/resourceGroups/$ResourceGroup`n  az role assignment create --assignee $DeployAppId --role 'Azure Kubernetes Service Cluster User Role' --scope /subscriptions/$SubscriptionId/resourceGroups/$ResourceGroup`n  # then, ONLY after verifying a deploy still works:`n  az role assignment delete --assignee $DeployAppId --role Owner --scope /subscriptions/$SubscriptionId"
            }
        }
        else {
            Add-Result -Hop 'deploy-identity' -Check 'has RBAC role assignment(s)' -Status WARN -Detail 'no role assignments found for SP'
        }
    }
    else {
        Add-Result -Hop 'deploy-identity' -Check 'service principal exists' -Status WARN -Detail 'no SP for the app (cannot check RBAC)'
    }
}

# ---------------------------------------------------------------------------
# HOP 4 — GITHUB PRODUCTION ENVIRONMENT
# ---------------------------------------------------------------------------
Write-Section "[4] GitHub environment ($GitHubRepo :: $GitHubEnv)"
if ($SkipGitHub) {
    Add-Result -Hop 'github-env' -Check 'skipped (-SkipGitHub)' -Status WARN
}
else {
    $ghOk = $true
    try { & gh auth status *> $null; if ($LASTEXITCODE -ne 0) { $ghOk = $false } } catch { $ghOk = $false }
    if (-not $ghOk) {
        Add-Result -Hop 'github-env' -Check 'gh CLI authenticated' -Status FAIL -Detail 'gh not logged in'
    }
    else {
        $env = $null
        try { $env = (& gh api "repos/$GitHubRepo/environments/$GitHubEnv" 2>$null) | ConvertFrom-Json } catch { $env = $null }
        if (-not $env) {
            Add-Result -Hop 'github-env' -Check "environment '$GitHubEnv' exists" -Status FAIL -Detail 'not found'
        }
        else {
            Add-Result -Hop 'github-env' -Check "environment '$GitHubEnv' exists" -Status PASS
            $rules = @($env.protection_rules)
            $hasReviewers = @($rules | Where-Object { $_.type -eq 'required_reviewers' }).Count -gt 0
            $hasWait = @($rules | Where-Object { $_.type -eq 'wait_timer' }).Count -gt 0
            $hasBranchPolicy = @($rules | Where-Object { $_.type -eq 'branch_policy' }).Count -gt 0
            if ($hasReviewers) { Add-Result -Hop 'github-env' -Check 'required reviewers configured' -Status PASS }
            else { Add-Result -Hop 'github-env' -Check 'required reviewers configured' -Status WARN -Detail 'no required_reviewers rule' `
                -Fix "# add required reviewers (replace <USER_ID>/<TEAM_ID> with real numeric ids from: gh api users/<login> --jq .id):`n  gh api -X PUT repos/$GitHubRepo/environments/$GitHubEnv -F 'reviewers[][type]=User' -F 'reviewers[][id]=<USER_ID>'" }
            if ($hasWait) { Add-Result -Hop 'github-env' -Check 'wait timer configured' -Status PASS }
            else { Add-Result -Hop 'github-env' -Check 'wait timer configured' -Status WARN -Detail 'no wait_timer (optional)' }
            if ($hasBranchPolicy -or $env.deployment_branch_policy) {
                Add-Result -Hop 'github-env' -Check 'deployment branch policy set' -Status PASS
            }
            else {
                Add-Result -Hop 'github-env' -Check 'deployment branch policy set' -Status WARN -Detail 'any branch may deploy' `
                    -Fix "# restrict deployments to protected branches only:`n  gh api -X PUT repos/$GitHubRepo/environments/$GitHubEnv -F 'deployment_branch_policy[protected_branches]=true' -F 'deployment_branch_policy[custom_branch_policies]=false'"
            }
            # Secret / variable NAMES only (never values).
            try {
                $secrets = (& gh api "repos/$GitHubRepo/environments/$GitHubEnv/secrets" 2>$null) | ConvertFrom-Json
                Add-Result -Hop 'github-env' -Check 'environment secrets present' -Status ($(if ($secrets.total_count -gt 0) { 'PASS' } else { 'WARN' })) -Detail "$($secrets.total_count) secret(s)"
            }
            catch { Add-Result -Hop 'github-env' -Check 'environment secrets present' -Status WARN -Detail 'could not read secrets list' }
        }
    }
}

# ---------------------------------------------------------------------------
# HOP 5 — TARGET HOST / SERVICE (AKS)
# ---------------------------------------------------------------------------
Write-Section "[5] Target host/service (AKS $AksCluster)"
$aks = Invoke-Az @('aks', 'show', '-g', $ResourceGroup, '-n', $AksCluster, '-o', 'json')
if (-not $aks) {
    Add-Result -Hop 'target-aks' -Check "$AksCluster exists" -Status FAIL -Detail 'not found or no access'
}
else {
    Add-Result -Hop 'target-aks' -Check "$AksCluster exists" -Status PASS -Detail "k8s $($aks.kubernetesVersion)"
    if ($aks.powerState.code -eq 'Running') { Add-Result -Hop 'target-aks' -Check 'power state Running' -Status PASS }
    else { Add-Result -Hop 'target-aks' -Check 'power state Running' -Status FAIL -Detail $aks.powerState.code }
    if ($aks.provisioningState -eq 'Succeeded') { Add-Result -Hop 'target-aks' -Check 'provisioningState Succeeded' -Status PASS }
    else { Add-Result -Hop 'target-aks' -Check 'provisioningState Succeeded' -Status WARN -Detail $aks.provisioningState }
    # Diagnostic settings (logs) on the cluster.
    $aksId = $aks.id
    $diag = Invoke-Az @('monitor', 'diagnostic-settings', 'list', '--resource', $aksId, '-o', 'json')
    $diagCount = @($diag.value).Count
    if ($diagCount -gt 0) { Add-Result -Hop 'target-aks' -Check 'diagnostic settings (logs) configured' -Status PASS -Detail "$diagCount setting(s)" }
    else { Add-Result -Hop 'target-aks' -Check 'diagnostic settings (logs) configured' -Status WARN -Detail 'no diagnostic settings on cluster' }
}

# ---------------------------------------------------------------------------
# HOP 6 — AZURE DNS (zone + records + lock + logs)
# ---------------------------------------------------------------------------
Write-Section "[6] Azure DNS ($DnsZone)"
$zone = Invoke-Az @('network', 'dns', 'zone', 'show', '-g', $ResourceGroup, '-n', $DnsZone, '-o', 'json')
if (-not $zone) {
    Add-Result -Hop 'dns' -Check "$DnsZone zone exists" -Status FAIL -Detail 'not found or no access'
}
else {
    Add-Result -Hop 'dns' -Check "$DnsZone zone exists" -Status PASS -Detail "$($zone.numberOfRecordSets) record set(s)"
    # Delete lock on the zone.
    $zoneLocks = Invoke-Az @('lock', 'list', '--resource', $zone.id, '-o', 'json')
    $zoneDelLock = @($zoneLocks | Where-Object { $_.level -eq 'CanNotDelete' -or $_.level -eq 'ReadOnly' })
    if ($zoneDelLock.Count -gt 0) { Add-Result -Hop 'dns' -Check 'zone delete lock present' -Status PASS }
    else { Add-Result -Hop 'dns' -Check 'zone delete lock present' -Status WARN -Detail 'no CanNotDelete lock on DNS zone' }
    # Target host must have a record in the zone (A or CNAME).
    $shortHost = $TargetHost.Replace(".$DnsZone", "")
    $rs = Invoke-Az @('network', 'dns', 'record-set', 'list', '-g', $ResourceGroup, '-z', $DnsZone, '-o', 'json')
    $match = @($rs | Where-Object { $_.name -eq $shortHost -or $_.fqdn -eq "$TargetHost." })
    if ($match.Count -gt 0) { Add-Result -Hop 'dns' -Check "record for $TargetHost exists" -Status PASS -Detail ($match[0].type) }
    else { Add-Result -Hop 'dns' -Check "record for $TargetHost exists" -Status WARN -Detail "no record set named '$shortHost' in zone" }
}

# ---------------------------------------------------------------------------
# HOP 7 — END-TO-END VALIDATION (host resolves + answers)
# ---------------------------------------------------------------------------
Write-Section "[7] Validation ($TargetHost)"
try {
    $resolved = [System.Net.Dns]::GetHostAddresses($TargetHost) | Select-Object -First 1
    if ($resolved) { Add-Result -Hop 'validation' -Check "$TargetHost resolves" -Status PASS -Detail $resolved.IPAddressToString }
    else { Add-Result -Hop 'validation' -Check "$TargetHost resolves" -Status FAIL }
}
catch { Add-Result -Hop 'validation' -Check "$TargetHost resolves" -Status FAIL -Detail $_.Exception.Message }

try {
    $code = & curl.exe -s -o NUL -w "%{http_code}" --max-time 15 "https://$TargetHost/health" 2>$null
    if ($code -match '^(200|204|301|302|401|403)$') {
        Add-Result -Hop 'validation' -Check "https://$TargetHost/health reachable (TLS)" -Status PASS -Detail "HTTP $code"
    }
    elseif ($code -and $code -ne '000') {
        Add-Result -Hop 'validation' -Check "https://$TargetHost/health reachable (TLS)" -Status WARN -Detail "HTTP $code"
    }
    else {
        Add-Result -Hop 'validation' -Check "https://$TargetHost/health reachable (TLS)" -Status WARN -Detail 'no response (may be internal-only)'
    }
}
catch { Add-Result -Hop 'validation' -Check "https://$TargetHost/health reachable (TLS)" -Status WARN -Detail $_.Exception.Message }

# ---------------------------------------------------------------------------
# SUMMARY
# ---------------------------------------------------------------------------
$pass = @($Results | Where-Object status -eq 'PASS').Count
$warn = @($Results | Where-Object status -eq 'WARN').Count
$fail = @($Results | Where-Object status -eq 'FAIL').Count
$overall = if ($fail -gt 0) { 'FAIL' } elseif ($warn -gt 0) { 'PASS_WITH_WARNINGS' } else { 'PASS' }

$summary = [pscustomobject]@{
    correlationId = $CorrelationId
    timestamp     = (Get-Date).ToUniversalTime().ToString('o')
    chain         = 'subscription -> resource-group -> deploy-identity -> github-env -> target-aks -> dns -> validation'
    subscription  = $SubscriptionId
    resourceGroup = $ResourceGroup
    deployAppId   = $DeployAppId
    githubEnv     = "$GitHubRepo::$GitHubEnv"
    aksCluster    = $AksCluster
    dnsZone       = $DnsZone
    targetHost    = $TargetHost
    totals        = [pscustomobject]@{ pass = $pass; warn = $warn; fail = $fail }
    overall       = $overall
    results       = $Results
}

if ($Json) {
    $summary | ConvertTo-Json -Depth 8
}
else {
    Write-Host "`n== SUMMARY =="
    Write-Host "  correlationId : $CorrelationId"
    Write-Host "  PASS=$pass  WARN=$warn  FAIL=$fail"
    Write-Host "  OVERALL       : $overall"

    if ($Remediate) {
        $fixes = @($Results | Where-Object { $_.status -ne 'PASS' -and $_.fix })
        Write-Host "`n== REMEDIATION (suggested — NOT executed) =="
        if ($fixes.Count -eq 0) {
            Write-Host "  (no scripted remediation available for the current findings)"
        }
        else {
            foreach ($f in $fixes) {
                Write-Host "`n  [$($f.status)] $($f.hop): $($f.check)"
                foreach ($ln in ($f.fix -split "`n")) { Write-Host "    $ln" }
            }
            Write-Host "`n  NOTE: review each command before running. RBAC + branch-policy changes affect production."
        }
    }
    elseif ($warn -gt 0 -or $fail -gt 0) {
        Write-Host "  (re-run with -Remediate to print suggested fix commands)"
    }
}

# Fail-closed: non-zero exit if any hop FAILed.
exit ($(if ($fail -gt 0) { 1 } else { 0 }))
