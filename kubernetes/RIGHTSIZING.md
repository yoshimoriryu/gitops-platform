# Right-sizing: requests & limits derived from observed usage

All numbers below come from `kubectl top pods -n procal --containers`, sampled repeatedly while
`kubernetes/test/rightsizing.js` held the system under flat load (50 VUs, closed-loop, no think
time) against `https://procal.local/`.

Cluster: single-node kind, ~16 CPU / ~13 GiB available to the node.

---

## Round 1 — baseline measurement

| Container | CPU idle | CPU peak | Mem idle | Mem peak |
|---|---|---|---|---|
| maps | 13m | **1133m** | 1378Mi | 1395Mi |
| dora | 4m | 145m | 82Mi | 84Mi |
| elasticmq | 3m | 7m | 72Mi | 89Mi |
| postgres | 2m | 4m | 22Mi | 23Mi |
| mailpit | 1m | 1m | 12Mi | 24Mi |
| boots | 1m | 1m | 5Mi | 8Mi |

### Finding: maps' memory was not load-driven

maps reported **1378Mi while essentially idle** (13m CPU) and only 1395Mi at full load — 17Mi of
growth across an 87x increase in CPU. That is not a working set responding to traffic. Node.js
sizes its heap against available system memory and does not aggressively collect when there is no
pressure, so the number reflected *what was available*, not *what was needed*.

Sizing `requests.memory` from 1395Mi would have reserved ~1.4GiB per replica permanently — roughly
5.6GiB once HPA scales to 4 replicas, on a 13GiB node.

### Fix

Capped V8's old-generation heap in `maps/maps-deployment.yaml`:

```yaml
- name: NODE_OPTIONS
  value: "--max-old-space-size=512"
```

---

## Round 2 — after capping the Node heap

| Container | CPU idle | CPU peak | Mem idle | Mem peak |
|---|---|---|---|---|
| maps | 53m | **1513m** | 72Mi | **677Mi** |
| dora | 4m | 139m | 82Mi | 89Mi |
| elasticmq | 4m | 8m | 61Mi | 89Mi |
| postgres | 2m | 4m | 22Mi | 23Mi |
| mailpit | 1m | 2m | 12Mi | 27Mi |
| boots | 0m | 1m | 4Mi | 9Mi |

Two things to note:

- **Peak RSS (677Mi) exceeds the 512Mi cap.** Expected: `--max-old-space-size` bounds only the old
  generation, while RSS also covers new space, compiled code, native buffers, and the runtime.
  Rule of thumb: budget heap cap + 30–50%.
- **CPU rose, 1133m → 1513m.** A smaller heap means more frequent GC, and GC costs CPU. Memory was
  traded for CPU, not saved outright.

---

## Final values

| Container | cpu request | cpu limit | mem request | mem limit |
|---|---|---|---|---|
| maps | 250m | 1500m | 256Mi | 1Gi |
| dora | 100m | 500m | 128Mi | 256Mi |
| postgres | 100m | 500m | 128Mi | 256Mi |
| elasticmq | 50m | 200m | 128Mi | 256Mi |
| mailpit | 10m | 100m | 64Mi | 128Mi |
| boots | 10m | 100m | 32Mi | 64Mi |

### Reasoning

**CPU requests are set near typical load, not peak.** A `request` is a *reservation* — the scheduler
holds that capacity whether or not it is used. Requesting maps' 1513m peak would tie up a full core
per replica while idle. 250m requested with a 1500m limit lets it burst to observed peak while
reserving only what it normally needs.

**CPU limits sit at or above observed peak.** maps peaked at 1513m, so its limit is 1500m — close
enough that a brief overshoot throttles rather than being capped hard, and the design intent is for
HPA to scale *out* rather than let one replica consume unbounded CPU.

**Memory limits sit above observed peak, with real headroom.** The asymmetry matters: exceeding a
CPU limit *throttles* (slow but alive), exceeding a memory limit **OOMKills** (dead, no warning).
maps peaked at 677Mi → 1Gi limit. Everything else peaked under 90Mi → 256Mi limits.

**Memory requests are lower than limits (Burstable QoS).** maps idles at 72Mi and peaks at 677Mi —
too wide a range to justify reserving the peak. The tradeoff: Burstable pods are evicted before
Guaranteed ones under node memory pressure. Acceptable here; a production database would more likely
be set `request == limit` for Guaranteed QoS.

**dora was never directly saturated.** Its 139m peak is secondary load — the test drove maps' `/`,
whose server-side rendering calls dora. A test targeting `/api/health` directly would give a truer
dora ceiling.

### Effect on HPA

maps' 250m CPU request is the denominator for HPA utilization. With a 70% target the scale-up
threshold is ~175m, and a single replica was measured at 1513m under load — so scaling triggers
immediately and visibly. See `kubernetes/maps/maps-hpa.yaml`.

---

## Reproducing

```bash
k6 run kubernetes/test/rightsizing.js                       # drive maps
k6 run -e PATH_=/api/health kubernetes/test/rightsizing.js  # drive dora directly
```

Sample during the run, keeping the highest values seen:

```bash
kubectl top pods -n procal --containers
```
