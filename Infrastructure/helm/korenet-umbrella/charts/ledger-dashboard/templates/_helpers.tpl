{{- define "ledger-dashboard.fullname" -}}
ledger-dashboard
{{- end }}

{{- define "ledger-dashboard.name" -}}
ledger-dashboard
{{- end }}

{{- define "ledger-dashboard.labels" -}}
app.kubernetes.io/name: ledger-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "ledger-dashboard.selectorLabels" -}}
app.kubernetes.io/name: ledger-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}
