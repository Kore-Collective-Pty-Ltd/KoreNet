#!/bin/bash
# Deploy all 11 UFG modules to AKS in parallel

set -e

NAMESPACE="korenet"
VERSION="77.7.7"
REGISTRY="korenetsacr.azurecr.io"

MODULES=(
  "ufg"
  "ull"
  "liquiditycard"
  "cardprocessor"
  "cardtokenvault"
  "escrow"
  "ucc"
  "tokenization"
  "fx"
  "onofframp"
  "kcsa"
)

echo "========================================="
echo "Deploying all 11 UFG modules to AKS"
echo "Namespace: ${NAMESPACE}"
echo "Version: ${VERSION}"
echo "========================================="

# Function to deploy a single module
deploy_module() {
  local module=$1
  local image="${REGISTRY}/${module}:${VERSION}"
  
  echo "[${module}] Creating deployment and service..."
  
  # Create deployment manifest
  cat > /tmp/${module}-deployment.yaml << EOF
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ${module}
  namespace: ${NAMESPACE}
spec:
  replicas: 3
  selector:
    matchLabels:
      app: ${module}
  template:
    metadata:
      labels:
        app: ${module}
    spec:
      containers:
      - name: ${module}
        image: ${image}
        ports:
        - containerPort: 8080
          name: http
        - containerPort: 50051
          name: grpc
        env:
        - name: ASPNETCORE_ENVIRONMENT
          value: "Production"
        livenessProbe:
          httpGet:
            path: /healthz
            port: 8080
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /healthz
            port: 8080
          initialDelaySeconds: 10
          periodSeconds: 5
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "1Gi"
            cpu: "500m"
---
apiVersion: v1
kind: Service
metadata:
  name: ${module}
  namespace: ${NAMESPACE}
spec:
  selector:
    app: ${module}
  ports:
  - name: http
    port: 80
    targetPort: 8080
    protocol: TCP
  - name: grpc
    port: 50051
    targetPort: 50051
    protocol: TCP
  type: ClusterIP
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: ${module}
  namespace: ${NAMESPACE}
  annotations:
    nginx.ingress.kubernetes.io/backend-protocol: "HTTP"
    nginx.ingress.kubernetes.io/enable-http2: "true"
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
spec:
  ingressClassName: nginx
  tls:
  - hosts:
    - ${module}.korenet.cloud
    secretName: wildcardcloudcert
  rules:
  - host: ${module}.korenet.cloud
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: ${module}
            port:
              number: 80
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: ${module}-grpc
  namespace: ${NAMESPACE}
  annotations:
    nginx.ingress.kubernetes.io/backend-protocol: "GRPC"
    nginx.ingress.kubernetes.io/enable-http2: "true"
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
spec:
  ingressClassName: nginx
  tls:
  - hosts:
    - grpc-${module}.korenet.cloud
    secretName: wildcardcloudcert
  rules:
  - host: grpc-${module}.korenet.cloud
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: ${module}
            port:
              number: 50051
EOF

  # Apply the manifest
  kubectl apply -f /tmp/${module}-deployment.yaml > /tmp/deploy_${module}.log 2>&1
  
  if [ $? -eq 0 ]; then
    echo "[${module}] ✓ Deployment successful"
    echo "SUCCESS" > /tmp/deploy_status_${module}.txt
  else
    echo "[${module}] ✗ Deployment failed"
    echo "FAILED" > /tmp/deploy_status_${module}.txt
  fi
}

# Start all deployments in parallel
echo "Starting parallel deployments..."
echo ""

for module in "${MODULES[@]}"; do
  deploy_module ${module} &
done

# Wait for all deployments to complete
wait

echo ""
echo "========================================="
echo "Deployment Summary"
echo "========================================="

for module in "${MODULES[@]}"; do
  status=$(cat /tmp/deploy_status_${module}.txt 2>/dev/null || echo "UNKNOWN")
  
  if [ "${status}" = "SUCCESS" ]; then
    echo "✓ ${module}"
  else
    echo "✗ ${module} (${status})"
  fi
done

echo ""
echo "Verify deployments: kubectl get pods -n ${NAMESPACE}"
