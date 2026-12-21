#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Provision LICK HMAC keys, mTLS certs, and JWT bearer tokens for all production fleet agents.

.PARAMETER AgentSlug
    Single agent slug; omit for all 30 production agents.

.PARAMETER SkipMtls
    Skip mTLS issuance (LICK + JWT only).

.EXAMPLE
    .\provision_agent_identity.ps1 -AgentSlug sentinel
    .\provision_agent_identity.ps1
#>
[CmdletBinding()]
param(
    [string]$AgentSlug = "",
    [switch]$SkipMtls,
    [switch]$DryRun,
    [string]$VaultName = "korenet-kv",
    [string]$JwtSecretName = "jwt-secret"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$RegistryYaml = Join-Path $RepoRoot "infra\agent-registry\agents.yaml"
$IssueMtls = Join-Path $PSScriptRoot "issue_agent_mtls_cert.ps1"
$GenJwt = Join-Path $RepoRoot "generate_superadmin_jwt_token.py"

if (-not (Test-Path $RegistryYaml)) { throw "Missing registry: $RegistryYaml" }

# Parse YAML minimally via python (PyYAML already used by generate_agent_registry.py)
$agentsJson = python -c @"
import json, yaml, sys
from pathlib import Path
data = yaml.safe_load(Path(r'$RegistryYaml').read_text(encoding='utf-8'))
agents = [a for a in data.get('agents', []) if a.get('tier') == 'production']
slug = '$AgentSlug'.strip()
if slug:
    agents = [a for a in agents if a['slug'] == slug]
print(json.dumps(agents))
"@
$agents = $agentsJson | ConvertFrom-Json
if (-not $agents -or $agents.Count -eq 0) { throw "No production agents matched" }

Write-Host "`n==> Provisioning identity for $($agents.Count) agent(s)" -ForegroundColor Cyan

$jwtSecret = $null
if (Get-Command az -ErrorAction SilentlyContinue) {
    $jwtSecret = az keyvault secret show --vault-name $VaultName --name $JwtSecretName --query value -o tsv 2>$null
}

foreach ($agent in $agents) {
    $slug = $agent.slug
    $lickRef = $agent.credentials.lickHmacKeyRef
    Write-Host "`n?? $slug" -ForegroundColor Magenta

    if ($DryRun) {
        Write-Host "  [dry-run] LICK: $lickRef" -ForegroundColor Yellow
        continue
    }

    # LICK HMAC key
    if (Get-Command az -ErrorAction SilentlyContinue) {
        $existing = az keyvault secret show --vault-name $VaultName --name $lickRef --query value -o tsv 2>$null
        if (-not $existing) {
            $bytes = New-Object byte[] 64
            [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
            $lickValue = [Convert]::ToBase64String($bytes)
            az keyvault secret set --vault-name $VaultName --name $lickRef --value $lickValue -o none | Out-Null
            Write-Host "  [ok] LICK key created: $lickRef" -ForegroundColor Green
        } else {
            Write-Host "  [ok] LICK key exists: $lickRef" -ForegroundColor Gray
        }
    }

    # JWT bearer (agent-scoped)
    $jwtRef = "agents/$slug/jwt-bearer-token"
    if ($jwtSecret -and (Test-Path $GenJwt)) {
        $env:KORENET_JWT_SECRET = $jwtSecret
        $token = python -c @"
import sys
sys.path.insert(0, r'$RepoRoot')
from generate_superadmin_jwt_token import generate_agent_jwt_token
print(generate_agent_jwt_token(agent_slug='$slug', bot_id='$($agent.botId)', display_name='$($agent.displayName -replace "'","''")'))
"@ 2>$null
        if ($token) {
            az keyvault secret set --vault-name $VaultName --name $jwtRef --value $token.Trim() -o none | Out-Null
            Write-Host "  [ok] JWT bearer stored: $jwtRef" -ForegroundColor Green
        }
    }

    # mTLS
    if (-not $SkipMtls -and (Test-Path $IssueMtls)) {
        & $IssueMtls -AgentSlug $slug
    }

    if ($agent.gtCode) {
        Write-Host "  [ok] GT training cert: $($agent.gtCode)" -ForegroundColor Gray
    }
}

Write-Host "`n==> Identity provisioning complete" -ForegroundColor Cyan
