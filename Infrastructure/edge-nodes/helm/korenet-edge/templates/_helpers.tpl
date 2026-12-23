{{/*
Expand the name of the chart.
*/}}
{{- define "korenet-edge.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "korenet-edge.fullname" -}}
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
{{- define "korenet-edge.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "korenet-edge.labels" -}}
helm.sh/chart: {{ include "korenet-edge.chart" . }}
{{ include "korenet-edge.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "korenet-edge.selectorLabels" -}}
app.kubernetes.io/name: {{ include "korenet-edge.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Regional suffix for canonical edge/bank/agent service names
(edge-/bank-/agent-<slug>-<region>). Defaults to the original
southafricanorth naming so existing SA releases render unchanged.
*/}}
{{- define "korenet-edge.bankRegion" -}}
{{- .Values.bank.region | default "southafricanorth" -}}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "korenet-edge.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "korenet-edge.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}
