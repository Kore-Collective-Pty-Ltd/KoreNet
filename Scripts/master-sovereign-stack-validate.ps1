param(
  [string]$RepoRoot = (Get-Location).Path,
  [string]$KubeconfigPath = "./kubeconfig",
  [string]$OutputDir = "./reports/sovereign-stack",
  [int]$HttpTimeoutSeconds = 10,
  [string]$Profile = "omega777-quantum-godmode-eternal",
  [switch]$FailOnWarn
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function New-CheckResult {
  param(
    [string]$Area,
    [string]$Name,
    [string]$Status,
    [string]$Detail,
    [hashtable]$Data
  )

  [pscustomobject]@{
    timestamp = (Get-Date).ToUniversalTime().ToString("o")
    area      = $Area
    name      = $Name
    status    = $Status
    detail    = $Detail
    data      = $Data
  }
}

function Invoke-Safe {
  param(
    [scriptblock]$Script,
    [string]$Area,
    [string]$Name
  )

  try {
    & $Script
  }
  catch {
    New-CheckResult -Area $Area -Name $Name -Status "FAIL" -Detail $_.Exception.Message -Data @{}
  }
}

function Get-FileCheck {
  param(
    [string]$Path,
    [string]$Area,
    [string]$Name
  )

  if (Test-Path -LiteralPath $Path) {
    return New-CheckResult -Area $Area -Name $Name -Status "PASS" -Detail "Found" -Data @{ path = $Path }
  }

  return New-CheckResult -Area $Area -Name $Name -Status "FAIL" -Detail "Missing file" -Data @{ path = $Path }
}

$repo = (Resolve-Path -LiteralPath $RepoRoot).Path
$results = New-Object System.Collections.Generic.List[object]

# Git working state check
$results.Add((Invoke-Safe -Area "git" -Name "main-state" -Script {
  $branch = (git -C $repo branch --show-current).Trim()
  $statusLines = git -C $repo status --porcelain=v1
  $dirty = [bool]$statusLines
  $upstream = (git -C $repo rev-parse --abbrev-ref --symbolic-full-name "@{u}" 2>$null).Trim()
  $divergence = "unknown"

  if ($upstream) {
    $divergence = (git -C $repo rev-list --left-right --count "$upstream...$branch").Trim()
  }

  $state = if ($branch -eq "main" -and -not $dirty) { "PASS" } elseif ($branch -eq "main") { "WARN" } else { "FAIL" }
  New-CheckResult -Area "git" -Name "main-state" -Status $state -Detail "Branch=$branch Dirty=$dirty" -Data @{
    branch     = $branch
    dirty      = $dirty
    upstream   = $upstream
    divergence = $divergence
  }
}))

# Critical integration artifacts
$criticalFiles = @(
  ".vscode/mcp.json",
  "AGENTS.md",
  "deploy/k8s/configmaps/mcp-config.yaml",
  "deploy/k8s/configmaps/mcp-graph-config.yaml",
  "deploy/k8s/configmaps/teams-eventbus-channels.yaml",
  "Infrastructure/helm/releases/servicebus.yaml",
  "Infrastructure/helm/releases/redis.yaml",
  "Infrastructure/helm/releases/fabric-data.yaml",
  "Infrastructure/k8s/mcp/mcp-bus-wireup.yaml",
  "eventgrid-servicebus-v777.yaml",
  "k8s/teams-integration-bridge.yaml"
)

foreach ($relative in $criticalFiles) {
  $results.Add((Get-FileCheck -Path (Join-Path $repo $relative) -Area "artifacts" -Name $relative))
}

# MCP topology and endpoint reachability
$mcpConfigPath = Join-Path $repo ".vscode/mcp.json"
$results.Add((Invoke-Safe -Area "mcp" -Name "config-parse" -Script {
  $raw = Get-Content -LiteralPath $mcpConfigPath -Raw
  $cfg = $raw | ConvertFrom-Json
  $servers = @($cfg.servers.PSObject.Properties)
  $httpServers = @($servers | Where-Object { $_.Value.type -eq "http" -and $null -ne $_.Value.url })

  $status = if ($servers.Count -gt 0) { "PASS" } else { "FAIL" }
  New-CheckResult -Area "mcp" -Name "config-parse" -Status $status -Detail "Servers=$($servers.Count) HttpServers=$($httpServers.Count)" -Data @{
    servers     = $servers.Name
    httpServers = $httpServers.Name
  }
}))

$results.Add((Invoke-Safe -Area "mcp" -Name "http-endpoint-reachability" -Script {
  $raw = Get-Content -LiteralPath $mcpConfigPath -Raw
  $cfg = $raw | ConvertFrom-Json
  $servers = $cfg.servers.PSObject.Properties | Where-Object { $_.Value.type -eq "http" -and $null -ne $_.Value.url }

  $reachable = 0
  $unreachable = 0
  $checks = @()

  foreach ($server in $servers) {
    $name = $server.Name
    $url = [string]$server.Value.url
    try {
      $resp = Invoke-WebRequest -Uri $url -Method Get -TimeoutSec $HttpTimeoutSeconds -SkipHttpErrorCheck
      $code = [int]$resp.StatusCode
      $isReachable = $code -ge 100
      if ($isReachable) { $reachable++ } else { $unreachable++ }
      $checks += @{ name = $name; url = $url; statusCode = $code; reachable = $isReachable }
    }
    catch {
      $unreachable++
      $checks += @{ name = $name; url = $url; statusCode = -1; reachable = $false; error = $_.Exception.Message }
    }
  }

  $status = if ($unreachable -eq 0) { "PASS" } elseif ($reachable -gt 0) { "WARN" } else { "FAIL" }
  New-CheckResult -Area "mcp" -Name "http-endpoint-reachability" -Status $status -Detail "Reachable=$reachable Unreachable=$unreachable" -Data @{ checks = $checks }
}))

# Master control plane and all control planes coverage
$results.Add((Invoke-Safe -Area "control-plane" -Name "master-control-plane-artifacts" -Script {
  $targets = @(
    "AGENTS.md",
    "deploy/k8s/configmaps/mcp-config.yaml",
    "deploy/k8s/configmaps/mcp-graph-config.yaml",
    "Infrastructure/k8s/mcp/mcp-bus-wireup.yaml",
    "infra/scripts/deploy-control-plane.sh",
    "Scripts/repair_and_probe_gbcc_sentinel_control_plane.ps1"
  )

  $missing = @()
  foreach ($t in $targets) {
    if (-not (Test-Path -LiteralPath (Join-Path $repo $t))) {
      $missing += $t
    }
  }

  $status = if ($missing.Count -eq 0) { "PASS" } elseif ($missing.Count -lt $targets.Count) { "WARN" } else { "FAIL" }
  New-CheckResult -Area "control-plane" -Name "master-control-plane-artifacts" -Status $status -Detail "Targets=$($targets.Count) Missing=$($missing.Count)" -Data @{ missing = $missing }
}))

$results.Add((Invoke-Safe -Area "control-plane" -Name "mcp-control-plane-endpoints" -Script {
  $raw = Get-Content -LiteralPath $mcpConfigPath -Raw
  $cfg = $raw | ConvertFrom-Json
  $allServers = @($cfg.servers.PSObject.Properties)

  $planeServers = @(
    $allServers | Where-Object {
      $_.Name -match "control-plane|runbook|eventbus|graph|fabric-proxy|korenet-mcp|korenet-fleet-topology-mcp|payments-mcp|settlement-mcp|ull-mcp|koreoracle-mcp|atomic-settlement-mcp"
    }
  )

  $httpPlaneServers = @($planeServers | Where-Object { $_.Value.type -eq "http" -and $null -ne $_.Value.url })
  $checks = @()
  $reachable = 0
  $unreachable = 0

  foreach ($server in $httpPlaneServers) {
    $name = $server.Name
    $url = [string]$server.Value.url
    try {
      $resp = Invoke-WebRequest -Uri $url -Method Get -TimeoutSec $HttpTimeoutSeconds -SkipHttpErrorCheck
      $code = [int]$resp.StatusCode
      $isReachable = $code -ge 100
      if ($isReachable) { $reachable++ } else { $unreachable++ }
      $checks += @{ name = $name; url = $url; statusCode = $code; reachable = $isReachable }
    }
    catch {
      $unreachable++
      $checks += @{ name = $name; url = $url; statusCode = -1; reachable = $false; error = $_.Exception.Message }
    }
  }

  $status = if ($unreachable -eq 0) { "PASS" } elseif ($reachable -gt 0) { "WARN" } else { "FAIL" }
  New-CheckResult -Area "control-plane" -Name "mcp-control-plane-endpoints" -Status $status -Detail "Defined=$($planeServers.Count) Http=$($httpPlaneServers.Count) Reachable=$reachable Unreachable=$unreachable" -Data @{ checks = $checks }
}))

# Teams/Copilot agents and manifest checks
$results.Add((Invoke-Safe -Area "teams" -Name "agent-manifests" -Script {
  $paths = Get-ChildItem -Path (Join-Path $repo "_publish") -Filter "declarative-agent-manifest.json" -Recurse -File -ErrorAction SilentlyContinue
  $status = if ($paths.Count -gt 0) { "PASS" } else { "WARN" }
  New-CheckResult -Area "teams" -Name "agent-manifests" -Status $status -Detail "Found=$($paths.Count)" -Data @{ sample = @($paths | Select-Object -First 5 -ExpandProperty FullName) }
}))

$results.Add((Invoke-Safe -Area "agents" -Name "fleet-definitions" -Script {
  $agents = Get-ChildItem -Path (Join-Path $repo ".github/agents") -Filter "*.agent.md" -File -ErrorAction SilentlyContinue
  $status = if ($agents.Count -ge 10) { "PASS" } elseif ($agents.Count -gt 0) { "WARN" } else { "FAIL" }
  New-CheckResult -Area "agents" -Name "fleet-definitions" -Status $status -Detail "Agents=$($agents.Count)" -Data @{ sample = @($agents | Select-Object -First 10 -ExpandProperty Name) }
}))

# Kubernetes checks for modules, services, cronjobs and control-plane visibility
$results.Add((Invoke-Safe -Area "kubernetes" -Name "cli-availability" -Script {
  $kubectl = Get-Command kubectl -ErrorAction SilentlyContinue
  if ($null -eq $kubectl) {
    return New-CheckResult -Area "kubernetes" -Name "cli-availability" -Status "FAIL" -Detail "kubectl not found" -Data @{}
  }
  New-CheckResult -Area "kubernetes" -Name "cli-availability" -Status "PASS" -Detail "kubectl available" -Data @{ path = $kubectl.Source }
}))

$results.Add((Invoke-Safe -Area "kubernetes" -Name "context" -Script {
  $kubeArgs = @()
  if (Test-Path -LiteralPath (Join-Path $repo $KubeconfigPath)) {
    $kubeArgs += "--kubeconfig"
    $kubeArgs += (Join-Path $repo $KubeconfigPath)
  }

  $ctx = (& kubectl @kubeArgs config current-context).Trim()
  $namespacesRaw = & kubectl @kubeArgs get ns -o json
  $nsObj = $namespacesRaw | ConvertFrom-Json
  $nsNames = @($nsObj.items.metadata.name)

  $status = if ($ctx) { "PASS" } else { "FAIL" }
  New-CheckResult -Area "kubernetes" -Name "context" -Status $status -Detail "Context=$ctx Namespaces=$($nsNames.Count)" -Data @{ context = $ctx; namespaces = $nsNames }
}))

$results.Add((Invoke-Safe -Area "kubernetes" -Name "workload-health" -Script {
  $kubeArgs = @()
  if (Test-Path -LiteralPath (Join-Path $repo $KubeconfigPath)) {
    $kubeArgs += "--kubeconfig"
    $kubeArgs += (Join-Path $repo $KubeconfigPath)
  }

  $podsRaw = & kubectl @kubeArgs get pods -A -o json
  $podsObj = $podsRaw | ConvertFrom-Json
  $pods = @($podsObj.items)
  $notReady = @()

  foreach ($pod in $pods) {
    $phase = [string]$pod.status.phase
    if ($phase -notin @("Running", "Succeeded")) {
      $notReady += "{0}/{1}:{2}" -f $pod.metadata.namespace, $pod.metadata.name, $phase
    }
  }

  $cronRaw = & kubectl @kubeArgs get cronjobs -A -o json 2>$null
  $cronCount = 0
  if ($LASTEXITCODE -eq 0 -and $cronRaw) {
    $cronObj = $cronRaw | ConvertFrom-Json
    $cronCount = @($cronObj.items).Count
  }

  $status = if ($notReady.Count -eq 0) { "PASS" } elseif ($notReady.Count -le 25) { "WARN" } else { "FAIL" }
  New-CheckResult -Area "kubernetes" -Name "workload-health" -Status $status -Detail "Pods=$($pods.Count) NonRunning=$($notReady.Count) CronJobs=$cronCount" -Data @{
    nonRunning = @($notReady | Select-Object -First 30)
    cronJobs   = $cronCount
  }
}))

# Fabric/Redis/AzureSQL signal checks from local configuration
# (PostgreSQL retired; the database surface is Azure SQL / FabricDb.)
$results.Add((Invoke-Safe -Area "data-plane" -Name "fabric-redis-sql-artifacts" -Script {
  $targets = @(
    "Infrastructure/helm/releases/fabric-data.yaml",
    "Infrastructure/helm/releases/redis.yaml",
    "Infrastructure/kubernetes/azuresql/azure-sql-secret.yaml",
    "Infrastructure/kubernetes/azuresql/external-secret.yaml",
    "k8s/storage/redis-pvc.yaml"
  )

  $missing = @()
  foreach ($t in $targets) {
    if (-not (Test-Path -LiteralPath (Join-Path $repo $t))) {
      $missing += $t
    }
  }

  $status = if ($missing.Count -eq 0) { "PASS" } elseif ($missing.Count -lt $targets.Count) { "WARN" } else { "FAIL" }
  New-CheckResult -Area "data-plane" -Name "fabric-redis-sql-artifacts" -Status $status -Detail "Targets=$($targets.Count) Missing=$($missing.Count)" -Data @{ missing = $missing }
}))

# Event fabric checks
$results.Add((Invoke-Safe -Area "eventing" -Name "servicebus-eventhub-eventgrid-signalr-artifacts" -Script {
  $targets = @(
    "eventgrid-servicebus-v777.yaml",
    "deploy/k8s/configmaps/teams-eventbus-channels.yaml",
    "deploy/k8s/configmaps/teams-eventbus-channels-korenet.yaml",
    "Infrastructure/helm/releases/servicebus.yaml"
  )

  $missing = @()
  foreach ($t in $targets) {
    if (-not (Test-Path -LiteralPath (Join-Path $repo $t))) {
      $missing += $t
    }
  }

  $status = if ($missing.Count -eq 0) { "PASS" } elseif ($missing.Count -lt $targets.Count) { "WARN" } else { "FAIL" }
  New-CheckResult -Area "eventing" -Name "servicebus-eventhub-eventgrid-signalr-artifacts" -Status $status -Detail "Targets=$($targets.Count) Missing=$($missing.Count)" -Data @{ missing = $missing }
}))

$nowTag = (Get-Date).ToUniversalTime().ToString("yyyyMMdd-HHmmss")
$outDirResolved = Join-Path $repo $OutputDir
New-Item -Path $outDirResolved -ItemType Directory -Force | Out-Null

$jsonPath = Join-Path $outDirResolved ("master-sovereign-stack-{0}.json" -f $nowTag)
$mdPath = Join-Path $outDirResolved ("master-sovereign-stack-{0}.md" -f $nowTag)

$passCount = @($results | Where-Object { $_.status -eq "PASS" }).Count
$warnCount = @($results | Where-Object { $_.status -eq "WARN" }).Count
$failCount = @($results | Where-Object { $_.status -eq "FAIL" }).Count
$overall = if ($failCount -gt 0) { "FAIL" } elseif ($warnCount -gt 0) { "WARN" } else { "PASS" }

$report = [pscustomobject]@{
  generatedUtc = (Get-Date).ToUniversalTime().ToString("o")
  profile      = $Profile
  sovereignTags = @(
    "omega777",
    "godmode",
    "eternal",
    "quantum",
    "korenation",
    "life=korenet"
  )
  overall      = $overall
  summary      = [pscustomobject]@{
    pass = $passCount
    warn = $warnCount
    fail = $failCount
  }
  results      = $results
}

$report | ConvertTo-Json -Depth 8 | Out-File -LiteralPath $jsonPath -Encoding utf8

$md = @()
$md += "# KoreNet Sovereign Stack Validation Report"
$md += ""
$md += "Generated (UTC): $($report.generatedUtc)"
$md += "Profile: **$($report.profile)**"
$md += "Sovereign Tags: **$($report.sovereignTags -join ', ')**"
$md += "Overall: **$overall**"
$md += ""
$md += "| Status | Count |"
$md += "|---|---:|"
$md += "| PASS | $passCount |"
$md += "| WARN | $warnCount |"
$md += "| FAIL | $failCount |"
$md += ""
$md += "| Area | Check | Status | Detail |"
$md += "|---|---|---|---|"
foreach ($r in $results) {
  $detail = ([string]$r.detail).Replace("|", "/")
  $md += "| $($r.area) | $($r.name) | $($r.status) | $detail |"
}

$md -join "`n" | Out-File -LiteralPath $mdPath -Encoding utf8

Write-Host "Master validation completed (profile: $Profile)."
Write-Host "Overall=$overall PASS=$passCount WARN=$warnCount FAIL=$failCount"
Write-Host "JSON=$jsonPath"
Write-Host "MARKDOWN=$mdPath"

if ($failCount -gt 0) {
  exit 1
}

if ($FailOnWarn -and $warnCount -gt 0) {
  exit 2
}

exit 0
