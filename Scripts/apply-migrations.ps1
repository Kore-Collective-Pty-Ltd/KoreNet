param(
  [string]$ConnectionString = $env:KORENET_SQL_CONNECTION_STRING,
  [string]$MigrationFile = 'db/migrations/001_create_visibility_tables.sql'
)

if (-not $ConnectionString) {
  Write-Error "KORENET_SQL_CONNECTION_STRING is not set. Provide -ConnectionString or set env var."
  exit 1
}

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = Split-Path -Parent $root
$migration = Join-Path $repo $MigrationFile

if (-not (Test-Path $migration)) {
  Write-Error "Migration file not found: $migration"
  exit 1
}
if ((Get-Content $migration -TotalCount 3) -match 'RETIRED') {
  Write-Error "Migration file is retired PostgreSQL provenance and cannot be applied: $migration"
  exit 1
}

$sqlcmd = Get-Command sqlcmd -ErrorAction SilentlyContinue
if (-not $sqlcmd) {
  Write-Error "sqlcmd (mssql-tools18) not found. Install ODBC Driver 18 tools."
  exit 1
}

# Parse Server=/Database=/credentials out of the ADO-style connection string.
$kv = @{}
foreach ($pair in $ConnectionString -split ';') {
  if ($pair -match '^\s*([^=]+)\s*=\s*(.+)$') { $kv[$Matches[1].Trim().ToLower()] = $Matches[2].Trim() }
}
$server = $kv['server'] -replace '^tcp:', ''
$database = $kv['initial catalog']; if (-not $database) { $database = $kv['database'] }
$user = $kv['user id']; if (-not $user) { $user = $kv['uid'] }
$password = $kv['password']; if (-not $password) { $password = $kv['pwd'] }
if (-not $server -or -not $database -or -not $user -or -not $password) {
  Write-Error "Connection string must include Server, Initial Catalog/Database, User Id, Password."
  exit 1
}

Write-Host "Applying migration to $server / $database"
& sqlcmd -S $server -d $database -U $user -P $password -N -l 15 -b -i $migration
exit $LASTEXITCODE
