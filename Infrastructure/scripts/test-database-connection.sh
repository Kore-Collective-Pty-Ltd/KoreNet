#!/bin/bash

set -e

echo "Testing Database Connection for Bitcoin Service"
echo "=================================================="

NAMESPACE=${NAMESPACE:-korenet}
SQL_HOST=${SQL_HOST:-mssql}
SQL_PORT=${SQL_PORT:-1433}
SQL_USER=${SQL_USER:-sa}
SQL_DATABASE=${SQL_DATABASE:-korenet}
SQL_PASSWORD=${SQL_PASSWORD:?SQL_PASSWORD must be set in the environment - no default credentials}

echo "Namespace: $NAMESPACE"
echo "SQL host: $SQL_HOST:$SQL_PORT  database: $SQL_DATABASE  user: $SQL_USER"
echo ""

echo "Checking mssql pod status..."
kubectl get pods -l app=mssql -n "$NAMESPACE" || echo "mssql pods not found"

echo ""
echo "Testing database connectivity from within cluster..."
kubectl run --rm -i --tty --restart=Never mssql-test \
  --image=mcr.microsoft.com/mssql-tools \
  --namespace="$NAMESPACE" \
  --env="SQL_PASSWORD=$SQL_PASSWORD" \
  -- /opt/mssql-tools/bin/sqlcmd -S "$SQL_HOST,$SQL_PORT" -U "$SQL_USER" -P "$SQL_PASSWORD" -d "$SQL_DATABASE" -Q "SELECT @@VERSION;" \
  || echo "Database connection test failed"

echo ""
echo "Checking if Bitcoin service tables exist..."
kubectl run --rm -i --tty --restart=Never mssql-check \
  --image=mcr.microsoft.com/mssql-tools \
  --namespace="$NAMESPACE" \
  --env="SQL_PASSWORD=$SQL_PASSWORD" \
  -- /opt/mssql-tools/bin/sqlcmd -S "$SQL_HOST,$SQL_PORT" -U "$SQL_USER" -P "$SQL_PASSWORD" -d "$SQL_DATABASE" -l 5 -Q "SELECT name FROM sys.tables ORDER BY name;" \
  || echo "Table check failed"
