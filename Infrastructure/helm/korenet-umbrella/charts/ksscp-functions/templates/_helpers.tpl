{{- define "ksscp-functions.fullname" -}}
{{- printf "ksscp-functions" -}}
{{- end -}}

{{- define "ksscp-functions.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}
