{{- define "bank-dashboard.fullname" -}}
bank-dashboard
{{- end }}

{{- define "bank-dashboard.name" -}}
bank-dashboard
{{- end }}

{{- define "bank-dashboard.labels" -}}
app.kubernetes.io/name: bank-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "bank-dashboard.selectorLabels" -}}
app.kubernetes.io/name: bank-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}
