{{- define "native-chain-node.name" -}}
{{- .Chart.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "native-chain-node.fullname" -}}
{{- if .Values.fullnameOverride -}}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s" .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}

{{- define "native-chain-node.labels" -}}
app.kubernetes.io/name: {{ include "native-chain-node.fullname" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/part-of: universal-node-mesh
app.kubernetes.io/managed-by: {{ .Release.Service }}
chain: {{ .Values.chain }}
korenet.cloud/tier: {{ .Values.tier }}
{{- end -}}

{{- define "native-chain-node.selectorLabels" -}}
app.kubernetes.io/name: {{ include "native-chain-node.fullname" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{- define "native-chain-node.image" -}}
{{- if .Values.image.digest -}}
{{- printf "%s@%s" .Values.image.repository .Values.image.digest -}}
{{- else -}}
{{- printf "%s:%s" .Values.image.repository .Values.image.tag -}}
{{- end -}}
{{- end -}}

{{- define "native-chain-node.serviceAccountName" -}}
{{- if .Values.serviceAccount.name -}}
{{- .Values.serviceAccount.name -}}
{{- else -}}
{{- printf "%s-native-chain-node" (include "native-chain-node.fullname" .) -}}
{{- end -}}
{{- end -}}
