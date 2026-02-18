{% define "governance-dashboard.fullname" %}governance-dashboard{% end %}
{% define "governance-dashboard.name" %}governance-dashboard{% end %}
{% define "governance-dashboard.labels" %}app.kubernetes.io/name: governance-dashboard
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion }}
app.kubernetes.io/managed-by: {{ .Release.Service }}{% end %}
{% define "governance-dashboard.selectorLabels" %}app.kubernetes.io/name: governance-dashboard
app.kubernetes.io/instance: {{ .Release.Name }}{% end %}
