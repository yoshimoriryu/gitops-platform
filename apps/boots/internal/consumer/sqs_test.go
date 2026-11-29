package consumer

import (
	"context"
	"testing"

	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/service/sqs/types"
	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/propagation"
	"go.opentelemetry.io/otel/trace"
)

func TestExtractContext_ReadsTraceparentAttribute(t *testing.T) {
	otel.SetTextMapPropagator(propagation.TraceContext{})

	attrs := map[string]types.MessageAttributeValue{
		"traceparent": {
			DataType:    aws.String("String"),
			StringValue: aws.String("00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"),
		},
	}
	ctx := ExtractContext(context.Background(), attrs)
	sc := trace.SpanContextFromContext(ctx)
	if !sc.IsValid() {
		t.Fatalf("expected a valid remote span context")
	}
	if got := sc.TraceID().String(); got != "4bf92f3577b34da6a3ce929d0e0e4736" {
		t.Errorf("trace id = %s", got)
	}
	if got := sc.SpanID().String(); got != "00f067aa0ba902b7" {
		t.Errorf("span id = %s", got)
	}
	if !sc.IsRemote() {
		t.Errorf("expected remote span context")
	}
}

func TestExtractContext_NoAttributesIsNoop(t *testing.T) {
	ctx := ExtractContext(context.Background(), nil)
	if trace.SpanContextFromContext(ctx).IsValid() {
		t.Fatalf("expected no span context without attributes")
	}
}
