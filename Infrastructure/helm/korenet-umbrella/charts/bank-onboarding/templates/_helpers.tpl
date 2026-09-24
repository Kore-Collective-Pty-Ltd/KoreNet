{{- define "bank-onboarding.fullname" -}}
{{- printf "bank-onboarding" -}}
{{- end -}}

{{- define "bank-onboarding.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}
