package email

import (
	"context"
	"crypto/tls"
	"fmt"
	"net"
	"net/smtp"
	"time"

	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/codes"
	"go.opentelemetry.io/otel/trace"

	bootscfg "boots/internal/config"
	"boots/internal/obs"
)

// dialTimeout bounds the TCP connect to the SMTP relay so a black-holed
// endpoint surfaces as an error (and a finished span) instead of a hang.
const dialTimeout = 10 * time.Second

type Sender struct {
	cfg *bootscfg.Config
}

func New(cfg *bootscfg.Config) *Sender {
	return &Sender{cfg: cfg}
}

// send wraps the raw SMTP conversation in a client span and a duration
// histogram. The recipient is deliberately not recorded anywhere.
func (s *Sender) send(ctx context.Context, to, subject, body string) (err error) {
	ctx, span := otel.Tracer(obs.TracerName).Start(ctx, "smtp.send",
		trace.WithSpanKind(trace.SpanKindClient),
		trace.WithAttributes(
			attribute.String("server.address", s.cfg.SMTPHost),
			attribute.Int("server.port", s.cfg.SMTPPort),
			attribute.String("network.protocol.name", "smtp"),
		),
	)
	start := time.Now()
	defer func() {
		outcome := "ok"
		if err != nil {
			outcome = "error"
			span.RecordError(err)
			span.SetStatus(codes.Error, err.Error())
		}
		obs.SMTPSendDuration.WithLabelValues(outcome).Observe(time.Since(start).Seconds())
		span.End()
	}()
	return s.sendSMTP(ctx, to, subject, body)
}

func (s *Sender) sendSMTP(ctx context.Context, to, subject, body string) error {
	addr := fmt.Sprintf("%s:%d", s.cfg.SMTPHost, s.cfg.SMTPPort)

	msg := fmt.Sprintf(
		"From: %s <%s>\r\n"+
			"To: %s\r\n"+
			"Subject: %s\r\n"+
			"MIME-Version: 1.0\r\n"+
			"Content-Type: text/plain; charset=\"utf-8\"\r\n"+
			"\r\n"+
			"%s",
		s.cfg.SMTPFromName, s.cfg.SMTPFromAddr, to, subject, body,
	)

	conn, err := (&net.Dialer{Timeout: dialTimeout}).DialContext(ctx, "tcp", addr)
	if err != nil {
		return fmt.Errorf("smtp dial: %w", err)
	}
	c, err := smtp.NewClient(conn, s.cfg.SMTPHost)
	if err != nil {
		conn.Close()
		return fmt.Errorf("smtp greeting: %w", err)
	}
	defer c.Close()

	if err := c.Hello("localhost"); err != nil {
		return fmt.Errorf("hello: %w", err)
	}
	tlsStarted := false
	if ok, _ := c.Extension("STARTTLS"); ok {
		if err := c.StartTLS(&tls.Config{ServerName: s.cfg.SMTPHost}); err != nil {
			return fmt.Errorf("starttls: %w", err)
		}
		tlsStarted = true
	} else if s.cfg.AppEnv == "production" {
		return fmt.Errorf("smtp server %s does not advertise STARTTLS; refusing plaintext in production", addr)
	}
	if ok, _ := c.Extension("AUTH"); ok && tlsStarted {
		auth := smtp.PlainAuth("", s.cfg.SMTPUsername, s.cfg.SMTPPassword, s.cfg.SMTPHost)
		if err := c.Auth(auth); err != nil {
			return fmt.Errorf("auth: %w", err)
		}
	}
	if err := c.Mail(s.cfg.SMTPFromAddr); err != nil {
		return fmt.Errorf("mail from: %w", err)
	}
	if err := c.Rcpt(to); err != nil {
		return fmt.Errorf("rcpt: %w", err)
	}
	w, err := c.Data()
	if err != nil {
		return fmt.Errorf("data: %w", err)
	}
	if _, err := w.Write([]byte(msg)); err != nil {
		return fmt.Errorf("write: %w", err)
	}
	if err := w.Close(); err != nil {
		return fmt.Errorf("close: %w", err)
	}
	return c.Quit()
}

func (s *Sender) loginCodeContent(name, code string) (subject, body string) {
	body = fmt.Sprintf(
		"Hi %s,\n\n"+
			"Your Procal login code is:\n\n"+
			"    %s\n\n"+
			"It expires in 15 minutes and can only be used once. Type it into the "+
			"Procal web app or iOS app to finish signing in.\n\n"+
			"If you didn't request this, ignore this email.\n\n"+
			"— %s",
		name, code, s.cfg.SMTPFromName,
	)
	return "Your Procal login code", body
}

func (s *Sender) approvalRequestContent(pmName, projectName string) (subject, body string) {
	body = fmt.Sprintf(
		"Hi,\n\n"+
			"%s has submitted an estimate for '%s' and is requesting your review.\n\n"+
			"Open the Procal iOS app to approve or reject it.\n\n"+
			"— %s",
		pmName, projectName, s.cfg.SMTPFromName,
	)
	return fmt.Sprintf("New estimate awaiting your review: %s", projectName), body
}

func (s *Sender) approvalDecisionContent(projectName, decision, comment string, estimateID int, mapsURL string) (subject, body string) {
	verdict := "rejected"
	verdictTitle := "Rejected"
	if decision == "approved" {
		verdict = "approved"
		verdictTitle = "Approved"
	}
	url := fmt.Sprintf("%s/estimates/%d", mapsURL, estimateID)
	commentLine := ""
	if comment != "" {
		commentLine = fmt.Sprintf("\n\nComment: %s", comment)
	}
	body = fmt.Sprintf(
		"Hi,\n\n"+
			"Your estimate for '%s' has been %s.%s\n\n"+
			"View it here: %s\n\n"+
			"— %s",
		projectName, verdict, commentLine, url, s.cfg.SMTPFromName,
	)
	return fmt.Sprintf("Estimate %s: %s", verdictTitle, projectName), body
}

func (s *Sender) SendLoginCode(ctx context.Context, to, name, code string) error {
	subject, body := s.loginCodeContent(name, code)
	return s.send(ctx, to, subject, body)
}

func (s *Sender) SendApprovalRequest(ctx context.Context, to, pmName, projectName string) error {
	subject, body := s.approvalRequestContent(pmName, projectName)
	return s.send(ctx, to, subject, body)
}

func (s *Sender) SendApprovalDecision(ctx context.Context, to, projectName, decision, comment string, estimateID int, mapsURL string) error {
	subject, body := s.approvalDecisionContent(projectName, decision, comment, estimateID, mapsURL)
	return s.send(ctx, to, subject, body)
}
