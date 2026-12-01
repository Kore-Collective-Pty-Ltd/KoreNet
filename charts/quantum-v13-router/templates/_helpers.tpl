{{/* Standalone helpers — umbrella root templates/_helpers.tpl is missing;
     these defs let this subchart render independently of it. */}}
{{- define "korenet.fullname" -}}{{- .Release.Name }}{{- end -}}
{{- define "korenet.labels" -}}
app.kubernetes.io/name: {{ .Chart.Name }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}
{{- define "korenet.selectorLabels" -}}
app.kubernetes.io/name: {{ .Chart.Name }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}
{{- define "korenet.serviceAccountName" -}}default{{- end -}}
