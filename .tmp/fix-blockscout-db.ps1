$adminConn = "host=korenetprog.postgres.database.azure.com port=5432 dbname=postgres user=bryanadmin password=S!exy!@#12345 sslmode=require"
$sql = @"
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_user WHERE usename = 'blockscout_app') THEN
    CREATE USER blockscout_app WITH PASSWORD 'BlockScoutRepofd6e4680d52c366e';
  END IF;
END\$\$;
SELECT 'user check done';
"@

# Create a SQL file
Set-Content -Path "C:\Code\KoreNet\KoreNet\.tmp\blockscout-setup.sql" -Value $sql -Encoding utf8

# Create blockscout DB and grant permissions via temp pod
kubectl run psql-blockscout-fix --image=postgres:16 --restart=Never -n korenet `
  --env="PGPASSWORD=S!exy!@#12345" `
  --command -- sh -c @"
psql 'host=korenetprog.postgres.database.azure.com port=5432 dbname=postgres user=bryanadmin sslmode=require' -c "SELECT usename FROM pg_user WHERE usename='blockscout_app';"
psql 'host=korenetprog.postgres.database.azure.com port=5432 dbname=postgres user=bryanadmin sslmode=require' -c "SELECT datname FROM pg_database WHERE datname='blockscout';"
"@ 2>&1

Write-Host "Pod launched"
