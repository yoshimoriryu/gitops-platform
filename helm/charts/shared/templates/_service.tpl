{{- define "shared.service" -}}
apiVersion: v1
kind: Service
metadata:
  name: {{ include "shared.fullname" . }}
  labels:
    {{- include "shared.labels" . | nindent 4 }}
spec:
  type: {{ .Values.service.type }}
  ports:
    - name: {{ .Values.service.name | default "http" }}
      port: {{ .Values.service.port }}
      targetPort: {{ .Values.containerPort.name }}
      protocol: TCP
  selector:
    {{- include "shared.selectorLabels" . | nindent 4 }}
{{- end }}
