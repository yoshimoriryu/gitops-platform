#!/usr/bin/env bash
# Bring up the local kind demo.
#   demo/up.sh            kind + stand-ins + `helm install` of ./helm (works on a private repo)
#   demo/up.sh --argocd   kind + stand-ins + Argo CD syncing ./helm from GitHub
#
# Needs: docker, kind, kubectl, helm.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

CLUSTER=procal-demo
NS=procal
TAG=demo
ARGOCD_VERSION=v3.6.3
MODE=helm
[ "${1:-}" = "--argocd" ] && MODE=argocd

log() { printf '\n==> %s\n' "$*"; }

for tool in docker kind kubectl helm; do
  command -v "$tool" >/dev/null || { echo "missing tool: $tool" >&2; exit 1; }
done
docker info >/dev/null 2>&1 || { echo "docker is not running" >&2; exit 1; }

log "kind cluster $CLUSTER"
if kind get clusters 2>/dev/null | grep -qx "$CLUSTER"; then
  echo "cluster already exists, reusing it"
else
  kind create cluster --config demo/kind-config.yaml --wait 120s
fi
kubectl config use-context "kind-$CLUSTER" >/dev/null

log "build and load the service images"
for svc in dora maps boots; do
  docker build -q -t "local/procal/$svc:$TAG" "apps/$svc" >/dev/null
  kind load docker-image "local/procal/$svc:$TAG" --name "$CLUSTER"
done

log "stand-ins for RDS and SQS"
kubectl apply -f demo/deps.yaml
# Throwaway local credentials. dora and boots read these from env, which makes
# them skip AWS Secrets Manager.
DB_PASSWORD=dora-local-dev
kubectl -n "$NS" create secret generic procal-demo \
  --from-literal=POSTGRES_PASSWORD="$DB_PASSWORD" \
  --from-literal=DATABASE_URL="postgresql+asyncpg://dora:$DB_PASSWORD@postgres:5432/dora" \
  --from-literal=JWT_SECRET=local-dev-jwt-not-a-secret \
  --from-literal=AWS_ACCESS_KEY_ID=local \
  --from-literal=AWS_SECRET_ACCESS_KEY=local \
  --from-literal=SMTP_USERNAME=local \
  --from-literal=SMTP_PASSWORD=local \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl -n "$NS" rollout status deploy/postgres deploy/elasticmq --timeout=180s

if [ "$MODE" = helm ]; then
  log "helm install procal (migrate and seed run as hooks first)"
  helm upgrade --install procal helm -n "$NS" \
    -f demo/values-kind.yaml --wait --timeout 6m
else
  log "install Argo CD $ARGOCD_VERSION"
  kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
  kubectl apply -n argocd --server-side --force-conflicts \
    -f "https://raw.githubusercontent.com/argoproj/argo-cd/$ARGOCD_VERSION/manifests/install.yaml"
  kubectl -n argocd rollout status deploy/argocd-server deploy/argocd-repo-server \
    deploy/argocd-applicationset-controller deploy/argocd-redis --timeout=300s
  kubectl -n argocd rollout status statefulset/argocd-application-controller --timeout=300s

  REPO_URL="${DEMO_REPO_URL:-https://github.com/yoshimoriryu/gitops-platform.git}"
  REVISION="${DEMO_REVISION:-$(git rev-parse --abbrev-ref HEAD)}"
  if [ -n "${DEMO_REPO_TOKEN:-}" ]; then
    # Only needed while the repository is private. The token is read from the
    # environment and never printed.
    log "register repository credentials with Argo CD"
    kubectl -n argocd create secret generic demo-repo \
      --from-literal=type=git --from-literal=url="$REPO_URL" \
      --from-literal=username=git --from-literal=password="$DEMO_REPO_TOKEN" \
      --dry-run=client -o yaml \
      | kubectl label --local -f - argocd.argoproj.io/secret-type=repository -o yaml \
      | kubectl apply -f -
  fi
  log "apply the Application ($REPO_URL @ $REVISION)"
  sed -e "s#__REPO_URL__#$REPO_URL#g" -e "s#__REVISION__#$REVISION#g" \
    demo/argocd-application.yaml | kubectl apply -f -
  echo "waiting for Argo CD to sync and the pods to become Ready"
  for _ in $(seq 1 60); do
    kubectl -n "$NS" get deploy dora maps boots >/dev/null 2>&1 && break
    sleep 5
  done
  kubectl -n "$NS" rollout status deploy/dora deploy/maps deploy/boots --timeout=360s
fi

log "pods"
kubectl get pods -n "$NS"
echo
echo "maps is on http://localhost:30080   (make demo-smoke to check it, make demo-down to remove it)"
