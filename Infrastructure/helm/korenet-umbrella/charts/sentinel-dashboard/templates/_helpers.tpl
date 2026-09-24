{{- define "sentinel-dashboard.fullname" -}}
sentinel-dashboard
{{- end }}

{{- define "sentinel-dashboard.name" -}}
sentinel-dashboard
{{- end }}

{{- define "sentinel-dashboard.labels" -}}
app.kubernetes.io/name: sentinel-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "sentinel-dashboard.selectorLabels" -}}
app.kubernetes.io/name: sentinel-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}
