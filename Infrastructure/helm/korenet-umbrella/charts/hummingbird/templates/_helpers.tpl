<<<<<<<< HEAD:Infrastructure/helm/korenet-umbrella/charts/hummingbird/templates/_helpers.tpl
{{/*
Expand the name of the chart.
*/}}
{{- define "chart.name" -}}
|||||||| b0bff08cb:Infrastructure/helm/korenet-umbrella/charts/korebridge/templates/_helpers.tpl
{{/*
Expand the name of the chart.
*/}}
{{- define "korebridge.name" -}}
========
{{- define "chart.name" -}}
>>>>>>>> origin/devin/1760428926-blockchain-monitor-service:Infrastructure/helm/korenet-umbrella/charts/korebridge/templates/_helpers.tpl
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

<<<<<<<< HEAD:Infrastructure/helm/korenet-umbrella/charts/hummingbird/templates/_helpers.tpl
{{/*
Create a default fully qualified app name.
*/}}
{{- define "chart.fullname" -}}
|||||||| b0bff08cb:Infrastructure/helm/korenet-umbrella/charts/korebridge/templates/_helpers.tpl
{{/*
Create a default fully qualified app name.
We truncate at 63 chars because some Kubernetes name fields are limited to this (by the DNS naming spec).
If release name contains chart name it will be used as a full name.
*/}}
{{- define "korebridge.fullname" -}}
========
{{- define "chart.fullname" -}}
>>>>>>>> origin/devin/1760428926-blockchain-monitor-service:Infrastructure/helm/korenet-umbrella/charts/korebridge/templates/_helpers.tpl
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- printf "%s" $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}

<<<<<<<< HEAD:Infrastructure/helm/korenet-umbrella/charts/hummingbird/templates/_helpers.tpl
{{/*
Create chart name and version as used by the chart label.
*/}}
{{- define "chart.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "chart.labels" -}}
helm.sh/chart: {{ include "chart.chart" . }}
{{ include "chart.selectorLabels" . }}
{{- if .Chart.AppVersion }}
|||||||| b0bff08cb:Infrastructure/helm/korenet-umbrella/charts/korebridge/templates/_helpers.tpl
{{/*
Create chart name and version as used by the chart label.
*/}}
{{- define "korebridge.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "korebridge.labels" -}}
helm.sh/chart: {{ include "korebridge.chart" . }}
{{ include "korebridge.selectorLabels" . }}
{{- if .Chart.AppVersion }}
========
{{- define "chart.labels" -}}
helm.sh/chart: {{ include "chart.name" . }}
{{ include "chart.selectorLabels" . }}
>>>>>>>> origin/devin/1760428926-blockchain-monitor-service:Infrastructure/helm/korenet-umbrella/charts/korebridge/templates/_helpers.tpl
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

<<<<<<<< HEAD:Infrastructure/helm/korenet-umbrella/charts/hummingbird/templates/_helpers.tpl
{{/*
Selector labels
*/}}
{{- define "chart.selectorLabels" -}}
app.kubernetes.io/name: {{ include "chart.name" . }}
|||||||| b0bff08cb:Infrastructure/helm/korenet-umbrella/charts/korebridge/templates/_helpers.tpl
{{/*
Selector labels
*/}}
{{- define "korebridge.selectorLabels" -}}
app.kubernetes.io/name: {{ include "korebridge.name" . }}
========
{{- define "chart.selectorLabels" -}}
app.kubernetes.io/name: {{ include "chart.name" . }}
>>>>>>>> origin/devin/1760428926-blockchain-monitor-service:Infrastructure/helm/korenet-umbrella/charts/korebridge/templates/_helpers.tpl
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}
<<<<<<<< HEAD:Infrastructure/helm/korenet-umbrella/charts/hummingbird/templates/_helpers.tpl

{{/*
Create the name of the service account to use
*/}}
{{- define "chart.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "chart.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}
|||||||| b0bff08cb:Infrastructure/helm/korenet-umbrella/charts/korebridge/templates/_helpers.tpl

{{/*
Create the name of the service account to use
*/}}
{{- define "korebridge.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "korebridge.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}
========
>>>>>>>> origin/devin/1760428926-blockchain-monitor-service:Infrastructure/helm/korenet-umbrella/charts/korebridge/templates/_helpers.tpl
