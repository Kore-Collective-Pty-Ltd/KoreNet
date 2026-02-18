{{- define "verify.name" -}}
verify
{{- end -}}

{{- define "verify.fullname" -}}
{{ printf "%s-%s" .Release.Name "verify" | trunc 63 | trimSuffix "-" }}
{{- end -}}

{{- define "verify.chart" -}}
{{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}
