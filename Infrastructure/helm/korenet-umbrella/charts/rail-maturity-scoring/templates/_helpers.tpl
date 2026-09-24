{{- define "rail-maturity-scoring.fullname" -}}
{{- printf "rail-maturity-scoring" -}}
{{- end -}}

{{- define "rail-maturity-scoring.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}
