{{- define "omegaomega-korenet-portal.name" -}}
omegaomega-korenet-portal
{{- end }}

{{- define "omegaomega-korenet-portal.fullname" -}}
{{ printf "%s-%s" .Release.Name (include "omegaomega-korenet-portal.name" .) | trunc 63 | trimSuffix "-" }}
{{- end }}
