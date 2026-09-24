{{- define "universal-settlement.fullname" -}}
{{- printf "universal-settlement" -}}
{{- end -}}

{{- define "universal-settlement.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}
