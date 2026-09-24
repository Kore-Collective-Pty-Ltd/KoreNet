{{- define "command-dashboard.fullname" -}}
{{- printf "command-dashboard" -}}
{{- end -}}

{{- define "command-dashboard.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}
