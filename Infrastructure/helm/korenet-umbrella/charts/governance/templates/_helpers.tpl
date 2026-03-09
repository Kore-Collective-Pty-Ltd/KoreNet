{{- define "governance.fullname" -}}
{{- .Release.Name }}-governance
{{- end }}

{{- define "governance.labels" -}}
app.kubernetes.io/name: governance
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "governance.selectorLabels" -}}
app.kubernetes.io/name: governance
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}
