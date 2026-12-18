{{- define "onboarding-portal.fullname" -}}
{{- printf "onboarding-portal" -}}
{{- end -}}

{{- define "onboarding-portal.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}
