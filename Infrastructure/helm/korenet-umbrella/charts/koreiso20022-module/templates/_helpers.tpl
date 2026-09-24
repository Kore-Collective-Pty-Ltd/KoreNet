{/*
Expand the name of the chart.
*/}
{{- define "koreiso20022-module.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{/*
Create a default fully qualified app name.
*/}
{{- define "koreiso20022-module.fullname" -}}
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
{{- define "koreiso20022-module.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{/*
Common labels
*/}
{{- define "koreiso20022-module.labels" -}}
helm.sh/chart: {{ include "koreiso20022-module.chart" . }}
{{ include "koreiso20022-module.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{/*
Selector labels
*/}
{{- define "koreiso20022-module.selectorLabels" -}}
app.kubernetes.io/name: {{ include "koreiso20022-module.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}

{/*
Create the name of the service account to use
*/}
{{- define "koreiso20022-module.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "koreiso20022-module.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}
