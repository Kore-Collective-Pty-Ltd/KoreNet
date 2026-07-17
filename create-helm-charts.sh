#!/bin/bash


set -e

CHARTS_DIR="/home/ubuntu/repos/KoreNet/Infrastructure/helm/korenet-umbrella/charts"

echo "======================================"
echo "Creating Helm Charts for New Services"
echo "Version: 7.7.7"
echo "======================================"

create_helm_chart() {
    local SERVICE_NAME=$1
    local SERVICE_PORT=$2
    local SERVICE_DESC=$3
    local IMAGE_TAG=${4:-7.7.7}
    
    echo ""
    echo "Creating Helm chart for $SERVICE_NAME..."
    
    local CHART_DIR="$CHARTS_DIR/$SERVICE_NAME"
    mkdir -p "$CHART_DIR/templates"
    
    cat > "$CHART_DIR/Chart.yaml" <<EOF
apiVersion: v2
name: $SERVICE_NAME
description: $SERVICE_DESC
type: application
version: 7.7.7
appVersion: "7.7.7"
EOF

    cat > "$CHART_DIR/values.yaml" <<EOF
replicaCount: 2

image:
  repository: korenetsacr.azurecr.io/korenet/${SERVICE_NAME}
  pullPolicy: Always
  tag: "${IMAGE_TAG}"

imagePullSecrets:
  - name: acr-secret

nameOverride: ""
fullnameOverride: ""

serviceAccount:
  create: true
  automount: true
  annotations: {}
  name: ""

podAnnotations: {}
podLabels: {}

podSecurityContext:
  runAsNonRoot: true
  runAsUser: 1000

securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop:
    - ALL
  readOnlyRootFilesystem: true

service:
  type: ClusterIP
  port: ${SERVICE_PORT}
  targetPort: ${SERVICE_PORT}
  name: http

ingress:
  enabled: true
  className: nginx
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/enable-http2: "true"
    nginx.ingress.kubernetes.io/backend-protocol: "GRPC"
  hosts:
    - host: ${SERVICE_NAME}.korenet.cloud
      paths:
        - path: /
          pathType: Prefix
  tls:
    - secretName: wildcardcloudcert
      hosts:
        - ${SERVICE_NAME}.korenet.cloud

resources:
  limits:
    cpu: 500m
    memory: 512Mi
  requests:
    cpu: 250m
    memory: 256Mi

livenessProbe:
  httpGet:
    path: /health
    port: ${SERVICE_PORT}
  initialDelaySeconds: 30
  periodSeconds: 10

readinessProbe:
  httpGet:
    path: /health
    port: ${SERVICE_PORT}
  initialDelaySeconds: 20
  periodSeconds: 10

autoscaling:
  enabled: false
  minReplicas: 2
  maxReplicas: 10
  targetCPUUtilizationPercentage: 80

volumes: []
volumeMounts: []

nodeSelector: {}
tolerations: []
affinity: {}

env:
  - name: ASPNETCORE_ENVIRONMENT
    value: "Production"
  - name: ASPNETCORE_URLS
    value: "http://+:${SERVICE_PORT}"
  - name: JWT__SecretKey
    valueFrom:
      secretKeyRef:
        name: korenet-secrets
        key: jwt-secret
  - name: JWT__Issuer
    value: "korenet.cloud"
  - name: JWT__Audience
    value: "api.korenet.cloud"
EOF

    cat > "$CHART_DIR/templates/deployment.yaml" <<'EOF'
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
      annotations:
        {{- with .Values.podAnnotations }}
        {{- toYaml . | nindent 8 }}
        {{- end }}
      labels:
        {{- include "chart.labels" . | nindent 8 }}
        {{- with .Values.podLabels }}
        {{- toYaml . | nindent 8 }}
        {{- end }}
    spec:
      {{- with .Values.imagePullSecrets }}
      imagePullSecrets:
        {{- toYaml . | nindent 8 }}
      {{- end }}
      serviceAccountName: {{ include "chart.serviceAccountName" . }}
      securityContext:
        {{- toYaml .Values.podSecurityContext | nindent 8 }}
      containers:
      - name: {{ .Chart.Name }}
        securityContext:
          {{- toYaml .Values.securityContext | nindent 12 }}
        image: "{{ .Values.image.repository }}:{{ .Values.image.tag | default .Chart.AppVersion }}"
        imagePullPolicy: {{ .Values.image.pullPolicy }}
        ports:
        - name: {{ .Values.service.name }}
          containerPort: {{ .Values.service.targetPort }}
          protocol: TCP
        env:
          {{- toYaml .Values.env | nindent 10 }}
        livenessProbe:
          {{- toYaml .Values.livenessProbe | nindent 10 }}
        readinessProbe:
          {{- toYaml .Values.readinessProbe | nindent 10 }}
        resources:
          {{- toYaml .Values.resources | nindent 10 }}
        {{- with .Values.volumeMounts }}
        volumeMounts:
          {{- toYaml . | nindent 10 }}
        {{- end }}
      {{- with .Values.volumes }}
      volumes:
        {{- toYaml . | nindent 8 }}
      {{- end }}
      {{- with .Values.nodeSelector }}
      nodeSelector:
        {{- toYaml . | nindent 8 }}
      {{- end }}
      {{- with .Values.affinity }}
      affinity:
        {{- toYaml . | nindent 8 }}
      {{- end }}
      {{- with .Values.tolerations }}
      tolerations:
        {{- toYaml . | nindent 8 }}
      {{- end }}
EOF

    cat > "$CHART_DIR/templates/service.yaml" <<'EOF'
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
      targetPort: {{ .Values.service.targetPort }}
      protocol: TCP
      name: {{ .Values.service.name }}
  selector:
    {{- include "chart.selectorLabels" . | nindent 4 }}
EOF

    cat > "$CHART_DIR/templates/ingress.yaml" <<'EOF'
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
                  number: {{ $.Values.service.port }}
          {{- end }}
    {{- end }}
{{- end }}
EOF

    cat > "$CHART_DIR/templates/serviceaccount.yaml" <<'EOF'
{{- if .Values.serviceAccount.create -}}
apiVersion: v1
kind: ServiceAccount
metadata:
  name: {{ include "chart.serviceAccountName" . }}
  labels:
    {{- include "chart.labels" . | nindent 4 }}
  {{- with .Values.serviceAccount.annotations }}
  annotations:
    {{- toYaml . | nindent 4 }}
  {{- end }}
automountServiceAccountToken: {{ .Values.serviceAccount.automount }}
{{- end }}
EOF

    cat > "$CHART_DIR/templates/_helpers.tpl" <<'EOF'
{{/*
Expand the name of the chart.
*/}}
{{- define "chart.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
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

{{/*
Create chart name and version as used by the chart label.
*/}}
{{- define "chart.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "chart.labels" -}}
helm.sh/chart: {{ include "chart.chart" . }}
{{ include "chart.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "chart.selectorLabels" -}}
app.kubernetes.io/name: {{ include "chart.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "chart.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "chart.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}
EOF

    echo "✓ Created Helm chart for $SERVICE_NAME"
}

create_helm_chart "hummingbird" 5020 "Transaction tracing and monitoring service with L1-L6 deep traces"
create_helm_chart "watchdog" 5021 "System monitoring and health check service for KoreNet infrastructure"
create_helm_chart "apikoremesh" 5022 "Global API mesh routing and load balancing service"
create_helm_chart "globalmesh" 5023 "Global mesh dashboard and topology visualization service"
create_helm_chart "korenation" 5024 "Sovereign nation services and governance management"
create_helm_chart "one-korenet" 5025 "Global unified dashboard for KoreNet operations"
create_helm_chart "quantum-handshake" 5026 "Post-quantum cryptographic handshake service"

echo ""
echo "======================================"
echo "✅ All Helm Charts Created!"
echo "======================================"
echo ""
echo "Created charts for:"
echo "  - hummingbird (Transaction Tracing)"
echo "  - watchdog (System Monitoring)"
echo "  - apikoremesh (API Mesh Routing)"
echo "  - globalmesh (Global Dashboard)"
echo "  - korenation (Sovereign Services)"
echo "  - one-korenet (Unified Dashboard)"
echo "  - quantum-handshake (Quantum Security)"
echo ""
echo "All charts configured with:"
echo "  ✓ gRPC backend protocol"
echo "  ✓ HTTP/2 enabled"
echo "  ✓ TLS with wildcardcloudcert secret"
echo "  ✓ Health checks (liveness + readiness)"
echo "  ✓ Resource limits"
echo "  ✓ Security context"
echo "  ✓ Service accounts"
echo "  ✓ Ingress with Let's Encrypt"
echo ""
