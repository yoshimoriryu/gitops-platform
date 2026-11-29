# procal Helm chart

Umbrella chart for procal on EKS: `dora` (FastAPI), `maps` (Next.js BFF) and `boots` (Go SQS→SMTP
worker), with shared templates in a `type: library` subchart.

> **This chart is a TEMPLATE. It describes no environment.**
>
> Hostname, image registry and tags, certificate ARN, secret name, queue URL, RDS host and bootstrap
> emails are **absent** from it — not empty, absent — and guarded by `required`. Rendering without an
> environment's values file fails immediately:
>
> ```
> Error: execution error at (procal/charts/maps/templates/deployment.yaml:1:3):
> global.image.registry is required -- set it in platform/envs/<env>/procal-values.yaml
> ```
>
> Always render with a cluster's values:
>
> ```bash
> helm template procal . -f ../platform/envs/dev/procal-values.yaml
> ```
>
> ⚠️ **Do not deploy from a laptop.** Argo CD reconciles this chart continuously; `helm upgrade` and
> `kubectl apply` both fight it. The deploy path is: push → Argo CD syncs.

Deployed from [`platform/`](../platform), which
supplies the values and owns the Applications.

## Layout

The **repo root is the chart root**, so `Chart.yaml`, `values.yaml`, `templates/` and `charts/` are
siblings:

```
.
├── Chart.yaml
├── values.yaml                   structural + tunable defaults only
├── templates/
│   └── gatewayclass.yaml         cluster-scoped ALB GatewayClass, gated off
└── charts/
    ├── shared/                   type: library — partials, renders nothing itself
    ├── dora/                     + migrate and seed Jobs (Helm hooks)
    ├── maps/                     + Gateway, HTTPRoutes, TargetGroupConfiguration
    └── boots/
```

`charts/` keeps its name: it is the only directory Helm scans for subcharts.

## Which values live where

Four tiers, each with a different mechanism. The distinction that matters: `""` means **"no
override"** and never means "you must set this".

| Tier | Mechanism | Fails when | Examples |
|---|---|---|---|
| **Structural** | literal in chart | never | probes, `strategy`, `containerPort`, `securityContext`, `topologySpread` |
| **Tunable** | literal in chart, env may override | never | `replicaCount`, `autoscaling.*`, `pdb.*`, `resources` |
| **Required** | **absent** from chart, `required` in template | `helm template` | see below |
| **Optional override** | `""` in chart | never | `nameOverride`, `fullnameOverride`, `serviceAccount.name` |

Currently guarded:

```
global.hostname          global.image.registry
global.secretName        global.sqsQueueUrl
<service>.image.tag      (per subchart, via shared.image)
```

Plus, by convention rather than guard, in the env file: `global.accountId`, dora's `RDS_HOST` and
`BOOTSTRAP_*_EMAIL` set, `boots.smtp.host` and `fromAddress`, and the ALB `certificateArn`.

⚠️ `image.tag` does **not** fall back to `.Chart.AppVersion`. That would silently ship whatever
version the chart metadata carries, which is a chart-authoring fact rather than a deployment
decision.

## Using the shared partials

A service template collapses to one line:

```yaml
{{ include "shared.deployment" . }}
```

`.` passes the **consumer's** context, so inside the partial `.Values`, `.Chart` and `.Release`
resolve to the calling subchart. That is how one partial serves all three services.

Available: `shared.deployment`, `shared.service`, `shared.serviceaccount`, `shared.hpa`,
`shared.pdb`, `shared.gatewayClass`, plus helpers `shared.image`, `shared.mapsUrl`,
`shared.fullname`, `shared.labels`, `shared.selectorLabels`.

`charts/boots/values.yaml` is the smallest complete example of the contract.

### ⚠️ Selector labels are immutable

`shared.selectorLabels` emits `app: <name>`, matching the Deployments as they exist in the cluster.
`helm create`'s default is `app.kubernetes.io/name`, which fails adoption on an immutable field — the
only remedy is deleting and recreating the Deployment. Never put anything but
`shared.selectorLabels` in `spec.selector`.

`shared.labels` already includes them, so do not add both to a pod template — that yields a duplicate
`app:` key.

### ⚠️ Render from the repo root, never from a subchart

`helm lint charts/boots` fails with `no template "shared.deployment"`: the library chart is not
loaded outside the umbrella render. Expected, and the cost of a sibling library chart.

### ⚠️ Do not run `helm dependency update`

With `file://` dependencies it packages the subcharts into `charts/*.tgz`, which then shadow the
directories — your edits silently stop taking effect. Helm auto-discovers plain subchart
directories, so nothing needs vendoring. `Chart.lock` files are present from an earlier run; no
`.tgz` accompanies them, and it should stay that way.

## The edge

maps owns it. `charts/maps/templates/` renders a `Gateway` (named by `shared.fullname`, so `maps`),
two `HTTPRoute`s, and a `TargetGroupConfiguration` for the AWS Load Balancer Controller's Gateway API
support.

| Route | Listener | Behaviour |
|---|---|---|
| `maps-redirect` | `http` (:80) | `RequestRedirect` → 301 to `https://` |
| `maps` | `https` (:443) | serves the app |

Both are emitted from `charts/maps/templates/httproute.yaml` via the `maps.httproute.head` partial,
which shares the metadata and `parentRefs` between them so each route differs only in name,
`sectionName` and rules.

⚠️ **`sectionName` is what makes the redirect work.** A route that omits it attaches to *every*
compatible listener — port 80 would then serve the app instead of redirecting. Check with:

```bash
kubectl get gateway maps -n procal -o jsonpath='{.status.listeners[*].attachedRoutes}'
```

Both should read `1`, with *different* routes.

dora is deliberately not routed externally — maps is a BFF and proxies it at `/api/v1/*`.

`templates/gatewayclass.yaml` renders the cluster-scoped `GatewayClass` plus its
`LoadBalancerConfiguration`, gated on `gateway.enabled` **and** `gateway.createGatewayClass` — both
`false` by default, since a GatewayClass is install-once per cluster and only one release may own it.

### ⚠️ The `alb` GatewayClass must exist first

A `Gateway` naming a GatewayClass that is not registered is accepted by the API server and then
**never programmed** — no load balancer appears, and nothing reports an error. Verify before syncing:

```bash
kubectl get gatewayclass
```

If `alb` is missing, either set `gateway.createGatewayClass: true` on exactly one release, or create
it out of band. Note the AWS Load Balancer Controller also needs its Gateway API support enabled —
check its deployment args, since the CRDs being installed is not proof the controller reconciles
them.

## Prerequisites

The `procal` namespace must exist **with its label**, which `CreateNamespace=true` cannot set:

```bash
kubectl apply -f ../platform/base/namespace.yaml
```

`elbv2.k8s.aws/pod-readiness-gate-inject: enabled` is what makes the load balancer controller inject
readiness gates, so a rollout waits on real load balancer state instead of a timer. The namespace
lives in `platform/`, outside Argo CD's ownership, so prune can never delete it and everything
inside it.

## Usage

```bash
helm lint . -f ../platform/envs/dev/procal-values.yaml
helm template procal . -f ../platform/envs/dev/procal-values.yaml > /tmp/all.yaml; echo "exit=$?"
kubectl diff -n procal -f /tmp/all.yaml
```

⚠️ **Check the exit code, not just the output.** An empty diff means "identical" *or* "nothing
rendered" — a YAML error produces zero output and a clean-looking diff.

⚠️ **Pass `-n procal` to `kubectl diff`.** With no `metadata.namespace` in the manifests it uses your
*current context* namespace and silently diffs against the wrong place.

`kubectl diff` against a Helm chart is noisy — Helm adds five labels to every object, Argo CD adds a
tracking annotation, and the hook Jobs always render as creates. To see only signal:

```bash
kubectl diff -n procal -f /tmp/all.yaml \
  | awk '/^diff -u/{skip=($0 ~ /Job\./)} !skip' \
  | grep -E "^[+-]" \
  | grep -vE "^[+-]{3}|app\.kubernetes\.io|helm\.sh/chart|argocd\.argoproj|creationTimestamp|generation:|uid:|resourceVersion"
```

## Jobs run as hooks

dora's migrate and seed Jobs are `pre-install,pre-upgrade` hooks, weighted `-5` and `0` so
migrations finish before seeding and both complete **before** the Deployments update. That ordering
is structural, not a README instruction — it is what stops dora booting against an unmigrated schema
and crash-looping on `relation "users" does not exist`.

`hook-delete-policy: before-hook-creation` also removes the "Job templates are immutable, delete
first" dance. Argo CD translates these to `PreSync`, so the ordering survives there too.

A failed hook aborts the release, which is correct: never roll out an app whose schema did not
migrate.

## Not in this chart

NGINX Gateway Fabric, the AWS Load Balancer Controller, External Secrets and Argo CD are separate
releases with their own lifecycles. An app deploy should not be able to reinstall the load balancer
controller.

Per-cluster facts, the Argo CD `Application`s, the namespace and the platform manifests all live in
`platform/`.
