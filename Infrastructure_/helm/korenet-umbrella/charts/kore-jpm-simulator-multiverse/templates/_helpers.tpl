{{/*
Expand the name of the chart.
*/}}
{{- define "kore-jpm-simulator-multiverse.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "kore-jpm-simulator-multiverse.fullname" -}}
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
{{- define "kore-jpm-simulator-multiverse.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "kore-jpm-simulator-multiverse.labels" -}}
helm.sh/chart: {{ include "kore-jpm-simulator-multiverse.chart" . }}
{{ include "kore-jpm-simulator-multiverse.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "kore-jpm-simulator-multiverse.selectorLabels" -}}
app.kubernetes.io/name: {{ include "kore-jpm-simulator-multiverse.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "kore-jpm-simulator-multiverse.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "kore-jpm-simulator-multiverse.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}
