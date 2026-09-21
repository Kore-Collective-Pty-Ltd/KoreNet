[CmdletBinding()]
param(
    [string]$ConnectionString,
    [Parameter(Mandatory=$true)]
    [string]$MigrationPath,
    [Parameter(Mandatory=$true)]
    [string]$ExpectedDatabase,
    [switch]$DryRun,
    [string]$PythonExecutable = 'python'
)

$ErrorActionPreference = 'Stop'
$arguments = @((Join-Path $PSScriptRoot 'migrate.py'), '--migration-path', $MigrationPath,
               '--expected-database', $ExpectedDatabase)
if ($DryRun) { $arguments += '--dry-run' }
if ($PSBoundParameters.ContainsKey('Verbose')) { $arguments += '--verbose' }
$previousDsn = $env:KORENET_PG_MIGRATION_DSN
try {
    if ($PSBoundParameters.ContainsKey('ConnectionString')) {
        $env:KORENET_PG_MIGRATION_DSN = $ConnectionString
    }
    & $PythonExecutable @arguments
    $result = $LASTEXITCODE
}
finally {
    $env:KORENET_PG_MIGRATION_DSN = $previousDsn
}
exit $result