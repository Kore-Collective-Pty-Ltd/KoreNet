{{/*
Expand the name of the chart.
*/}}
{{- define "card-pairing-portal.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "card-pairing-portal.fullname" -}}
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
{{- define "card-pairing-portal.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "card-pairing-portal.labels" -}}
helm.sh/chart: {{ include "card-pairing-portal.chart" . }}
{{ include "card-pairing-portal.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "card-pairing-portal.selectorLabels" -}}
app.kubernetes.io/name: {{ include "card-pairing-portal.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app: card-pairing-portal
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "card-pairing-portal.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "card-pairing-portal.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}
