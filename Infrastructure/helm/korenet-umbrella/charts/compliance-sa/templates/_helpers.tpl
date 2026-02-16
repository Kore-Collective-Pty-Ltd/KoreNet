{{/*
Expand the name of the chart.
*/}}
{{- define "compliance-sa.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "compliance-sa.fullname" -}}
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
Common labels
*/}}
{{- define "compliance-sa.labels" -}}
helm.sh/chart: {{ include "compliance-sa.name" . }}-{{ .Chart.Version | replace "+" "_" }}
{{ include "compliance-sa.selectorLabels" . }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "compliance-sa.selectorLabels" -}}
app.kubernetes.io/name: {{ include "compliance-sa.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}
