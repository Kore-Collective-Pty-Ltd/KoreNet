param([Parameter(Mandatory = $true)][string]$ParserAssembly, [string]$SqlText)
$ErrorActionPreference = 'Stop'
Add-Type -Path $ParserAssembly
$parser = [Microsoft.SqlServer.TransactSql.ScriptDom.TSql160Parser]::new($true)
$lane = Split-Path $PSScriptRoot -Parent
$source = if ($SqlText) { $SqlText } else { [System.IO.File]::ReadAllText((Join-Path $lane 'migrations/001_sqlserver.sql')) }
$reader = [System.IO.StringReader]::new($source)
$parseErrors = $null
try {
    $null = $parser.Parse($reader, [ref]$parseErrors)
    if ($parseErrors.Count -gt 0) {
        $parseErrors | ForEach-Object { Write-Output "Line $($_.Line): $($_.Message)" }
        throw 'Static SQL Server migration did not parse.'
    }
    Write-Output 'PASS: SQL Server 2022 ScriptDom parsed the supplied SQL; no SQL executed.'
} finally {
    $reader.Dispose()
}