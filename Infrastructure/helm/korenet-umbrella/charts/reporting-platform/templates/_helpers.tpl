{{- define "reporting-platform.fullname" -}}
{{- printf "reporting-platform" -}}
{{- end -}}

{{- define "reporting-platform.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}
