{{/*
Expand the name of the chart.
*/}}
{{- define "celestial-quantum-orchestrator.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "celestial-quantum-orchestrator.fullname" -}}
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
{{- define "celestial-quantum-orchestrator.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "celestial-quantum-orchestrator.labels" -}}
helm.sh/chart: {{ include "celestial-quantum-orchestrator.chart" . }}
{{ include "celestial-quantum-orchestrator.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
korenet.cloud/component: celestial-quantum-orchestrator
korenet.cloud/tier: orchestration
korenet.cloud/edition: genesis-celestial-quantum
{{- end }}

{{/*
Selector labels
*/}}
{{- define "celestial-quantum-orchestrator.selectorLabels" -}}
app.kubernetes.io/name: {{ include "celestial-quantum-orchestrator.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}

{{/*
Server-only selector labels (excludes CronJob pods)
*/}}
{{- define "celestial-quantum-orchestrator.selectorLabelsServer" -}}
app.kubernetes.io/name: {{ include "celestial-quantum-orchestrator.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
korenet.cloud/role: server
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "celestial-quantum-orchestrator.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "celestial-quantum-orchestrator.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}
