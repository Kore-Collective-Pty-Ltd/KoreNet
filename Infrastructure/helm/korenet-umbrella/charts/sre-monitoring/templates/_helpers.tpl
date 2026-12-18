{{- define "sre-monitoring.fullname" -}}
{{- printf "sre-monitoring" -}}
{{- end -}}

{{- define "sre-monitoring.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}
