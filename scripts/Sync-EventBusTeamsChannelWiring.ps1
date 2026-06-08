#Requires -Version 7.0
<#
.SYNOPSIS
  Sync EventBus Teams channel IDs into repo config, Helm values, and Key Vault.

.DESCRIPTION
  Reads infra/teams/eventbus-channel-ids.json and updates:
  - infra/teams/eventbus-channel-wiring.json (generated env/secret map)
  - deploy/k8s/configmaps/mcp-graph-config.yaml
  - deploy/k8s/configmaps/teams-eventbus-channels.yaml
  - Infrastructure/helm/.../teams-integration/values.yaml (teams.graph.channels)
  - Teams.Integration.Module/appsettings.json (ChannelRouting)
  - setup_teams_graph_env_vars.ps1 channel ID block

  With -PushKeyVault: az keyvault secret set on koreconfigsa
  With -ApplyKubectl: patch teams-secrets in cluster (requires kubectl + context)

.PARAMETER PushKeyVault
  Push all channel IDs to Azure Key Vault koreconfigsa.

.PARAMETER ApplyKubectl
  Patch the teams-secrets K8s secret in the default namespace.

.PARAMETER DryRun
  Show planned changes without writing files or calling Azure/kubectl.
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [string]$ChannelIdsPath = '',
    [string]$KeyVaultName = 'koreconfigsa',
    [switch]$PushKeyVault,
    [switch]$ApplyKubectl,
    [string[]]$KubectlNamespaces = @('korenet-copilot', 'korenet'),
    [string]$KubectlSecretName = 'teams-secrets',
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if (-not $ChannelIdsPath) {
    $ChannelIdsPath = Join-Path $root 'infra\teams\eventbus-channel-ids.json'
}

function Get-ChannelBySlug {
    param([object]$Payload, [string]$Slug)
    return $Payload.channels | Where-Object { $_.slug -eq $Slug } | Select-Object -First 1
}

function ConvertTo-CompactJson {
    param([object]$Object)
    return ($Object | ConvertTo-Json -Depth 12 -Compress)
}

if (-not (Test-Path $ChannelIdsPath)) {
    throw "Missing channel ID map: $ChannelIdsPath (run Provision-EventBusTeamsChannels.ps1 first)"
}

$payload = Get-Content $ChannelIdsPath -Raw | ConvertFrom-Json
$teamId = [string]$payload.teamId
$catalogPath = Join-Path $root 'infra\teams\eventbus-channels.json'
$catalogBySlug = @{}
if (Test-Path $catalogPath) {
    $catalog = Get-Content $catalogPath -Raw | ConvertFrom-Json
    foreach ($def in @($catalog.channels)) {
        if ($def.slug) { $catalogBySlug[[string]$def.slug] = $def }
    }
}

$opsSecretKeys = [ordered]@{
    'korenet-ops'                   = 'ops-channel-id'
    'korenet-gbcc'                  = 'gbcc-channel-id'
    'korenet-errors'                = 'errors-channel-id'
    'korenet-paymentmirror'         = 'paymentmirror-channel-id'
    'korenet-treasury'              = 'treasury-channel-id'
    'korenet-compliance'            = 'compliance-channel-id'
    'bank-escalations'              = 'bank-escalations-channel-id'
    'bank-escalations-fnb'          = 'fnb-channel-id'
    'bank-escalations-capitec'      = 'capitec-channel-id'
    'bank-escalations-absa'         = 'absa-channel-id'
    'bank-escalations-standardbank' = 'standardbank-channel-id'
    'bank-escalations-nedbank'      = 'nedbank-channel-id'
}

$envVarBySlug = [ordered]@{
    'korenet-ops'                   = 'TEAMS_OPS_CHANNEL_ID'
    'korenet-gbcc'                  = 'TEAMS_GBCC_CHANNEL_ID'
    'korenet-errors'                = 'TEAMS_ERRORS_CHANNEL_ID'
    'korenet-paymentmirror'         = 'TEAMS_PAYMENTMIRROR_CHANNEL_ID'
    'korenet-treasury'              = 'TEAMS_TREASURY_CHANNEL_ID'
    'korenet-compliance'            = 'TEAMS_COMPLIANCE_CHANNEL_ID'
    'bank-escalations'              = 'TEAMS_BANK_ESCALATIONS_CHANNEL_ID'
    'bank-escalations-fnb'          = 'TEAMS_CHANNEL_FNB'
    'bank-escalations-capitec'      = 'TEAMS_CHANNEL_CAPITEC'
    'bank-escalations-absa'         = 'TEAMS_CHANNEL_ABSA'
    'bank-escalations-standardbank' = 'TEAMS_CHANNEL_STANDARDBANK'
    'bank-escalations-nedbank'      = 'TEAMS_CHANNEL_NEDBANK'
}

$channelsBySlug = [ordered]@{}
$channelsByDisplayName = [ordered]@{}
$topicChannelMap = [ordered]@{}
$secretMap = [ordered]@{ 'team-id' = $teamId }

foreach ($ch in @($payload.channels)) {
    $slug = [string]$ch.slug
    $id = [string]$ch.channelId
    $display = [string]$ch.displayName
    if (-not $slug -or -not $id) { continue }

    $channelsBySlug[$slug] = $id
    $channelsByDisplayName[$display] = $id
    $secretMap["teams-channel-$slug"] = $id

    foreach ($topic in @($ch.eventbusTopics | Where-Object { $_ })) {
        if (-not $topicChannelMap.Contains($topic)) {
            $topicChannelMap[$topic] = $id
        }
    }
    if ($catalogBySlug.ContainsKey($slug)) {
        foreach ($topic in @($catalogBySlug[$slug].eventbusTopics | Where-Object { $_ })) {
            if (-not $topicChannelMap.Contains($topic)) {
                $topicChannelMap[$topic] = $id
            }
        }
    }
}

foreach ($entry in $opsSecretKeys.GetEnumerator()) {
    $ch = Get-ChannelBySlug -Payload $payload -Slug $entry.Key
    if ($ch) {
        $secretMap[$entry.Value] = [string]$ch.channelId
    }
}

$authKvSecrets = [ordered]@{
    'tenant-id'        = 'teams-tenant-id'
    'client-id'        = 'teams-client-id'
    'client-secret'    = 'teams-client-secret'
    'bot-app-id'       = 'teams-bot-app-id'
    'bot-app-password' = 'teams-client-secret'
    'card-hmac-secret' = 'teams-card-hmac-secret'
    'azure-openai-key'   = 'azure-openai-key'
}
if (-not $DryRun -and (Get-Command az -ErrorAction SilentlyContinue)) {
    foreach ($auth in $authKvSecrets.GetEnumerator()) {
        $kvValue = az keyvault secret show --vault-name $KeyVaultName --name $auth.Value --query value -o tsv 2>$null
        if ($LASTEXITCODE -eq 0 -and $kvValue) {
            $secretMap[$auth.Key] = $kvValue.Trim()
        }
        else {
            Write-Warning "Key Vault secret missing: $($auth.Value) (skipping $($auth.Key))"
        }
    }
}

$channelMapJson = [ordered]@{
    teamId                = $teamId
    provisionedAt         = [string]$payload.provisionedAt
    channelsBySlug        = $channelsBySlug
    channelsByDisplayName = $channelsByDisplayName
    topicChannelMap       = $topicChannelMap
}

$wiring = [ordered]@{
    syncedAt      = (Get-Date).ToUniversalTime().ToString('o')
    teamId        = $teamId
    teamEnvVar    = 'TEAMS_TEAM_ID'
    opsEnvVars    = $envVarBySlug
    opsSecretKeys = $opsSecretKeys
    secretMap     = $secretMap
    channelMap    = $channelMapJson
}

$opsChannel = Get-ChannelBySlug -Payload $payload -Slug 'korenet-ops'

Write-Host "`nEventBus Teams channel wiring sync" -ForegroundColor Cyan
Write-Host "  Source : $ChannelIdsPath"
Write-Host "  Team   : $teamId"
Write-Host "  Channels: $($payload.channels.Count)"
Write-Host "  Topics  : $($topicChannelMap.Count)"
if ($DryRun) { Write-Host "  Mode   : DRY RUN" -ForegroundColor Yellow }

$wiringPath = Join-Path $root 'infra\teams\eventbus-channel-wiring.json'
$mapJson = ConvertTo-CompactJson $channelMapJson
$mapJsonPretty = ($channelMapJson | ConvertTo-Json -Depth 12)
$mapIndented = (($mapJsonPretty -split "`r?`n") | ForEach-Object { "    $_" }) -join "`n"
$topicPretty = ($topicChannelMap | ConvertTo-Json -Depth 6)
$topicIndented = (($topicPretty -split "`r?`n") | ForEach-Object { "    $_" }) -join "`n"

if (-not $DryRun) {
    ($wiring | ConvertTo-Json -Depth 12) | Set-Content -Path $wiringPath -Encoding utf8
    Write-Host "  [ok] $wiringPath" -ForegroundColor Green
}

# --- mcp-graph-config ---
$mcpGraphPath = Join-Path $root 'deploy\k8s\configmaps\mcp-graph-config.yaml'
$mcpGraphYaml = @"
apiVersion: v1
kind: ConfigMap
metadata:
  name: mcp-graph-config
  namespace: korenet-copilot
  labels:
    app.kubernetes.io/part-of: korenet-mcp
data:
  TEAMS_TEAM_ID: "$teamId"
  TEAMS_CHANNEL_ID: "$($opsChannel.channelId)"
  GRAPH_NOTIFICATION_URL: "https://mcp-graph.korenet.cloud/api/graph/notifications"
  OPS_MAILBOX_UPN: "acbops@korenet.cloud"
"@
if (-not $DryRun) {
    Set-Content -Path $mcpGraphPath -Value $mcpGraphYaml -Encoding utf8
    Write-Host "  [ok] $mcpGraphPath" -ForegroundColor Green
}

# --- teams-eventbus-channels ConfigMap (all namespaces that reference it) ---
$teamsEventbusYaml = @"
apiVersion: v1
kind: ConfigMap
metadata:
  name: teams-eventbus-channels
  namespace: korenet-copilot
  labels:
    app.kubernetes.io/part-of: korenet-mcp
data:
  TEAMS_TEAM_ID: "$teamId"
  channel-map.json: |
$mapIndented
  topic-channel-map.json: |
$topicIndented
"@
$teamsEventbusPath = Join-Path $root 'deploy\k8s\configmaps\teams-eventbus-channels.yaml'
if (-not $DryRun) {
    Set-Content -Path $teamsEventbusPath -Value $teamsEventbusYaml -Encoding utf8
    Write-Host "  [ok] $teamsEventbusPath" -ForegroundColor Green

    foreach ($ns in @('korenet')) {
        if ($ns -eq 'korenet-copilot') { continue }
        $nsYaml = $teamsEventbusYaml -replace 'namespace: korenet-copilot', "namespace: $ns"
        $nsPath = Join-Path $root "deploy\k8s\configmaps\teams-eventbus-channels-$ns.yaml"
        Set-Content -Path $nsPath -Value $nsYaml -Encoding utf8
        Write-Host "  [ok] $nsPath" -ForegroundColor Green
    }
}

# --- Helm teams.graph.channels ---
$helmValuesPath = Join-Path $root 'Infrastructure\helm\KoreNet-umbrella\charts\teams-integration\values.yaml'
$helmChannels = [ordered]@{
    ops             = (Get-ChannelBySlug $payload 'korenet-ops').channelId
    gbcc            = (Get-ChannelBySlug $payload 'korenet-gbcc').channelId
    errors          = (Get-ChannelBySlug $payload 'korenet-errors').channelId
    paymentMirror   = (Get-ChannelBySlug $payload 'korenet-paymentmirror').channelId
    treasury        = (Get-ChannelBySlug $payload 'korenet-treasury').channelId
    compliance      = (Get-ChannelBySlug $payload 'korenet-compliance').channelId
    bankEscalations = (Get-ChannelBySlug $payload 'bank-escalations').channelId
    fnb             = (Get-ChannelBySlug $payload 'bank-escalations-fnb').channelId
    capitec         = (Get-ChannelBySlug $payload 'bank-escalations-capitec').channelId
    absa            = (Get-ChannelBySlug $payload 'bank-escalations-absa').channelId
    standardbank    = (Get-ChannelBySlug $payload 'bank-escalations-standardbank').channelId
    nedbank         = (Get-ChannelBySlug $payload 'bank-escalations-nedbank').channelId
}

if (Test-Path $helmValuesPath) {
    $helmText = Get-Content $helmValuesPath -Raw
    $helmText = [regex]::Replace(
        $helmText,
        '(?ms)^teams:\s*\r?\n\s*enabled:\s*true\s*\r?\n\s*graph:\s*\r?\n\s*tenantId:\s*''[^'']*''\s*\r?\n\s*clientId:\s*''[^'']*''\s*\r?\n\s*certThumbprint:\s*''[^'']*''\s*\r?\n\s*teamId:\s*''[^'']*''\s*\r?\n\s*channels:\s*\r?\n(?:\s*[^:]+:\s*''[^'']*''\s*\r?\n)+',
        @"
teams:
  enabled: true
  graph:
    tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c'
    clientId: 'ec240c51-f030-4c33-8691-55d7a9dffb0b'
    certThumbprint: ''
    teamId: '$teamId'
    channels:
      ops: '$($helmChannels.ops)'
      gbcc: '$($helmChannels.gbcc)'
      errors: '$($helmChannels.errors)'
      paymentMirror: '$($helmChannels.paymentMirror)'
      treasury: '$($helmChannels.treasury)'
      compliance: '$($helmChannels.compliance)'
      bankEscalations: '$($helmChannels.bankEscalations)'
      fnb: '$($helmChannels.fnb)'
      capitec: '$($helmChannels.capitec)'
      absa: '$($helmChannels.absa)'
      standardbank: '$($helmChannels.standardbank)'
      nedbank: '$($helmChannels.nedbank)'

"@
    )
    if (-not $DryRun) {
        Set-Content -Path $helmValuesPath -Value $helmText -Encoding utf8
        Write-Host "  [ok] $helmValuesPath (teams.graph)" -ForegroundColor Green
    }
}

# --- Teams.Integration.Module appsettings ---
$teamsModuleAppSettings = Join-Path $root 'Teams.Integration.Module\appsettings.json'
if (Test-Path $teamsModuleAppSettings) {
    $app = Get-Content $teamsModuleAppSettings -Raw | ConvertFrom-Json
    $app.Teams.Graph.TeamId = $teamId
    $app.Teams.ChannelRouting.OpsChannelId = $helmChannels.ops
    $app.Teams.ChannelRouting.GbccChannelId = $helmChannels.gbcc
    $app.Teams.ChannelRouting.ErrorsChannelId = $helmChannels.errors
    $app.Teams.ChannelRouting.PaymentMirrorChannelId = $helmChannels.paymentMirror
    $app.Teams.ChannelRouting.TreasuryChannelId = $helmChannels.treasury
    $app.Teams.ChannelRouting.ComplianceChannelId = $helmChannels.compliance
    $app.Teams.ChannelRouting.BankEscalationsChannelId = $helmChannels.bankEscalations
    $bankChannels = [ordered]@{
        FNB          = $helmChannels.fnb
        CAPITEC      = $helmChannels.capitec
        ABSA         = $helmChannels.absa
        STANDARDBANK = $helmChannels.standardbank
        NEDBANK      = $helmChannels.nedbank
    }
    $app.Teams.ChannelRouting | Add-Member -NotePropertyName BankChannels -NotePropertyValue ($bankChannels | ConvertTo-Json -Compress | ConvertFrom-Json) -Force
    if (-not $DryRun) {
        ($app | ConvertTo-Json -Depth 12) | Set-Content -Path $teamsModuleAppSettings -Encoding utf8
        Write-Host "  [ok] $teamsModuleAppSettings" -ForegroundColor Green
    }
}

# --- setup_teams_graph_env_vars.ps1 channel block ---
$setupScript = Join-Path $root 'setup_teams_graph_env_vars.ps1'
if (Test-Path $setupScript) {
    $envBlock = @"
# Main Teams team ID (KoreNet) ? synced from infra/teams/eventbus-channel-ids.json
`$teamId = "$teamId"
Set-KoreNetEnvVar -Name "TEAMS_TEAM_ID" -Value `$teamId

# Channel IDs (KoreNet team ? EventBus + operations routing)
Set-KoreNetEnvVar -Name "TEAMS_OPS_CHANNEL_ID" -Value "$($helmChannels.ops)"
Set-KoreNetEnvVar -Name "TEAMS_GBCC_CHANNEL_ID" -Value "$($helmChannels.gbcc)"
Set-KoreNetEnvVar -Name "TEAMS_ERRORS_CHANNEL_ID" -Value "$($helmChannels.errors)"
Set-KoreNetEnvVar -Name "TEAMS_PAYMENTMIRROR_CHANNEL_ID" -Value "$($helmChannels.paymentMirror)"
Set-KoreNetEnvVar -Name "TEAMS_TREASURY_CHANNEL_ID" -Value "$($helmChannels.treasury)"
Set-KoreNetEnvVar -Name "TEAMS_COMPLIANCE_CHANNEL_ID" -Value "$($helmChannels.compliance)"
Set-KoreNetEnvVar -Name "TEAMS_BANK_ESCALATIONS_CHANNEL_ID" -Value "$($helmChannels.bankEscalations)"
Set-KoreNetEnvVar -Name "TEAMS_CHANNEL_FNB" -Value "$($helmChannels.fnb)"
Set-KoreNetEnvVar -Name "TEAMS_CHANNEL_CAPITEC" -Value "$($helmChannels.capitec)"
Set-KoreNetEnvVar -Name "TEAMS_CHANNEL_ABSA" -Value "$($helmChannels.absa)"
Set-KoreNetEnvVar -Name "TEAMS_CHANNEL_STANDARDBANK" -Value "$($helmChannels.standardbank)"
Set-KoreNetEnvVar -Name "TEAMS_CHANNEL_NEDBANK" -Value "$($helmChannels.nedbank)"
"@
    $setupText = Get-Content $setupScript -Raw
    $setupText = [regex]::Replace(
        $setupText,
        '(?ms)# Main Teams team ID.*?Set-KoreNetEnvVar -Name "TEAMS_CHANNEL_NEDBANK".*?\r?\n',
        ($envBlock + "`n")
    )
    if (-not $DryRun) {
        Set-Content -Path $setupScript -Value $setupText -Encoding utf8
        Write-Host "  [ok] $setupScript" -ForegroundColor Green
    }
}

# --- Key Vault ---
if ($PushKeyVault -and -not $DryRun) {
    if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
        throw 'Azure CLI (az) is required for -PushKeyVault'
    }
    Write-Host "`nPushing $($secretMap.Count) secrets to Key Vault $KeyVaultName..." -ForegroundColor Cyan
    foreach ($entry in $secretMap.GetEnumerator()) {
        if ($PSCmdlet.ShouldProcess($entry.Key, "Set Key Vault secret")) {
            az keyvault secret set --vault-name $KeyVaultName --name $entry.Key --value $entry.Value --output none 2>&1 | Out-Null
            if ($LASTEXITCODE -ne 0) {
                Write-Warning "Failed to set secret: $($entry.Key)"
            }
            else {
                Write-Host "  [kv] $($entry.Key)" -ForegroundColor DarkGreen
            }
        }
    }
    $mapSecretName = 'eventbus-teams-channel-map'
    az keyvault secret set --vault-name $KeyVaultName --name $mapSecretName --value $mapJson --output none 2>&1 | Out-Null
    Write-Host "  [kv] $mapSecretName (JSON map)" -ForegroundColor DarkGreen
}

# --- kubectl teams-secrets apply (create or replace) ---
if ($ApplyKubectl -and -not $DryRun) {
    if (-not (Get-Command kubectl -ErrorAction SilentlyContinue)) {
        throw 'kubectl is required for -ApplyKubectl'
    }
    $configFiles = @(
        (Join-Path $root 'deploy\k8s\configmaps\mcp-graph-config.yaml'),
        (Join-Path $root 'deploy\k8s\configmaps\teams-eventbus-channels.yaml'),
        (Join-Path $root 'deploy\k8s\configmaps\teams-eventbus-channels-korenet.yaml')
    )
    foreach ($file in $configFiles) {
        if (-not (Test-Path $file)) { continue }
        Write-Host "`nApplying $(Split-Path $file -Leaf)..." -ForegroundColor Cyan
        kubectl apply -f $file
        if ($LASTEXITCODE -ne 0) { throw "kubectl apply failed: $file" }
    }

    foreach ($ns in $KubectlNamespaces) {
        Write-Host "`nApplying K8s secret $KubectlSecretName in $ns..." -ForegroundColor Cyan
        $dataLines = foreach ($entry in $secretMap.GetEnumerator()) {
            $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes([string]$entry.Value))
            "  $($entry.Key): $b64"
        }
        $secretYaml = @"
apiVersion: v1
kind: Secret
metadata:
  name: $KubectlSecretName
  namespace: $ns
type: Opaque
data:
$($dataLines -join "`n")
"@
        $secretFile = Join-Path $env:TEMP "teams-secrets-$ns.yaml"
        Set-Content -Path $secretFile -Value $secretYaml -Encoding utf8
        kubectl apply -f $secretFile
        if ($LASTEXITCODE -ne 0) { throw "kubectl apply failed for teams-secrets in $ns" }
        Write-Host "  [ok] teams-secrets applied in $ns ($($secretMap.Count) keys)" -ForegroundColor Green
    }
}

Write-Host "`nSync complete." -ForegroundColor Cyan
