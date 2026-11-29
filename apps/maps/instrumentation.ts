// Next.js instrumentation hook — runs once per server instance before any
// request is served. Sets up OpenTelemetry tracing for the Grafana LGTM stack
// (Tempo). Route handlers, server actions and every outbound `fetch` get spans
// automatically; the W3C traceparent is propagated to dora so one trace spans
// maps → dora → SQS → boots.
//
// Tracing is enabled only when an OTLP endpoint is configured — locally and in
// tests nothing is registered and nothing is exported. Export protocol is
// OTLP/HTTP (protobuf), the same as dora and boots, on the collector's :4318.
export async function register() {
  if (process.env.NEXT_RUNTIME !== "nodejs") return;
  if (
    !process.env.OTEL_EXPORTER_OTLP_ENDPOINT &&
    !process.env.OTEL_EXPORTER_OTLP_TRACES_ENDPOINT
  ) {
    return;
  }

  const { registerOTel } = await import("@vercel/otel");
  registerOTel({
    serviceName: process.env.OTEL_SERVICE_NAME ?? "maps",
    attributes: {
      "deployment.environment": process.env.APP_ENV ?? process.env.NODE_ENV ?? "development",
    },
    instrumentationConfig: {
      fetch: {
        // @vercel/otel only propagates context to Vercel deployment URLs by
        // default; our one upstream is dora on the cluster network.
        propagateContextUrls: [/.*/],
      },
    },
  });
}
