{{- define "one-dashboard.fullname" -}}
one-dashboard
{{- end }}

{{- define "one-dashboard.name" -}}
one-dashboard
{{- end }}

{{- define "one-dashboard.labels" -}}
app.kubernetes.io/name: one-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "one-dashboard.selectorLabels" -}}
app.kubernetes.io/name: one-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}
