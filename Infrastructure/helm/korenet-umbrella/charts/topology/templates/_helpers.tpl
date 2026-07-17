{{- define "topology.fullname" -}}
{{- .Release.Name }}-topology
{{- end }}

{{- define "topology.labels" -}}
app.kubernetes.io/name: topology
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "topology.selectorLabels" -}}
app.kubernetes.io/name: topology
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}
