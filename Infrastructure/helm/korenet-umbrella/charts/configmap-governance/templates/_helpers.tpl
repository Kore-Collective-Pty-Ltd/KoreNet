{{- define "configmap-governance.fullname" -}}
{{- printf "configmap-governance" -}}
{{- end -}}

{{- define "configmap-governance.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}
