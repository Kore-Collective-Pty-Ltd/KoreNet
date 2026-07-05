#!/bin/bash

set -e

echo "🗄️  Testing Database Connection for Bitcoin Service"
echo "=================================================="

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
