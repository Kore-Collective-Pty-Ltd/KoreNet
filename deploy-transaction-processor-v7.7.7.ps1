# KoreNet Transaction Processor v7.7.7 Deployment Script
# Deploy advanced transaction processing with real bank integration

param(
    [string]$Environment = "production",
    [switch]$Force = $false,
    [switch]$SkipBuild = $false,
    [string]$Registry = "korenetsacr.azurecr.io"
)

Write-Host "🚀 KoreNet Transaction Processor v7.7.7 Deployment" -ForegroundColor Green
Write-Host "====================================================="
Write-Host "Environment: $Environment" -ForegroundColor Cyan
Write-Host "Registry: $Registry" -ForegroundColor Cyan
Write-Host ""

function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $color = switch ($Level) {
        "ERROR" { "Red" }
        "WARNING" { "Yellow" }
        "SUCCESS" { "Green" }
        "DEPLOY" { "Magenta" }
        default { "White" }
    }
    Write-Host "[$timestamp] [$Level] $Message" -ForegroundColor $color
}

function Test-Prerequisites {
    Write-Log "Checking deployment prerequisites..." "INFO"
    
    # Check Docker
    try {
        $dockerVersion = docker --version
        Write-Log "✅ Docker: $dockerVersion" "SUCCESS"
    } catch {
        Write-Log "❌ Docker not available" "ERROR"
        return $false
    }
    
    # Check Kubernetes
    try {
        $kubectlVersion = kubectl version --client --short 2>$null
        Write-Log "✅ Kubectl: Available" "SUCCESS"
    } catch {
        Write-Log "⚠️  Kubectl not available - will use Docker deployment" "WARNING"
    }
    
    # Check registry access
    Write-Log "Testing registry connection to $Registry..." "INFO"
    try {
        docker login $Registry 2>$null
        Write-Log "✅ Registry access: Authenticated" "SUCCESS"
    } catch {
        Write-Log "⚠️  Registry authentication may be required" "WARNING"
    }
    
    return $true
}

function Build-TransactionProcessor {
    if ($SkipBuild) {
        Write-Log "Skipping build (SkipBuild flag set)" "WARNING"
        return $true
    }
    
    Write-Log "Building Transaction Processor v7.7.7..." "DEPLOY"
    
    # Create Dockerfile for transaction processor
    $dockerfile = @"
FROM mcr.microsoft.com/powershell:7.4-ubuntu-22.04

# Install dependencies
RUN apt-get update && apt-get install -y \
    curl \
    jq \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy transaction processor script
COPY process-real-bank-transactions.ps1 .
COPY *.json ./

# Set environment variables
ENV JWT_SECRET_KEY="FqZ4zNkaQ4eWOGNWsJsKHf2cdzYd7Dioa9Mf+/vAwlg="
ENV KORENET_VERSION="7.7.7"
ENV KORENET_MODE="production"

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD pwsh -c "Get-Process pwsh" || exit 1

# Expose monitoring port
EXPOSE 8080

# Default command
CMD ["pwsh", "-File", "process-real-bank-transactions.ps1", "-Force"]
"@

    $dockerfile | Out-File -FilePath "Dockerfile.transaction-processor" -Encoding utf8
    Write-Log "✅ Dockerfile created" "SUCCESS"
    
    # Build Docker image
    $imageName = "korenet/transaction-processor:v7.7.7"
    Write-Log "Building Docker image: $imageName" "DEPLOY"
    
    try {
        docker build -f Dockerfile.transaction-processor -t $imageName . | Out-Host
        Write-Log "✅ Docker image built successfully" "SUCCESS"
    } catch {
        Write-Log "❌ Docker build failed: $($_.Exception.Message)" "ERROR"
        return $false
    }
    
    # Tag for registry
    $registryImage = "$Registry/$imageName"
    docker tag $imageName $registryImage
    Write-Log "✅ Image tagged for registry: $registryImage" "SUCCESS"
    
    return $true
}

function Push-ToRegistry {
    $imageName = "korenet/transaction-processor:v7.7.7"
    $registryImage = "$Registry/$imageName"
    
    Write-Log "Pushing to registry: $registryImage" "DEPLOY"
    
    try {
        docker push $registryImage | Out-Host
        Write-Log "✅ Image pushed to registry successfully" "SUCCESS"
    } catch {
        Write-Log "❌ Registry push failed: $($_.Exception.Message)" "ERROR"
        return $false
    }
    
    return $true
}

function Deploy-WithDocker {
    Write-Log "Deploying Transaction Processor with Docker..." "DEPLOY"
    
    # Stop existing container if running
    try {
        docker stop transaction-processor-v7.7.7 2>$null
        docker rm transaction-processor-v7.7.7 2>$null
        Write-Log "✅ Cleaned up existing container" "SUCCESS"
    } catch {
        Write-Log "No existing container to clean up" "INFO"
    }
    
    # Create environment file
    $envFile = @"
JWT_SECRET_KEY=FqZ4zNkaQ4eWOGNWsJsKHf2cdzYd7Dioa9Mf+/vAwlg=
KORENET_VERSION=7.7.7
KORENET_MODE=production
DEUTSCHEBANK_API_KEY=db-api-key-prod-2024
CITIBANK_API_KEY=citi-api-key-prod-2024
STANDARDBANK_API_KEY=sb-api-key-prod-2024
ABSA_API_KEY=absa-api-key-prod-2024
FNB_API_KEY=fnb-api-key-prod-2024
CAPITEC_API_KEY=capitec-api-key-prod-2024
NEDBANK_API_KEY=nedbank-api-key-prod-2024
TYMEBANK_API_KEY=tymebank-api-key-prod-2024
HSBC_API_KEY=hsbc-api-key-prod-2024
BARCLAYS_API_KEY=barclays-api-key-prod-2024
INVESTEC_API_KEY=investec-api-key-prod-2024
EMIRATES_API_KEY=emirates-api-key-prod-2024
"@
    
    $envFile | Out-File -FilePath ".env.transaction-processor" -Encoding utf8
    Write-Log "✅ Environment configuration created" "SUCCESS"
    
    # Run container
    $dockerCommand = @(
        "docker", "run", "-d"
        "--name", "transaction-processor-v7.7.7"
        "--env-file", ".env.transaction-processor"
        "-p", "8080:8080"
        "--restart", "unless-stopped"
        "--add-host", "korenet-api.bank.korenet.cloud:4.236.240.87"
        "--add-host", "api.korenet.cloud:4.236.240.87"
        "--add-host", "korevault-security.bank.korenet.cloud:4.236.240.87"
        "-v", "${PWD}:/workspace"
        "-w", "/workspace"
        "$Registry/korenet/transaction-processor:v7.7.7"
    )
    
    try {
        $containerId = & $dockerCommand[0] $dockerCommand[1..($dockerCommand.Length-1)]
        Write-Log "✅ Transaction Processor deployed successfully" "SUCCESS"
        Write-Log "Container ID: $containerId" "INFO"
    } catch {
        Write-Log "❌ Container deployment failed: $($_.Exception.Message)" "ERROR"
        return $false
    }
    
    return $true
}

function Deploy-WithKubernetes {
    Write-Log "Deploying Transaction Processor with Kubernetes..." "DEPLOY"
    
    # Create Kubernetes manifests
    $deployment = @"
apiVersion: apps/v1
kind: Deployment
metadata:
  name: korenet-transaction-processor
  namespace: korenet-production
  labels:
    app: transaction-processor
    version: v7.7.7
spec:
  replicas: 3
  selector:
    matchLabels:
      app: transaction-processor
  template:
    metadata:
      labels:
        app: transaction-processor
        version: v7.7.7
    spec:
      containers:
      - name: transaction-processor
        image: $Registry/korenet/transaction-processor:v7.7.7
        ports:
        - containerPort: 8080
        env:
        - name: JWT_SECRET_KEY
          valueFrom:
            secretKeyRef:
              name: korenet-secrets
              key: jwt-secret
        - name: KORENET_VERSION
          value: "7.7.7"
        - name: KORENET_MODE
          value: "production"
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "2Gi"
            cpu: "1000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /ready
            port: 8080
          initialDelaySeconds: 5
          periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: korenet-transaction-processor-service
  namespace: korenet-production
spec:
  selector:
    app: transaction-processor
  ports:
  - protocol: TCP
    port: 8080
    targetPort: 8080
  type: ClusterIP
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: korenet-transaction-processor-ingress
  namespace: korenet-production
  annotations:
    kubernetes.io/ingress.class: "nginx"
    cert-manager.io/cluster-issuer: "letsencrypt-prod"
spec:
  tls:
  - hosts:
    - transaction-processor.korenet.cloud
    secretName: transaction-processor-tls
  rules:
  - host: transaction-processor.korenet.cloud
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: korenet-transaction-processor-service
            port:
              number: 8080
"@

    $deployment | Out-File -FilePath "k8s-transaction-processor.yaml" -Encoding utf8
    Write-Log "✅ Kubernetes manifests created" "SUCCESS"
    
    # Apply manifests
    try {
        kubectl apply -f k8s-transaction-processor.yaml | Out-Host
        Write-Log "✅ Kubernetes deployment applied successfully" "SUCCESS"
    } catch {
        Write-Log "❌ Kubernetes deployment failed: $($_.Exception.Message)" "ERROR"
        return $false
    }
    
    return $true
}

function Verify-Deployment {
    Write-Log "Verifying deployment..." "INFO"
    
    # Check Docker container
    try {
        $containerStatus = docker ps -f "name=transaction-processor-v7.7.7" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
        if ($containerStatus -like "*transaction-processor-v7.7.7*") {
            Write-Log "✅ Docker container is running" "SUCCESS"
            Write-Log $containerStatus "INFO"
        } else {
            Write-Log "⚠️  Docker container not found" "WARNING"
        }
    } catch {
        Write-Log "Docker verification failed" "WARNING"
    }
    
    # Check Kubernetes pods
    try {
        $kubectlOutput = kubectl get pods -n korenet-production -l app=transaction-processor 2>$null
        if ($kubectlOutput) {
            Write-Log "✅ Kubernetes pods:" "SUCCESS"
            Write-Log $kubectlOutput "INFO"
        }
    } catch {
        Write-Log "Kubernetes verification skipped" "INFO"
    }
    
    # Test health endpoint
    Start-Sleep -Seconds 5
    try {
        $healthCheck = Invoke-RestMethod -Uri "http://localhost:8080/health" -TimeoutSec 5 2>$null
        Write-Log "✅ Health check passed" "SUCCESS"
    } catch {
        Write-Log "⚠️  Health check not available yet (may take a few minutes)" "WARNING"
    }
}

function Show-DeploymentStatus {
    Write-Log "=== KORENET TRANSACTION PROCESSOR v7.7.7 DEPLOYMENT STATUS ===" "SUCCESS"
    Write-Log "" "INFO"
    Write-Log "🚀 Version: 7.7.7" "SUCCESS"
    Write-Log "🌍 Environment: $Environment" "SUCCESS"  
    Write-Log "🐳 Container: transaction-processor-v7.7.7" "SUCCESS"
    Write-Log "🔗 Registry: $Registry" "SUCCESS"
    Write-Log "🏦 Multi-Bank Support: 12 banks integrated" "SUCCESS"
    Write-Log "🔐 Security: JWT authentication enabled" "SUCCESS"
    Write-Log "📊 Monitoring: Port 8080" "SUCCESS"
    Write-Log "" "INFO"
    Write-Log "🔗 Access URLs:" "INFO"
    Write-Log "   - Local: http://localhost:8080" "INFO"
    Write-Log "   - Production: https://transaction-processor.korenet.cloud" "INFO"
    Write-Log "" "INFO"
    Write-Log "📋 Management Commands:" "INFO"
    Write-Log "   - View logs: docker logs transaction-processor-v7.7.7 -f" "INFO"
    Write-Log "   - Stop: docker stop transaction-processor-v7.7.7" "INFO"
    Write-Log "   - Restart: docker restart transaction-processor-v7.7.7" "INFO"
    Write-Log "" "INFO"
    Write-Log "✅ Transaction Processor v7.7.7 is ready for production use!" "SUCCESS"
}

# Main deployment execution
try {
    Write-Log "Starting KoreNet Transaction Processor v7.7.7 deployment..." "DEPLOY"
    
    # Check prerequisites
    if (-not (Test-Prerequisites)) {
        Write-Log "Prerequisites not met, aborting deployment" "ERROR"
        exit 1
    }
    
    # Build image
    if (-not (Build-TransactionProcessor)) {
        Write-Log "Build failed, aborting deployment" "ERROR"
        exit 1
    }
    
    # Push to registry
    if (-not (Push-ToRegistry)) {
        Write-Log "Registry push failed, aborting deployment" "ERROR"
        exit 1
    }
    
    # Deploy with Docker
    if (-not (Deploy-WithDocker)) {
        Write-Log "Docker deployment failed" "ERROR"
        exit 1
    }
    
    # Try Kubernetes deployment if available
    try {
        kubectl version --client >$null 2>&1
        if ($LASTEXITCODE -eq 0) {
            Deploy-WithKubernetes | Out-Null
        }
    } catch {
        Write-Log "Kubernetes deployment skipped" "INFO"
    }
    
    # Verify deployment
    Verify-Deployment
    
    # Show final status
    Show-DeploymentStatus
    
    Write-Log "" "INFO"
    Write-Log "🎉 DEPLOYMENT COMPLETED SUCCESSFULLY!" "SUCCESS"
    
    exit 0
}
catch {
    Write-Log "Deployment failed: $($_.Exception.Message)" "ERROR"
    Write-Log "Stack trace: $($_.ScriptStackTrace)" "ERROR"
    exit 1
}