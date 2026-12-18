<#
.SYNOPSIS
  Provision the KoreNet agent/mesh/bus auth environment for VS Code + local
  KoreNet runtime: bearer token, LICK signing key, Sentinel bearer + LICK, and
  the mTLS client certificate — all resolved from Azure Key Vault (never
  hardcoded, never printed).

.DESCRIPTION
  Sets USER-scope environment variables (persist across VS Code restarts) AND
  the current process, so:
    * .vscode/mcp.json headers  ${env:KORENET_MCP_JWT} / ${env:SENTINEL_BEARER_TOKEN}
      resolve for every HTTP MCP server (bearer on every agent<->mesh call).
    * stdio MCP servers inherit KORE_LICK_HMAC_KEY / SENTINEL_* to LICK-sign
      their own outbound calls to buses/backends.
    * mTLS client cert/key are written to .certs/mtls and pointed at by
      KORENET_MTLS_CERT_FILE / KORENET_MTLS_KEY_FILE for comms that support it.

  Secret VALUES are never echoed. Re-run after a Key Vault rotation. Relaunch
  VS Code after running so the MCP client picks up the new environment.

.PARAMETER VaultName
  Key Vault name (default koreconfigsa).

.PARAMETER Persist
  Also setx USER-scope (default $true). Use -Persist:$false for process-only.
#>
[CmdletBinding()]
param(
    [string]$VaultName = 'koreconfigsa',
    [bool]$Persist = $true
)

$ErrorActionPreference = 'Stop'
$az = Get-Command az.cmd -ErrorAction SilentlyContinue
if (-not $az) { $az = Get-Command az -ErrorAction SilentlyContinue }
if (-not $az) { Write-Error 'Azure CLI (az) not found on PATH.'; exit 1 }

$acct = & $az.Source account show --query id -o tsv --only-show-errors 2>$null
if ([string]::IsNullOrWhiteSpace($acct)) { Write-Error 'Not logged in to Azure (az login).'; exit 1 }

function Get-Secret([string[]]$Candidates) {
    foreach ($name in $Candidates) {
        $v = & $az.Source keyvault secret show --vault-name $VaultName --name $name --query value -o tsv --only-show-errors 2>$null
        if (-not [string]::IsNullOrWhiteSpace($v)) { return [pscustomobject]@{ Name = $name; Value = $v } }
    }
    return $null
}

function Set-Env([string]$Name, [string]$Value, [string]$Source) {
    if ([string]::IsNullOrWhiteSpace($Value)) { Write-Host "  SKIP  $Name (not resolved)"; return }
    [Environment]::SetEnvironmentVariable($Name, $Value, 'Process')
    if ($Persist) { [Environment]::SetEnvironmentVariable($Name, $Value, 'User') }
    Write-Host "  SET   $Name  <- $Source  (len=$($Value.Length))"
}

  function Clear-Env([string]$Name) {
    [Environment]::SetEnvironmentVariable($Name, $null, 'Process')
    if ($Persist) { [Environment]::SetEnvironmentVariable($Name, $null, 'User') }
    Write-Host "  CLEAR $Name  (invalid or incomplete source material)"
  }

Write-Host "Resolving KoreNet auth env from Key Vault '$VaultName' (values never printed)..."

# --- bearer (fleet/hub JWT) ---
# These vars are consumed as Bearer tokens, so they must hold a real JWT, not a
# signing secret. Prefer the pre-minted fleet superadmin JWT; jwt-secret-key /
# JWT-SECRET-KEY are raw HS256 signing keys and produce 403s when used directly.
$jwt = Get-Secret @('fleet-korenet-fleet-jwt-superadmin', 'JWT-API-KEY', 'jwt-secret-key')
if ($jwt) {
    $isJwt = ($jwt.Value.Trim().Split('.').Count -eq 3)
    if (-not $isJwt) {
        Write-Host "  SKIP  bearer envs - $($jwt.Name) is a signing secret, not a JWT (would 403). Mint or store a fleet JWT instead."
    } else {
        foreach ($n in 'KORENET_MCP_JWT', 'KORENET_BEARER_TOKEN', 'KORENET_API_TOKEN') { Set-Env $n $jwt.Value "kv:$VaultName/$($jwt.Name)" }
    }
}

# --- HS256 fleet signing secret (for clients that mint their own fleet JWT) ---
$jwtSecret = Get-Secret @('KORENET-JWT-SECRET', 'JWT-SECRET-KEY')
if ($jwtSecret) { Set-Env 'KORENET_JWT_SECRET' $jwtSecret.Value "kv:$VaultName/$($jwtSecret.Name)" }

# --- LICK HMAC signing key (fleet default) ---
$lick = Get-Secret @('KORE-LICK-HMAC-KEY', 'UNIVERSAL-LICK-HMAC-KEY', 'LICK-HMAC-KEY', 'LICK-KEY-DEFAULT')
if ($lick) {
    foreach ($n in 'KORE_LICK_HMAC_KEY', 'KORENET_LICK_KEY', 'KORENET_LICK_HMAC_KEY', 'LICK_HMAC_KEY') { Set-Env $n $lick.Value "kv:$VaultName/$($lick.Name)" }
}

# --- Sentinel agent bearer + LICK ---
$sb = Get-Secret @('SENTINEL-BEARER', 'fleet-sentinel-jwt-superadmin')
if ($sb) { foreach ($n in 'SENTINEL_BEARER_TOKEN', 'KORENET_SENTINEL_BEARER_TOKEN') { Set-Env $n $sb.Value "kv:$VaultName/$($sb.Name)" } }
$sl = Get-Secret @('fleet-sentinel-lick-hmac-key')
if ($sl) { Set-Env 'SENTINEL_LICK_HMAC_KEY' $sl.Value "kv:$VaultName/$($sl.Name)" }

# --- Teams/Graph delivery for graph-mcp (msgraph.postTeamsMessage) ---
$gt = Get-Secret @('MicrosoftGraph-TenantId', 'teams-tenant-id', 'AZURE-TENANT-ID')
if ($gt) { Set-Env 'GRAPH_TENANT_ID' $gt.Value "kv:$VaultName/$($gt.Name)" }
$gc = Get-Secret @('MicrosoftGraph-ClientId', 'teams-client-id')
if ($gc) { Set-Env 'GRAPH_CLIENT_ID' $gc.Value "kv:$VaultName/$($gc.Name)" }
$gs = Get-Secret @('MicrosoftGraph-ClientSecret', 'teams-client-secret')
if ($gs) { Set-Env 'GRAPH_CLIENT_SECRET' $gs.Value "kv:$VaultName/$($gs.Name)" }
$tid = Get-Secret @('teams-team-id', 'team-id')
if ($tid) { Set-Env 'TEAMS_TEAM_ID' $tid.Value "kv:$VaultName/$($tid.Name)" }
$cid = Get-Secret @('teams-channel-korenet-ops', 'teams-ops-channel-id', 'ops-channel-id')
if ($cid) { Set-Env 'TEAMS_CHANNEL_ID' $cid.Value "kv:$VaultName/$($cid.Name)" }
$wh = Get-Secret @('teams-webhook-url')
if ($wh) { Set-Env 'TEAMS_WEBHOOK_URL' $wh.Value "kv:$VaultName/$($wh.Name)" }

# --- M365 agent-plugin auth key (gates /api/v1/fleet/* for MCP/agent callers) ---
# Not stored in Key Vault; the canonical source is the cluster secret
# korenet-agent-auth-key. kubectl access is best-effort — skipped silently if
# the cluster is unreachable.
$agentKey = $null
$kubectlCandidates = @((Get-Command kubectl -ErrorAction SilentlyContinue).Source,
                       'C:\Program Files\Docker\Docker\resources\bin\kubectl.exe')
foreach ($k in ($kubectlCandidates | Where-Object { $_ } | Select-Object -Unique)) {
    try {
        $b64 = (& $k get secret korenet-agent-auth-key -n default -o jsonpath='{.data.KORENET_AGENT_AUTH_KEY}' 2>$null)
        if ($b64) { $agentKey = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b64)); break }
    } catch { }
}
if ($agentKey) { Set-Env 'KORENET_AGENT_AUTH_KEY' $agentKey 'kubectl:korenet-agent-auth-key' }
else { Write-Host '  SKIP  KORENET_AGENT_AUTH_KEY (cluster secret korenet-agent-auth-key unreachable)' }

# --- mTLS client cert/key (delivered with comms where supported) ---
$certDir = Join-Path $PSScriptRoot '..\..\.certs\mtls'
$certDir = [System.IO.Path]::GetFullPath($certDir)
if (-not (Test-Path $certDir)) { New-Item -ItemType Directory -Path $certDir -Force | Out-Null }
$mc = Get-Secret @('fleet-sentinel-mtls-cert')
$mk = Get-Secret @('fleet-sentinel-mtls-key')
if ($mc -and $mk -and
  $mc.Value -match '-----BEGIN CERTIFICATE-----' -and
  $mc.Value -match '-----END CERTIFICATE-----' -and
  $mk.Value -match '-----BEGIN (?:RSA |EC )?PRIVATE KEY-----' -and
  $mk.Value -match '-----END (?:RSA |EC )?PRIVATE KEY-----') {
    $certFile = Join-Path $certDir 'sentinel-mtls-cert.pem'
    Set-Content -Path $certFile -Value $mc.Value -Encoding ascii -NoNewline
    Set-Env 'KORENET_MTLS_CERT_FILE' $certFile "kv:$VaultName/fleet-sentinel-mtls-cert"
    $keyFile = Join-Path $certDir 'sentinel-mtls-key.pem'
    Set-Content -Path $keyFile -Value $mk.Value -Encoding ascii -NoNewline
    Set-Env 'KORENET_MTLS_KEY_FILE' $keyFile "kv:$VaultName/fleet-sentinel-mtls-key"
}
else {
  Remove-Item (Join-Path $certDir 'sentinel-mtls-cert.pem') -Force -ErrorAction SilentlyContinue
  Remove-Item (Join-Path $certDir 'sentinel-mtls-key.pem') -Force -ErrorAction SilentlyContinue
  Clear-Env 'KORENET_MTLS_CERT_FILE'
  Clear-Env 'KORENET_MTLS_KEY_FILE'
  Write-Host '  SKIP  mTLS client identity (fleet-sentinel certificate/key are absent or incomplete)'
}

# --- KoreNet API base URLs (not secrets; ensure they are always set) ---
foreach ($n in 'KORENET_API_BASE_URL', 'KORENET_API_URL', 'KORENET_API_BASE') {
    if (-not [Environment]::GetEnvironmentVariable($n, 'User')) {
        Set-Env $n 'https://api.korenet.cloud' 'default'
    }
}
if (-not [Environment]::GetEnvironmentVariable('BENJII_MEMORY_URL', 'User')) {
    Set-Env 'BENJII_MEMORY_URL' 'https://benjii-prime.korenet.cloud' 'default'
}
$primeLick = Get-Secret @('BENJII-PRIME-LICK-HMAC-KEY')
if ($primeLick) { Set-Env 'BENJII_PRIME_LICK_HMAC_KEY' $primeLick.Value "kv:$VaultName/$($primeLick.Name)" }

Write-Host ''
Write-Host 'Done. Relaunch VS Code so the MCP client inherits the new environment.'
Write-Host 'The bearer + LICK + Sentinel bearer + mTLS env are now set for VS Code and the local KoreNet runtime.'
