{{/*
Expand the name of the chart.
*/}}
{{- define "benjii-commandcenter.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "benjii-commandcenter.fullname" -}}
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

{{- define "benjii-commandcenter.labels" -}}
helm.sh/chart: {{ include "benjii-commandcenter.name" . }}
app.kubernetes.io/name: {{ include "benjii-commandcenter.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "benjii-commandcenter.selectorLabels" -}}
app.kubernetes.io/name: {{ include "benjii-commandcenter.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}
