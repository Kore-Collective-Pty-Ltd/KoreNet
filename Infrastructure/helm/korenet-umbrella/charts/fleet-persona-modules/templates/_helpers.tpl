{{- define "fleet-persona-modules.labels" -}}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/part-of: korenet-fleet-persona
{{- end }}
