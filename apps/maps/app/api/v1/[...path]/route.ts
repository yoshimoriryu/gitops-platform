// Pass-through proxy from the public maps ALB to the private `dora` ALB.
//
// Intended for the diego iOS app: `dora` is on a private ALB and not
// reachable from the public internet, so diego calls
// `https://procal.example.com/api/v1/*` and this handler forwards
// to `dora.procal.example.com/*` over the VPC.
//
// dora validates the JWT itself; this layer is a dumb forwarder. We strip
// cookies (diego is bearer-only) and Set-Cookie (don't want browser cookies
// leaking through this path either way).
import { NextRequest } from "next/server";
import { doraFetch } from "@/lib/dora";
import { log, serializeError } from "@/lib/log";
import { getMetrics, normalizeRoute } from "@/lib/metrics";

// Hop-by-hop headers (RFC 7230 §6.1) plus a few we don't want to forward.
const STRIP_REQUEST_HEADERS = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
  "host",
  "content-length", // body is re-sent; let fetch recompute
  "cookie",
]);

async function proxy(req: NextRequest, segments: string[]): Promise<Response> {
  const target = `/${segments.join("/")}${req.nextUrl.search}`;
  const path = `/api/v1/${segments.join("/")}`;
  const route = normalizeRoute(path);
  const metrics = getMetrics();
  const start = performance.now();

  const record = (status: number) => {
    const duration_ms = Math.round((performance.now() - start) * 100) / 100;
    metrics.proxyRequests.inc({ method: req.method, route, status: String(status) });
    metrics.proxyDuration.observe({ method: req.method, route, status: String(status) }, duration_ms / 1000);
    return { method: req.method, path, route, status, duration_ms };
  };

  const fwdHeaders = new Headers();
  req.headers.forEach((value, key) => {
    if (!STRIP_REQUEST_HEADERS.has(key.toLowerCase())) {
      fwdHeaders.set(key, value);
    }
  });

  const hasBody = !["GET", "HEAD"].includes(req.method);
  const body = hasBody ? await req.arrayBuffer() : undefined;

  let upstream: Response;
  try {
    upstream = await doraFetch(target, {
      method: req.method,
      headers: fwdHeaders,
      body,
    });
  } catch (err) {
    // dora unreachable (DNS, connection refused, timeout): surface as 502
    // instead of an unhandled 500 with no log line.
    log.error("proxy upstream unreachable", { http: record(502), err: serializeError(err) });
    return Response.json({ detail: "upstream unavailable" }, { status: 502 });
  }

  const respHeaders = new Headers(upstream.headers);
  respHeaders.delete("set-cookie");

  log.info("proxy request", { http: record(upstream.status) });

  return new Response(upstream.body, {
    status: upstream.status,
    headers: respHeaders,
  });
}

type RouteCtx = { params: Promise<{ path: string[] }> };

export async function GET(req: NextRequest, ctx: RouteCtx) {
  return proxy(req, (await ctx.params).path);
}
export async function POST(req: NextRequest, ctx: RouteCtx) {
  return proxy(req, (await ctx.params).path);
}
export async function PATCH(req: NextRequest, ctx: RouteCtx) {
  return proxy(req, (await ctx.params).path);
}
export async function PUT(req: NextRequest, ctx: RouteCtx) {
  return proxy(req, (await ctx.params).path);
}
export async function DELETE(req: NextRequest, ctx: RouteCtx) {
  return proxy(req, (await ctx.params).path);
}
