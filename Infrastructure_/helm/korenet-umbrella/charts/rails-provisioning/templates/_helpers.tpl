{{- define "rails-provisioning.fullname" -}}
{{- printf "rails-provisioning" -}}
{{- end -}}

{{- define "rails-provisioning.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}
