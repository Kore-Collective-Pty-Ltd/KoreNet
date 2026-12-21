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
$previousDsn = $env:KORENET_SQL_CONNECTION_STRING
try {
    if ($PSBoundParameters.ContainsKey('ConnectionString')) {
        $env:KORENET_SQL_CONNECTION_STRING = $ConnectionString
    }
    & $PythonExecutable @arguments
    $result = $LASTEXITCODE
}
finally {
    $env:KORENET_SQL_CONNECTION_STRING = $previousDsn
}
exit $result