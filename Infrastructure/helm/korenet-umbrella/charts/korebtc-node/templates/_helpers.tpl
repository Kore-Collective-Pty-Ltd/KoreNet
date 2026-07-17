{{/* Common helpers for korebtc-node chart */}}

{{- define "korebtc-node.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "korebtc-node.fullname" -}}
{{- if .Values.fullnameOverride -}}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- $name := default .Chart.Name .Values.nameOverride -}}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}

{{- define "korebtc-node.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "korebtc-node.labels" -}}
helm.sh/chart: {{ include "korebtc-node.chart" . }}
app.kubernetes.io/name: {{ include "korebtc-node.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/component: korebtc-node
app.kubernetes.io/part-of: korenet-umbrella
korenet.cloud/chain: korebtc
korenet.cloud/sovereign: "true"
{{- end -}}

{{- define "korebtc-node.selectorLabels" -}}
app.kubernetes.io/name: {{ include "korebtc-node.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end -}}

{{- define "korebtc-node.serviceAccountName" -}}
{{- if .Values.serviceAccount.create -}}
{{- default (include "korebtc-node.fullname" .) .Values.serviceAccount.name -}}
{{- else -}}
{{- default "default" .Values.serviceAccount.name -}}
{{- end -}}
{{- end -}}
