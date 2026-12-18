{{- define "sentinel-chat.fullname" -}}
{{- printf "sentinel-chat" -}}
{{- end -}}

{{- define "sentinel-chat.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}
