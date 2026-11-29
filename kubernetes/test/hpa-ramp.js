import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'https://procal.local';
const PATH_ = __ENV.PATH_ || '/';

export const options = {
  insecureSkipTLSVerify: true,
  stages: [
    { duration: '1m', target: 20 },
    { duration: '2m', target: 200 },
    { duration: '2m', target: 200 },
    { duration: '4m', target: 0 },
  ],
};

export default function () {
  const res = http.get(`${BASE}${PATH_}`);
  check(res, { 'status is 200': (r) => r.status === 200 });
}
