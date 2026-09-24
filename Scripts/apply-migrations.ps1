param(
  [string]$DatabaseUrl = $env:DATABASE_URL
)

if (-not $DatabaseUrl) {
  Write-Error "DATABASE_URL is not set. Provide -DatabaseUrl or set env var."
  exit 1
}

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = Split-Path -Parent $root
$migration = Join-Path $repo 'db/migrations/001_create_visibility_tables.sql'

if (-not (Test-Path $migration)) {
  Write-Error "Migration file not found: $migration"
  exit 1
}

Write-Host "Applying migration to $DatabaseUrl"

# Support psql if available; otherwise try node-based simple apply via pg-promise
$psql = Get-Command psql -ErrorAction SilentlyContinue
if ($psql) {
  $env:PGPASSWORD = ([System.Uri]$DatabaseUrl).UserInfo.Split(':')[1]
  & psql $DatabaseUrl -f $migration
  exit $LASTEXITCODE
}

Write-Host "psql not found; applying via Node.js"
node -e "const fs=require('fs');const pgp=require('pg-promise')();const cn=process.env.DATABASE_URL;const db=pgp(cn);const sql=fs.readFileSync(process.argv[1],'utf8');db.none(sql).then(()=>{console.log('Migration applied');process.exit(0)}).catch(e=>{console.error(e.message||e);process.exit(1)})" "$migration"
