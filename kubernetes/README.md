# Procal on EKS (ingress-alb)

Full-stack deployment of procal — `maps` (Next.js BFF), `dora` (FastAPI) and `boots` (Go SQS→SMTP worker) — to Amazon EKS, reachable over HTTPS at **https://app.example.com**.

State lives outside the cluster: **RDS** for Postgres, **SQS** for the email queue, **SES** for delivery, **Secrets Manager** for credentials. The cluster runs stateless workloads only.

> This is the **Ingress + AWS Load Balancer Controller** variant of the EKS deployment, adapted from a teammate's `gateway-api` branch (which uses Gateway API + NGINX Gateway Fabric + NLB instead — see that branch for the Gateway-based approach). The app manifests (`dora/`, `maps/`, `boots/`, `db/`) are unchanged; only the edge layer (`gateway/` → `ingress/`) and this README differ. The earlier kind/`procal.local` setup is preserved on `local`.

**Contents**

1. [Architecture](#architecture)
2. [Prerequisites](#prerequisites)
3. [What's here](#whats-here)
4. [Cluster prerequisites](#cluster-prerequisites) — subnet tags, AWS Load Balancer Controller
5. [Deploy](#deploy)
6. [How to reach the app](#how-to-reach-the-app)
7. [The email path](#the-email-path)
8. [Autoscaling (HPA)](#autoscaling-hpa)
9. [Disruption budget (PDB)](#disruption-budget-pdb)
10. [Zero-downtime rolling updates](#zero-downtime-rolling-updates)
11. [Load testing](#load-testing)
12. [Common operations](#common-operations)
13. [Teardown](#teardown)
14. [Troubleshooting](#troubleshooting)

## Architecture

| Component | Value |
|---|---|
| Cluster | `procal-cluster`, `ap-southeast-3`, 2 nodes |
| VPC | `vpc-0123456789abcdef0` — 3 public / 3 private / 3 isolated (RDS) subnets |
| Images | ECR `123456789012.dkr.ecr.ap-southeast-3.amazonaws.com/procal/*` |
| Database | RDS `procal-database`, Postgres 17.6, `rds.force_ssl=1` |
| Queue | SQS `procal-boots-sqs` (+ DLQ) |
| Secrets | Secrets Manager `procal-secrets` |
| Edge | Ingress + AWS Load Balancer Controller → ALB, target-type `ip`, TLS from ACM |

### Request path

```
browser → app.example.com
  → Route53 A/ALIAS record (created manually, points at the ALB)
  → ALB :443, TLS terminated here with the ACM cert
  → target group → pod IP :3000, plaintext HTTP   ← ip targets, no node hop
  → maps pod
```

`dora` is **not** exposed externally — no Ingress rule points at it. maps is a BFF — server components call dora over `http://dora:8000` in-cluster, and `maps/app/api/v1/[...path]` proxies the iOS app. Keeping dora private is deliberate.

### One controller, one job

**AWS Load Balancer Controller** watches the `Ingress` directly — no Gateway API, no second data-plane controller. It provisions the ALB, target groups, and listener rules straight from `ingress/ingress.yaml`'s annotations.

This collapses what the gateway-api branch splits into two components (NGF routing + LBC provisioning) into one. The tradeoff the gateway-api branch's README notes for choosing Gateway API — an ALB Ingress **cannot rewrite paths** — doesn't bite here because dora is never routed through the Ingress at all; only `maps` has a rule, so no rewrite is ever needed.

⚠️ **`alb.ingress.kubernetes.io/target-type: ip` is what registers pod IPs directly** as ALB targets, skipping the NodePort hop that `target-type: instance` would use. Same effect as the gateway-api branch's NLB `nlb-target-type: ip`.

### Identity: Pod Identity, not IRSA

Deliberate split, unlike the gateway-api branch's all-Pod-Identity cluster — this branch runs **both** mechanisms, because the baseline milestone requires demonstrating both:

| ServiceAccount | Mechanism | Role | Grants |
|---|---|---|---|
| `procal/dora` | Pod Identity | `procal-dora-role` | `sqs:SendMessage`, `secretsmanager:GetSecretValue` |
| `procal/boots` | Pod Identity | `procal-boots-role` | `sqs:Receive/Delete/GetQueueAttributes`, `secretsmanager:GetSecretValue` |
| `kube-system/aws-load-balancer-controller` | **IRSA** | `lbc-role` | `AWSLoadBalancerControllerIAMPolicy` (EC2, ELBv2, ACM, WAF) |

App workloads (dora, boots) use **Pod Identity** — no OIDC provider needed for them, no per-role trust-policy JSON, just an association (`eks create-pod-identity-association`). The **ALB controller uses IRSA** instead — this cluster *does* need an IAM OIDC provider registered (`eksctl utils associate-iam-oidc-provider` or the console equivalent) plus a standard OIDC trust policy on `lbc-role`, scoped to the `kube-system:aws-load-balancer-controller` ServiceAccount via the `system:serviceaccount:kube-system:aws-load-balancer-controller` subject condition.

Because the Pod Identity associations live in the EKS control plane rather than in a manifest, `dora`/`boots` ServiceAccount YAML in this repo names no role — verify that mapping against reality with:

```bash
aws eks list-pod-identity-associations --cluster-name procal-cluster --region ap-southeast-3
```

The LBC's ServiceAccount, by contrast, DOES carry the `eks.amazonaws.com/role-arn` annotation (standard IRSA) — Helm sets it when installing the chart with `serviceAccount.annotations."eks\.amazonaws\.com/role-arn"=arn:aws:iam::123456789012:role/lbc-role`.

## Prerequisites

| Tool | Purpose |
|---|---|
| `aws` CLI v2 | AWS access via SSO profile `sandbox` |
| `kubectl` | talks to the cluster |
| `helm` | installs AWS Load Balancer Controller |
| `k6` | load testing |

```bash
aws sso login --profile sandbox
aws eks update-kubeconfig --name procal-cluster --region ap-southeast-3 --profile sandbox
```

⚠️ **Every `kubectl` call authenticates through the AWS CLI.** When the SSO token expires, kubectl fails with `getting credentials: exec: executable aws failed with exit code 255` — that's an expired token, not a broken cluster. Re-run `aws sso login`.

## What's here

| Path | Contents |
|---|---|
| `namespace.yaml` | the `procal` namespace |
| `dora/` | Deployment, Service, ServiceAccount, ConfigMap, HPA, PDB |
| `maps/` | Deployment, Service, HPA, PDB |
| `boots/` | Deployment (no Service — headless consumer), ServiceAccount, ConfigMap |
| `db/` | migrate + seed **Jobs** only — the database is RDS |
| `ingress/` | single ALB Ingress resource (replaces the gateway-api branch's `gateway/` — no Gateway API, no NGF) |
| `test/` | k6 load scripts |

No Secret manifests. `DB_PASSWORD` and `JWT_SECRET` are read from Secrets Manager at startup, so nothing sensitive is committed. `db/` keeps its name but holds only Jobs — they're dora's image running `alembic upgrade head` and `seed.py`, which is why they need dora's ServiceAccount.

## Cluster prerequisites

One-time infrastructure, in order. Skip to [Deploy](#deploy) if the cluster is already prepared.

### 1. Tag subnets for load balancer placement

The cloud-controller-manager discovers subnets by tag. Without these, `Service: LoadBalancer` fails with a subnet-discovery error:

```bash
aws --profile sandbox ec2 create-tags \
  --resources subnet-0123456789abcdef0 subnet-0123456789abcdef0 subnet-0123456789abcdef0 \
  --tags Key=kubernetes.io/role/elb,Value=1 \
         Key=kubernetes.io/cluster/procal-cluster,Value=shared

aws --profile sandbox ec2 create-tags \
  --resources subnet-0123456789abcdef0 subnet-0123456789abcdef0 subnet-0123456789abcdef0 \
  --tags Key=kubernetes.io/role/internal-elb,Value=1 \
         Key=kubernetes.io/cluster/procal-cluster,Value=shared
```

The three isolated RDS subnets stay untagged — nothing should ever place a load balancer there.

### 2. AWS Load Balancer Controller (IRSA)

Must exist **before** the Ingress, or there's nothing to provision the ALB from it.

Unlike the gateway-api branch's Pod Identity setup, this role uses **IRSA** — deliberate, to demonstrate both mechanisms in one cluster (see [Identity](#identity-pod-identity-not-irsa)). Needs an IAM OIDC provider registered against the cluster first — a console-created cluster has an OIDC issuer URL but does NOT auto-register it as an IAM Identity Provider, that's a manual step:

```bash
# 1. Register the cluster's OIDC issuer as an IAM Identity Provider (skip if already done)
eksctl utils associate-iam-oidc-provider --cluster procal-cluster --region ap-southeast-3 --approve

# 2. Role + trust policy scoped to the LBC ServiceAccount via OIDC sub claim
OIDC_ID=$(aws eks describe-cluster --name procal-cluster --region ap-southeast-3 \
  --query "cluster.identity.oidc.issuer" --output text | cut -d'/' -f5)

aws iam create-role --role-name lbc-role \
  --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Federated":"arn:aws:iam::123456789012:oidc-provider/oidc.eks.ap-southeast-3.amazonaws.com/id/'"$OIDC_ID"'"},"Action":"sts:AssumeRoleWithWebIdentity","Condition":{"StringEquals":{"oidc.eks.ap-southeast-3.amazonaws.com/id/'"$OIDC_ID"':sub":"system:serviceaccount:kube-system:aws-load-balancer-controller"}}}]}'

aws iam attach-role-policy --role-name lbc-role \
  --policy-arn arn:aws:iam::123456789012:policy/AWSLoadBalancerControllerIAMPolicy

# 3. Install the controller, ServiceAccount annotated with the IRSA role
helm repo add eks https://aws.github.io/eks-charts && helm repo update eks
helm upgrade --install aws-load-balancer-controller eks/aws-load-balancer-controller -n kube-system \
  --set clusterName=procal-cluster \
  --set region=ap-southeast-3 \
  --set vpcId=vpc-0123456789abcdef0 \
  --set serviceAccount.create=true \
  --set serviceAccount.name=aws-load-balancer-controller \
  --set serviceAccount.annotations."eks\.amazonaws\.com/role-arn"=arn:aws:iam::123456789012:role/lbc-role

kubectl wait -n kube-system --for=condition=Available deploy/aws-load-balancer-controller --timeout=5m
```

No Gateway API CRDs, no NGINX Gateway Fabric — `kubectl apply -f ingress/ingress.yaml` (see [Deploy](#deploy)) is the only remaining piece once this controller is running. external-dns is also skipped here; the Route53 record is created by hand once the ALB's DNS name exists (optional automation, not required for baseline).

## Deploy

```bash
kubectl apply -f namespace.yaml
kubectl apply -f dora/ -f maps/ -f boots/
```

Then the schema. Job pod templates are immutable, so delete before re-applying:

```bash
kubectl delete job -n procal db-migrate-job db-seed-job --ignore-not-found
kubectl apply -f db/db-migrate-job.yaml
kubectl wait --for=condition=complete job/db-migrate-job -n procal --timeout=300s
kubectl apply -f db/db-seed-job.yaml
kubectl wait --for=condition=complete job/db-seed-job -n procal --timeout=300s
```

⚠️ **Run migrations before dora is healthy, or expect restarts.** dora's startup lifespan looks up `BOOTSTRAP_ADMIN_EMAIL`; against an empty schema that raises `relation "users" does not exist` and the container exits 3. It self-heals once the migration lands, but the restart count is alarming if you don't know why.

Finally the edge — one manifest, no Helm release, no Gateway/HTTPRoute:

```bash
kubectl apply -f ingress/ingress.yaml
```

### Validate before applying

```bash
kubectl apply --dry-run=server -f dora/ -f maps/ -f boots/ -f ingress/ingress.yaml
```

Server-side dry-run catches misplaced fields that would otherwise fail mid-apply, where the error scrolls past among the successes.

### Verify

```bash
kubectl get pods,svc -n procal
kubectl get ingress -n procal procal
kubectl describe ingress -n procal procal | grep -A2 Events
```

Want an `ADDRESS` populated on the Ingress (the ALB's DNS name) within a couple minutes. **No `ADDRESS` after 3-4 minutes means subnet-tag discovery failed** — check the public subnets carry `kubernetes.io/role/elb=1` and `kubernetes.io/cluster/procal-cluster=shared` (§ Cluster prerequisites step 1), then check the controller logs (`kubectl logs -n kube-system deploy/aws-load-balancer-controller`) for the actual discovery error — it won't surface in `kubectl describe ingress`.

## How to reach the app

The AWS-specific configuration lives directly as annotations on the Ingress (`ingress/ingress.yaml`) — no Helm flags, no separate Gateway object:

```yaml
annotations:
  kubernetes.io/ingress.class: alb
  alb.ingress.kubernetes.io/scheme: internet-facing
  alb.ingress.kubernetes.io/target-type: ip                 # register pod IPs, skip the NodePort hop
  alb.ingress.kubernetes.io/listen-ports: '[{"HTTP":80},{"HTTPS":443}]'
  alb.ingress.kubernetes.io/ssl-redirect: '443'              # HTTP:80 -> HTTPS:443, built in
  alb.ingress.kubernetes.io/certificate-arn: <CERT_ARN>
```

`ssl-redirect` is the whole story for HTTP→HTTPS here — one annotation, no second listener, no `sectionName` choreography, no `RequestRedirect` rule. The ALB adds the redirect rule on port 80 itself. This is the concrete payoff of the earlier tradeoff: an ALB Ingress can't rewrite paths, but since dora is never routed through it, that limitation costs nothing, and in exchange the TLS/redirect setup collapses from the gateway-api branch's ~60 lines (two listeners + a dedicated redirect HTTPRoute + `sectionName` binding) to one annotation.

### Pod readiness gates

`namespace.yaml` carries `elbv2.k8s.aws/pod-readiness-gate-inject: enabled` — this applies to ALB target registration the same way it does for the gateway-api branch's NLB. LBC's webhook injects a readiness gate per target group into pods it registers:

```
target-health.elbv2.k8s.aws/k8s-procal-procalng-<hash>=True
```

A pod is not `Ready` until the ALB reports it **healthy in its target group**. Rollouts then wait on real load balancer state instead of a guess.

⚠️ **`kubectl get pods` shows container readiness, not pod readiness.** A pod can read `1/1 Running` while its gates are still `False` and the Deployment is correctly refusing to progress. Check conditions directly:

```bash
kubectl get pod -n procal <pod> -o jsonpath='{range .status.conditions[*]}{.type}={.status}{"\n"}{end}'
```

### Smoke test

```bash
curl -sS -o /dev/null -w "https %{http_code}\n" https://app.example.com/
curl -sSI http://app.example.com | head -3
```

`200` over HTTPS with a valid certificate, and `301` with `Location: https://…` over plain HTTP.

Confirm targets are pod IPs rather than NodePorts — this is the visible payoff of `target-type: ip`:

```bash
aws elbv2 describe-target-health --target-group-arn <arn> --region ap-southeast-3 \
  --query 'TargetHealthDescriptions[].[Target.Id,Target.Port,TargetHealth.State]' --output text
# 10.0.0.10  3000  healthy      ← pod IP
# not: i-0123456789abcdef0  31623  healthy
```

## The email path

Login is email + 6-digit OTP; there are no passwords. The full chain:

```
dora → SQS → boots → SMTP (SES Mail Manager ingress) → rule set "send-to-internet" → SES → inbox
```

Bootstrap users come from `db-seed-job`; addresses live in `dora/dora-config-map.yaml`.

### ⚠️ SES is in sandbox mode

`ProductionAccessEnabled: false` on this shared account. **Only verified recipients receive mail**, capped at 200/day and 1/second — those two numbers are the giveaway that an account is sandboxed, since production starts at 50,000/day.

```bash
aws --profile sandbox sesv2 get-account --query ProductionAccessEnabled
aws --profile sandbox sesv2 create-email-identity --email-identity someone@example.com
```

The recipient then clicks a confirmation link. Production access is the mentor's call on a shared account — verify recipients instead.

### The sender needs no mailbox

`SMTP_FROM_ADDRESS` is `no-reply@app.example.com`, which is not a real inbox. It doesn't need to be: `example.com` is verified as a **domain** identity with DKIM, and domain verification covers subdomains — so verifying the parent zone once covers `app.example.com` (and every other team member's subdomain) without a separate identity per person. Domain verification proves DNS control, never mailbox existence — that's how every `no-reply@` works.

Recipient verification is the opposite: it requires a real, readable inbox, because confirmation happens by clicking a link.

### ⚠️ Failures here are silent by design

The Mail Manager rule set has one rule with `ActionFailurePolicy: DROP`. When the `Send` action fails, the message is discarded — **no bounce, no retry, and nothing reported back to boots**. The ingress point already returned SMTP `250`, so boots correctly treats it as sent and deletes the SQS message. Acceptance is not delivery.

That combination makes a broken email path look like a working one. The only visibility is CloudWatch:

```bash
aws --profile sandbox cloudwatch get-metric-statistics \
  --namespace AWS/SES/MailManager --metric-name ActionSuccessful \
  --dimensions Name=RuleSetId,Value=rs-e2rbio5esgxp3vmlh6v2wcnd \
  --start-time $(date -u -v-15M +%Y-%m-%dT%H:%M:%SZ) --end-time $(date -u +%Y-%m-%dT%H:%M:%SZ) \
  --period 300 --statistics Sum
```

`ExecutionSuccessful: 1` with `ActionSuccessful: 0` means the rule ran and the send failed. Adding an **Archive** to the rule set would make the messages inspectable — worth doing.

### Isolating a failure

Bypass the whole queue and hit SES directly. This distinguishes an SES problem from a Mail Manager or boots problem in one command:

```bash
aws --profile sandbox sesv2 send-email \
  --from-email-address no-reply@app.example.com \
  --destination ToAddresses=you@example.com \
  --content '{"Simple":{"Subject":{"Data":"test"},"Body":{"Text":{"Data":"test"}}}}'
```

## Autoscaling (HPA)

Both services: `minReplicas: 2`, `maxReplicas: 4`, target **70% CPU utilization**.

```
desiredReplicas = ceil( currentReplicas × (currentMetric / targetMetric) )
```

**`Utilization` is a percentage of the CPU *request*, not of a core.** maps requests `250m`, so 70% means a scale-up threshold of **175m average per pod**. A single replica measured **1513m** under load (see [RIGHTSIZING.md](RIGHTSIZING.md)) — 605% — so it goes straight to `maxReplicas`.

CPU requests are therefore a hard prerequisite: no request means no denominator, and the HPA reports `<unknown>` forever.

⚠️ **`replicas:` must stay out of the Deployment manifests.** HPA writes to the `scale` subresource; leaving `replicas:` in the manifest means the next `kubectl apply` resets it, fighting the autoscaler. The flapping looks like an HPA bug but is self-inflicted.

Scale-up is fast; scale-down waits out a 5-minute stabilization window.

## Disruption budget (PDB)

`dora/dora-pdb.yaml` and `maps/maps-pdb.yaml` — both `maxUnavailable: 1`.

### What a PDB governs

| | Governed by |
|---|---|
| Your own rolling update (`kubectl apply`, image change) | Deployment `strategy.rollingUpdate` — **not** the PDB |
| `kubectl drain`, node upgrades, autoscaler evictions | **PDB** |
| Node crash, OOMKill, `kubectl delete pod` | **Nothing** — involuntary or API-bypassing |

A PDB constrains the **eviction API only**.

### ⚠️ Why `minReplicas: 2` is part of the PDB, not separate from it

A PDB rations availability; it cannot create it. Kubernetes computes:

```
desiredHealthy      = replicas - maxUnavailable
disruptionsAllowed  = currentHealthy - desiredHealthy
```

| replicas | `maxUnavailable: 1` → desiredHealthy | after one eviction |
|---|---|---|
| **1** | `1 - 1 = 0` | 0 healthy — **service down** |
| **2** | `2 - 1 = 1` | 1 healthy — **service up** |

Both display `ALLOWED DISRUPTIONS: 1`. At one replica that number is a lie: `desiredHealthy` is **zero**, meaning "I'm fine with nothing running", and the eviction is always permitted. The PDB is decorative.

With one replica there is no good option — `minAvailable: 1` gives `disruptionsAllowed: 0` and blocks `kubectl drain` **forever**, which is a self-inflicted outage during maintenance. The second replica is what makes the budget mean anything: evictions become sequential, because the second is blocked until the first pod's replacement is Ready.

`maxUnavailable` is preferred over `minAvailable` because it holds at any scale — with `maxReplicas: 4`, `minAvailable: 1` would permit three simultaneous evictions.

### Demonstrating enforcement

`kubectl drain --dry-run=server` **cannot** show a PDB working: dry-run evaluates each eviction independently against unchanged state, so the budget never depletes. It shows intent, not enforcement. To see a real block, temporarily set `maxUnavailable: 0`, then drain — and remember `drain` **cordons the node even when evictions fail**, so always `kubectl uncordon` afterwards.

## Zero-downtime rolling updates

```yaml
strategy:
  rollingUpdate:
    maxUnavailable: 0    # never dip below desired count (default is 25%)
    maxSurge: 1
```

```yaml
lifecycle:
  preStop: {exec: {command: ["sh", "-c", "sleep 5"]}}   # container-level
terminationGracePeriodSeconds: 30                        # pod-level
```

**`maxUnavailable: 0` alone still drops requests.** On pod deletion two things happen in parallel: kubelet sends SIGTERM, *and* the endpoints controller removes the pod from the Service so kube-proxy can rewrite iptables on every node. The second is asynchronous — during that window traffic still routes to a pod that has begun shutting down. `preStop` delays SIGTERM so the pod keeps serving while endpoint removal propagates.

Measured on kind: **0 failures / 239,606 requests**, p95 28.8ms. One request hit `max: 5017ms` — held for the full `preStop` window rather than dropped. That's the trade: a delayed response instead of a failed one.

⚠️ `maxUnavailable: 0` also means a **failing rollout deadlocks**. The old ReplicaSet cannot scale down until the new one has an available pod, so a bad image tag leaves both ReplicaSets at 1 replica indefinitely. Delete the stale ReplicaSet by hand.

### `preStop` vs readiness gates

`preStop: sleep 5` is a *guess* at how long endpoint propagation takes. For `maps` — the one workload behind the ALB — readiness gates replace the guess on the way **in** — a pod isn't Ready until the ALB says it's healthy — and the target group's deregistration delay covers the way **out**, draining connections before the pod goes.

`dora` keeps `preStop` too even though it's never behind a load balancer target group (it sits behind a ClusterIP Service only, called in-cluster by maps) — endpoint propagation to kube-proxy still has the same asynchronous gap regardless of what's in front of the Service.

## Load testing

```bash
k6 run test/rightsizing.js       # flat load — read `kubectl top` against it
k6 run test/hpa-ramp.js          # ramp up/down — watch replicas move
k6 run test/zero-downtime.js     # asserts 0 failed requests
```

Point them at the public hostname. In a second terminal:

```bash
kubectl top pods -n procal --containers
kubectl get hpa -n procal -w
```

k6 exits **non-zero** if a single request fails — the exit code is the proof, not an eyeballed table.

## Common operations

```bash
# Re-run migrations/seed (Job pod templates are immutable — delete first)
kubectl delete job db-migrate-job db-seed-job -n procal
kubectl apply -f db/db-migrate-job.yaml -f db/db-seed-job.yaml

# Ship a new image
docker build -t …/procal/maps:1.0.1 ../maps
docker push …/procal/maps:1.0.1
# bump the tag in maps/maps-deployment.yaml, then:
kubectl apply -f maps/ && kubectl rollout status deploy/maps -n procal

# ConfigMap changes need a restart — env is read once at startup
kubectl apply -f boots/ && kubectl rollout restart deploy/boots -n procal

# Logs
kubectl logs -n procal deploy/dora --tail=50 -f
kubectl logs -n procal deploy/dora --previous    # the crashed container, not the running one

# Reach RDS (it is in isolated subnets — no route from your laptop)
kubectl run pgcheck -n procal --rm -it --restart=Never --image=postgres:17-alpine -- \
  psql "postgresql://dora:<password>@<RDS_HOST>:5432/dora?sslmode=require"
```

## Teardown

### 1. Drop the app, keep the cluster

```bash
kubectl delete -f ingress/ingress.yaml -f dora/ -f maps/ -f boots/ -f db/
```

⚠️ `kubectl apply` has no memory of deleted files — removing a manifest from the repo does **not** remove the object from the cluster. Objects created by earlier revisions linger until deleted explicitly. That gap is the argument for `--prune` or a GitOps controller.

RDS data is untouched — it lives outside the cluster.

### 2. Release the load balancer

```bash
kubectl delete -f ingress/ingress.yaml
```

Deleting the Ingress removes the ALB directly — **the main recurring cost**. Do this when you're done for the day; re-`apply` the same manifest to bring it back (new ALB, new DNS name unless you kept a stable Route53 record pointed at it via an alias that gets repointed).

To remove the controller too:

```bash
helm uninstall aws-load-balancer-controller -n kube-system
```

No external-dns in this branch, so no DNS records to clean up automatically — if you pointed Route53 manually at the ALB, remove that record by hand.

## Troubleshooting

**`getting credentials: exec: executable aws failed with exit code 255`.** Expired SSO token, not a cluster problem. `aws sso login --profile sandbox`.

**dora stuck at `Init:0/1`.** An older revision had a `wait-for-db` initContainer polling `pg_isready -h db` — a Service that no longer exists now the database is RDS. It waits forever. The initContainer is gone from this branch; if you see this, you're running a stale manifest.

**dora crashes with `Failed to fetch secrets from AWS Secrets Manager (secret: procal-<env>-secrets)`.** `SECRET_NAME` is missing from `dora-config-map.yaml`, so dora falls back to the default in `app/config.py` — which its IAM policy doesn't permit. Set `SECRET_NAME: procal-secrets`.

**`db-migrate-job` or `db-seed-job` fails with a credentials error.** The Jobs need `serviceAccountName: dora`. They run dora's image, so they hit Secrets Manager on import — under the `default` ServiceAccount there's no Pod Identity association and no credentials.

**maps in `CrashLoopBackOff` with `ECONNREFUSED` to dora.** Cascade, not a maps bug — fix dora first. Note that after many restarts the backoff is pinned at its 5-minute ceiling, so maps can look broken long after dora recovers. `kubectl delete pod` to reset the timer rather than waiting.

**Ingress has no `ADDRESS` after several minutes, or the ALB never appears.** Check subnet tags first — public subnets need `kubernetes.io/role/elb=1` **and** `kubernetes.io/cluster/procal-cluster=shared` (§ Cluster prerequisites step 1), missing either one fails ALB auto-discovery silently. Then confirm the controller is actually running (`kubectl get pods -n kube-system -l app.kubernetes.io/name=aws-load-balancer-controller`) and check its logs for the real discovery error — `kubectl describe ingress` won't show it.

**`rollout restart` on `maps` looks stuck at `UP-TO-DATE 1`.** Usually not stuck. With `target-type: ip` the old pod enters `draining`/`Target.DeregistrationInProgress` and the target group's deregistration delay (300s by default) must elapse before it's removed. Readiness gates also hold the new pod un-Ready until the ALB reports it healthy. Confirm with `describe-target-health` before assuming failure — a slower rollout is the feature, not a fault.

**Login code never arrives, but everything reports success.** Recipient isn't verified in the SES sandbox. The failure is swallowed by `ActionFailurePolicy: DROP` — see [The email path](#the-email-path). Check `ActionSuccessful` in CloudWatch; an SQS queue at depth 0 proves the queue worked, not that mail was sent.

**PDB shows `ALLOWED DISRUPTIONS: 1` but a drain still took the service down.** Check the replica count. At 1 replica that budget permits total unavailability — see [Disruption budget](#disruption-budget-pdb).

**`relation "users" does not exist`.** Migrations haven't run against this database. Delete and re-apply both Jobs.
