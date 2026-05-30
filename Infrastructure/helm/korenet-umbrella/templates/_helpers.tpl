{{/*
Expand the name of the chart.
*/}}
{{- define "korenet-umbrella.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "korenet-umbrella.fullname" -}}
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
Create chart name and version as used by the chart label.
*/}}
{{- define "korenet-umbrella.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "korenet-umbrella.labels" -}}
helm.sh/chart: {{ include "korenet-umbrella.chart" . }}
{{ include "korenet-umbrella.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "korenet-umbrella.selectorLabels" -}}
app.kubernetes.io/name: {{ include "korenet-umbrella.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "korenet-umbrella.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "korenet-umbrella.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
Namespace helper
*/}}
{{- define "korenet-umbrella.namespace" -}}
{{- default .Release.Namespace .Values.namespace }}
{{- end }}

{{/*
Zero-trust ingress annotations — auth-url variant (all services except korenet-api).
nginx forwards original request headers to the validate endpoint; ZeroTrustMiddleware
enforces the check there. 2xx → allow; 4xx → block. Rate-limiting, WAF, and full
sovereign security-header set are included.
Usage: {{- include "korenet.zeroTrustIngressAnnotations" . | nindent 4 }}
*/}}
{{- define "korenet.zeroTrustIngressAnnotations" -}}
nginx.ingress.kubernetes.io/auth-url: "http://korenet-api.default.svc.cluster.local:8080/api/v1/fleet/zero-trust/validate"
nginx.ingress.kubernetes.io/auth-response-headers: "X-Correlation-Id,X-Zero-Trust-RequestId,X-LICK-Validated"
nginx.ingress.kubernetes.io/auth-snippet: |
  proxy_set_header X-Zero-Trust-Probe "sovereign-gate";
  proxy_set_header X-Real-IP $remote_addr;
  proxy_set_header X-Original-URI $request_uri;
nginx.ingress.kubernetes.io/enable-modsecurity: "true"
nginx.ingress.kubernetes.io/modsecurity-snippet: |
  SecRuleEngine On
  SecRequestBodyAccess On
  SecResponseBodyAccess Off
  SecAuditEngine RelevantOnly
nginx.ingress.kubernetes.io/limit-rps: "50"
nginx.ingress.kubernetes.io/limit-connections: "20"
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
Zero-trust ingress annotations — mTLS variant (korenet-api only).
Uses nginx client-cert verification backed by the fleet CA secret instead of auth-url
to avoid a circular self-validation loop. ZeroTrustMiddleware handles in-process enforcement.
Usage: {{- include "korenet.zeroTrustMtlsAnnotations" . | nindent 4 }}
*/}}
{{- define "korenet.zeroTrustMtlsAnnotations" -}}
nginx.ingress.kubernetes.io/auth-tls-secret: "korenet/ca-secret"
nginx.ingress.kubernetes.io/auth-tls-verify-client: "on"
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
<<<<<<< HEAD
Canonical TLS secret for *.korenet.cloud ingresses (Azure Key Vault wildcardcloudcert).
=======
Canonical TLS secret for *.korenet.cloud ingresses (GoDaddy wildcardcloudcert-fullchain).
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
Usage in tls blocks: secretName: {{ include "korenet.tlsSecretName" (dict "secretName" .secretName "root" $) }}
*/}}
{{- define "korenet.tlsSecretName" -}}
{{- $secretName := .secretName -}}
{{- $root := .root -}}
<<<<<<< HEAD
{{- default ($root.Values.global.tls.certificates.cloud.secretName | default "wildcardcloudcert") $secretName -}}
=======
{{- default ($root.Values.global.tls.certificates.cloud.secretName | default "wildcardcloudcert-fullchain") $secretName -}}
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
{{- end }}

{{/*
Zero-trust ingress annotations — Teams embed static-tab variant.
Read-only GET-only surfaces on the explicit allowlist. No auth-url, no mTLS.
Content-Security-Policy permits framing by teams.microsoft.com only.
Usage: {{- include "korenet.zeroTrustTeamsEmbedAnnotations" . | nindent 4 }}
*/}}
{{- define "korenet.zeroTrustTeamsEmbedAnnotations" -}}
nginx.ingress.kubernetes.io/limit-rps: "20"
nginx.ingress.kubernetes.io/limit-connections: "10"
nginx.ingress.kubernetes.io/ssl-redirect: "true"
nginx.ingress.kubernetes.io/force-ssl-redirect: "true"
nginx.ingress.kubernetes.io/configuration-snippet: |
  set $corr_id $http_x_correlation_id;
  if ($corr_id = "") { set $corr_id $request_id; }
  more_set_headers "X-Correlation-Id: $corr_id";
  more_set_headers "Strict-Transport-Security: max-age=63072000; includeSubDomains; preload";
  more_set_headers "X-Frame-Options: ALLOWFROM https://teams.microsoft.com";
  more_set_headers "X-Content-Type-Options: nosniff";
  more_set_headers "Referrer-Policy: strict-origin";
  more_set_headers "X-XSS-Protection: 1; mode=block";
  more_set_headers "Content-Security-Policy: default-src 'self'; frame-ancestors https://teams.microsoft.com";
  more_set_headers "X-Zero-Trust-Gateway: korenet-nginx-teams-embed";
{{- end }}
