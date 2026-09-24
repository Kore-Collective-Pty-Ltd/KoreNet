{/*
Expand the name of the chart.
*/}
{{- define "korenet-api.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{/*
Create a default fully qualified app name.
*/}
{{- define "korenet-api.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{/*
Release-scoped Vector Zulu secret name prevents multiple CSI providers from
synchronizing different key sets into the same Kubernetes Secret.
*/}}
{{- define "korenet-api.vectorZuluSecretName" -}}
{{- default (printf "%s-vector-zulu-credentials" (include "korenet-api.fullname" .)) .Values.vectorZuluCredentials.secretName | trunc 63 | trimSuffix "-" }}
{{- end }}

{/*
Create chart name and version as used by the chart label.
*/}
{{- define "korenet-api.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{/*
Common labels
*/}
{{- define "korenet-api.labels" -}}
helm.sh/chart: {{ include "korenet-api.chart" . }}
{{ include "korenet-api.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{/*
Selector labels
*/}
{{- define "korenet-api.selectorLabels" -}}
app.kubernetes.io/name: {{ include "korenet-api.name" . }}
app.kubernetes.io/instance: {{ .Values.helmInstance | default .Release.Name }}
{{- end }}

{/*
Create the name of the service account to use
*/}
{{- define "korenet-api.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "korenet-api.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
Zero-trust mTLS ingress annotations for korenet-api.
Uses client-cert verification (fleet CA) instead of auth-url to avoid circular
self-validation. ZeroTrustMiddleware enforces all runtime checks in-process.
*/}}
{{- define "korenet-api.clientAuthAnnotations" -}}
{{- if .Values.ingress.clientAuth.enabled }}
nginx.ingress.kubernetes.io/auth-tls-secret: "{{ .Release.Namespace }}/{{ .Values.ingress.clientAuth.secretName }}"
nginx.ingress.kubernetes.io/auth-tls-verify-client: {{ .Values.ingress.clientAuth.verifyClient | default "optional" | quote }}
nginx.ingress.kubernetes.io/auth-tls-verify-depth: {{ .Values.ingress.clientAuth.verifyDepth | default 1 | quote }}
nginx.ingress.kubernetes.io/auth-tls-pass-certificate-to-upstream: {{ .Values.ingress.clientAuth.passCertToUpstream | default true | quote }}
{{- end }}
{{- end }}

{{- define "korenet-api.zeroTrustMtlsAnnotations" -}}
nginx.ingress.kubernetes.io/auth-tls-secret: "{{ .Release.Namespace }}/{{ .Values.ingress.clientAuth.secretName | default "ca-secret" }}"
{{- /*
  Edge mTLS is OPTIONAL, not mandatory: verify-client "on" makes nginx hard-reject every
  certless client on the public api.korenet.cloud host with "400 No required SSL certificate
  was sent" (an outage of the public API). Per this helper's own design intent, the edge must
  NOT reject before ZeroTrustMiddleware + LICK enforce zero-trust in-process. Honour
  values.ingress.clientAuth.verifyClient (default "optional"); certs are still verified and
  passed upstream when presented.
*/}}
nginx.ingress.kubernetes.io/auth-tls-verify-client: {{ .Values.ingress.clientAuth.verifyClient | default "optional" | quote }}
nginx.ingress.kubernetes.io/auth-tls-verify-depth: "2"
nginx.ingress.kubernetes.io/auth-tls-pass-certificate-to-upstream: "true"
nginx.ingress.kubernetes.io/enable-modsecurity: "true"
nginx.ingress.kubernetes.io/modsecurity-snippet: |
  SecRuleEngine On
  SecRequestBodyAccess On
  SecResponseBodyAccess Off
  SecAuditEngine RelevantOnly
nginx.ingress.kubernetes.io/limit-rps: "100"
nginx.ingress.kubernetes.io/limit-connections: "50"
nginx.ingress.kubernetes.io/ssl-redirect: "true"
nginx.ingress.kubernetes.io/force-ssl-redirect: "true"
nginx.ingress.kubernetes.io/configuration-snippet: |
  set $corr_id $http_x_correlation_id;
  if ($corr_id = "") { set $corr_id $request_id; }
  more_set_headers "X-Correlation-Id: $corr_id";
  more_set_headers "Strict-Transport-Security: max-age=63072000; includeSubDomains; preload";
  more_set_headers "X-Frame-Options: DENY";
  more_set_headers "X-Content-Type-Options: nosniff";
  more_set_headers "Referrer-Policy: no-referrer";
  more_set_headers "X-XSS-Protection: 1; mode=block";
  more_set_headers "Content-Security-Policy: default-src 'self'; frame-ancestors 'none'";
  more_set_headers "Permissions-Policy: geolocation=(), microphone=(), camera=()";
  more_set_headers "X-Zero-Trust-Gateway: korenet-nginx";
{{- end }}

{{/*
Sovereign external-runner ingress: optional mTLS at nginx edge so CI/scripts without
fleet client certs are not rejected (403) before ZeroTrustMiddleware + LICK in the API.
*/}}
{{- define "korenet-api.sovereignExternalIngressAnnotations" -}}
nginx.ingress.kubernetes.io/auth-tls-secret: "{{ .Release.Namespace }}/{{ .Values.ingress.clientAuth.secretName | default "korenetcloud" }}"
nginx.ingress.kubernetes.io/auth-tls-verify-client: "optional"
nginx.ingress.kubernetes.io/auth-tls-verify-depth: {{ .Values.ingress.clientAuth.verifyDepth | default 1 | quote }}
nginx.ingress.kubernetes.io/auth-tls-pass-certificate-to-upstream: {{ .Values.ingress.clientAuth.passCertToUpstream | default true | quote }}
nginx.ingress.kubernetes.io/ssl-redirect: "true"
nginx.ingress.kubernetes.io/force-ssl-redirect: "true"
nginx.ingress.kubernetes.io/backend-protocol: "HTTP"
nginx.ingress.kubernetes.io/proxy-read-timeout: "600"
nginx.ingress.kubernetes.io/proxy-send-timeout: "600"
nginx.ingress.kubernetes.io/proxy-connect-timeout: "30"
nginx.ingress.kubernetes.io/configuration-snippet: |
  set $corr_id $http_x_correlation_id;
  if ($corr_id = "") { set $corr_id $request_id; }
  more_set_headers "X-Correlation-Id: $corr_id";
  more_set_headers "X-Sovereign-External-Ingress: korenet-nginx-optional-mtls";
{{- end }}
