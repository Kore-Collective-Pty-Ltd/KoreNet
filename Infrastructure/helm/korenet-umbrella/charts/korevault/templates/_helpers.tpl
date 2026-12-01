{{- define "korevault.fullname" -}}
{{- printf "%s-%s" .Release.Name .Chart.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "korevault.labels" -}}
app.kubernetes.io/name: {{ .Chart.Name }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}

{{- define "korevault.image" -}}
{{- $img := .image -}}
{{- if not $img.tag }}{{ fail (printf "korevault.%s.image.tag is required" .component) }}{{ end -}}
{{- printf "%s:%s" $img.repository $img.tag -}}
{{- end -}}

{{/* Secret-backed env shared by every KoreVault pod. Values never enter Helm. */}}
{{- define "korevault.secretEnv" -}}
{{- $s := .Values.existingSecret -}}
{{- $k := .Values.secretKeys -}}
- name: KV_DB_DSN
  valueFrom:
    secretKeyRef:
      name: {{ $s }}
      key: {{ $k.dbDsn }}
- name: JWT_SECRET
  valueFrom:
    secretKeyRef:
      name: {{ $s }}
      key: {{ $k.jwtSecret }}
- name: HMAC_KEY
  valueFrom:
    secretKeyRef:
      name: {{ $s }}
      key: {{ $k.hmacKey }}
- name: JWT_KID
  valueFrom:
    secretKeyRef:
      name: {{ $s }}
      key: {{ $k.jwtKid }}
- name: HMAC_KID
  valueFrom:
    secretKeyRef:
      name: {{ $s }}
      key: {{ $k.hmacKid }}
{{- end -}}
