[CmdletBinding()]
param(
    [string]$ConnectionString,
    [string]$MigrationPath,
    [string]$ExpectedDatabase,
    [switch]$DryRun,
    [string]$PythonExecutable = 'python'
)

$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($MigrationPath) -or [string]::IsNullOrWhiteSpace($ExpectedDatabase)) {
    throw 'Specify -MigrationPath and -ExpectedDatabase; use -DryRun for parse-only validation.'
}
$directory = Get-Item -LiteralPath $MigrationPath
if (-not $directory.PSIsContainer) { throw 'MigrationPath must be a directory.' }

$unsupported = @(Get-ChildItem -LiteralPath $directory.FullName -Recurse -File -Force | Where-Object {
    $_.Extension -in @('.bat', '.cmd', '.ps1', '.py', '.sh') -or
    ($_.Extension -eq '.sql' -and $_.DirectoryName -ne $directory.FullName)
})
if ($unsupported.Count) {
    throw 'Mixed or nested script bundles require an explicit execution plan. No files were executed or removed.'
}

$parameters = @{
    MigrationPath = $directory.FullName
    ExpectedDatabase = $ExpectedDatabase
    DryRun = $DryRun
    PythonExecutable = $PythonExecutable
}
if ($PSBoundParameters.ContainsKey('ConnectionString')) { $parameters.ConnectionString = $ConnectionString }
if ($PSBoundParameters.ContainsKey('Verbose')) { $parameters.Verbose = $PSBoundParameters['Verbose'] }
& (Join-Path $PSScriptRoot 'infra/sql/migrate.ps1') @parameters
exit $LASTEXITCODE
