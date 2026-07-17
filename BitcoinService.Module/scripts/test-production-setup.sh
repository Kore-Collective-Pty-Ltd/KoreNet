#!/bin/bash

set -e

echo "🧪 Testing Bitcoin Service Production Setup"
echo "=========================================="

cd "$(dirname "$0")/.."

echo "📦 Installing dependencies..."
npm install

echo ""
echo "🔍 Running production setup check..."
npm run production-setup

echo ""
echo "🧪 Running linting..."
npm run lint

echo ""
echo "🧪 Running tests..."
npm test

echo ""
echo "🏗️  Testing build process..."
npm run build

echo ""
echo "🗄️  Testing database initialization (dry run)..."
echo "Note: This requires DATABASE_URL to be set"
if [ -n "$DATABASE_URL" ]; then
    npm run init-db
else
    echo "⚠️  DATABASE_URL not set, skipping database initialization test"
fi

echo ""
echo "🎉 Production setup test completed!"
