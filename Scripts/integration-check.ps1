param(
  [string]$DatabaseUrl = $env:DATABASE_URL,
  [string]$RedisUrl = $env:REDIS_URL
)

$errors = @()

# DB check
if ($DatabaseUrl) {
  Write-Host "Checking DB connectivity..."
  node -e "const pgp=require('pg-promise')();const db=pgp(process.env.DATABASE_URL);db.one('select 1 as ok').then(r=>{console.log('DB ok', r.ok)}).catch(e=>{console.error('DB error', e.message);process.exit(1)})"
  if ($LASTEXITCODE -ne 0) { $errors += 'db' }
} else {
  Write-Host "DATABASE_URL not set; skipping DB check."
}

# Redis check
if ($RedisUrl) {
  Write-Host "Checking Redis connectivity..."
  node -e "const {createClient}=require('redis');(async()=>{try{const c=createClient({url:process.env.REDIS_URL});c.on('error',e=>{});await c.connect();await c.ping();console.log('Redis ok');await c.quit();}catch(e){console.error('Redis error',e.message);process.exit(1)}})()"
  if ($LASTEXITCODE -ne 0) { $errors += 'redis' }
} else {
  Write-Host "REDIS_URL not set; skipping Redis check."
}

if ($errors.Count -gt 0) {
  Write-Error ("Integration checks failed: " + ($errors -join ', '))
  exit 1
}

Write-Host "Integration checks passed."
