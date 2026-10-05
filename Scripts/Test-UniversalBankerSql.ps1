[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$server = '(localdb)\MSSQLLocalDB'
$database = 'KoreNetUniversalBankerMigrationTest'
$root = Split-Path $PSScriptRoot -Parent
$migration = Join-Path $root 'UniversalOnboarding.Module/sql/050_universal_banker.sql'
$rollback = Join-Path $root 'UniversalOnboarding.Module/sql/rollback/050_universal_banker.sql'
$checks = Join-Path $root 'UniversalOnboarding.Module/sql/tests/050_universal_banker.sql'
$created = $false

function Invoke-TestSql {
    param([string[]]$SqlArguments)
    & sqlcmd -S $server -E -b @SqlArguments
    if ($LASTEXITCODE -ne 0) { throw "SQL Server test command failed with exit code $LASTEXITCODE." }
}

try {
    Invoke-TestSql -SqlArguments @('-d', 'master', '-Q', "IF DB_ID(N'$database') IS NOT NULL THROW 51200, 'Test database already exists; refusing to reuse it.', 1; CREATE DATABASE [$database];")
    $created = $true
    Invoke-TestSql -SqlArguments @('-d', $database, '-Q', 'CREATE SCHEMA onboarding;')
    Invoke-TestSql -SqlArguments @('-d', $database, '-i', $migration)
    Invoke-TestSql -SqlArguments @('-d', $database, '-i', $migration)
    Invoke-TestSql -SqlArguments @('-d', $database, '-i', $checks)
    $rejection = & sqlcmd -S $server -E -b -d $database -i $rollback 2>&1 | Out-String
    if ($LASTEXITCODE -eq 0 -or $rejection -notmatch '51002') {
        throw 'Rollback did not reject populated banker records with the expected error.'
    }
    Invoke-TestSql -SqlArguments @('-d', $database, '-Q', 'IF (SELECT COUNT(*) FROM onboarding.banker_credentials) <> 1 THROW 51201, ''Rollback lost certification evidence.'', 1; DELETE FROM onboarding.banker_credentials; DELETE FROM onboarding.banker_missions;')
    Invoke-TestSql -SqlArguments @('-d', $database, '-i', $rollback)
    Invoke-TestSql -SqlArguments @('-d', $database, '-i', $rollback)
    Invoke-TestSql -SqlArguments @('-d', $database, '-Q', 'IF EXISTS (SELECT 1 FROM sys.tables WHERE schema_id = SCHEMA_ID(N''onboarding'')) THROW 51202, ''Rollback left banker tables behind.'', 1;')
    [ordered]@{
        eventType = 'banker.sql.validation'
        correlationId = [guid]::NewGuid().ToString()
        timestampUtc = [DateTime]::UtcNow.ToString('o')
        status = 'PASS'
        server = $server
        database = $database
        migration = '050'
        checks = @('apply', 'rerun', 'constraints', 'tenant-foreign-key', 'rowversion', 'rollback-preserves-data', 'empty-rollback', 'rollback-rerun')
    } | ConvertTo-Json -Depth 3
}
finally {
    if ($created) {
        Invoke-TestSql -SqlArguments @('-d', 'master', '-Q', "ALTER DATABASE [$database] SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE [$database];")
    }
}