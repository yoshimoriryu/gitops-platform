package email

import (
	"strings"
	"testing"

	bootscfg "boots/internal/config"
)

func newTestSender() *Sender {
	return New(&bootscfg.Config{
		SMTPFromName: "Project Cost Calculator",
		SMTPFromAddr: "no-reply@example.com",
	})
}

func TestLoginCodeContent(t *testing.T) {
	s := newTestSender()
	subject, body := s.loginCodeContent("Alice", "123456")

	if subject != "Your Procal login code" {
		t.Errorf("subject = %q", subject)
	}
	if !strings.Contains(body, "Hi Alice,") {
		t.Errorf("body missing greeting: %q", body)
	}
	if !strings.Contains(body, "123456") {
		t.Errorf("body missing code: %q", body)
	}
	if strings.Contains(body, "http://") || strings.Contains(body, "https://") {
		t.Errorf("login email should no longer contain a URL: %q", body)
	}
	if !strings.Contains(body, "— Project Cost Calculator") {
		t.Errorf("body missing signature: %q", body)
	}
}

func TestApprovalRequestContent_IsNotificationOnly(t *testing.T) {
	s := newTestSender()
	subject, body := s.approvalRequestContent("PM Alice", "Project X")

	if subject != "New estimate awaiting your review: Project X" {
		t.Errorf("subject = %q", subject)
	}
	if !strings.Contains(body, "PM Alice has submitted an estimate for 'Project X'") {
		t.Errorf("body missing PM/project: %q", body)
	}
	if !strings.Contains(body, "Open the Procal iOS app to approve or reject") {
		t.Errorf("body missing app instruction: %q", body)
	}
	if strings.Contains(body, "/approve?token=") {
		t.Errorf("body should not contain a token approval link: %q", body)
	}
	if strings.Contains(body, "http://") || strings.Contains(body, "https://") {
		t.Errorf("body should not contain any URL: %q", body)
	}
}

func TestApprovalDecisionContent_Approved(t *testing.T) {
	s := newTestSender()
	subject, body := s.approvalDecisionContent("Project X", "approved", "", 42, "https://maps.example.com")

	if subject != "Estimate Approved: Project X" {
		t.Errorf("subject = %q", subject)
	}
	if !strings.Contains(body, "has been approved") {
		t.Errorf("body missing approval verdict: %q", body)
	}
	if !strings.Contains(body, "https://maps.example.com/estimates/42") {
		t.Errorf("body missing estimate URL: %q", body)
	}
	if strings.Contains(body, "Comment:") {
		t.Errorf("body should not contain Comment: line when comment is empty: %q", body)
	}
}

func TestApprovalDecisionContent_RejectedWithComment(t *testing.T) {
	s := newTestSender()
	subject, body := s.approvalDecisionContent("Project X", "rejected", "Budget too high", 42, "https://maps.example.com")

	if subject != "Estimate Rejected: Project X" {
		t.Errorf("subject = %q", subject)
	}
	if !strings.Contains(body, "has been rejected") {
		t.Errorf("body missing rejection verdict: %q", body)
	}
	if !strings.Contains(body, "Comment: Budget too high") {
		t.Errorf("body missing comment: %q", body)
	}
}

func TestApprovalDecisionContent_UnknownDecisionTreatedAsRejected(t *testing.T) {
	s := newTestSender()
	subject, body := s.approvalDecisionContent("Project X", "weird", "", 42, "https://maps.example.com")

	if subject != "Estimate Rejected: Project X" {
		t.Errorf("subject = %q (expected default-to-rejected)", subject)
	}
	if !strings.Contains(body, "has been rejected") {
		t.Errorf("body should default to rejected: %q", body)
	}
}
