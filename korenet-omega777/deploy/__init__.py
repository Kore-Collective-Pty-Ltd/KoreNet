"""ACR build script for Omega777."""

# Build and push to Azure Container Registry:
# az acr build --registry korenetsacr --image omega777-api:7.7.7 --file korenet-omega777/Dockerfile korenet-omega777/

# Deploy to AKS:
# kubectl apply -f korenet-omega777/deploy/k8s-omega777.yaml

# Verify:
# kubectl get pods -l component=sovereign-monetary
# curl https://omega777.korenet.cloud/health
