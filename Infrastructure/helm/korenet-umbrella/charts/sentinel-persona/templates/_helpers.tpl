{/*
Expand the name of the chart.
*/}
{{- define "sentinel-persona.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{/*
Create a default fully qualified app name.
*/}
{{- define "sentinel-persona.fullname" -}}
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

{/*
Create chart name and version as used by the chart label.
*/}
{{- define "sentinel-persona.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{/*
Common labels
*/}
{{- define "sentinel-persona.labels" -}}
helm.sh/chart: {{ include "sentinel-persona.chart" . }}
{{ include "sentinel-persona.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{/*
Selector labels
*/}
{{- define "sentinel-persona.selectorLabels" -}}
app.kubernetes.io/name: {{ include "sentinel-persona.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{/*
Create the name of the service account to use
*/}
{{- define "sentinel-persona.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "sentinel-persona.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}
