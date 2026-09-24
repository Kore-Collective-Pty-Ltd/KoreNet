{{- define "dex2.fullname" -}}
dex2
{{- end }}

{{- define "dex2.name" -}}
dex2
{{- end }}

{{- define "dex2.labels" -}}
app.kubernetes.io/name: dex2
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "dex2.selectorLabels" -}}
app.kubernetes.io/name: dex2
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}
