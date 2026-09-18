# Load Phase 9 platform wiring + PNR ops auth for sovereign-liquidity-production-deploy-v1.
# Sources (in order): existing process env, repo .env, scripts/.env.phase9, Azure Key Vault.
# Does not echo secret values.

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..\..")).Path
$EnvFile = Join-Path $RepoRoot ".env"
$Phase9EnvFile = Join-Path $PSScriptRoot ".env.phase9"

function Set-Phase9Var {
    param([string]$Name, [string]$Value)
    if ([string]::IsNullOrWhiteSpace($Value)) { return $false }
    Set-Item -Path "Env:$Name" -Value $Value
    return $true
}

function Import-DotEnv {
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

Import-DotEnv -Path $EnvFile
Import-DotEnv -Path $Phase9EnvFile

if (-not $env:SERVICE_BUS_CONNECTION_STRING) {
    $sb = Get-KvSecret @(
        "ServiceBus-ConnectionString",
        "SERVICEBUS-CONNECTION-STRING",
        "SERVICE-BUS-CONNECTION-STRING"
    )
    Set-Phase9Var -Name "SERVICE_BUS_CONNECTION_STRING" -Value $sb | Out-Null
}
if (-not $env:SERVICEBUS_CONNECTION_STRING -and $env:SERVICE_BUS_CONNECTION_STRING) {
    Set-Phase9Var -Name "SERVICEBUS_CONNECTION_STRING" -Value $env:SERVICE_BUS_CONNECTION_STRING | Out-Null
}

if (-not $env:KORENET_EVENTHUB_CONNECTION_STRING) {
    $eh = Get-KvSecret @(
        "EVENTHUB-CONNECTION-STRING",
        "KORENET-EVENTHUB-CONNECTION-STRING",
        "KORENET-EVENT-HUB-CONNECTION-STRING"
    )
    Set-Phase9Var -Name "KORENET_EVENTHUB_CONNECTION_STRING" -Value $eh | Out-Null
}

if (-not $env:TEAMS_WEBHOOK_URL) {
    $wh = Get-KvSecret @("teams-webhook-url", "TEAMS-WEBHOOK-URL", "MSTEAMS-OPS-WEBHOOK")
    Set-Phase9Var -Name "TEAMS_WEBHOOK_URL" -Value $wh | Out-Null
}

if (-not $env:KORENET_API_BASE) {
    $base = if ($env:KORENET_API_URL) { $env:KORENET_API_URL } else { "https://api.korenet.cloud" }
    Set-Phase9Var -Name "KORENET_API_BASE" -Value $base | Out-Null
}

if (-not $env:KORENET_EVENTHUB_NAME) {
    Set-Phase9Var -Name "KORENET_EVENTHUB_NAME" -Value "korenet-infrastructure-errors" | Out-Null
}

# PNR ops auth (phase 5 live arm + phase 8 verify) \x97 same session, no secret echo
$pnrLoader = Join-Path $PSScriptRoot "load_pnr_env.ps1"
if (Test-Path $pnrLoader) {
    & $pnrLoader | Out-Null
}

$status = [ordered]@{
    SERVICE_BUS_CONNECTION_STRING = [bool]$env:SERVICE_BUS_CONNECTION_STRING
    KORENET_EVENTHUB_CONNECTION_STRING = [bool]$env:KORENET_EVENTHUB_CONNECTION_STRING
    TEAMS_WEBHOOK_URL = [bool]$env:TEAMS_WEBHOOK_URL
    KORENET_API_BASE = $env:KORENET_API_BASE
    KORENET_EVENTHUB_NAME = $env:KORENET_EVENTHUB_NAME
    SENTINEL_BEARER = [bool]$env:SENTINEL_BEARER
    PNR_BEARER_TOKEN = [bool]$env:PNR_BEARER_TOKEN
    PNR_PREFLIGHT_URL = $env:PNR_PREFLIGHT_URL
}
$status | ConvertTo-Json -Compress
