#!/bin/bash

set -e

echo "Testing Database Connection for Bitcoin Service"
echo "=================================================="

NAMESPACE=${NAMESPACE:-korenet}
SQL_SERVER=${SQL_SERVER:-korenet-sql-san-prod.database.windows.net}
SQL_DATABASE=${SQL_DATABASE:-KoreNetProd}
SQL_USER=${SQL_USER:-korenet}
SQL_PASSWORD=${SQL_PASSWORD:?Set SQL_PASSWORD (or source korenet-secrets) — fail-closed, no default}

echo "Namespace: $NAMESPACE"
echo "SQL Server: $SQL_SERVER,1433 / $SQL_DATABASE"
echo ""

echo "Testing database connectivity from within cluster..."
kubectl run --rm -i --tty --restart=Never sql-test \
  --image=mcr.microsoft.com/mssql-tools:latest \
  --namespace=$NAMESPACE \
  --env="SQLCMDPASSWORD=$SQL_PASSWORD" \
  -- /opt/mssql-tools/bin/sqlcmd -S "$SQL_SERVER,1433" -U "$SQL_USER" -d "$SQL_DATABASE" -C -b \
     -Q "SELECT @@VERSION;" || echo "Database connection test failed"

echo ""
echo "Checking if Bitcoin service tables exist..."
kubectl run --rm -i --tty --restart=Never sql-check \
  --image=mcr.microsoft.com/mssql-tools:latest \
  --namespace=$NAMESPACE \
  --env="SQLCMDPASSWORD=$SQL_PASSWORD" \
  -- /opt/mssql-tools/bin/sqlcmd -S "$SQL_SERVER,1433" -U "$SQL_USER" -d "$SQL_DATABASE" -C -b \
     -Q "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'dbo' AND (TABLE_NAME LIKE '%bitcoin%' OR TABLE_NAME IN ('transactions', 'confirmations', 'compliance_checks'));" || echo "Table check failed"

echo ""
echo "Database connection test completed!"
