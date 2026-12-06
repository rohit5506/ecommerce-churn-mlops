# E-Commerce Churn Prediction MLOps Platform

Production-style, portable **Kubernetes MLOps & GitOps** platform running identically on local **kind** and **Oracle Cloud Infrastructure (OCI) ARM64 k3s** using Terraform, Kubernetes Gateway API (Envoy Gateway + cert-manager + Let's Encrypt), ArgoCD, GitHub Actions + Trivy + GHCR, MLflow + MinIO, Prometheus + Grafana, Prefect 3.x, and Evidently AI.

## Live Production Endpoints (OCI k3s + Let's Encrypt HTTPS)

| Service | URL |
| :--- | :--- |
| **Storefront UI (Streamlit)** | https://rohitproject2.duckdns.org |
| **Order API (FastAPI Swagger)** | https://rohitproject2.duckdns.org/api/docs |
| **MLflow Model Registry** | https://mlflow.rohitproject2.duckdns.org |
| **Grafana Observability** | https://grafana.rohitproject2.duckdns.org |
| **ArgoCD GitOps** | https://argocd.rohitproject2.duckdns.org |

## Architecture (3-Layer Portable Design)

```mermaid
flowchart TB
  User["User / Browser (HTTPS)"] -->|"DNS: rohitproject2.duckdns.org"| GW

  subgraph Cluster["Layer 1: Cluster (infra/clusters/)"]
    direction LR
    Kind["Local kind (3-node)"]
    OCI["OCI ARM64 k3s (2 OCPU, 12 GB RAM)"]
  end

  subgraph Platform["Layer 2: Platform (infra/platform/ - Terraform)"]
    direction TB
    GW["Envoy Gateway (Gateway API + HTTP->HTTPS 301)"]
    CM["cert-manager (Let's Encrypt HTTP-01)"]
    Argo["ArgoCD (GitOps Auto-Sync + Self-Heal)"]
    MinIO["MinIO S3 (mlflow-artifacts, dvc-storage)"]
    MLflow["MLflow 3.x (SQLite PVC + S3 Artifacts)"]
    Prom["kube-prometheus-stack (Prometheus + Grafana)"]
    CM -.->|"TLS Certs"| GW
    MLflow --> MinIO
  end

  subgraph App["Layer 3: App & Continuous Training (charts/ecommerce-app/)"]
    direction TB
    UI["Storefront UI (Streamlit :8501)"]
    API["Order API (FastAPI :8000, /metrics)"]
    Churn["Churn Service (FastAPI :8001, @champion, /metrics)"]
    PG[("PostgreSQL 16 (StatefulSet)")]
    CT["Prefect CT CronJob (Weekly + Evidently AI Drift)"]
    UI --> API
    API --> PG
    API --> Churn
    CT -->|"Extract RFM"| PG
    CT -->|"Drift HTML Report"| MinIO
    CT -->|"Register & Promote @champion"| MLflow
    CT -->|"POST /reload"| Churn
  end

  GW -->|"/"| UI
  GW -->|"/api -> /"| API
  GW -->|"mlflow.*"| MLflow
  GW -->|"grafana.*"| Prom
  GW -->|"argocd.*"| Argo
  Argo -->|"Syncs Helm Chart"| App
  Prom -->|"Scrapes ServiceMonitors"| API
  Prom -->|"Scrapes ServiceMonitors"| Churn
```

## Observability & Model Registry Screenshots

### Grafana Kubernetes Compute Resources
![Grafana Dashboard](docs/images/grafana-dashboard.png)

### MLflow Model Registry (`customer-churn` `@champion`)
![MLflow Registry](docs/images/mlflow-registry.png)

## Repository Structure

```text
├── .github/workflows/ci.yml        # Multi-arch (amd64/arm64) build, Trivy scan, GHCR push
├── infra/
│   ├── clusters/
│   │   ├── kind/                   # Local 3-node kind cluster config
│   │   └── oci-k3s/                # OCI VCN, subnet, security list, A1.Flex k3s Terraform
│   └── platform/                   # Portable Terraform: Envoy Gateway, cert-manager, ArgoCD, MinIO, MLflow, Prometheus/Grafana
├── charts/ecommerce-app/           # Helm chart (Postgres, Order API, Storefront UI, Churn Service, CT CronJob, HTTPRoute, ServiceMonitors)
├── gitops/                         # ArgoCD Application manifests (local kind & OCI k3s overlays)
└── services/
    ├── order_api/                  # FastAPI + SQLAlchemy + Prometheus metrics
    ├── storefront_ui/              # Streamlit UI with live ML churn scoring
    ├── churn_service/              # FastAPI model serving (@champion hot-reload + custom Prometheus metrics)
    └── ct_pipeline/                # Prefect 3.x CT flow + Evidently AI drift report -> MinIO + MLflow promotion
```
