{{- define "benjii-dashboard.fullname" -}}
benjii-dashboard
{{- end }}

{{- define "benjii-dashboard.name" -}}
benjii-dashboard
{{- end }}

{{- define "benjii-dashboard.labels" -}}
app.kubernetes.io/name: benjii-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "benjii-dashboard.selectorLabels" -}}
app.kubernetes.io/name: benjii-dashboard
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}
