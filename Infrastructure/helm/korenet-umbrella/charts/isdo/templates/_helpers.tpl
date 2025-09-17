{{/*
Expand the name of the chart.
*/}}
<<<<<<<< HEAD:Infrastructure/helm/korenet-umbrella/charts/isdo/templates/_helpers.tpl
{{- define "isdo.name" -}}
========
{{- define "korebridge.name" -}}
>>>>>>>> origin/devin/1756670018-tls-http2-grpc-ingress-fixes:Infrastructure/helm/korenet-umbrella/charts/korebridge/templates/_helpers.tpl
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
We truncate at 63 chars because some Kubernetes name fields are limited to this (by the DNS naming spec).
If release name contains chart name it will be used as a full name.
*/}}
<<<<<<<< HEAD:Infrastructure/helm/korenet-umbrella/charts/isdo/templates/_helpers.tpl
{{- define "isdo.fullname" -}}
========
{{- define "korebridge.fullname" -}}
>>>>>>>> origin/devin/1756670018-tls-http2-grpc-ingress-fixes:Infrastructure/helm/korenet-umbrella/charts/korebridge/templates/_helpers.tpl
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
<<<<<<<< HEAD:Infrastructure/helm/korenet-umbrella/charts/isdo/templates/_helpers.tpl
{{- define "isdo.chart" -}}
========
{{- define "korebridge.chart" -}}
>>>>>>>> origin/devin/1756670018-tls-http2-grpc-ingress-fixes:Infrastructure/helm/korenet-umbrella/charts/korebridge/templates/_helpers.tpl
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
<<<<<<<< HEAD:Infrastructure/helm/korenet-umbrella/charts/isdo/templates/_helpers.tpl
{{- define "isdo.labels" -}}
helm.sh/chart: {{ include "isdo.chart" . }}
{{ include "isdo.selectorLabels" . }}
========
{{- define "korebridge.labels" -}}
helm.sh/chart: {{ include "korebridge.chart" . }}
{{ include "korebridge.selectorLabels" . }}
>>>>>>>> origin/devin/1756670018-tls-http2-grpc-ingress-fixes:Infrastructure/helm/korenet-umbrella/charts/korebridge/templates/_helpers.tpl
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
<<<<<<<< HEAD:Infrastructure/helm/korenet-umbrella/charts/isdo/templates/_helpers.tpl
{{- define "isdo.selectorLabels" -}}
app.kubernetes.io/name: {{ include "isdo.name" . }}
========
{{- define "korebridge.selectorLabels" -}}
app.kubernetes.io/name: {{ include "korebridge.name" . }}
>>>>>>>> origin/devin/1756670018-tls-http2-grpc-ingress-fixes:Infrastructure/helm/korenet-umbrella/charts/korebridge/templates/_helpers.tpl
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
<<<<<<<< HEAD:Infrastructure/helm/korenet-umbrella/charts/isdo/templates/_helpers.tpl
{{- define "isdo.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "isdo.fullname" .) .Values.serviceAccount.name }}
========
{{- define "korebridge.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "korebridge.fullname" .) .Values.serviceAccount.name }}
>>>>>>>> origin/devin/1756670018-tls-http2-grpc-ingress-fixes:Infrastructure/helm/korenet-umbrella/charts/korebridge/templates/_helpers.tpl
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}
