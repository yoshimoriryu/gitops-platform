# platform

GitOps config for **procal** on EKS. Argo CD watches this repository; nothing in
here is ever `kubectl apply`'d by hand except `bootstrap/root.yaml` and
`base/namespace.yaml`.

In the original setup this directory was its own repository. It is now one part
of a monorepo, so the Argo CD Applications point at this repository with a
`path:` for each part:

| Path in this repo | Holds | Read by |
| --- | --- | --- |
| `apps/boots`, `apps/dora`, `apps/maps` | app source, Dockerfile, CI that pushes images to ECR | the app pipelines |
| `helm/` | **how** to deploy: charts, templates, generic default values | Argo CD (chart source) |
| `platform/` (this) | **what** runs **where**: Argo CD Applications, per-cluster values, platform manifests | Argo CD |

Rule of thumb: if it names a hostname, secret, queue, database, cert or
cluster, it is a per-environment fact and belongs in `envs/<env>/` here, not in
a chart three people share.

## Layout

```
bootstrap/root.yaml          the one hand-applied Application (app-of-apps)
base/namespace.yaml          applied by hand too: it carries a label Argo CD cannot set
apps/                        one Argo CD Application per thing that runs
  procal-dev.yaml            umbrella chart from ../helm + envs/dev values
  procal-staging.yaml        same chart + envs/staging values
  procal-production.yaml     same chart + envs/production values
  argocd-ingress.yaml        platform/argocd/ from this directory
platform/argocd/ingress.yaml Argo CD UI behind the shared ALB
envs/<env>/procal-values.yaml  everything specific to that environment
```

The original also had a `clusters/` directory of Argo CD cluster-registration
Secrets and an Application that synced it. Those files held cluster
credentials, so they are not part of this import.

## Bootstrap a cluster

Prerequisites (out-of-band, once):

1. Argo CD installed in namespace `argocd` with `server.insecure: "true"` in
   `argocd-cmd-params-cm` (TLS terminates at the ALB).
2. If the repository is private, a repository credential registered in Argo CD
   for `https://github.com/yoshimoriryu/gitops-platform.git`. Credentials are
   created in the cluster, never committed.

Then:

```bash
kubectl apply -f base/namespace.yaml     # once: the readiness-gate label
kubectl apply -f bootstrap/root.yaml
```

`base/namespace.yaml` is applied by hand and never synced. A namespace under
Argo CD's management can be pruned, and deleting a namespace deletes everything
in it, including resources no chart owns. `CreateNamespace=true` is not a
substitute: it cannot set the `elbv2.k8s.aws/pod-readiness-gate-inject` label
that makes the load balancer controller inject readiness gates.

`root` syncs `platform/apps`, which creates the procal Applications and
`argocd-ingress`; each syncs its target.

## Sync policy per environment

`procal-dev` and `argocd-ingress` have `automated` sync with `prune` and
`selfHeal`: anything not in Git is reverted within seconds, so there is no
`helm upgrade` by hand. `procal-staging` and `procal-production` ship without
`automated`, so a sync is a conscious act: open the app, read **App Diff**,
then **Sync**. `releaseName: procal` keeps rendered names identical to what
`helm install procal` creates, so Argo CD adopts live objects instead of
duplicating them.

## The chart is a template

`helm/` holds **no environment facts**: hostname, certificate ARN, secret name,
queue URL, RDS host and bootstrap emails are all empty strings there. Always
render it with an env file:

```bash
helm template procal ../helm -f envs/dev/procal-values.yaml
```

Env files are not interchangeable between environments. `envs/dev/` exposes
maps through Gateway API (`global.gateway.*`, `maps.httpRoute`); staging and
production use an ALB Ingress (`maps.ingress.*`). Helm ignores unknown values
keys rather than rejecting them, so crossing them renders cleanly and silently
drops the edge.

The cluster itself was created in the AWS Console, not from code.
