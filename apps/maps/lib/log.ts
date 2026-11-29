// Structured JSON logger for Loki. One object per line on stdout; a log
// collector (Alloy / Promtail) picks up container stdout, so there is no
// Loki client here. Lines carry trace_id/span_id when an OTel span is active
// so Grafana can jump from a log line to its trace in Tempo.
import { trace, isSpanContextValid } from "@opentelemetry/api";

export type Level = "debug" | "info" | "warn" | "error";
type Threshold = Level | "silent";

const ORDER: Record<Threshold, number> = { debug: 10, info: 20, warn: 30, error: 40, silent: 100 };

// Read per call so LOG_LEVEL can be flipped in tests and at runtime.
function threshold(): number {
  const raw = (process.env.LOG_LEVEL ?? "info").toLowerCase() as Threshold;
  return ORDER[raw] ?? ORDER.info;
}

export interface SerializedError {
  name: string;
  message: string;
  stack?: string;
  status?: number;
}

export function serializeError(err: unknown): SerializedError {
  if (err instanceof Error) {
    const out: SerializedError = { name: err.name, message: err.message, stack: err.stack };
    const status = (err as { status?: unknown }).status;
    if (typeof status === "number") out.status = status;
    return out;
  }
  return { name: "Error", message: String(err) };
}

function emit(level: Level, msg: string, fields?: Record<string, unknown>): void {
  if (ORDER[level] < threshold()) return;

  const line: Record<string, unknown> = {
    ts: new Date().toISOString(),
    level,
    service: process.env.OTEL_SERVICE_NAME ?? "maps",
    msg,
  };
  const span = trace.getActiveSpan()?.spanContext();
  if (span && isSpanContextValid(span)) {
    line.trace_id = span.traceId;
    line.span_id = span.spanId;
  }
  if (fields) Object.assign(line, fields);

  process.stdout.write(JSON.stringify(line) + "\n");
}

export const log = {
  debug: (msg: string, fields?: Record<string, unknown>) => emit("debug", msg, fields),
  info: (msg: string, fields?: Record<string, unknown>) => emit("info", msg, fields),
  warn: (msg: string, fields?: Record<string, unknown>) => emit("warn", msg, fields),
  error: (msg: string, fields?: Record<string, unknown>) => emit("error", msg, fields),
};

/** Server actions swallow errors into `{ error }` for the UI; log them first. */
export function logActionError(action: string, err: unknown): void {
  const e = serializeError(err);
  const level: Level = e.status !== undefined && e.status < 500 ? "warn" : "error";
  log[level]("server action failed", { action, err: e });
}
