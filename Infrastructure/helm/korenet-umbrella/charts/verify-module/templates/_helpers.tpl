{{- define "verify-module.name" -}}
verify-module
{{- end -}}

{{- define "verify-module.fullname" -}}
{{ printf "%s-%s" .Release.Name "verify" | trunc 63 | trimSuffix "-" }}
{{- end -}}

{{- define "verify-module.chart" -}}
{{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}
