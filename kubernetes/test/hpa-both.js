// Drive BOTH HPAs from a single run using two concurrent k6 scenarios.
//
//   k6 run kubernetes/test/hpa-both.js
//
// Watch both autoscalers react in another terminal:
//   kubectl get hpa -n procal -w
//
// Why two scenarios instead of one endpoint:
//   `/`           → maps (Next.js SSR, CPU-heavy) — and its SSR calls dora,
//                   so dora gets secondary load on a delay.
//   `/api/health` → dora directly, bypassing maps entirely (path-based Ingress rule).
// Hitting only `/` scales maps hard but barely moves dora (~10x cheaper per
// request). Running both profiles at once pushes each tier past its own
// 70% threshold without waiting for the cascade.
//
// Total VUs are kept at 100 on purpose: nginx's http2_max_concurrent_streams
// defaults to 128, and exceeding it produces `INTERNAL_ERROR` stream resets
// that look like application failures but are the ingress controller refusing
// multiplexed streams.

import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'https://procal.local';

const RAMP = [
  { duration: '1m', target: 10 },  // warm up
  { duration: '2m', target: 50 },  // ramp — both HPAs should scale up here
  { duration: '2m', target: 50 },  // hold at peak
  { duration: '4m', target: 0 },   // long tail-off: scale-down has a 5m
                                   // stabilization window, so a short ramp
                                   // down would end before replicas drop
];

export const options = {
  insecureSkipTLSVerify: true,
  scenarios: {
    frontend: {
      executor: 'ramping-vus',
      exec: 'frontend',
      stages: RAMP,
      tags: { tier: 'maps' },
    },
    backend: {
      executor: 'ramping-vus',
      exec: 'backend',
      stages: RAMP,
      tags: { tier: 'dora' },
    },
  },
};

export function frontend() {
  const res = http.get(`${BASE}/`);
  check(res, { 'maps 200': (r) => r.status === 200 });
}

export function backend() {
  const res = http.get(`${BASE}/api/health`);
  check(res, { 'dora 200': (r) => r.status === 200 });
}
