{{/*
Expand the name of the chart.
*/}}
{{- define "teams-integration.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
We truncate at 63 chars because some Kubernetes name fields are limited to this (by the DNS naming spec).
If release name contains chart name it will be used as a full name.
*/}}
{{- define "teams-integration.fullname" -}}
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
{{- define "teams-integration.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "teams-integration.labels" -}}
helm.sh/chart: {{ include "teams-integration.chart" . }}
{{ include "teams-integration.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "teams-integration.selectorLabels" -}}
app.kubernetes.io/name: {{ include "teams-integration.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}

{{/*
Key Vault CSI user-assigned identity (must match cluster KV accessor; korenet-deploy SA).
*/}}
{{- define "teams-integration.kvClientId" -}}
{{- ((.Values.global | default dict).workloadIdentity | default dict).clientId | default .Values.botAgents.secretProvider.clientID | default "71ab2b92-a0c1-4c66-a3c7-868df99a822b" -}}
{{- end }}

{{/*
Key Vault secret name for a Teams bot password (benjii uses legacy teams-benjii-secret).
*/}}
{{- define "teams-integration.botKvSecretName" -}}
{{- if eq .slug "benjii" -}}
teams-benjii-secret
{{- else -}}
teams-bot-{{ .slug }}-secret
{{- end -}}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "teams-integration.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "teams-integration.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}
