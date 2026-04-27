#!/bin/sh
PGPASSWORD="S!exy!@#12345"
export PGPASSWORD

echo "=== Granting permissions to blockscout_app on blockscout DB ==="
psql "host=korenetprog.postgres.database.azure.com port=5432 dbname=blockscout user=bryanadmin sslmode=require" \
  -c "GRANT ALL PRIVILEGES ON DATABASE blockscout TO blockscout_app;"

psql "host=korenetprog.postgres.database.azure.com port=5432 dbname=blockscout user=bryanadmin sslmode=require" \
  -c "GRANT ALL ON SCHEMA public TO blockscout_app;"

psql "host=korenetprog.postgres.database.azure.com port=5432 dbname=blockscout user=bryanadmin sslmode=require" \
  -c "ALTER SCHEMA public OWNER TO blockscout_app;"

psql "host=korenetprog.postgres.database.azure.com port=5432 dbname=blockscout user=bryanadmin sslmode=require" \
  -c "GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO blockscout_app;"

psql "host=korenetprog.postgres.database.azure.com port=5432 dbname=blockscout user=bryanadmin sslmode=require" \
  -c "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO blockscout_app;"

psql "host=korenetprog.postgres.database.azure.com port=5432 dbname=blockscout user=bryanadmin sslmode=require" \
  -c "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO blockscout_app;"

echo "=== Done ==="
