package obs

import (
	"context"
	"encoding/json"
	"log/slog"
	"net/http"
	"time"
)

// NewHTTPServer returns the sidecar HTTP listener that Kubernetes probes and
// Prometheus scrape. boots serves no business traffic; this is observability
// only. The helm chart already declares containerPort 8080 named "health"
// and probes GET /health on it.
//
//	GET /health   → 200 {"status":"ok"}   (liveness + readiness)
//	GET /metrics  → Prometheus exposition
func NewHTTPServer(addr string) *http.Server {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]string{"status": "ok"})
	})
	mux.Handle("GET /metrics", MetricsHandler())
	return &http.Server{
		Addr:              addr,
		Handler:           mux,
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       10 * time.Second,
		WriteTimeout:      10 * time.Second,
		IdleTimeout:       60 * time.Second,
	}
}

// Serve runs srv until ctx is cancelled, then shuts it down gracefully.
// Listener errors are logged, not fatal: a broken metrics port must not take
// the SQS consumer down with it.
func Serve(ctx context.Context, srv *http.Server, log *slog.Logger) {
	go func() {
		<-ctx.Done()
		shutdownCtx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		_ = srv.Shutdown(shutdownCtx)
	}()
	log.Info("http listening", "addr", srv.Addr)
	if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
		log.Error("http server failed", "addr", srv.Addr, "err", err.Error())
	}
}
