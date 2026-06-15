#!/bin/bash

echo "🚀 Deploying Sentinel Ecosystem to SentinelPWA..."

echo "📦 Building SentinelWebApi..."
dotnet build SentinelWebApi/SentinelWebApi.csproj --configuration Release
if [ $? -ne 0 ]; then
    echo "❌ SentinelWebApi build failed"
    exit 1
fi

echo "📦 Building SentinelWebApp..."
dotnet build SentinelWebApp/SentinelWebApp.csproj --configuration Release
if [ $? -ne 0 ]; then
    echo "❌ SentinelWebApp build failed"
    exit 1
fi

echo "🐳 Building Docker containers..."
docker-compose -f docker-compose.sentinelpwa.yml build

echo "🚀 Starting SentinelPWA deployment..."
docker-compose -f docker-compose.sentinelpwa.yml up -d

echo "⏳ Waiting for services to start..."
sleep 30

echo "🔍 Checking service health..."
curl -f ${API_HEALTH_ENDPOINT:-http://localhost:8080}/api/monitoring/health || echo "⚠️ API health check failed"
curl -f ${WEB_HEALTH_ENDPOINT:-http://localhost:80} || echo "⚠️ Web app health check failed"

echo "✅ SentinelPWA deployment completed!"
echo "🌐 Web App: ${WEB_APP_URL:-http://sentinelpwa.com}"
echo "🔌 API: ${API_URL:-http://api.sentinelpwa.com}"
echo "📊 Traefik Dashboard: ${TRAEFIK_URL:-http://traefik.sentinelpwa.com}"

echo "📋 To check logs:"
echo "  docker-compose -f docker-compose.sentinelpwa.yml logs -f"
echo "📋 To stop services:"
echo "  docker-compose -f docker-compose.sentinelpwa.yml down"
