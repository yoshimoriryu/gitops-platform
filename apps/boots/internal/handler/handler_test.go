package handler

import (
	"context"
	"strings"
	"testing"

	bootscfg "boots/internal/config"
)

type fakeSender struct {
	loginCalls    []loginCall
	approvalCalls []approvalCall
	decisionCalls []decisionCall
	err           error
}

type loginCall struct{ to, name, code string }
type approvalCall struct{ to, pmName, projectName string }
type decisionCall struct {
	to, projectName, decision, comment, mapsURL string
	estimateID                                  int
}

func (f *fakeSender) SendLoginCode(_ context.Context, to, name, code string) error {
	f.loginCalls = append(f.loginCalls, loginCall{to, name, code})
	return f.err
}

func (f *fakeSender) SendApprovalRequest(_ context.Context, to, pmName, projectName string) error {
	f.approvalCalls = append(f.approvalCalls, approvalCall{to, pmName, projectName})
	return f.err
}

func (f *fakeSender) SendApprovalDecision(_ context.Context, to, projectName, decision, comment string, estimateID int, mapsURL string) error {
	f.decisionCalls = append(f.decisionCalls, decisionCall{to, projectName, decision, comment, mapsURL, estimateID})
	return f.err
}

func newHandler(s *fakeSender) *Handler {
	return New(&bootscfg.Config{MapsURL: "https://maps.fallback.com"}, s)
}

func TestHandle_LoginCode(t *testing.T) {
	s := &fakeSender{}
	h := newHandler(s)
	body := `{"type":"login_code","to":"a@b.com","name":"Alice","code":"123456"}`

	if err := h.Handle(context.Background(), body); err != nil {
		t.Fatalf("Handle: %v", err)
	}
	if len(s.loginCalls) != 1 {
		t.Fatalf("expected 1 login call, got %d", len(s.loginCalls))
	}
	c := s.loginCalls[0]
	if c.to != "a@b.com" || c.name != "Alice" || c.code != "123456" {
		t.Errorf("unexpected call: %+v", c)
	}
}

func TestHandle_ApprovalRequest(t *testing.T) {
	s := &fakeSender{}
	h := newHandler(s)
	body := `{"type":"approval_request","to":"approver@b.com","pm_name":"PM","project_name":"Proj"}`

	if err := h.Handle(context.Background(), body); err != nil {
		t.Fatalf("Handle: %v", err)
	}
	if len(s.approvalCalls) != 1 {
		t.Fatalf("expected 1 approval call, got %d", len(s.approvalCalls))
	}
	c := s.approvalCalls[0]
	if c.to != "approver@b.com" || c.pmName != "PM" || c.projectName != "Proj" {
		t.Errorf("unexpected call: %+v", c)
	}
}

func TestHandle_ApprovalDecision(t *testing.T) {
	s := &fakeSender{}
	h := newHandler(s)
	body := `{"type":"approval_decision","to":"pm@b.com","project_name":"Proj","decision":"approved","comment":"","estimate_id":42,"maps_url":"https://maps.example.com"}`

	if err := h.Handle(context.Background(), body); err != nil {
		t.Fatalf("Handle: %v", err)
	}
	if len(s.decisionCalls) != 1 {
		t.Fatalf("expected 1 decision call, got %d", len(s.decisionCalls))
	}
	c := s.decisionCalls[0]
	if c.decision != "approved" || c.estimateID != 42 || c.projectName != "Proj" {
		t.Errorf("unexpected call: %+v", c)
	}
}

func TestHandle_InvalidJSON(t *testing.T) {
	s := &fakeSender{}
	h := newHandler(s)

	err := h.Handle(context.Background(), "not json")
	if err == nil {
		t.Fatal("expected error for invalid JSON")
	}
	if !strings.Contains(err.Error(), "invalid json") {
		t.Errorf("error message = %q", err.Error())
	}
}

func TestHandle_UnknownType(t *testing.T) {
	s := &fakeSender{}
	h := newHandler(s)
	body := `{"type":"send_sms","to":"a@b.com"}`

	err := h.Handle(context.Background(), body)
	if err == nil {
		t.Fatal("expected error for unknown type")
	}
	if !strings.Contains(err.Error(), "unknown message type") {
		t.Errorf("error message = %q", err.Error())
	}
	if len(s.loginCalls)+len(s.approvalCalls)+len(s.decisionCalls) != 0 {
		t.Errorf("sender should not have been called for unknown type")
	}
}

func TestHandle_PropagatesSenderError(t *testing.T) {
	s := &fakeSender{err: errSentinel}
	h := newHandler(s)
	body := `{"type":"login_code","to":"a@b.com","name":"Alice","code":"123456"}`

	err := h.Handle(context.Background(), body)
	if err != errSentinel {
		t.Errorf("expected sentinel error, got %v", err)
	}
}

var errSentinel = sentinelErr("smtp down")

type sentinelErr string

func (e sentinelErr) Error() string { return string(e) }
