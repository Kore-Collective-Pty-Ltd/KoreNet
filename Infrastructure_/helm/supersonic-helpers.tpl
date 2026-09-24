{{/*
Supersonic Environment Variables Template
This template automatically injects Supersonic optimization environment variables
into any deployment that includes blockchain, validator, bridge, or node components.
*/}}
{{- define "korenet.supersonicEnv" -}}
- name: SUPERSONIC_ENABLED
  value: "true"
- name: SUPERSONIC_PARALLEL_PROCESSING
  value: "true"
- name: SUPERSONIC_BATCH_SIZE
  value: {{ .Values.supersonic.batchSize | default "1000" | quote }}
- name: SUPERSONIC_CACHE_ENABLED
  value: "true"
- name: SUPERSONIC_COMPRESSION
  value: "true"
- name: SUPERSONIC_ASYNC_OPERATIONS
  value: "true"
- name: SUPERSONIC_PARALLEL_DOWNLOADS
  value: {{ .Values.supersonic.parallelDownloads | default "8" | quote }}
- name: SUPERSONIC_PARALLEL_VALIDATIONS
  value: {{ .Values.supersonic.parallelValidations | default "16" | quote }}
{{- end -}}

{{/*
Check if deployment should have Supersonic enabled
Returns true for blockchain-related services
*/}}
{{- define "korenet.isSupersonicEnabled" -}}
{{- $name := .Chart.Name | lower -}}
{{- if or (contains "validator" $name) (contains "bridge" $name) (contains "bitcoin" $name) (contains "ethereum" $name) (contains "blockchain" $name) (contains "node" $name) (contains "tron" $name) (contains "bsc" $name) (contains "polygon" $name) (contains "avalanche" $name) (contains "arbitrum" $name) (contains "korechain" $name) (contains "atomic" $name) (contains "flash" $name) (contains "swap" $name) -}}
true
{{- else -}}
false
{{- end -}}
{{- end -}}
