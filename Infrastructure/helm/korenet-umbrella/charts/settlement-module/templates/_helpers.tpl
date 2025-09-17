{{- define "settlement-module.name" -}}
settlement-module
{{- end -}}

{{- define "settlement-module.fullname" -}}
{{ printf "%s-%s" .Release.Name "settlement" | trunc 63 | trimSuffix "-" }}
{{- end -}}

{{- define "settlement-module.chart" -}}
{{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}
