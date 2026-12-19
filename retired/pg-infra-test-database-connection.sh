#!/bin/bash

set -e

echo "🗄️  Testing Database Connection for Bitcoin Service"
echo "=================================================="

<<<<<<< origin/main
NAMESPACE=${NAMESPACE:-korenet}
DATABASE_URL=${DATABASE_URL:-"postgresql://korenet:password@postgresql:5432/korenet"}

echo "Namespace: $NAMESPACE"
echo "Database URL: ${DATABASE_URL//:*@/:***@}"
echo ""

echo "📡 Checking PostgreSQL pod status..."
kubectl get pods -l app=postgresql -n $NAMESPACE || echo "PostgreSQL pods not found"

echo ""
echo "🔌 Testing database connectivity from within cluster..."
kubectl run --rm -i --tty --restart=Never postgres-test \
  --image=postgres:13 \
  --namespace=$NAMESPACE \
  --env="PGPASSWORD=password" \
  -- psql -h postgresql -U korenet -d korenet -c "SELECT version();" || echo "Database connection test failed"

echo ""
echo "📊 Checking if Bitcoin service tables exist..."
kubectl run --rm -i --tty --restart=Never postgres-check \
  --image=postgres:13 \
  --namespace=$NAMESPACE \
  --env="PGPASSWORD=password" \
  -- psql -h postgresql -U korenet -d korenet -c "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_name LIKE '%bitcoin%' OR table_name IN ('transactions', 'confirmations', 'compliance_checks');" || echo "Table check failed"

echo ""
echo "🎉 Database connection test completed!"
=======
# Azure SQL (PostgreSQL retired). Credentials are never defaulted: supply SQL_USER /
# SQL_PASSWORD from Key Vault (korenet-secrets key sql-connection-string) before running.
NAMESPACE=${NAMESPACE:-korenet}
SQL_SERVER=${SQL_SERVER:-korenet-sql-san-prod.database.windows.net}
SQL_PORT=${SQL_PORT:-1433}
SQL_DATABASE=${SQL_DATABASE:-KoreNetProd}
SQL_USER=${SQL_USER:?SQL_USER must be set (SQL login for the connectivity probe)}
SQL_PASSWORD=${SQL_PASSWORD:?SQL_PASSWORD must be set from Key Vault; no default credential}
SQLCMD_IMAGE=${SQLCMD_IMAGE:-mcr.microsoft.com/mssql/server:2022-latest}
SQLCMD_BIN=${SQLCMD_BIN:-/opt/mssql-tools18/bin/sqlcmd}

echo "Namespace: $NAMESPACE"
echo "SQL server: tcp:${SQL_SERVER},${SQL_PORT} (database: ${SQL_DATABASE}, user: ${SQL_USER})"
echo ""

echo "🔐 Checking korenet-secrets/sql-connection-string presence (value not printed)..."
kubectl get secret korenet-secrets -n "$NAMESPACE" \
  -o go-template='{{if index .data "sql-connection-string"}}sql-connection-string: present{{else}}sql-connection-string: MISSING{{end}}{{"\n"}}' \
  || echo "korenet-secrets not found"

echo ""
echo "🔌 Testing database connectivity from within cluster..."
kubectl run --rm -i --tty --restart=Never sql-test \
  --image="$SQLCMD_IMAGE" \
  --namespace="$NAMESPACE" \
  --env="SQLCMDPASSWORD=${SQL_PASSWORD}" \
  --command -- "$SQLCMD_BIN" -S "tcp:${SQL_SERVER},${SQL_PORT}" -d "$SQL_DATABASE" -U "$SQL_USER" -N -l 30 -b \
  -Q "SELECT @@VERSION;" || echo "Database connection test failed"

echo ""
echo "📊 Checking if Bitcoin service tables exist..."
kubectl run --rm -i --tty --restart=Never sql-check \
  --image="$SQLCMD_IMAGE" \
  --namespace="$NAMESPACE" \
  --env="SQLCMDPASSWORD=${SQL_PASSWORD}" \
  --command -- "$SQLCMD_BIN" -S "tcp:${SQL_SERVER},${SQL_PORT}" -d "$SQL_DATABASE" -U "$SQL_USER" -N -l 30 -b \
  -Q "SELECT TABLE_SCHEMA, TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME LIKE '%bitcoin%' OR TABLE_NAME IN ('transactions', 'confirmations', 'compliance_checks');" || echo "Table check failed"

echo ""
echo "🎉 Database connection test completed!"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
