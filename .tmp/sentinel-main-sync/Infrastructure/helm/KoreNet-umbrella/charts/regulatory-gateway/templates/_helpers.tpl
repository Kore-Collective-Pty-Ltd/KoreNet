{{- define "chart.fullname" -}}
{{ .Release.Name }}-{{ .Chart.Name }}
{{- end }}
{{- define "chart.labels" -}}
app.kubernetes.io/name: {{ .Chart.Name }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}
{{- define "chart.selectorLabels" -}}
app.kubernetes.io/name: {{ .Chart.Name }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}

{{- define "regulatory-gateway.fullname" -}}
regulatory-gateway
{{- end }}

{{- define "regulatory-gateway.name" -}}
regulatory-gateway
{{- end }}

{{- define "regulatory-gateway.labels" -}}
app.kubernetes.io/name: regulatory-gateway
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "regulatory-gateway.selectorLabels" -}}
app.kubernetes.io/name: regulatory-gateway
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}
