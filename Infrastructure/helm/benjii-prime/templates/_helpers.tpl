{{- define "benjii-prime.name" -}}
{{- default "benjii-prime" .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "benjii-prime.fullname" -}}
{{- default (include "benjii-prime.name" .) .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "benjii-prime.labels" -}}
app.kubernetes.io/name: {{ include "benjii-prime.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/component: control-plane
app.kubernetes.io/part-of: korenet
app: {{ include "benjii-prime.name" . }}
{{- end -}}

{{- define "benjii-prime.selectorLabels" -}}
app: {{ include "benjii-prime.name" . }}
{{- end -}}

{{- define "benjii-prime.serviceAccountName" -}}
{{- if .Values.serviceAccount.create -}}
{{- default (include "benjii-prime.fullname" .) .Values.serviceAccount.name -}}
{{- else -}}
{{- default "default" .Values.serviceAccount.name -}}
{{- end -}}
{{- end -}}
