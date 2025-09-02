{{/*
Expand the name of the chart.
*/}}
{{- define "korevault-module.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
We truncate at 63 chars because some Kubernetes name fields are limited to this (by the DNS naming spec).
If release name contains chart name it will be used as a full name.
*/}}
{{- define "korevault-module.fullname" -}}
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
{{- define "korevault-module.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "korevault-module.labels" -}}
helm.sh/chart: {{ include "korevault-module.chart" . }}
{{ include "korevault-module.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "korevault-module.selectorLabels" -}}
app.kubernetes.io/name: {{ include "korevault-module.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "korevault-module.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "korevault-module.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
KoreVault API fullname
*/}}
{{- define "korevault-module.api.fullname" -}}
{{- printf "%s-api" (include "korevault-module.fullname" .) }}
{{- end }}

{{/*
KoreVault Worker fullname
*/}}
{{- define "korevault-module.worker.fullname" -}}
{{- printf "%s-worker" (include "korevault-module.fullname" .) }}
{{- end }}
