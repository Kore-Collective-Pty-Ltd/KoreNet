# SentinelPWA Deployment Guide

This document outlines the deployment configuration for the Sentinel ecosystem to the SentinelPWA domain.

## Architecture Overview

The SentinelPWA deployment consists of:

- **SentinelWebApp**: Blazor WASM PWA served at `${WEBAPP_URL:-https://sentinelpwa.com}`
- **SentinelWebApi**: ASP.NET Core API served at `${API_URL:-https://api.sentinelpwa.com}`
- **Database**: SQL Server for data persistence
- **Reverse Proxy**: Traefik for SSL termination and routing

## Deployment Options

### Option 1: Docker Compose (Recommended for Development)

```bash
# Build and deploy locally
./deploy-sentinelpwa.sh

# Or manually with docker-compose
docker-compose -f docker-compose.sentinelpwa.yml up -d
```

### Option 2: GitHub Actions (Recommended for Production)

The deployment is automated via GitHub Actions workflow in `.github/workflows/deploy-sentinelpwa.yml`.

**Triggers:**
- Push to main branch with changes to `SentinelWebApp/**` or `SentinelWebApi/**`
- Manual workflow dispatch

**Process:**
1. Build and test both applications
2. Create Docker images and push to GitHub Container Registry
3. Deploy WebApp to GitHub Pages with custom domain
4. Deploy API container to production environment

### Option 3: Manual Deployment

```bash
# Build applications
dotnet build SentinelWebApi/SentinelWebApi.csproj --configuration Release
dotnet build SentinelWebApp/SentinelWebApp.csproj --configuration Release

# Publish applications
dotnet publish SentinelWebApi/SentinelWebApi.csproj --configuration Release --output ./api-dist
dotnet publish SentinelWebApp/SentinelWebApp.csproj --configuration Release --output ./web-dist

# Deploy to your hosting provider
```

## Configuration

### Web App Configuration

The SentinelWebApp is configured to communicate with the API at `${API_URL:-https://api.sentinelpwa.com}` via the `appsettings.json` file.

### API Configuration

The SentinelWebApi includes:
- CORS configuration for `${DOMAIN:-sentinelpwa.com}` domain
- Health check endpoints
- Swagger/OpenAPI documentation
- Authentication and authorization

### Domain Configuration

**Required DNS Records:**
```
${DOMAIN:-sentinelpwa.com}         A     [Your-Server-IP]
www.${DOMAIN:-sentinelpwa.com}     CNAME ${DOMAIN:-sentinelpwa.com}
api.${DOMAIN:-sentinelpwa.com}     CNAME ${DOMAIN:-sentinelpwa.com}
traefik.${DOMAIN:-sentinelpwa.com} CNAME ${DOMAIN:-sentinelpwa.com}
```

## Security

- SSL/TLS certificates automatically managed by Let's Encrypt
- CORS properly configured for cross-origin requests
- Security headers implemented in Nginx configuration
- Database credentials managed via environment variables

## Monitoring

- Health check endpoints available at `/api/monitoring/health`
- Traefik dashboard for monitoring proxy status
- Application logs available via Docker Compose

## URLs

After successful deployment:

- **Web App**: ${WEBAPP_URL:-https://sentinelpwa.com}
- **API**: ${API_URL:-https://api.sentinelpwa.com}
- **API Documentation**: ${API_URL:-https://api.sentinelpwa.com}/swagger
- **Health Check**: ${API_URL:-https://api.sentinelpwa.com}/api/monitoring/health
- **Traefik Dashboard**: ${TRAEFIK_URL:-https://traefik.sentinelpwa.com}

## Troubleshooting

### Check Service Status
```bash
docker-compose -f docker-compose.sentinelpwa.yml ps
```

### View Logs
```bash
docker-compose -f docker-compose.sentinelpwa.yml logs -f [service-name]
```

### Test API Connectivity
```bash
curl ${API_URL:-https://api.sentinelpwa.com}/api/monitoring/health
```

### Test Web App
```bash
curl ${WEBAPP_URL:-https://sentinelpwa.com}
```

## Scaling

For production scaling:
1. Use Kubernetes with the provided Helm charts in `Infrastructure/helm/`
2. Configure Azure Container Apps or AWS ECS
3. Implement load balancing and auto-scaling policies
4. Set up monitoring and alerting with Azure Monitor or CloudWatch

## Backup and Recovery

- Database backups automated via SQL Server maintenance plans
- Application state stored in external services (Azure Key Vault, etc.)
- Container images versioned and stored in GitHub Container Registry
- Infrastructure as Code maintained in Git repository
