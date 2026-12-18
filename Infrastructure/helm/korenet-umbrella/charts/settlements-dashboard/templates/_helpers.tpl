{{- define "settlements-dashboard.fullname" -}}
settlements-dashboard
{{- end }}

{{- define "settlements-dashboard.name" -}}
settlements-dashboard
{{- end }}

{{- define "settlements-dashboard.labels" -}}
app.kubernetes.io/name: settlements-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "settlements-dashboard.selectorLabels" -}}
app.kubernetes.io/name: settlements-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}
