# gitops-platform

[![CI](https://github.com/yoshimoriryu/gitops-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/yoshimoriryu/gitops-platform/actions/workflows/ci.yml)

The GitOps side of a small three-service application on managed Kubernetes (Amazon EKS): the application source, a Helm chart that deploys it, the plain Kubernetes manifests the chart grew out of, and the Argo CD configuration that keeps a cluster in sync with Git. Git is the single source of truth. After the one-time bootstrap, nothing reaches the cluster through a manual `kubectl apply`.

It was built as a three-person team project in a DevOps training programme (cycle 4, July to September 2026). The application, Procal, is a cost-estimate tool with three services in this repository: `dora` (a Python API), `maps` (a Next.js web UI that fronts it) and `boots` (a Go worker that turns queue messages into email).

```mermaid
flowchart LR
    apps["apps/<br/>boots, dora, maps"] -->|"pipeline builds"| images["container images<br/>in ECR"]
    images -->|"tag set in values"| helm["helm/<br/>umbrella chart"]
    envs["platform/envs/<br/>dev, staging, production"] -->|"values"| helm
    helm -->|"rendered by"| argo["Argo CD<br/>platform/apps"]
    argo -->|"sync, prune, self-heal"| cluster["EKS cluster"]
```

## Layout

| Path | What it holds |
|---|---|
| `apps/boots/`, `apps/dora/`, `apps/maps/` | The three services with their Dockerfiles, tests and compose files. |
| `helm/` | The `procal` umbrella chart with one subchart per service and a shared helper chart. It carries no environment facts. |
| `kubernetes/` | The same stack as plain manifests (ALB Ingress variant), plus load-test scripts and a right-sizing note. |
| `platform/` | Argo CD config: the root Application, one Application per environment, per-environment values, and the Argo CD ingress. |

`kubernetes/` is kept next to `helm/` on purpose. It shows the step from hand-written manifests to a chart: the same Deployments, Services, HPAs and disruption budgets, before the repeated parts were pulled into templates and the environment-specific parts into values.

## How to read it

1. [`platform/README.md`](platform/README.md) for how a cluster is bootstrapped and how Argo CD fans out from `bootstrap/root.yaml`.
2. [`helm/README.md`](helm/README.md) for the chart structure and why the chart holds no environment facts.
3. [`kubernetes/README.md`](kubernetes/README.md) for the EKS deployment walk-through, identity (IRSA and Pod Identity), autoscaling and troubleshooting.
4. `apps/*/README.md` for each service.

## Team

Built with my teammates Elian Richard and Djie Valencia Santoso. We worked on concepts over tools, and split the work to finish on time; each of us could rebuild the whole platform.

The platform half (`helm/`, `kubernetes/`, `platform/`) is the work of all three of us. The application source (`boots`, `dora`, `maps`) came with the programme; we built the platform that ships and runs it.

## History and placeholders

This code was imported from six private repositories as a single commit. Commits on the main branches were 34 (`boots`), 19 (`dora`), 28 (`maps`), 42 (`helm`) and 26 (`platform`, originally `infra-config`), between 29 July and 8 September 2026. The `kubernetes` repository had 1 commit on its main branch and 19 across its branches; `kubernetes/` here is the Ingress-based EKS branch.

Everything that identified the original environment has been replaced:

- AWS account IDs, resource IDs and addresses are placeholders such as `123456789012` and `vpc-0123456789abcdef0`.
- Hostnames use `example.com`, and email addresses use `example.com` too.
- Certificate ARNs, queue and secret names, and cluster endpoints are made up.
- Argo CD repository URLs point at this repository, with a `path:` for each part, because it is now a monorepo.
- The Argo CD cluster-registration Secrets (`clusters/`) were left out. They held cluster credentials.

Treat the code as reference material, not something that applies as-is.

`apps/boots/.gitlab-ci.yml`, `apps/dora/.gitlab-ci.yml` and `apps/maps/.gitlab-ci.yml` are the original application pipelines, left as they were apart from the scrubbing. They test, build a multi-architecture image and push it to ECR. They show the real build flow but do not run here.

## CI on GitHub

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs static checks and the unit tests, on every push and pull request:

- `helm`: `helm lint`, then `helm template` with each environment's values piped through `kubeconform -strict -ignore-missing-schemas`.
- `manifests`: `kubeconform` on `kubernetes/` and on the Argo CD config in `platform/`. Kinds without a bundled schema, such as Argo CD's `Application`, are skipped.
- `boots`: `go vet` and `go test -race`.
- `dora`: `pytest`, against in-memory SQLite with the AWS calls mocked.
- `maps`: `tsc --noEmit` and `vitest`.
- `gitleaks` over the full git history, in git mode with a pinned image.

No job needs AWS credentials or a cluster.
