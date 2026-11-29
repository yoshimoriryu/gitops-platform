package obs

import (
	"net/http"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/collectors"
	"github.com/prometheus/client_golang/prometheus/promhttp"
)

// Registry is the single Prometheus registry served on /metrics. A dedicated
// registry (not the global default) keeps tests hermetic and avoids double
// registration of the Go/process collectors.
var Registry = prometheus.NewRegistry()

var (
	// MessagesReceived counts SQS messages pulled off the queue.
	MessagesReceived = prometheus.NewCounter(prometheus.CounterOpts{
		Name: "boots_messages_received_total",
		Help: "SQS messages received from the notification queue.",
	})
	// MessagesHandled counts handler outcomes per message type.
	MessagesHandled = prometheus.NewCounterVec(prometheus.CounterOpts{
		Name: "boots_messages_handled_total",
		Help: "Messages processed by the handler, by type and outcome (ok|error|invalid).",
	}, []string{"type", "outcome"})
	// HandleDuration measures end-to-end handling time (decode + SMTP send).
	HandleDuration = prometheus.NewHistogramVec(prometheus.HistogramOpts{
		Name:    "boots_handle_duration_seconds",
		Help:    "Time spent handling one message, by type.",
		Buckets: []float64{.05, .1, .25, .5, 1, 2.5, 5, 10, 30},
	}, []string{"type"})
	// SMTPSendDuration measures a single SMTP dial→quit round trip.
	SMTPSendDuration = prometheus.NewHistogramVec(prometheus.HistogramOpts{
		Name:    "boots_smtp_send_duration_seconds",
		Help:    "SMTP send duration, by outcome (ok|error).",
		Buckets: []float64{.1, .25, .5, 1, 2.5, 5, 10, 30},
	}, []string{"outcome"})
	// SQSErrors counts failed SQS API calls by operation.
	SQSErrors = prometheus.NewCounterVec(prometheus.CounterOpts{
		Name: "boots_sqs_errors_total",
		Help: "Failed SQS API calls, by operation (receive|delete).",
	}, []string{"op"})
)

func init() {
	Registry.MustRegister(
		collectors.NewGoCollector(),
		collectors.NewProcessCollector(collectors.ProcessCollectorOpts{}),
		MessagesReceived,
		MessagesHandled,
		HandleDuration,
		SMTPSendDuration,
		SQSErrors,
	)
	// Pre-create the known label series so dashboards see zeros, not gaps,
	// before the first message arrives.
	for _, typ := range []string{"login_code", "approval_request", "approval_decision", "unknown", "invalid"} {
		for _, outcome := range []string{"ok", "error", "invalid"} {
			MessagesHandled.WithLabelValues(typ, outcome)
		}
		HandleDuration.WithLabelValues(typ)
	}
	for _, outcome := range []string{"ok", "error"} {
		SMTPSendDuration.WithLabelValues(outcome)
	}
	for _, op := range []string{"receive", "delete"} {
		SQSErrors.WithLabelValues(op)
	}
}

// MetricsHandler serves the registry in Prometheus exposition format.
func MetricsHandler() http.Handler {
	return promhttp.HandlerFor(Registry, promhttp.HandlerOpts{})
}
