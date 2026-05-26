{{- define "dex-dashboard.fullname" -}}
dex-dashboard
{{- end }}

{{- define "dex-dashboard.name" -}}
dex-dashboard
{{- end }}

{{- define "dex-dashboard.labels" -}}
app.kubernetes.io/name: dex-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "dex-dashboard.selectorLabels" -}}
app.kubernetes.io/name: dex-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}
