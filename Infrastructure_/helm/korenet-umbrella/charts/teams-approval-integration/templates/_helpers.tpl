{{/*
Expand the name of the chart.
*/}}
{{- define "teams-approval-integration.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "teams-approval-integration.fullname" -}}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "teams-approval-integration.labels" -}}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{ include "teams-approval-integration.selectorLabels" . }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "teams-approval-integration.selectorLabels" -}}
app.kubernetes.io/name: {{ include "teams-approval-integration.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}
