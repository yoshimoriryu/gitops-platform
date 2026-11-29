package config

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"strconv"

	awsconfig "github.com/aws/aws-sdk-go-v2/config"
	"github.com/aws/aws-sdk-go-v2/service/secretsmanager"
)

type Config struct {
	AppEnv         string
	AwsRegion      string
	AwsEndpointURL string
	SQSQueueURL    string
	SecretName     string
	MapsURL        string

	// Observability. LogLevel: debug|info|warn|error. HTTPAddr hosts
	// /health and /metrics (helm probes port 8080, name "health").
	// OTel is configured purely through the standard OTEL_* env vars
	// (OTEL_EXPORTER_OTLP_ENDPOINT, OTEL_SERVICE_NAME, ...), see obs.SetupTracing.
	LogLevel    string
	HTTPAddr    string
	ServiceName string

	SMTPHost     string
	SMTPPort     int
	SMTPUsername string
	SMTPPassword string
	SMTPFromAddr string
	SMTPFromName string
}

func Load(ctx context.Context) (*Config, error) {
	cfg := &Config{
		AppEnv:         getenv("APP_ENV", "development"),
		AwsRegion:      getenv("AWS_REGION", "ap-southeast-3"),
		AwsEndpointURL: os.Getenv("AWS_ENDPOINT_URL"),
		SQSQueueURL:    os.Getenv("SQS_QUEUE_URL"),
		SecretName:     getenv("SECRET_NAME", "procal-dev-secrets"),
		MapsURL:        getenv("MAPS_URL", "http://localhost:5173"),
		LogLevel:       getenv("LOG_LEVEL", "info"),
		HTTPAddr:       getenv("HTTP_ADDR", ":8080"),
		ServiceName:    getenv("OTEL_SERVICE_NAME", "boots"),
		SMTPHost:       getenv("SMTP_HOST", "smtp.gmail.com"),
		SMTPPort:       getenvInt("SMTP_PORT", 587),
		SMTPFromAddr:   getenv("SMTP_FROM_ADDRESS", "no-reply@example.com"),
		SMTPFromName:   getenv("SMTP_FROM_NAME", "Project Cost Calculator"),
	}

	if cfg.SQSQueueURL == "" {
		return nil, fmt.Errorf("SQS_QUEUE_URL must be set")
	}

	if cfg.AppEnv == "test" {
		cfg.SMTPUsername = "test@example.com"
		cfg.SMTPPassword = "test-password"
		return cfg, nil
	}

	// SMTP creds provided via env — no AWS Secrets Manager call needed.
	cfg.SMTPUsername = os.Getenv("SMTP_USERNAME")
	cfg.SMTPPassword = os.Getenv("SMTP_PASSWORD")
	if cfg.SMTPUsername != "" && cfg.SMTPPassword != "" {
		return cfg, nil
	}

	awsCfg, err := awsconfig.LoadDefaultConfig(ctx, awsconfig.WithRegion(cfg.AwsRegion))
	if err != nil {
		return nil, fmt.Errorf("aws config: %w", err)
	}
	sm := secretsmanager.NewFromConfig(awsCfg)
	out, err := sm.GetSecretValue(ctx, &secretsmanager.GetSecretValueInput{
		SecretId: &cfg.SecretName,
	})
	if err != nil {
		return nil, fmt.Errorf("fetch secret %q: %w", cfg.SecretName, err)
	}
	var secret struct {
		SMTPUsername string `json:"SMTP_USERNAME"`
		SMTPPassword string `json:"SMTP_PASSWORD"`
	}
	if err := json.Unmarshal([]byte(*out.SecretString), &secret); err != nil {
		return nil, fmt.Errorf("parse secret: %w", err)
	}
	if secret.SMTPUsername == "" || secret.SMTPPassword == "" {
		return nil, fmt.Errorf("secret %q missing SMTP_USERNAME or SMTP_PASSWORD", cfg.SecretName)
	}
	cfg.SMTPUsername = secret.SMTPUsername
	cfg.SMTPPassword = secret.SMTPPassword
	return cfg, nil
}

func getenv(k, def string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return def
}

func getenvInt(k string, def int) int {
	if v := os.Getenv(k); v != "" {
		if n, err := strconv.Atoi(v); err == nil {
			return n
		}
	}
	return def
}
