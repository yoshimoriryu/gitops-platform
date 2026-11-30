#!/usr/bin/env bash
# Wait for every pod to be Ready, then make one request through maps to dora.
set -euo pipefail

NS=procal
BASE="${DEMO_URL:-http://localhost:30080}"

kubectl -n "$NS" wait --for=condition=Ready pod \
  -l 'app in (dora,maps,boots,postgres,elasticmq)' --timeout=240s
kubectl get pods -A

# Retry briefly: the NodePort mapping can lag a second behind Ready.
check() {
  local path="$1" code=000
  for _ in $(seq 1 20); do
    code="$(curl -s -o /dev/null -w '%{http_code}' "$BASE$path" || true)"
    [ "$code" = 200 ] && break
    sleep 3
  done
  echo "GET $BASE$path -> $code"
  [ "$code" = 200 ]
}

check /api/health        # maps itself
check /api/v1/ready      # maps proxies to dora, which checks Postgres
echo "smoke ok"
