import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'https://procal.local';
const PATH_ = __ENV.PATH_ || '/';

export const options = {
  insecureSkipTLSVerify: true,
  vus: Number(__ENV.VUS || 50),
  duration: __ENV.DURATION || '90s',
};

export default function () {
  const res = http.get(`${BASE}${PATH_}`);
  check(res, { 'status is 200': (r) => r.status === 200 });
}
