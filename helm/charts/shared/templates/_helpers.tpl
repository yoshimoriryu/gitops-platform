{{- define "shared.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "shared.fullname" -}}
{{- default (include "shared.name" .) .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "shared.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "shared.labels" -}}
helm.sh/chart: {{ include "shared.chart" . }}
{{ include "shared.selectorLabels" . }}
app.kubernetes.io/name: {{ include "shared.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "shared.selectorLabels" -}}
app: {{ include "shared.name" . }}
{{- end }}

{{- define "shared.image" -}}
{{- $registry := required "global.image.registry is required -- set it in infra-config envs/<env>/procal-values.yaml" .Values.global.image.registry -}}
{{- $tag := required (printf "%s.image.tag is required -- set it in infra-config envs/<env>/procal-values.yaml" (include "shared.name" .)) .Values.image.tag -}}
{{- printf "%s/%s/%s:%s" $registry .Values.global.image.repository .Values.image.name $tag }}
{{- end }}

{{- define "shared.mapsUrl" -}}
{{- printf "https://%s" (required "global.hostname is required -- set it in infra-config envs/<env>/procal-values.yaml" .Values.global.hostname) }}
{{- end }}

{{- define "shared.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "shared.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}
