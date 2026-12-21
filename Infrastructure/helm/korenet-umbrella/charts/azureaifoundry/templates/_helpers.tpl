{/*
Expand the name of the chart.
*/}
{{- define "azureaifoundry.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{/*
Create a default fully qualified app name.
*/}
{{- define "azureaifoundry.fullname" -}}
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
{{- define "azureaifoundry.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{/*
Common labels
*/}
{{- define "azureaifoundry.labels" -}}
helm.sh/chart: {{ include "azureaifoundry.chart" . }}
{{ include "azureaifoundry.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{/*
Selector labels
*/}
{{- define "azureaifoundry.selectorLabels" -}}
app.kubernetes.io/name: {{ include "azureaifoundry.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}

{/*
Create the name of the service account to use
*/}
{{- define "azureaifoundry.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "azureaifoundry.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}
