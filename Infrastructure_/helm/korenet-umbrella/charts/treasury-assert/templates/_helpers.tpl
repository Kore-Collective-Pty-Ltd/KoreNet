{{/*
Expand the name of the chart.
*/}}
{{- define "treasury-assert.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "treasury-assert.fullname" -}}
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
{{- define "treasury-assert.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "treasury-assert.labels" -}}
helm.sh/chart: {{ include "treasury-assert.chart" . }}
{{ include "treasury-assert.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/part-of: korenet
app.kubernetes.io/component: treasury-override
{{- end }}

{{/*
Selector labels
*/}}
{{- define "treasury-assert.selectorLabels" -}}
app.kubernetes.io/name: {{ include "treasury-assert.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}
