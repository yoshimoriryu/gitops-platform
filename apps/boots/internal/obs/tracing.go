package obs

import (
	"context"
	"fmt"
	"os"

	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/exporters/otlp/otlptrace/otlptracehttp"
	"go.opentelemetry.io/otel/propagation"
	"go.opentelemetry.io/otel/sdk/resource"
	sdktrace "go.opentelemetry.io/otel/sdk/trace"
	semconv "go.opentelemetry.io/otel/semconv/v1.26.0"
)

// TracerName is the instrumentation scope for spans created by boots itself.
const TracerName = "boots"

// SetupTracing installs the global TracerProvider and W3C propagator.
//
// Tracing is enabled only when OTEL_EXPORTER_OTLP_ENDPOINT is set (the OTel
// SDK reads it, along with OTEL_EXPORTER_OTLP_HEADERS etc.). Without it the
// no-op provider stays in place: spans cost nothing and nothing is exported,
// which is what `go test` and local docker-compose want. Traces go out over
// OTLP/HTTP (protobuf), the same protocol dora and maps use, so one Alloy or
// Tempo distributor endpoint on :4318 serves all three apps.
//
// The returned shutdown flushes pending spans; call it on exit.
func SetupTracing(ctx context.Context, service, env string) (func(context.Context) error, error) {
	// W3C trace-context is what dora injects into SQS message attributes.
	otel.SetTextMapPropagator(propagation.NewCompositeTextMapPropagator(
		propagation.TraceContext{}, propagation.Baggage{},
	))

	if os.Getenv("OTEL_EXPORTER_OTLP_ENDPOINT") == "" &&
		os.Getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT") == "" {
		return func(context.Context) error { return nil }, nil
	}

	exp, err := otlptracehttp.New(ctx)
	if err != nil {
		return nil, fmt.Errorf("otlp exporter: %w", err)
	}
	res, err := resource.Merge(resource.Default(), resource.NewWithAttributes(
		semconv.SchemaURL,
		semconv.ServiceName(service),
		semconv.DeploymentEnvironment(env),
	))
	if err != nil {
		return nil, fmt.Errorf("otel resource: %w", err)
	}
	tp := sdktrace.NewTracerProvider(
		sdktrace.WithBatcher(exp),
		sdktrace.WithResource(res),
	)
	otel.SetTracerProvider(tp)
	return tp.Shutdown, nil
}

// Carrier adapts SQS string message attributes to the OTel propagator.
type Carrier map[string]string

func (c Carrier) Get(key string) string { return c[key] }
func (c Carrier) Set(key, value string) { c[key] = value }
func (c Carrier) Keys() []string {
	keys := make([]string, 0, len(c))
	for k := range c {
		keys = append(keys, k)
	}
	return keys
}
