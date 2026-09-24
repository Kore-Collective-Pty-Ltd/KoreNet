{{/* Common labels for all Agent OS Foundation resources. */}}
{{- define "aof.labels" -}}
app.kubernetes.io/part-of: agent-os-foundation
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}
