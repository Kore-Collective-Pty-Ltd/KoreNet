# KoreNet Azure Deployment Build Script
# API First Deployment for Production

Write-Host "🐳 Building KoreNet Docker Images for Azure - API First Deployment" -ForegroundColor Green
Write-Host "==============================================================="

$VERSION = "7.7.7"
$REGISTRY = "korenetsacr.azurecr.io"
$NAMESPACE = "korenet"

Write-Host "🚀 Building korenet-api first (priority deployment)" -ForegroundColor Blue

try {
    # Build korenet-api first for immediate Azure deployment
    Write-Host "Building korenet-api..." -ForegroundColor Yellow
    docker build -t "$REGISTRY/$NAMESPACE/korenet-api:$VERSION" -f "../../KoreNet.API/Dockerfile" "../.."
    Write-Host "✅ korenet-api build completed" -ForegroundColor Green

    Write-Host "📤 Pushing korenet-api to Azure Container Registry..." -ForegroundColor Yellow
    docker push "$REGISTRY/$NAMESPACE/korenet-api:$VERSION"
    Write-Host "✅ korenet-api pushed to registry" -ForegroundColor Green

    Write-Host "🔄 Building required services: cryptohost, stripehook, globalmesh" -ForegroundColor Yellow

    # Build required services as per user specification
    Write-Host "Building cryptohost..." -ForegroundColor Yellow
    docker build -t "$REGISTRY/$NAMESPACE/cryptohost:$VERSION" -f "../../CryptoHostService.Module/Dockerfile" "../.."
    Write-Host "✅ cryptohost build completed" -ForegroundColor Green

    Write-Host "Building globalmesh..." -ForegroundColor Yellow
    docker build -t "$REGISTRY/$NAMESPACE/globalmesh:$VERSION" -f "../../GlobalMesh.Dashboard/Dockerfile" "../.."
    Write-Host "✅ globalmesh build completed" -ForegroundColor Green

    Write-Host "Building stripehook..." -ForegroundColor Yellow
    docker build -t "$REGISTRY/$NAMESPACE/stripehook:$VERSION" -f "../../KoreNet.StripeWebhook/Dockerfile" "../.."
    Write-Host "✅ stripehook build completed" -ForegroundColor Green

    Write-Host "📤 Pushing required services to Azure Container Registry..." -ForegroundColor Yellow
    docker push "$REGISTRY/$NAMESPACE/cryptohost:$VERSION"
    docker push "$REGISTRY/$NAMESPACE/globalmesh:$VERSION"
    docker push "$REGISTRY/$NAMESPACE/stripehook:$VERSION"

    Write-Host "✅ All required services pushed to registry successfully!" -ForegroundColor Green
    Write-Host "🎉 Azure deployment build completed: korenet-api, cryptohost, stripehook, globalmesh" -ForegroundColor Green
}
catch {
    Write-Host "💥 Build failed: $_" -ForegroundColor Red
    exit 1
}