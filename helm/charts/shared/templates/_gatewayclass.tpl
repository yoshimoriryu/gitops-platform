{{/*
Cluster-scoped AWS ALB GatewayClass + its namespaced LoadBalancerConfiguration.

These are cluster infrastructure, not per-app resources, so they are owned by
the UMBRELLA release (charts/../templates/gatewayclass.yaml), not by any single
service subchart. The consumer gates this on `.Values.gateway.enabled` at the
call site; the partial itself emits unconditionally.

Names are deterministic (derived from .Values.gateway.className), NOT
release-prefixed: the GatewayClass is install-once per cluster and the
Gateway/HTTPRoute of every subchart references it by that stable class name.

Labels come from shared.labels, which resolves against the caller's chart -- so
this stays valid whether the umbrella or a subchart is the caller.
*/}}
{{- define "shared.gatewayClass" -}}
{{- $lbcName := printf "%s-lb-config" .Values.gateway.className -}}
apiVersion: gateway.k8s.aws/v1
kind: LoadBalancerConfiguration
metadata:
  name: {{ $lbcName }}
  namespace: {{ .Release.Namespace }}
  labels:
    {{- include "shared.labels" . | nindent 4 }}
spec:
  scheme: {{ .Values.gateway.scheme }}
  {{- with .Values.gateway.loadBalancerSubnets }}
  loadBalancerSubnets:
    {{- range . }}
    - identifier: {{ .identifier }}{{ if .comment }} # {{ .comment }}{{ end }}
    {{- end }}
  {{- end }}
  listenerConfigurations:
    - protocolPort: HTTPS:{{ .Values.gateway.httpsPort }}
      defaultCertificate: {{ .Values.gateway.certificateArn }}
    - protocolPort: HTTP:{{ .Values.gateway.httpPort }}
---
# GatewayClass is CLUSTER-SCOPED and install-once. Only one release per cluster
# may own the class named .Values.gateway.className.
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: {{ .Values.gateway.className }}
  labels:
    {{- include "shared.labels" . | nindent 4 }}
spec:
  controllerName: {{ .Values.gateway.controllerName }}
  parametersRef:
    group: gateway.k8s.aws
    kind: LoadBalancerConfiguration
    name: {{ $lbcName }}
    namespace: {{ .Release.Namespace }}
{{- end }}
