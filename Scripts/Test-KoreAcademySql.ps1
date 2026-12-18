[CmdletBinding()]
param(
    [switch]$KeepDatabase
)

# Provisions a disposable Azure SQL (Basic) database on the KoreNet test server,
# applies the KoreAcademy migrations (001 + 002) twice to prove idempotency, runs
# the real-SQL parity tests with KOREACADEMY_SQL_TEST_CONNECTION set, then drops
# the database. All connections are Entra token-authenticated (az login locally,
# Workload Identity in-cluster); no password or LocalDB path exists.
#
#   KORENET_SQL_TEST_SERVER   optional Azure SQL FQDN (default: korenet-sql-san-prod)

$ErrorActionPreference = 'Stop'
$database = 'KoreAcademySqlTest_' + [guid]::NewGuid().ToString('N').Substring(0, 12)
$root = Split-Path $PSScriptRoot -Parent
$helper = Join-Path $PSScriptRoot 'azure_sql_test_db.py'
$sqlDir = Join-Path $root 'services/koreacademy/sql'
$migrations = @('001_academy_mssql.sql', '002_academy_assessments_mssql.sql') | ForEach-Object { Join-Path $sqlDir $_ }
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
    Invoke-TestSql -HelperArguments @('query', '--query', 'CREATE SCHEMA koreacademy;') | Out-Null
    foreach ($pass in 1..2) {
        $fileArgs = @('exec') + ($migrations | ForEach-Object { @('--file', $_) })
        Invoke-TestSql -HelperArguments $fileArgs | Out-Null
    }
    $tableCount = (Invoke-TestSql -HelperArguments @('scalar', '--query', "SELECT COUNT(*) FROM sys.tables WHERE schema_id = SCHEMA_ID(N'koreacademy');") | Select-Object -Last 1).Trim()
    if ($tableCount -ne '11') { throw "Expected 11 koreacademy tables after migration, found $tableCount." }

    $env:KOREACADEMY_SQL_TEST_CONNECTION = $connection
    Push-Location $root
    try {
        & python -m pytest tests/test_koreacademy_mssql.py tests/test_koreacademy_assessments.py -q -k 'real_sql'
        if ($LASTEXITCODE -ne 0) { throw "Python SQL parity tests failed with exit code $LASTEXITCODE." }
    }
    finally { Pop-Location }

    [ordered]@{
        eventType     = 'koreacademy.sql.validation'
        correlationId = [guid]::NewGuid().ToString()
        timestampUtc  = [DateTime]::UtcNow.ToString('o')
        status        = 'PASS'
        server        = ($connection -replace '.*Server=tcp:([^,;]+).*', '$1')
        database      = $database
        edition       = 'Basic'
        auth          = 'entra-token'
        migrations    = @('001', '002')
        checks        = @('apply', 'rerun-idempotent', 'table-count-11', 'python-real-sql-parity')
    } | ConvertTo-Json -Depth 3
}
finally {
    Remove-Item Env:KOREACADEMY_SQL_TEST_CONNECTION -ErrorAction SilentlyContinue
    if ($created -and -not $KeepDatabase) {
        & python $helper drop --database $database
        if ($LASTEXITCODE -ne 0) { Write-Warning "Disposable database $database was not dropped; remove it manually." }
    }
}
