import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'https://procal.local';
const PATH_ = __ENV.PATH_ || '/';

export const options = {
  insecureSkipTLSVerify: true,
  vus: Number(__ENV.VUS || 20),
  duration: __ENV.DURATION || '3m',
  thresholds: {
    http_req_failed: ['rate==0'],
    http_req_duration: ['p(95)<1000'],
  },
};

export default function () {
  const res = http.get(`${BASE}${PATH_}`);
  check(res, { 'status is 200': (r) => r.status === 200 });
}
