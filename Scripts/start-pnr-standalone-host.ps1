#!/usr/bin/env pwsh
# Starts KoreOps.PNR.StandaloneHost for emergency payroll when full KoreNet.API cannot build.
param(
    [string]$Port = "5050",
    [switch]$ArmGoLive
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$env:PNR_GO_LIVE_ARMED = if ($ArmGoLive) { "true" } else { "false" }
if (-not $env:SENTINEL_BEARER) {
    $env:SENTINEL_BEARER = az keyvault secret show --vault-name koreconfigsa --name SENTINEL-BEARER --query value -o tsv
}

$project = Join-Path (Split-Path $PSScriptRoot -Parent) "KoreOps.PNR.StandaloneHost\KoreOps.PNR.StandaloneHost.csproj"
Write-Host "Starting PNR standalone host on http://localhost:$Port ..." -ForegroundColor Cyan
dotnet run --project $project --urls "http://localhost:$Port" --no-launch-profile
