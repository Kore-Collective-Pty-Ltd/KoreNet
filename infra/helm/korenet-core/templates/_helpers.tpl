{{/*
Expand the name of the chart.
*/}}
{{- define "korenet-core.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "korenet-core.fullname" -}}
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
{{- define "korenet-core.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "korenet-core.labels" -}}
helm.sh/chart: {{ include "korenet-core.chart" . }}
{{ include "korenet-core.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
environment: {{ .Values.global.env }}
blockchain-mode: {{ .Values.global.blockchainMode }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "korenet-core.selectorLabels" -}}
app.kubernetes.io/name: {{ include "korenet-core.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "korenet-core.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "korenet-core.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
Image pull secrets
*/}}
{{- define "korenet-core.imagePullSecrets" -}}
{{- if .Values.global.imagePullSecrets }}
imagePullSecrets:
{{- range .Values.global.imagePullSecrets }}
  - name: {{ .name }}
{{- end }}
{{- end }}
{{- end }}

{{/*
Common environment variables
*/}}
{{- define "korenet-core.commonEnv" -}}
- name: ASPNETCORE_ENVIRONMENT
  value: {{ .Values.global.env }}
- name: BLOCKCHAIN_MODE
  value: {{ .Values.global.blockchainMode }}
- name: Azure__KeyVault__Uri
  value: {{ .Values.global.azure.vaultUri }}
{{- end }}

{{/*
Secret volume mounts for Key Vault CSI
*/}}
{{- define "korenet-core.secretVolumeMounts" -}}
- name: secrets-store
  mountPath: "/mnt/secrets-store"
  readOnly: true
{{- end }}

{{/*
Secret volumes for Key Vault CSI
*/}}
{{- define "korenet-core.secretVolumes" -}}
- name: secrets-store
  csi:
    driver: secrets-store.csi.k8s.io
    readOnly: true
    volumeAttributes:
      secretProviderClass: "azure-keyvault-secrets"
{{- end }}
