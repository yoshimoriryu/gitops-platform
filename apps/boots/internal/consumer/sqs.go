package consumer

import (
	"context"
	"log/slog"
	"time"

	"github.com/aws/aws-sdk-go-v2/aws"
	awsconfig "github.com/aws/aws-sdk-go-v2/config"
	"github.com/aws/aws-sdk-go-v2/service/sqs"
	"github.com/aws/aws-sdk-go-v2/service/sqs/types"
	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/codes"
	"go.opentelemetry.io/otel/trace"

	bootscfg "boots/internal/config"
	"boots/internal/obs"
)

type Handler interface {
	Handle(ctx context.Context, body string) error
}

type Consumer struct {
	cfg    *bootscfg.Config
	client *sqs.Client
	h      Handler
	log    *slog.Logger
}

func New(ctx context.Context, cfg *bootscfg.Config, h Handler, log *slog.Logger) (*Consumer, error) {
	awsCfg, err := awsconfig.LoadDefaultConfig(ctx, awsconfig.WithRegion(cfg.AwsRegion))
	if err != nil {
		return nil, err
	}
	opts := func(o *sqs.Options) {}
	if cfg.AwsEndpointURL != "" {
		ep := cfg.AwsEndpointURL
		opts = func(o *sqs.Options) { o.BaseEndpoint = &ep }
	}
	if log == nil {
		log = slog.Default()
	}
	return &Consumer{
		cfg:    cfg,
		client: sqs.NewFromConfig(awsCfg, opts),
		h:      h,
		log:    log,
	}, nil
}

func (c *Consumer) Run(ctx context.Context) {
	for {
		if ctx.Err() != nil {
			return
		}

		out, err := c.client.ReceiveMessage(ctx, &sqs.ReceiveMessageInput{
			QueueUrl:            &c.cfg.SQSQueueURL,
			MaxNumberOfMessages: 10,
			WaitTimeSeconds:     20,
			// dora publishes W3C trace context (traceparent/tracestate) as
			// message attributes; without asking for them SQS omits them.
			MessageAttributeNames: []string{"All"},
		})
		if err != nil {
			if ctx.Err() != nil {
				return
			}
			obs.SQSErrors.WithLabelValues("receive").Inc()
			c.log.ErrorContext(ctx, "sqs receive failed", "err", err.Error())
			time.Sleep(2 * time.Second)
			continue
		}

		for _, m := range out.Messages {
			c.process(ctx, m)
		}
	}
}

// process handles one message inside a consumer span that continues the
// trace dora started when it published the notification.
func (c *Consumer) process(ctx context.Context, m types.Message) {
	obs.MessagesReceived.Inc()
	msgID := aws.ToString(m.MessageId)

	ctx = ExtractContext(ctx, m.MessageAttributes)
	ctx, span := otel.Tracer(obs.TracerName).Start(ctx, "sqs.process",
		trace.WithSpanKind(trace.SpanKindConsumer),
		trace.WithAttributes(
			attribute.String("messaging.system", "aws_sqs"),
			attribute.String("messaging.operation.type", "process"),
			attribute.String("messaging.message.id", msgID),
			attribute.String("messaging.destination.name", c.cfg.SQSQueueURL),
		),
	)
	defer span.End()

	log := c.log.With("message_id", msgID)
	start := time.Now()

	if err := c.h.Handle(ctx, aws.ToString(m.Body)); err != nil {
		// Nack: leave message; SQS will redeliver after visibility timeout,
		// eventually moving to DLQ per the queue's redrive policy.
		span.RecordError(err)
		span.SetStatus(codes.Error, err.Error())
		log.ErrorContext(ctx, "message handling failed, will retry",
			"err", err.Error(), "duration_ms", time.Since(start).Milliseconds())
		return
	}

	if _, err := c.client.DeleteMessage(ctx, &sqs.DeleteMessageInput{
		QueueUrl:      &c.cfg.SQSQueueURL,
		ReceiptHandle: m.ReceiptHandle,
	}); err != nil {
		obs.SQSErrors.WithLabelValues("delete").Inc()
		span.RecordError(err)
		span.SetStatus(codes.Error, "delete failed")
		log.ErrorContext(ctx, "sqs delete failed", "err", err.Error())
		return
	}
	log.InfoContext(ctx, "message handled", "duration_ms", time.Since(start).Milliseconds())
}

// ExtractContext returns ctx enriched with the remote span context carried in
// SQS string message attributes (traceparent / tracestate / baggage).
func ExtractContext(ctx context.Context, attrs map[string]types.MessageAttributeValue) context.Context {
	if len(attrs) == 0 {
		return ctx
	}
	carrier := obs.Carrier{}
	for k, v := range attrs {
		if v.StringValue != nil {
			carrier[k] = *v.StringValue
		}
	}
	return otel.GetTextMapPropagator().Extract(ctx, carrier)
}
