#!/bin/bash

set -e

echo "🚀 Deploying KoreNet v13.0 Services (Simple Kubernetes Deployment)..."
echo "=================================================================="

# Check if minikube is running
if ! kubectl cluster-info &> /dev/null; then
    echo "🔄 Starting Minikube cluster..."
    minikube start --driver=docker --memory=4096 --cpus=2
fi

# Build and deploy v13.0 API service
echo "📦 Building and deploying v13.0 API service..."
cd /home/ubuntu/repos/KoreNet/v13api
eval $(minikube docker-env)
docker build -t korenet/v13-api:13.0.0 .

# Create simple Kubernetes deployment for v13.0 API
kubectl create namespace korenet --dry-run=client -o yaml | kubectl apply -f -

cat > v13-api-deployment.yaml << 'EOL'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: korenet-v13-api
  namespace: korenet
spec:
  replicas: 2
  selector:
    matchLabels:
      app: korenet-v13-api
  template:
    metadata:
      labels:
        app: korenet-v13-api
    spec:
      containers:
      - name: korenet-v13-api
        image: korenet/v13-api:13.0.0
        imagePullPolicy: Never
        ports:
        - containerPort: 8080
        env:
        - name: PYTHONPATH
          value: "/app"
---
apiVersion: v1
kind: Service
metadata:
  name: korenet-v13-api-service
  namespace: korenet
spec:
  selector:
    app: korenet-v13-api
  ports:
  - port: 80
    targetPort: 8080
  type: ClusterIP
EOL

kubectl apply -f v13-api-deployment.yaml

# Wait for v13.0 API deployment to be ready
echo "⏳ Waiting for v13.0 API deployment to be ready..."
kubectl wait --for=condition=available --timeout=300s deployment/korenet-v13-api -n korenet

# Build and deploy Treasury Dashboard
echo "📦 Building and deploying Treasury Dashboard..."
cd /home/ubuntu/repos/KoreNet/treasury-dashboard-build
docker build -t korenet/treasury-dashboard:13.0.0 .

cat > treasury-deployment.yaml << 'EOL'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: korenet-treasury-dashboard
  namespace: korenet
spec:
  replicas: 1
  selector:
    matchLabels:
      app: korenet-treasury-dashboard
  template:
    metadata:
      labels:
        app: korenet-treasury-dashboard
    spec:
      containers:
      - name: korenet-treasury-dashboard
        image: korenet/treasury-dashboard:13.0.0
        imagePullPolicy: Never
        ports:
        - containerPort: 3001
---
apiVersion: v1
kind: Service
metadata:
  name: korenet-treasury-service
  namespace: korenet
spec:
  selector:
    app: korenet-treasury-dashboard
  ports:
  - port: 80
    targetPort: 3001
  type: ClusterIP
EOL

kubectl apply -f treasury-deployment.yaml

# Wait for Treasury deployment to be ready
echo "⏳ Waiting for Treasury Dashboard deployment to be ready..."
kubectl wait --for=condition=available --timeout=300s deployment/korenet-treasury-dashboard -n korenet

echo "📊 Deployment Status"
echo "===================="
kubectl get pods -n korenet
echo ""
kubectl get services -n korenet

echo "✅ KoreNet v13.0 services deployed successfully to Kubernetes!"
echo ""
echo "🚀 Services ready for port forwarding and public exposure"
