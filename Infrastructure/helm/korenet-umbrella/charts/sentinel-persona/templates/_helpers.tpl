{{- define "sentinel-persona.fullname" -}}
{{- .Release.Name }}-sentinel-persona
{{- end }}

{{- define "sentinel-persona.labels" -}}
app.kubernetes.io/name: sentinel-persona
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "sentinel-persona.selectorLabels" -}}
app.kubernetes.io/name: sentinel-persona
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}
