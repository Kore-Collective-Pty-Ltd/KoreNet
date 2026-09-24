{{/*
Expand the name of the chart.
*/}}
{{- define "koreone-card-issuance.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
We truncate at 63 chars because some Kubernetes name fields are limited to this (by the DNS naming spec).
If release name contains chart name it will be used as a full name.
*/}}
{{- define "koreone-card-issuance.fullname" -}}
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
{{- define "koreone-card-issuance.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "koreone-card-issuance.labels" -}}
helm.sh/chart: {{ include "koreone-card-issuance.chart" . }}
{{ include "koreone-card-issuance.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/part-of: korenet
app.kubernetes.io/component: card-issuance
{{- end }}

{{/*
Selector labels
*/}}
{{- define "koreone-card-issuance.selectorLabels" -}}
app.kubernetes.io/name: {{ include "koreone-card-issuance.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "koreone-card-issuance.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "koreone-card-issuance.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
Normalize env values so templates can consume either a map or a list of name/value entries.
*/}}
{{- define "koreone-card-issuance.envMap" -}}
{{- $envMap := dict -}}
{{- if kindIs "slice" .Values.env -}}
{{- range .Values.env }}
{{- $_ := set $envMap .name .value -}}
{{- end -}}
{{- else if kindIs "map" .Values.env -}}
{{- range $key, $value := .Values.env }}
{{- $_ := set $envMap $key $value -}}
{{- end -}}
{{- end -}}
{{- toYaml $envMap -}}
{{- end -}}
