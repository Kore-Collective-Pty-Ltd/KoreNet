# Load PNR ops auth env vars for sovereign-liquidity deploy (phase 5/8 live arm + verify).
# Sources (in order): existing process env, repo .env, scripts/.env.phase9, Azure Key Vault.
# Does not echo secret values.

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..\..")).Path

function Set-PnrVar {
    param([string]$Name, [string]$Value)
    if ([string]::IsNullOrWhiteSpace($Value)) { return $false }
    Set-Item -Path "Env:$Name" -Value $Value
    return $true
}

function Import-DotEnvFile {
    param([string]$Path)
    if (-not (Test-Path $Path)) { return }
    Get-Content $Path | ForEach-Object {
        $line = $_.Trim()
        if ($line -eq "" -or $line.StartsWith("#")) { return }
        $idx = $line.IndexOf("=")
        if ($idx -lt 1) { return }
        $name = $line.Substring(0, $idx).Trim()
        $value = $line.Substring($idx + 1).Trim().Trim('"').Trim("'")
        if ($value) { Set-Item -Path "Env:$name" -Value $value -ErrorAction SilentlyContinue }
    }
}

function Get-KvSecretFromVault {
    param([string]$VaultName, [string[]]$Names)
    if (-not (Get-Command az -ErrorAction SilentlyContinue)) { return $null }
    foreach ($n in $Names) {
        $v = az keyvault secret show --vault-name $VaultName --name $n --query value -o tsv 2>$null
        if ($LASTEXITCODE -eq 0 -and $v) { return $v }
    }
    return $null
}

function Get-KvSecret {
    param([string[]]$Names, [string[]]$Vaults = @("koreconfigsa", "korenet-kv"))
    foreach ($vault in $Vaults) {
        $v = Get-KvSecretFromVault -VaultName $vault -Names $Names
        if ($v) { return $v }
    }
    return $null
}

Import-DotEnvFile -Path (Join-Path $RepoRoot ".env")
Import-DotEnvFile -Path (Join-Path $PSScriptRoot ".env.phase9")

# Canonical bearer used by KoreOps.PNR.Module PnrSentinelAuthAttribute
if (-not $env:SENTINEL_BEARER) {
    $sb = Get-KvSecret @("SENTINEL-BEARER", "SENTINEL_BEARER")
    Set-PnrVar -Name "SENTINEL_BEARER" -Value $sb | Out-Null
}

# Operator aliases / runbook-executor wiring
if (-not $env:PNR_BEARER_TOKEN -and $env:SENTINEL_BEARER) {
    Set-PnrVar -Name "PNR_BEARER_TOKEN" -Value $env:SENTINEL_BEARER | Out-Null
}
if (-not $env:PNR_BEARER_TOKEN) {
    $pnr = Get-KvSecret @("PNR-BEARER-TOKEN", "PNR_BEARER_TOKEN", "pnr-bearer-token")
    Set-PnrVar -Name "PNR_BEARER_TOKEN" -Value $pnr | Out-Null
    if ($pnr -and -not $env:SENTINEL_BEARER) {
        Set-PnrVar -Name "SENTINEL_BEARER" -Value $pnr | Out-Null
    }
}

# mcp-runbook-executor uses PNR_PREFLIGHT_TOKEN from k8s pnr-ops-auth/JWT_BEARER
if (-not $env:PNR_PREFLIGHT_TOKEN) {
    if ($env:PNR_BEARER_TOKEN) {
        Set-PnrVar -Name "PNR_PREFLIGHT_TOKEN" -Value $env:PNR_BEARER_TOKEN | Out-Null
    } else {
        $pref = Get-KvSecret @("PNR-PREFLIGHT-TOKEN", "JWT-BEARER", "CRM-API-KEY")
        Set-PnrVar -Name "PNR_PREFLIGHT_TOKEN" -Value $pref | Out-Null
    }
}

# X-API-Key fallback accepted by PnrSentinelAuthAttribute
if (-not $env:CRM_API_KEY) {
    $crm = Get-KvSecret @("CRM-API-KEY", "CRM_API_KEY")
    Set-PnrVar -Name "CRM_API_KEY" -Value $crm | Out-Null
}

if (-not $env:PNR_PREFLIGHT_URL) {
    Set-PnrVar -Name "PNR_PREFLIGHT_URL" -Value "https://pnr.korenet.cloud" | Out-Null
}

$status = [ordered]@{
    SENTINEL_BEARER = [bool]$env:SENTINEL_BEARER
    PNR_BEARER_TOKEN = [bool]$env:PNR_BEARER_TOKEN
    PNR_PREFLIGHT_TOKEN = [bool]$env:PNR_PREFLIGHT_TOKEN
    CRM_API_KEY = [bool]$env:CRM_API_KEY
    PNR_PREFLIGHT_URL = $env:PNR_PREFLIGHT_URL
}
$status | ConvertTo-Json -Compress
