{{- define "transaction-gate.fullname" -}}
{{- .Release.Name }}-transaction-gate
{{- end }}

{{- define "transaction-gate.labels" -}}
app.kubernetes.io/name: transaction-gate
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "transaction-gate.selectorLabels" -}}
app.kubernetes.io/name: transaction-gate
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}
