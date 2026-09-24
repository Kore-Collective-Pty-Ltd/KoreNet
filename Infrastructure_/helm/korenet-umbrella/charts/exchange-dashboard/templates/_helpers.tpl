{{- define "exchange-dashboard.fullname" -}}
exchange-dashboard
{{- end }}

{{- define "exchange-dashboard.name" -}}
exchange-dashboard
{{- end }}

{{- define "exchange-dashboard.labels" -}}
app.kubernetes.io/name: exchange-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "exchange-dashboard.selectorLabels" -}}
app.kubernetes.io/name: exchange-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}
