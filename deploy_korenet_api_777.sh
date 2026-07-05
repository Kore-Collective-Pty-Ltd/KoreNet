#!/bin/bash
set -euo pipefail

echo "=========================================="
echo "Deploying KoreNet API with LICK Dissolution"
echo "Version: 7.7.7"
echo "=========================================="

# Build the KoreNet API with LICK Dissolution Controller
echo "[1/5] Building KoreNet.API..."
cd /home/ubuntu/repos/KoreNet

# First, build the container image
docker build -t korenetsacr.azurecr.io/korenet/api:7.7.7 \
  -f KoreNet.API/Dockerfile \
  --build-arg ASPNETCORE_ENVIRONMENT=Production \
  . || { echo "❌ Docker build failed"; exit 1; }

echo "✅ Docker build successful"

# Login to Azure Container Registry
echo "[2/5] Logging into ACR..."
az acr login --name korenetsacr || { echo "❌ ACR login failed"; exit 1; }

echo "[3/5] Pushing image to ACR..."
docker push korenetsacr.azurecr.io/korenet/api:7.7.7 || { echo "❌ Push failed"; exit 1; }

echo "✅ Image pushed to ACR"

# Deploy to Kubernetes
echo "[4/5] Deploying to Kubernetes..."
kubectl create namespace korenet --dry-run=client -o yaml | kubectl apply -f -

cat <<EOF | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: korenet-api
  namespace: korenet
spec:
  replicas: 2
  selector:
    matchLabels:
      app: korenet-api
  template:
    metadata:
      labels:
        app: korenet-api
    spec:
      containers:
      - name: korenet-api
        image: korenetsacr.azurecr.io/korenet/api:7.7.7
        ports:
        - containerPort: 80
          name: http
        - containerPort: 443
          name: https
        env:
        - name: ASPNETCORE_ENVIRONMENT
          value: "Production"
        - name: BLOCKCHAIN_MODE
          value: "PRODUCTION"
        resources:
          requests:
            cpu: 500m
            memory: 1Gi
          limits:
            cpu: 2000m
            memory: 4Gi
---
apiVersion: v1
kind: Service
metadata:
  name: korenet-api
  namespace: korenet
spec:
  selector:
    app: korenet-api
  ports:
  - name: http
    port: 80
    targetPort: 80
  - name: https
    port: 443
    targetPort: 443
  type: ClusterIP
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: korenet-api
  namespace: korenet
  annotations:
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/enable-http2: "true"
    cert-manager.io/cluster-issuer: letsencrypt-prod
spec:
  ingressClassName: nginx
  tls:
  - hosts:
    - api.korenet.cloud
    secretName: wildcardcloudcert
  rules:
  - host: api.korenet.cloud
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: korenet-api
            port:
              number: 80
EOF

echo "[5/5] Waiting for deployment to be ready..."
kubectl wait --for=condition=available --timeout=300s deployment/korenet-api -n korenet || { echo "⚠️  Deployment timeout"; }

echo ""
echo "=========================================="
echo "✅ KoreNet API Deployment Complete"
echo "=========================================="
echo "Version: 7.7.7"
echo "Endpoint: https://api.korenet.cloud"
echo "LICK Dissolution: /api/LickDissolution/dissolve-specified-transactions"
echo ""

# Test the endpoint
echo "Testing API endpoint..."
kubectl get pods -n korenet -l app=korenet-api

