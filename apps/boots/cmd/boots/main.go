package main

import (
	"context"
	"log/slog"
	"os"
	"os/signal"
	"syscall"
	"time"

	"boots/internal/config"
	"boots/internal/consumer"
	"boots/internal/email"
	"boots/internal/handler"
	"boots/internal/obs"
)

func main() {
	ctx, cancel := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer cancel()

	cfg, err := config.Load(ctx)
	if err != nil {
		// Logger not built yet: fall back to a bare JSON logger so even this
		// failure is machine-parseable.
		obs.NewLogger(os.Stdout, "info", "boots").Error("config load failed", "err", err.Error())
		os.Exit(1)
	}

	log := obs.NewLogger(os.Stdout, cfg.LogLevel, cfg.ServiceName)
	slog.SetDefault(log)

	shutdownTracing, err := obs.SetupTracing(ctx, cfg.ServiceName, cfg.AppEnv)
	if err != nil {
		log.Error("tracing setup failed", "err", err.Error())
		os.Exit(1)
	}
	defer func() {
		flushCtx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		if err := shutdownTracing(flushCtx); err != nil {
			log.Warn("tracer shutdown", "err", err.Error())
		}
	}()

	sender := email.New(cfg)
	h := handler.New(cfg, sender)

	c, err := consumer.New(ctx, cfg, h, log)
	if err != nil {
		log.Error("consumer init failed", "err", err.Error())
		os.Exit(1)
	}

	// /health + /metrics on HTTP_ADDR (default :8080). Runs beside the
	// consumer loop and stops with the same signal context.
	go obs.Serve(ctx, obs.NewHTTPServer(cfg.HTTPAddr), log)

	log.Info("consuming", "queue", cfg.SQSQueueURL, "smtp_host", cfg.SMTPHost,
		"env", cfg.AppEnv, "tracing", os.Getenv("OTEL_EXPORTER_OTLP_ENDPOINT") != "")
	c.Run(ctx)
	log.Info("shutdown")
}
