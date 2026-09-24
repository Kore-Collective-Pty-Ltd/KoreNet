{{- define "korechain-blockscout.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "korechain-blockscout.fullname" -}}
{{- if .Values.fullnameOverride -}}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- $name := default .Chart.Name .Values.nameOverride -}}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}

{{- define "korechain-blockscout.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "korechain-blockscout.labels" -}}
helm.sh/chart: {{ include "korechain-blockscout.chart" . }}
app.kubernetes.io/name: {{ include "korechain-blockscout.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/component: block-explorer
korenet.io/chain: korechain
korenet.io/chain-id: "7777"
{{- end -}}

{{- define "korechain-blockscout.selectorLabels" -}}
app.kubernetes.io/name: {{ include "korechain-blockscout.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end -}}

{{- define "korechain-blockscout.backendSelectorLabels" -}}
{{- include "korechain-blockscout.selectorLabels" . }}
app.kubernetes.io/part: backend
{{- end -}}

{{- define "korechain-blockscout.frontendSelectorLabels" -}}
{{- include "korechain-blockscout.selectorLabels" . }}
app.kubernetes.io/part: frontend
{{- end -}}

{{- define "korechain-blockscout.serviceAccountName" -}}
{{- if .Values.serviceAccount.create -}}
{{- default (include "korechain-blockscout.fullname" .) .Values.serviceAccount.name -}}
{{- else -}}
{{- default "default" .Values.serviceAccount.name -}}
{{- end -}}
{{- end -}}
