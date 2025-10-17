<<<<<<<< HEAD:Infrastructure/helm/korenet-umbrella/charts/korenation/templates/_helpers.tpl
{{/*
Expand the name of the chart.
*/}}
{{- define "chart.name" -}}
|||||||| b0bff08cb:Infrastructure/helm/korenet-umbrella/charts/koredoctor/templates/_helpers.tpl
{{/*
Expand the name of the chart.
*/}}
{{- define "koredoctor.name" -}}
========
{{- define "chart.name" -}}
>>>>>>>> origin/devin/1760428926-blockchain-monitor-service:Infrastructure/helm/korenet-umbrella/charts/koredoctor/templates/_helpers.tpl
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

<<<<<<<< HEAD:Infrastructure/helm/korenet-umbrella/charts/korenation/templates/_helpers.tpl
{{/*
Create a default fully qualified app name.
*/}}
{{- define "chart.fullname" -}}
|||||||| b0bff08cb:Infrastructure/helm/korenet-umbrella/charts/koredoctor/templates/_helpers.tpl
{{/*
Create a default fully qualified app name.
We truncate at 63 chars because some Kubernetes name fields are limited to this (by the DNS naming spec).
If release name contains chart name it will be used as a full name.
*/}}
{{- define "koredoctor.fullname" -}}
========
{{- define "chart.fullname" -}}
>>>>>>>> origin/devin/1760428926-blockchain-monitor-service:Infrastructure/helm/korenet-umbrella/charts/koredoctor/templates/_helpers.tpl
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- printf "%s" $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}

<<<<<<<< HEAD:Infrastructure/helm/korenet-umbrella/charts/korenation/templates/_helpers.tpl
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
|||||||| b0bff08cb:Infrastructure/helm/korenet-umbrella/charts/koredoctor/templates/_helpers.tpl
{{/*
Create chart name and version as used by the chart label.
*/}}
{{- define "koredoctor.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "koredoctor.labels" -}}
helm.sh/chart: {{ include "koredoctor.chart" . }}
{{ include "koredoctor.selectorLabels" . }}
{{- if .Chart.AppVersion }}
========
{{- define "chart.labels" -}}
helm.sh/chart: {{ include "chart.name" . }}
{{ include "chart.selectorLabels" . }}
>>>>>>>> origin/devin/1760428926-blockchain-monitor-service:Infrastructure/helm/korenet-umbrella/charts/koredoctor/templates/_helpers.tpl
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

<<<<<<<< HEAD:Infrastructure/helm/korenet-umbrella/charts/korenation/templates/_helpers.tpl
{{/*
Selector labels
*/}}
{{- define "chart.selectorLabels" -}}
app.kubernetes.io/name: {{ include "chart.name" . }}
|||||||| b0bff08cb:Infrastructure/helm/korenet-umbrella/charts/koredoctor/templates/_helpers.tpl
{{/*
Selector labels
*/}}
{{- define "koredoctor.selectorLabels" -}}
app.kubernetes.io/name: {{ include "koredoctor.name" . }}
========
{{- define "chart.selectorLabels" -}}
app.kubernetes.io/name: {{ include "chart.name" . }}
>>>>>>>> origin/devin/1760428926-blockchain-monitor-service:Infrastructure/helm/korenet-umbrella/charts/koredoctor/templates/_helpers.tpl
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}
<<<<<<<< HEAD:Infrastructure/helm/korenet-umbrella/charts/korenation/templates/_helpers.tpl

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
|||||||| b0bff08cb:Infrastructure/helm/korenet-umbrella/charts/koredoctor/templates/_helpers.tpl

{{/*
Create the name of the service account to use
*/}}
{{- define "koredoctor.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "koredoctor.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}
========
>>>>>>>> origin/devin/1760428926-blockchain-monitor-service:Infrastructure/helm/korenet-umbrella/charts/koredoctor/templates/_helpers.tpl
