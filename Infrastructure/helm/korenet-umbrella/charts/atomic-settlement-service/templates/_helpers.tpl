{{/*
Expand the name of the chart.
*/}}
{{- define "atomic-settlement-service.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "atomic-settlement-service.fullname" -}}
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

{{- define "atomic-settlement-service.labels" -}}
helm.sh/chart: {{ include "atomic-settlement-service.name" . }}
app.kubernetes.io/name: {{ include "atomic-settlement-service.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "atomic-settlement-service.selectorLabels" -}}
app.kubernetes.io/name: {{ include "atomic-settlement-service.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}
