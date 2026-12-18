# Homelab Reliability Platform (HRP)
### Automated SRE Observability, Chaos Engineering & Incident Correlation Engine

---

## 1. Executive Summary & Problem Statement

### The Problem
In modern cloud-native environments, deploying microservices on Kubernetes is only day-one work. The real operational challenge happens on day two when incidents occur:
1. **Alert Fatigue & Context Switching:** When a service degrades, on-call engineers receive raw alerts (e.g., `PodOOMKilled` or `HighWorkerFailureRate`) and must manually jump between Grafana dashboards, Prometheus queries, `kubectl describe pod` outputs, log aggregators, and distributed traces just to figure out *what* broke.
2. **Siloed Telemetry:** Metrics tell you *that* something is broken, logs tell you *why* it broke, and traces tell you *where* in the request lifecycle it broke. Without unified correlation, Mean Time to Detect (MTTD) and Mean Time to Resolve (MTTR) skyrocket.
3. **Lack of Local Reproducibility:** Many engineers only learn observability tools at a surface level because standard cloud-scale monitoring stacks require 32GB+ of RAM, making realistic SRE labs impossible to run on local hardware.

### The Solution
The **Homelab Reliability Platform (HRP)** is a fully self-hosted, memory-optimized, production-grade observability and automated incident triage platform running on a single WSL2 Kubernetes (`k3s`) node within a strict **7.4 GiB RAM envelope** (~4.4 GiB used steady-state).

Instead of stopping at passive dashboards, HRP introduces an **Automated Python SRE Incident Analyzer**. When a failure occurs in the microservice tier, Alertmanager triggers the Incident Analyzer, which programmatically queries Prometheus (metrics), Loki (logs), and the Kubernetes API (pod status & events) to assemble a unified root-cause analysis report (with optional Discord webhook delivery) within seconds of the incident.

---

## 2. System Architecture

- **Workload Plane (`namespace: apps`):**
  - **FastAPI (`services/api/`):** Accepts `POST /jobs` (`202 Accepted`), writes state to Redis Hash `job:<job_id>` (1h TTL) + queue `jobs_queue` atomically, exposes `/metrics`, and injects W3C `traceparent` headers.
  - **Redis (`redis:7-alpine`):** Dual-purpose state store + FIFO work queue.
  - **Python Worker (`services/worker/`):** Polls via `BRPOP`, extracts `traceparent`, emits structured JSON logs with `trace_id`, exposes metrics on `:8001`, and supports built-in chaos hooks (`compute`, `error`, `cpu_spike`, `memory_leak`).
- **Observability Plane (`namespace: monitoring`, provisioned via Terraform):**
  - **Prometheus + Alertmanager (`kube-prometheus-stack`):** 12h retention / 2GiB cap, custom `ServiceMonitor`s, and `PrometheusRule` alerts (`HighAPI5xxRate`, `HighWorkerFailureRate`, `PodOOMKilled`, `PodCrashLooping`, `WorkerCPUThrottling`).
  - **FluentBit + Loki (Single-Binary):** C-based DaemonSet shipping CRI container logs to Loki.
  - **Grafana Tempo (Single-Binary):** OTLP/HTTP trace receiver (`:4318`) linked to Loki logs.
  - **Grafana:** Auto-provisioned **HRP Golden Signals** dashboard (`ConfigMap`) + pre-wired Prometheus, Loki, and Tempo data sources.
- **SRE Control Plane (`namespace: monitoring`):**
  - **Python SRE Incident Analyzer (`services/incident-analyzer/`):** Least-privilege `ServiceAccount` (`ClusterRole`: `get`/`list` on `pods` & `events`), Prometheus/Loki/K8s collectors, deterministic root-cause correlator, and Discord embed notifier.
- **CI/CD & GitOps:**
  - **GitHub Actions (`.github/workflows/ci-pipeline.yml`):** Runs `ruff` + `pytest` on PRs and builds/pushes images to GHCR on merges to `main`.
  - **FluxCD (`deploy/k8s/flux/gitops-sync.yaml`):** Lean `source-controller` + `kustomize-controller` syncing `deploy/k8s/` from `main`.

---

## 3. Repository Structure

```text
homelab-reliability-platform/
├── .github/workflows/ci-pipeline.yml     # Ruff lint, pytest, GHCR image builds
├── services/
│   ├── api/                              # FastAPI job submission & status API
│   ├── worker/                           # Redis BRPOP worker + chaos hooks
│   └── incident-analyzer/                # Alertmanager webhook + SRE correlator
├── deploy/
│   ├── terraform/                        # Terraform + memory-capped Helm values (LGTM)
│   └── k8s/
│       ├── apps/                         # Redis, API, Worker Deployments & Services
│       ├── observability/                # ServiceMonitors, Alert rules, Golden Signals dashboard
│       ├── incident-analyzer/            # RBAC (ServiceAccount/ClusterRole) + Deployment
│       └── flux/                         # FluxCD GitRepository & Kustomizations
└── chaos/                                # Load generator & fault-injection scripts
```

---

## 4. Quickstart & Verification

1. **Apply Terraform Observability Stack:**
   ```bash
   terraform -chdir=deploy/terraform init
   terraform -chdir=deploy/terraform apply
   ```
2. **Deploy Workloads, Observability Configs & Incident Analyzer:**
   ```bash
   kubectl apply -f deploy/k8s/apps/
   kubectl apply -f deploy/k8s/observability/
   kubectl apply -f deploy/k8s/incident-analyzer/
   ```
3. **Run Chaos Scenarios:**
   ```bash
   kubectl port-forward -n apps svc/api 8000:8000
   ./chaos/trigger-error-storm.sh 10
   ./chaos/trigger-memory-leak.sh
   ./chaos/trigger-cpu-throttle.sh
   ./chaos/trigger-redis-outage.sh
   ```
4. **Optional Discord Notifications:**
   ```bash
   kubectl create secret generic incident-analyzer-secrets -n monitoring \
     --from-literal=discord_webhook_url='YOUR_DISCORD_WEBHOOK_URL'
   ```
