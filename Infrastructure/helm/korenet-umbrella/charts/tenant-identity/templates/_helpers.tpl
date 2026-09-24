{{- define "tenant-identity.fullname" -}}
{{- printf "tenant-identity" -}}
{{- end -}}

{{- define "tenant-identity.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}
