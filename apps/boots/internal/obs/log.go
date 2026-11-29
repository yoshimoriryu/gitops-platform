// Package obs wires the three observability signals boots emits for the
// Grafana LGTM stack: structured JSON logs on stdout (Loki), a Prometheus
// registry served on /metrics (Mimir) and OpenTelemetry traces exported over
// OTLP (Tempo). Every log line written through a context-aware slog call
// carries trace_id/span_id so Loki and Tempo can be joined in Grafana.
package obs

import (
	"context"
	"io"
	"log/slog"
	"os"
	"strings"

	"go.opentelemetry.io/otel/trace"
)

// NewLogger returns a JSON slog.Logger writing to w (stdout in main) at the
// given level ("debug", "info", "warn", "error"; anything else → info).
func NewLogger(w io.Writer, level, service string) *slog.Logger {
	if w == nil {
		w = os.Stdout
	}
	h := slog.NewJSONHandler(w, &slog.HandlerOptions{
		Level: ParseLevel(level),
		ReplaceAttr: func(_ []string, a slog.Attr) slog.Attr {
			// Loki-friendly, lower-case field names shared with dora/maps.
			switch a.Key {
			case slog.TimeKey:
				a.Key = "ts"
			case slog.LevelKey:
				a.Key = "level"
				a.Value = slog.StringValue(strings.ToLower(a.Value.String()))
			case slog.MessageKey:
				a.Key = "msg"
			}
			return a
		},
	})
	return slog.New(&traceHandler{Handler: h}).With("service", service)
}

// ParseLevel maps a LOG_LEVEL string onto slog levels.
func ParseLevel(s string) slog.Level {
	switch strings.ToLower(strings.TrimSpace(s)) {
	case "debug":
		return slog.LevelDebug
	case "warn", "warning":
		return slog.LevelWarn
	case "error":
		return slog.LevelError
	default:
		return slog.LevelInfo
	}
}

// traceHandler decorates every record with the active span's ids when the
// caller used a *Context logging method (InfoContext, ErrorContext, ...).
type traceHandler struct{ slog.Handler }

func (h *traceHandler) Handle(ctx context.Context, r slog.Record) error {
	if sc := trace.SpanContextFromContext(ctx); sc.IsValid() {
		r.AddAttrs(
			slog.String("trace_id", sc.TraceID().String()),
			slog.String("span_id", sc.SpanID().String()),
		)
	}
	return h.Handler.Handle(ctx, r)
}

func (h *traceHandler) WithAttrs(attrs []slog.Attr) slog.Handler {
	return &traceHandler{Handler: h.Handler.WithAttrs(attrs)}
}

func (h *traceHandler) WithGroup(name string) slog.Handler {
	return &traceHandler{Handler: h.Handler.WithGroup(name)}
}
