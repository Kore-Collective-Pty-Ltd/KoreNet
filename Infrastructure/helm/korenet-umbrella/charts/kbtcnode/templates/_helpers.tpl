{{/*
Expand the name of the chart.
*/}}
{{- define "kbtcnode.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "kbtcnode.fullname" -}}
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
Chart label
*/}}
{{- define "kbtcnode.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "kbtcnode.labels" -}}
helm.sh/chart: {{ include "kbtcnode.chart" . }}
{{ include "kbtcnode.selectorLabels" . }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
korenet.io/component: bitcoin-node
korenet.io/network: {{ .Values.network | quote }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "kbtcnode.selectorLabels" -}}
app.kubernetes.io/name: {{ include "kbtcnode.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}

{{/*
Service account name
*/}}
{{- define "kbtcnode.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "kbtcnode.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
Namespace — uses namespaceOverride if set, else release namespace
*/}}
{{- define "kbtcnode.namespace" -}}
{{- if .Values.namespaceOverride }}
{{- .Values.namespaceOverride }}
{{- else }}
{{- .Release.Namespace }}
{{- end }}
{{- end }}

{{/*
RPC probe command (uses creds from env vars set by the secret)
*/}}
{{- define "kbtcnode.rpcProbeCmd" -}}
- bitcoin-cli
- -rpcuser=$(KOREBTC_RPC_USER)
- -rpcpassword=$(KOREBTC_RPC_PASSWORD)
- -rpcport={{ .Values.service.rpcPort }}
- -rpcconnect=127.0.0.1
- getblockchaininfo
{{- end }}
