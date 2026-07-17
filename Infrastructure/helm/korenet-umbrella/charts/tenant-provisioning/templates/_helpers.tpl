{{- define "tenant-provisioning.fullname" -}}
{{- printf "tenant-provisioning" -}}
{{- end -}}

{{- define "tenant-provisioning.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}
