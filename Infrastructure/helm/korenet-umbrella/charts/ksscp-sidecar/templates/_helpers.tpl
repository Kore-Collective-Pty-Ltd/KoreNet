{{- define "ksscp-sidecar.fullname" -}}
{{- printf "ksscp-sidecar" -}}
{{- end -}}

{{- define "ksscp-sidecar.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}
