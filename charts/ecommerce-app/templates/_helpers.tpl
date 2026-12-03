{{- define "ecommerce-app.labels" -}}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/part-of: ecommerce-app
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}
