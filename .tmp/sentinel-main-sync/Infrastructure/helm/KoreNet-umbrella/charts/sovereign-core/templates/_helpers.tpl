{{/*
Expand the name of the chart.
*/}}
{{- define "sovereign-core.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "sovereign-core.fullname" -}}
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
{{- define "sovereign-core.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "sovereign-core.labels" -}}
helm.sh/chart: {{ include "sovereign-core.chart" . }}
{{ include "sovereign-core.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/component: sovereign
app.kubernetes.io/part-of: kore-nation
{{- end }}

{{/*
Selector labels
*/}}
{{- define "sovereign-core.selectorLabels" -}}
app.kubernetes.io/name: {{ include "sovereign-core.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "sovereign-core.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "sovereign-core.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "korenet-deploy" .Values.serviceAccount.name }}
{{- end }}
{{- end }}
