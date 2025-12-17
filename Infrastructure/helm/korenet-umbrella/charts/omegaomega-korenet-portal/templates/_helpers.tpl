{{- define "omegaomega-korenet-portal.name" -}}
omegaomega-korenet-portal
{{- end }}

{{- define "omegaomega-korenet-portal.fullname" -}}
{{ printf "%s-%s" .Release.Name (include "omegaomega-korenet-portal.name" .) | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "omegaomega-korenet-portal.labels" -}}
helm.sh/chart: {{ include "omegaomega-korenet-portal.name" . }}
app.kubernetes.io/name: {{ include "omegaomega-korenet-portal.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | default "7.7.7" | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "omegaomega-korenet-portal.selectorLabels" -}}
app.kubernetes.io/name: {{ include "omegaomega-korenet-portal.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}
