[CmdletBinding()]
param()

# Validates the Universal Banker migration (050) on a disposable Azure SQL
# (Basic) database: apply, rerun, constraint checks, rollback guard, rollback.
# Entra token auth only (az login locally, Workload Identity in-cluster).
#
#   KORENET_SQL_TEST_SERVER   optional Azure SQL FQDN (default: korenet-sql-san-prod)

$ErrorActionPreference = 'Stop'
$database = 'KoreNetUniversalBankerTest_' + [guid]::NewGuid().ToString('N').Substring(0, 12)
$root = Split-Path $PSScriptRoot -Parent
$helper = Join-Path $PSScriptRoot 'azure_sql_test_db.py'
$migration = Join-Path $root 'UniversalOnboarding.Module/sql/050_universal_banker.sql'
$rollback = Join-Path $root 'UniversalOnboarding.Module/sql/rollback/050_universal_banker.sql'
$checks = Join-Path $root 'UniversalOnboarding.Module/sql/tests/050_universal_banker.sql'
$created = $false

function Invoke-TestSql {
    param([string[]]$HelperArguments)
    $out = & python $helper @HelperArguments --database $database
    if ($LASTEXITCODE -ne 0) { throw "Azure SQL test command failed with exit code $LASTEXITCODE." }
    $out
}

try {
    $connection = (Invoke-TestSql -HelperArguments @('create') | Select-Object -Last 1).Trim()
    $created = $true
    Invoke-TestSql -HelperArguments @('query', '--query', 'CREATE SCHEMA onboarding;') | Out-Null
    Invoke-TestSql -HelperArguments @('exec', '--file', $migration) | Out-Null
    Invoke-TestSql -HelperArguments @('exec', '--file', $migration) | Out-Null
    Invoke-TestSql -HelperArguments @('exec', '--file', $checks) | Out-Null
    # Rollback must refuse while banker records exist (error 51002).
    Invoke-TestSql -HelperArguments @('exec', '--file', $rollback, '--expect-fail-code', '51002') | Out-Null
    Invoke-TestSql -HelperArguments @('query', '--query', 'IF (SELECT COUNT(*) FROM onboarding.banker_credentials) <> 1 THROW 51201, ''Rollback lost certification evidence.'', 1; DELETE FROM onboarding.banker_credentials; DELETE FROM onboarding.banker_missions;') | Out-Null
    Invoke-TestSql -HelperArguments @('exec', '--file', $rollback) | Out-Null
    Invoke-TestSql -HelperArguments @('exec', '--file', $rollback) | Out-Null
    Invoke-TestSql -HelperArguments @('query', '--query', 'IF EXISTS (SELECT 1 FROM sys.tables WHERE schema_id = SCHEMA_ID(N''onboarding'')) THROW 51202, ''Rollback left banker tables behind.'', 1;') | Out-Null
    [ordered]@{
        eventType     = 'banker.sql.validation'
        correlationId = [guid]::NewGuid().ToString()
        timestampUtc  = [DateTime]::UtcNow.ToString('o')
        status        = 'PASS'
        server        = ($connection -replace '.*Server=tcp:([^,;]+).*', '$1')
        database      = $database
        edition       = 'Basic'
        auth          = 'entra-token'
        migration     = '050'
        checks        = @('apply', 'rerun', 'constraints', 'tenant-foreign-key', 'rowversion', 'rollback-preserves-data', 'empty-rollback', 'rollback-rerun')
    } | ConvertTo-Json -Depth 3
}
finally {
    if ($created) {
        & python $helper drop --database $database
        if ($LASTEXITCODE -ne 0) { Write-Warning "Disposable database $database was not dropped; remove it manually." }
    }
}
