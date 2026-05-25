{{- define "compliance-dashboard.fullname" -}}
compliance-dashboard
{{- end }}

{{- define "compliance-dashboard.name" -}}
compliance-dashboard
{{- end }}

{{- define "compliance-dashboard.labels" -}}
app.kubernetes.io/name: compliance-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "compliance-dashboard.selectorLabels" -}}
app.kubernetes.io/name: compliance-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}
