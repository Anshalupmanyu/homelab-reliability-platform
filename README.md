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
The **Homelab Reliability Platform (HRP)** is a fully self-hosted, memory-optimized, production-grade observability and automated incident triage platform running on a single WSL2 Kubernetes (`k3s`) node within a strict **7.4 GiB RAM envelope** (~4.8 GiB used with full stack + FluxCD, leaving ~2.6 GiB headroom).

Instead of stopping at passive dashboards, HRP introduces an **Automated Python SRE Incident Analyzer**. When a failure occurs in the microservice tier, Alertmanager triggers the Incident Analyzer, which programmatically queries Prometheus (metrics), Loki (logs), and the Kubernetes API (pod status & events) to assemble a unified root-cause analysis report (with optional Discord webhook delivery) within seconds of the incident.

---

## 2. System Architecture & Data Flow

```text
[Client / Chaos Scripts]
         │  HTTP (POST /jobs, GET /jobs/{id}, GET /health)
         ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  k3s Single-Node Cluster (WSL2 Ubuntu — 7.4 GiB RAM Envelope)           │
│                                                                         │
│  1. WORKLOAD PLANE (Namespace: apps)                                    │
│     [FastAPI :8000] ──(LPUSH / HSET + traceparent)──► [Redis :6379]     │
│           │                                                 ▲           │
│           │                                           (BRPOP / HSET)    │
│           │                                                 │           │
│           │                                          [Worker :8001]     │
│           └──── OTLP/HTTP (:4318), JSON stdout, /metrics ───┘           │
│                                      │                                  │
│                                      ▼                                  │
│  2. OBSERVABILITY PLANE (Namespace: monitoring)                         │
│     • Prometheus + Alertmanager (kube-prometheus-stack, 12h retention)  │
│     • FluentBit DaemonSet ──► Loki (Single-Binary)                      │
│     • Grafana Tempo (Single-Binary, OTLP :4317/:4318)                   │
│     • Grafana (HRP Golden Signals Dashboard + Trace-to-Log links)       │
│                                      │                                  │
│                                      │ Webhook POST /webhook            │
│                                      ▼                                  │
│  3. SRE CONTROL PLANE (Namespace: monitoring)                           │
│     [Python Incident Analyzer :8080] (ServiceAccount + read-only RBAC)  │
│       ├─► Prometheus API (5xx rate, fail rate, memory, CPU throttling)  │
│       ├─► Loki API (ERROR logs -> extracts job_id & trace_id)           │
│       └─► K8s CoreV1Api (OOMKilled, CrashLoopBackOff, Warning events)   │
│                                      │                                  │
│  4. GITOPS CD (Namespace: flux-system)                                  │
│     [FluxCD: source-controller + kustomize-controller] ◄── GitHub main  │
└──────────────────────────────────────┼──────────────────────────────────┘
                                       │ HTTPS Embed (Optional Secret)
                                       ▼
                              [Discord Webhook]
```

### Component Breakdown & Configured Memory Limits
| Plane | Component | Role | Memory Limit |
| :--- | :--- | :--- | :--- |
| **Workload (`apps`)** | **FastAPI (`hrp-api`)** | Async job API, Redis pipeline, OTel + `/metrics` | `150Mi` |
| **Workload (`apps`)** | **Redis (`redis:7-alpine`)** | State Hash (`job:<id>`, 1h TTL) + FIFO List (`jobs_queue`) | `64Mi` |
| **Workload (`apps`)** | **Python Worker (`hrp-worker`)** | `BRPOP` consumer, chaos hooks, OTel + `:8001/metrics` | `128Mi` |
| **Observability (`monitoring`)** | **Prometheus** | Scrapes `apps` & cluster metrics (`12h` / `2GiB` cap) | `900Mi` |
| **Observability (`monitoring`)** | **Alertmanager** | Routes `namespace="apps"` alerts to Incident Analyzer | `128Mi` |
| **Observability (`monitoring`)** | **Grafana** | Unified UI + `HRP Golden Signals` dashboard | `384Mi` |
| **Observability (`monitoring`)** | **Loki (Single-Binary)** | Log storage & LogQL (`24h` retention, `2Gi` PVC) | `400Mi` |
| **Observability (`monitoring`)** | **Tempo (Single-Binary)** | OTLP trace receiver (`12h` retention) | `256Mi` |
| **Observability (`monitoring`)** | **FluentBit** | C-based CRI log shipper DaemonSet | `64Mi` |
| **Observability (`monitoring`)** | **kube-state-metrics / node-exporter** | Pod state & host metrics (`hostRootFsMount: false` for WSL2) | `96Mi` / `64Mi` |
| **SRE Control (`monitoring`)** | **Incident Analyzer** | Queries Prom/Loki/K8s API & synthesizes root cause | `150Mi` |

---

## 3. Repository Structure

```text
homelab-reliability-platform/
├── .github/workflows/ci-pipeline.yml     # Ruff lint, pytest, GHCR image builds
├── services/
│   ├── api/                              # FastAPI job submission & status API
│   │   └── tests/test_api.py             # Unit tests (mocked Redis)
│   ├── worker/                           # Redis BRPOP worker + chaos hooks
│   └── incident-analyzer/                # Alertmanager webhook + SRE correlator
│       ├── collectors/                   # prom_client, loki_client, k8s_client
│       └── tests/test_correlator.py      # Unit tests for correlation heuristics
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

## 4. Reproduce Everything from Scratch

### Prerequisites
- Ubuntu on WSL2 (or Linux host) with `systemd` enabled (`/etc/wsl.conf`: `[boot]\nsystemd=true`)
- `docker`, `kubectl`, `terraform` (`>= 1.5`), `helm`, and `flux` CLI installed

### Step 1: Install Lean `k3s` & Isolate Kubeconfig
```bash
curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="--disable=traefik --disable=servicelb --write-kubeconfig-mode 644" sh -

mkdir -p ~/.kube
sudo cp /etc/rancher/k3s/k3s.yaml ~/.kube/k3s.yaml
sudo chown $USER:$USER ~/.kube/k3s.yaml
chmod 600 ~/.kube/k3s.yaml
export KUBECONFIG=~/.kube/k3s.yaml

kubectl create namespace apps
kubectl create namespace monitoring
```

### Step 2: Clone Repo, Build Images & Import into `k3s`
```bash
git clone https://github.com/Anshalupmanyu/homelab-reliability-platform.git
cd homelab-reliability-platform

docker build -t hrp-api:v2 services/api/
docker build -t hrp-worker:v3 services/worker/
docker build -t hrp-incident-analyzer:v3 services/incident-analyzer/

docker save hrp-api:v2 | sudo k3s ctr images import -
docker save hrp-worker:v3 | sudo k3s ctr images import -
docker save hrp-incident-analyzer:v3 | sudo k3s ctr images import -
```

### Step 3: Deploy the Observability Stack via Terraform
```bash
terraform -chdir=deploy/terraform init
terraform -chdir=deploy/terraform apply
```
Verify all pods in `monitoring` reach `Running` (`kubectl get pods -n monitoring`).

### Step 4: Deploy Workloads, Alert Rules, Dashboard & Incident Analyzer
```bash
kubectl apply -f deploy/k8s/apps/
kubectl apply -f deploy/k8s/observability/
kubectl apply -f deploy/k8s/incident-analyzer/
```
*(Optional)* Enable live Discord incident cards:
```bash
kubectl create secret generic incident-analyzer-secrets -n monitoring \
  --from-literal=discord_webhook_url='YOUR_DISCORD_WEBHOOK_URL'
```

### Step 5: Enable Lean GitOps Sync (FluxCD)
```bash
flux install --components=source-controller,kustomize-controller
kubectl apply -f deploy/k8s/flux/gitops-sync.yaml
flux get all -A
```

### Step 6: Run Unit Tests & Chaos Scenarios
```bash
# Unit tests & lint
ruff check --select E4,E7,E9,F services/
PYTHONPATH=services/api pytest services/api/tests/
PYTHONPATH=services/incident-analyzer pytest services/incident-analyzer/tests/

# Port-forward API and trigger chaos
kubectl port-forward -n apps svc/api 8000:8000
./chaos/trigger-error-storm.sh 10
./chaos/trigger-memory-leak.sh
./chaos/trigger-cpu-throttle.sh
./chaos/trigger-redis-outage.sh

# Open Grafana (admin / admin) -> Dashboards -> HRP Golden Signals
kubectl port-forward -n monitoring svc/kube-prometheus-stack-grafana 3000:80
```
