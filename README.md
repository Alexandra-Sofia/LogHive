# Loghive

**Loghive** is a distributed log ingestion and observability system deployed on Kubernetes. 
It partitions log data by criticality across two MongoDB replica sets with different consistency guarantees, 
and uses controlled fault injection to empirically characterize the CAP tradeoff at each consistency boundary.

---

## What it does

Loghive ingests structured log events from three log sets (ACCESS, HDFS_DATAXCEIVER, HDFS_NAMESYSTEM) 
and automatically routes them to one of two MongoDB replica sets based on log level:

- **CRITICAL and WARNING** logs go to the strong replica set (writeConcern: majority, readConcern: majority)
- **INFO and DEBUG** logs go to the eventual replica set (writeConcern: 1, readConcern: local)

Every read response includes a staleness metadata block showing how far behind the serving replica was 
at query time. A fault injection service allows controlled disruption of either replica set — pod kills, 
network delays, and packet drops — through a React control panel or a REST API.

---

## Quick start

```bash
# Prerequisites: Docker Desktop (WSL2 integration enabled), kubectl, kind, Helm, Terraform
# See docs/setup.md for installation instructions.

git clone <your-repo-url> loghive
cd loghive
bash deploy.sh
```

Once deployed:

| Endpoint | URL |
|---|---|
| UI | http://localhost:8080 |
| API docs | http://localhost:8080/api/docs |
| Injector docs | http://localhost:8080/inject/docs |
| Traefik dashboard | http://localhost:8090/dashboard#/ |

---

## Architecture overview

```
                        Traefik (ingress)
                              │
          ┌───────────────────┼───────────────────┐
          │                   │                   │
    loghive-ui          loghive-api        loghive-injector
    (React SPA)         (FastAPI)          (FastAPI + k8s client)
                              │
              ┌───────────────┴───────────────┐
              │                               │
    loghive-mongo-strong           loghive-mongo-eventual
    rs-strong (3 pods)             rs-eventual (3 pods)
    writeConcern: majority         writeConcern: 1
    CRITICAL · WARNING             INFO · DEBUG
```

The cluster runs on kind (Kubernetes in Docker) provisioned by Terraform, with all services deployed via Helm charts.

---

## Components

| Service | Description |
|---|---|
| `loghive-api` | FastAPI log ingestor and analytics engine |
| `loghive-mongo-strong` | MongoDB 3-node replica set, majority consistency |
| `loghive-mongo-eventual` | MongoDB 3-node replica set, eventual consistency |
| `loghive-injector` | Fault injection service with Kubernetes RBAC |
| `loghive-ui` | React dashboard — cluster health, fault control, log UI |
| `loghive-seeder` | One-shot Kubernetes Job, populates both replica sets |

---

## Documentation

| Document | Contents |
|---|---|
| [docs/architecture.md](docs/architecture.md) | System design, CAP framing, data flow, design decisions |
| [docs/setup.md](docs/setup.md) | Environment installation, WSL2, tooling |
| [docs/deployment.md](docs/deployment.md) | Build, deploy, verify, teardown, iterative workflow |
| [docs/experiments.md](docs/experiments.md) | Fault scenario runbook, measurement guide, result collection |
| [docs/api.md](docs/api.md) | Full API reference for loghive-api and loghive-injector |
| [docs/data-model.md](docs/data-model.md) | MongoDB schema, index rationale, tier routing rules |

---

## Stack

- **Kubernetes**: kind (local), portable to GKE / EKS / k3s
- **IaaC**: Terraform (tehcyx/kind provider) + Helm
- **Ingress**: Traefik v3
- **Database**: MongoDB 7 (Bitnami Helm chart)
- **API**: Python 3.12, FastAPI, pymongo
- **UI**: React 18, Vite, nginx
- **Fault injection**: Python kubernetes client, tc netem

---

## Repository structure

```
loghive/
├── deploy.sh                 # single-command deploy
├── terraform/                # cluster + service provisioning
├── helm/                     # Helm charts for all six components
│   ├── loghive-mongo/
│   ├── loghive-api/
│   ├── loghive-injector/
│   ├── loghive-ui/
│   └── loghive-seeder/
├── services/                 # application source code
│   ├── api/
│   ├── injector/
│   ├── seeder/
│   └── ui/
└── docs/                     # documentation
```

---

