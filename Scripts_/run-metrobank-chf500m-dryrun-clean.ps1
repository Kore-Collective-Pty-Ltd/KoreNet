[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$wrapperPath = Join-Path $scriptDir "invoke-metrobank-chf500m-runbook.ps1"
$confirmationPhrase = "CONFIRM RUNBOOK EXECUTION: RB-METROBANK-CHF500M-KIP-POSTCOMPLETE-GFO777"

if (-not (Test-Path -LiteralPath $wrapperPath)) {
    throw "Missing MetroBank wrapper script: $wrapperPath"
}

Write-Host "Launching MetroBank dry-run in a clean child PowerShell process..." -ForegroundColor Cyan
Write-Host "Wrapper: $wrapperPath"

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $wrapperPath -ConfirmationPhrase $confirmationPhrase
exit $LASTEXITCODE