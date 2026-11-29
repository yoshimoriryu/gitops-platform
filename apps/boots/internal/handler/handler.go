package handler

import (
	"context"
	"encoding/json"
	"fmt"
	"time"

	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/trace"

	bootscfg "boots/internal/config"
	"boots/internal/obs"
)

type Sender interface {
	SendLoginCode(ctx context.Context, to, name, code string) error
	SendApprovalRequest(ctx context.Context, to, pmName, projectName string) error
	SendApprovalDecision(ctx context.Context, to, projectName, decision, comment string, estimateID int, mapsURL string) error
}

type Handler struct {
	cfg    *bootscfg.Config
	sender Sender
}

func New(cfg *bootscfg.Config, s Sender) *Handler {
	return &Handler{cfg: cfg, sender: s}
}

// message mirrors dora's SQS payload. To and Code are PII / a live OTP —
// never log or attach them to spans.
type message struct {
	Type        string `json:"type"`
	To          string `json:"to"`
	Name        string `json:"name"`
	Code        string `json:"code"`
	PMName      string `json:"pm_name"`
	ProjectName string `json:"project_name"`
	Decision    string `json:"decision"`
	Comment     string `json:"comment"`
	EstimateID  int    `json:"estimate_id"`
	MapsURL     string `json:"maps_url"`
}

func (h *Handler) Handle(ctx context.Context, body string) (err error) {
	start := time.Now()
	msgType := "invalid"
	defer func() {
		outcome := "ok"
		if err != nil {
			outcome = "error"
			if msgType == "invalid" || msgType == "unknown" {
				outcome = "invalid"
			}
		}
		obs.MessagesHandled.WithLabelValues(msgType, outcome).Inc()
		obs.HandleDuration.WithLabelValues(msgType).Observe(time.Since(start).Seconds())
	}()

	var m message
	if err := json.Unmarshal([]byte(body), &m); err != nil {
		return fmt.Errorf("invalid json: %w", err)
	}

	span := trace.SpanFromContext(ctx)
	switch m.Type {
	case "login_code", "approval_request", "approval_decision":
		msgType = m.Type
	default:
		msgType = "unknown"
	}
	span.SetAttributes(
		attribute.String("notification.type", msgType),
		attribute.Int("notification.estimate_id", m.EstimateID),
	)

	mapsURL := m.MapsURL
	if mapsURL == "" {
		mapsURL = h.cfg.MapsURL
	}

	switch m.Type {
	case "login_code":
		return h.sender.SendLoginCode(ctx, m.To, m.Name, m.Code)
	case "approval_request":
		return h.sender.SendApprovalRequest(ctx, m.To, m.PMName, m.ProjectName)
	case "approval_decision":
		return h.sender.SendApprovalDecision(ctx, m.To, m.ProjectName, m.Decision, m.Comment, m.EstimateID, mapsURL)
	default:
		return fmt.Errorf("unknown message type: %q", m.Type)
	}
}
