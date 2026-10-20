#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Load KORENET_CRM_PG_CONNECTION_STRING from korenet-secrets and persist it.

.DESCRIPTION
  Writes repo .env (gitignored) and sets the User-level environment variable
  KORENET_CRM_PG_CONNECTION_STRING for new shells/IDE sessions.

.EXAMPLE
  .\Scripts\set_crm_pg_connection_string.ps1
#>

# RETIRED (PostgreSQL): pre-consolidation ops tool. KoreNetProd (Azure SQL) is authoritative.
throw "RETIRED: PostgreSQL-era tool - provenance only, cannot run."
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)

function Get-CrmConnectionString {
    foreach ($ns in @("default", "korenet")) {
        $json = kubectl get secret korenet-secrets -n $ns -o json 2>$null
        if (-not $json) { continue }
        $data = ($json | ConvertFrom-Json).data
        $keys = @(
            "KORENET_CRM_PG_CONNECTION_STRING",
            "KORENET_PG_CONNECTION_STRING",
            "POSTGRES_CONNECTION_STRING",
            "ConnectionStrings__FabricDb"
        )
        foreach ($key in $keys) {
            if (-not $data.$key) { continue }
            $raw = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($data.$key)).Trim()
            if ($raw -match '^(postgresql|postgres)://') {
                $uri = ($raw -split ';')[0] -replace '/[^/]*$', '/korenet_crm'
                return $uri
            }
            $parts = @()
            $replaced = $false
            foreach ($part in ($raw -split ';')) {
                if ($part -match '^(?i)(database|dbname)=') {
                    $parts += 'Database=korenet_crm'
                    $replaced = $true
                } elseif ($part.Trim()) {
                    $parts += $part.Trim()
                }
            }
            if (-not $replaced) { $parts += 'Database=korenet_crm' }
            return ($parts -join ';')
        }
    }
    throw "Could not load CRM Postgres connection string from korenet-secrets"
}

$conn = Get-CrmConnectionString
$envPath = Join-Path $RepoRoot ".env"
"KORENET_CRM_PG_CONNECTION_STRING=$conn" | Set-Content -Path $envPath -Encoding utf8 -NoNewline
Add-Content -Path $envPath -Value "" -Encoding utf8

[Environment]::SetEnvironmentVariable("KORENET_CRM_PG_CONNECTION_STRING", $conn, "User")
$env:KORENET_CRM_PG_CONNECTION_STRING = $conn

Write-Host "KORENET_CRM_PG_CONNECTION_STRING set (User env + $envPath)"
Write-Host "Database: korenet_crm on Azure Postgres"
