#!/bin/bash
# Create Helm charts for all 11 UFG modules in parallel

set -e

VERSION="7.7.7"
CHART_DIR="Infrastructure/helm/korenet-umbrella/charts"

mkdir -p ${CHART_DIR}

MODULES=(
  "ufg:UFG"
  "ull:ULL"
  "liquiditycard:LiquidityCard"
  "cardprocessor:CardProcessor"
  "cardtokenvault:CardTokenVault"
  "escrow:Escrow"
  "ucc:UCC"
  "tokenization:Tokenization"
  "fx:FX"
  "onofframp:OnOffRamp"
  "kcsa:KCSA"
)

echo "Creating Helm charts for all 11 UFG modules in parallel (version ${VERSION})..."

for module_pair in "${MODULES[@]}"; do
  (
    IFS=':' read -r module_name module_display <<< "$module_pair"
    
    MODULE_CHART_DIR="${CHART_DIR}/${module_name}"
    mkdir -p ${MODULE_CHART_DIR}/templates
    
    # Create Chart.yaml
    cat > ${MODULE_CHART_DIR}/Chart.yaml << EOF
apiVersion: v2
name: ${module_name}
description: ${module_display} Module for KoreNet UFG System
type: application
version: ${VERSION}
appVersion: "${VERSION}"
maintainers:
  - name: Kore Collective
    email: dev@korechain.cloud
EOF

    # Create values.yaml
    cat > ${MODULE_CHART_DIR}/values.yaml << EOF
replicaCount: 3

image:
  repository: korenetsacr.azurecr.io/${module_name}
  pullPolicy: IfNotPresent
  tag: "${VERSION}"

imagePullSecrets:
  - name: acr-secret

serviceAccount:
  create: false
  name: "Korenet-deploy"

service:
  type: ClusterIP
  port: 80
  grpcPort: 50051

ingress:
  enabled: true
  className: nginx
  annotations:
    cert-manager.io/cluster-issuer: "letsencrypt-prod"
    nginx.ingress.kubernetes.io/backend-protocol: "GRPC"
    nginx.ingress.kubernetes.io/enable-http2: "true"
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
  hosts:
    - host: ${module_name}.korenet.cloud
      paths:
        - path: /
          pathType: Prefix
  tls:
    - secretName: wildcardcloudcert
      hosts:
        - ${module_name}.korenet.cloud

resources:
  limits:
    cpu: 2000m
    memory: 4Gi
  requests:
    cpu: 500m
    memory: 1Gi

autoscaling:
  enabled: true
  minReplicas: 3
  maxReplicas: 10
  targetCPUUtilizationPercentage: 80
  targetMemoryUtilizationPercentage: 80

env:
  - name: ASPNETCORE_ENVIRONMENT
    value: "Production"
  - name: ASPNETCORE_URLS
    value: "http://+:80;http://+:50051"
  # Azure SQL connection string, sourced from korenet-secrets (never inlined).
  - name: KORENET_SQL_CONNECTION_STRING
    valueFrom:
      secretKeyRef:
        name: korenet-secrets
        key: sql-connection-string
  - name: ConnectionStrings__Fabric
    valueFrom:
      secretKeyRef:
        name: korenet-secrets
        key: sql-connection-string

configMap:
  data:
    appsettings.Production.json: |
      {
        "Logging": {
          "LogLevel": {
            "Default": "Information",
            "Microsoft.AspNetCore": "Warning"
          }
        },
        "ConnectionStrings": {
          "Fabric": ""
        },
        "Fabric": {
          "GrpcEndpoint": "http://fabric-grpc.default.svc.cluster.local:50051"
        },
        "RabbitMQ": {
          "Host": "rabbitmq.default.svc.cluster.local",
          "Port": 5672
        },
        "Redis": {
          "ConnectionString": "korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False"
        }
      }
EOF

    # Create deployment.yaml
    cat > ${MODULE_CHART_DIR}/templates/deployment.yaml << 'EOF'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ include "chart.fullname" . }}
  labels:
    {{- include "chart.labels" . | nindent 4 }}
spec:
  {{- if not .Values.autoscaling.enabled }}
  replicas: {{ .Values.replicaCount }}
  {{- end }}
  selector:
    matchLabels:
      {{- include "chart.selectorLabels" . | nindent 6 }}
  template:
    metadata:
      labels:
        {{- include "chart.selectorLabels" . | nindent 8 }}
    spec:
      {{- with .Values.imagePullSecrets }}
      imagePullSecrets:
        {{- toYaml . | nindent 8 }}
      {{- end }}
      serviceAccountName: {{ .Values.serviceAccount.name }}
      containers:
      - name: {{ .Chart.Name }}
        image: "{{ .Values.image.repository }}:{{ .Values.image.tag | default .Chart.AppVersion }}"
        imagePullPolicy: {{ .Values.image.pullPolicy }}
        ports:
        - name: http
          containerPort: 80
          protocol: TCP
        - name: grpc
          containerPort: 50051
          protocol: TCP
        env:
        {{- toYaml .Values.env | nindent 8 }}
        resources:
          {{- toYaml .Values.resources | nindent 10 }}
        livenessProbe:
          httpGet:
            path: /health
            port: http
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: http
          initialDelaySeconds: 10
          periodSeconds: 5
EOF

    # Create service.yaml
    cat > ${MODULE_CHART_DIR}/templates/service.yaml << 'EOF'
apiVersion: v1
kind: Service
metadata:
  name: {{ include "chart.fullname" . }}
  labels:
    {{- include "chart.labels" . | nindent 4 }}
spec:
  type: {{ .Values.service.type }}
  ports:
    - port: {{ .Values.service.port }}
      targetPort: http
      protocol: TCP
      name: http
    - port: {{ .Values.service.grpcPort }}
      targetPort: grpc
      protocol: TCP
      name: grpc
  selector:
    {{- include "chart.selectorLabels" . | nindent 4 }}
EOF

    # Create ingress.yaml
    cat > ${MODULE_CHART_DIR}/templates/ingress.yaml << 'EOF'
{{- if .Values.ingress.enabled -}}
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: {{ include "chart.fullname" . }}
  labels:
    {{- include "chart.labels" . | nindent 4 }}
  {{- with .Values.ingress.annotations }}
  annotations:
    {{- toYaml . | nindent 4 }}
  {{- end }}
spec:
  ingressClassName: {{ .Values.ingress.className }}
  {{- if .Values.ingress.tls }}
  tls:
    {{- range .Values.ingress.tls }}
    - hosts:
        {{- range .hosts }}
        - {{ . | quote }}
        {{- end }}
      secretName: {{ .secretName }}
    {{- end }}
  {{- end }}
  rules:
    {{- range .Values.ingress.hosts }}
    - host: {{ .host | quote }}
      http:
        paths:
          {{- range .paths }}
          - path: {{ .path }}
            pathType: {{ .pathType }}
            backend:
              service:
                name: {{ include "chart.fullname" $ }}
                port:
                  number: {{ $.Values.service.grpcPort }}
          {{- end }}
    {{- end }}
{{- end }}
EOF

    # Create _helpers.tpl
    cat > ${MODULE_CHART_DIR}/templates/_helpers.tpl << 'EOF'
{{- define "chart.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "chart.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{- define "chart.labels" -}}
helm.sh/chart: {{ include "chart.name" . }}
{{ include "chart.selectorLabels" . }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "chart.selectorLabels" -}}
app.kubernetes.io/name: {{ include "chart.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}
EOF

    # Create hpa.yaml
    cat > ${MODULE_CHART_DIR}/templates/hpa.yaml << 'EOF'
{{- if .Values.autoscaling.enabled }}
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: {{ include "chart.fullname" . }}
  labels:
    {{- include "chart.labels" . | nindent 4 }}
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: {{ include "chart.fullname" . }}
  minReplicas: {{ .Values.autoscaling.minReplicas }}
  maxReplicas: {{ .Values.autoscaling.maxReplicas }}
  metrics:
  {{- if .Values.autoscaling.targetCPUUtilizationPercentage }}
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: {{ .Values.autoscaling.targetCPUUtilizationPercentage }}
  {{- end }}
  {{- if .Values.autoscaling.targetMemoryUtilizationPercentage }}
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: {{ .Values.autoscaling.targetMemoryUtilizationPercentage }}
  {{- end }}
{{- end }}
EOF

    echo "✓ Created Helm chart for ${module_name}"
  ) &
done

wait

echo "✓ All 11 Helm charts created successfully!"
