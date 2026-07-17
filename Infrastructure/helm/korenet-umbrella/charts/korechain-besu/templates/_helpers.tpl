{{/*
Expand the name of the chart.
*/}}
{{- define "korechain-besu.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "korechain-besu.fullname" -}}
{{- if .Values.fullnameOverride -}}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- $name := default .Chart.Name .Values.nameOverride -}}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}

{{- define "korechain-besu.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "korechain-besu.labels" -}}
helm.sh/chart: {{ include "korechain-besu.chart" . }}
app.kubernetes.io/name: {{ include "korechain-besu.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/component: evm-execution
korenet.io/chain: korechain
korenet.io/chain-id: "{{ .Values.chain.chainId }}"
{{- end -}}

{{- define "korechain-besu.selectorLabels" -}}
app.kubernetes.io/name: {{ include "korechain-besu.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end -}}

{{- define "korechain-besu.serviceAccountName" -}}
{{- if .Values.serviceAccount.create -}}
{{- default (include "korechain-besu.fullname" .) .Values.serviceAccount.name -}}
{{- else -}}
{{- default "default" .Values.serviceAccount.name -}}
{{- end -}}
{{- end -}}
