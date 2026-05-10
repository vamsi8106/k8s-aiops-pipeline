{{- define "qwen3-backend.name" -}}
{{- .Chart.Name }}
{{- end }}

{{- define "qwen3-backend.fullname" -}}
{{- .Release.Name }}-{{ .Chart.Name }}
{{- end }}

{{/*
Common labels applied to every resource
*/}}
{{- define "qwen3-backend.labels" -}}
app: {{ include "qwen3-backend.name" . }}
chart: {{ .Chart.Name }}-{{ .Chart.Version }}
release: {{ .Release.Name }}
{{- end }}

{{/*
Selector labels used by Deployment and Service to match pods
*/}}
{{- define "qwen3-backend.selectorLabels" -}}
app: {{ include "qwen3-backend.name" . }}
release: {{ .Release.Name }}
{{- end }}
