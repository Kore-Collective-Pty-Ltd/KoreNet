{{- define "settlement.name" -}}
settlement
{{- end -}}

{{- define "settlement.fullname" -}}
{{ printf "%s-%s" .Release.Name "settlement" | trunc 63 | trimSuffix "-" }}
{{- end -}}

{{- define "settlement.chart" -}}
{{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}
