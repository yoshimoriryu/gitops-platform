.PHONY: demo demo-argocd demo-smoke demo-down

# Local kind cluster running the chart. See "Run it locally" in README.md.
demo:
	./demo/up.sh

# Same, but Argo CD syncs the chart from GitHub (repo must be readable).
demo-argocd:
	./demo/up.sh --argocd

demo-smoke:
	./demo/smoke.sh

demo-down:
	./demo/down.sh
