# Architecture

## Overview

Loghive is a distributed log store designed to make the CAP theorem observable. It deploys two MongoDB replica sets with different consistency configurations and routes log documents between them based on log criticality. A fault injection layer allows controlled disruption of either replica set, producing measurable differences in latency, staleness, and availability that are captured in every API response.

The system runs entirely on Kubernetes, provisioned by Terraform and deployed via Helm.

---

## Design motivation

Log data is not uniform in criticality. A CRITICAL or WARNING log records a system failure — losing or serving stale data for these events is unacceptable. An INFO or DEBUG log records routine activity — high write throughput and availability matter more than strict consistency.

This asymmetry maps directly to the CAP theorem tradeoff:

- The **strong replica set** prioritizes consistency over availability. Writes require acknowledgment from a majority of replicas. Reads are served only from the primary. Under a network partition, the strong tier refuses writes rather than risk inconsistency.
- The **eventual replica set** prioritizes availability over consistency. Writes are acknowledged by a single node. Reads are served by the nearest replica regardless of replication lag. Under a partition, the eventual tier continues serving potentially stale data.

By routing logs to different tiers based on their level, Loghive creates a system where the consistency boundary is not a configuration flag but a structural property of the data flow.

---

## Component diagram

```
Windows 11 (host)
└── WSL2
    └── Docker Desktop
        └── kind cluster (1 control-plane + 5 workers)
            │
            ├── traefik (ingress controller, namespace: traefik)
            │
            └── loghive namespace
                ├── loghive-ui          (React SPA, nginx)
                ├── loghive-api         (FastAPI, 2 replicas)
                ├── loghive-injector    (FastAPI, 1 replica)
                ├── loghive-seeder      (Kubernetes Job, one-shot)
                ├── loghive-mongo-strong-{0,1,2}   (StatefulSet)
                └── loghive-mongo-eventual-{0,1,2} (StatefulSet)
```

---

## Data flow

### Write path

```
Client POST /api/insert-logs
    │
    ▼
loghive-api
    │
    ├── inspect log.level
    │
    ├── CRITICAL / WARNING ──► loghive-mongo-strong (rs-strong)
    │                          writeConcern: majority
    │                          blocks until 2/3 nodes ack
    │
    └── INFO / DEBUG ─────────► loghive-mongo-eventual (rs-eventual)
                                writeConcern: 1
                                returns after primary ack only
```

Every document written receives a `writtenAt` UTC timestamp and a `tier` field at insertion time. These fields power downstream staleness calculations.

### Read path

```
Client GET /api/analytics/*?tier=strong|eventual
    │
    ▼
loghive-api
    │
    ├── route to the requested replica set
    ├── execute aggregation pipeline
    ├── record served_at = now()
    ├── compute staleness_ms = served_at - max(doc.writtenAt)
    │
    └── return { results: [...], staleness: { tier, served_at, staleness_ms } }
```

Staleness is the wall-clock delta between when a document was written and when the replica served it. Under normal conditions the strong tier shows near-zero staleness. Under fault conditions the eventual tier can show staleness of seconds or minutes depending on replication lag.

---

## Consistency configuration

| Property | Strong tier | Eventual tier |
|---|---|---|
| Replica set name | rs-strong | rs-eventual |
| writeConcern | majority | 1 |
| readConcern | majority | local |
| readPreference | primary | secondaryPreferred |
| Log levels served | CRITICAL, WARNING | INFO, DEBUG |
| PVC size | 2Gi | 4Gi |
| Expected write volume | ~20% of total | ~80% of total |

The PVC size asymmetry reflects the expected log volume distribution: most log events are INFO or DEBUG.

---

## Fault injection architecture

The injector service runs with a Kubernetes ServiceAccount that holds a Role granting:

- `pods`: get, list, delete
- `pods/exec`: create
- `statefulsets`: get, list

This allows the injector to delete MongoDB pods (triggering StatefulSet-managed restarts) and exec `tc netem` commands inside MongoDB containers for network delay and packet drop injection.

### Fault primitives

**Pod kill / restart** — deletes a StatefulSet pod by index. Kubernetes restarts it automatically. Index 0 is typically the primary; indices 1 and 2 are secondaries.

**Network delay** — executes `tc qdisc add dev eth0 root netem delay Xms Yms` inside the target pod container. Affects all traffic on the pod's virtual network interface. Send `delay_ms=0` to clear.

**Request drop** — executes `tc qdisc add dev eth0 root netem loss X%` across all pods in a replica set. Simulates packet loss at the network layer.

### Pre-defined scenarios

| Scenario | Action | Measures |
|---|---|---|
| A | Kill secondary (index 1) on target tier | Read staleness under degraded replica set |
| B | Apply 500ms delay on primary (index 0) of strong tier | Write latency inflation under majority writeConcern |
| C | Kill primary (index 0) of strong tier | Failover time and availability gap during re-election |

Each scenario runs a scripted sequence with a 30-second observation window before cleanup.

---

## Kubernetes topology

Five worker nodes with MongoDB pods distributed for fault isolation:

```
worker-1: loghive-mongo-strong-0 (primary)
worker-2: loghive-mongo-strong-1 (secondary) + loghive-api
worker-3: loghive-mongo-strong-2 (secondary)
worker-4: loghive-mongo-eventual-0 (primary) + loghive-ui
worker-5: loghive-mongo-eventual-1 (secondary) + loghive-injector
          loghive-mongo-eventual-2 (secondary)
```

Pod anti-affinity is set to `soft` on both StatefulSets, meaning Kubernetes will attempt to spread MongoDB pods across workers but will not block scheduling if a worker is unavailable.

---

## IaaC layer

Terraform manages the full stack in dependency order:

```
kind cluster
    └── loghive namespace
        └── traefik (Helm)
            └── loghive-mongo (Helm)
                ├── loghive-api (Helm)
                │   └── loghive-ui (Helm)
                ├── loghive-injector (Helm)
                └── loghive-seeder (Helm, async)
```

The storage class is parameterized (`var.storage_class`, default: `standard` for kind). Changing this variable to `standard-rwo` (GKE) or `gp2` (EKS) is the only Terraform change needed to port the system to a real cloud provider. All Helm charts remain identical.

---

## Portability

The Helm charts and Docker images are environment-agnostic. The Terraform provider block is the only environment-specific layer. Tested targets:

| Environment | Terraform provider | Storage class | Notes |
|---|---|---|---|
| kind (local) | tehcyx/kind | standard | Default |
| GKE | hashicorp/google | standard-rwo | Change provider + storage_class |
| EKS | hashicorp/aws | gp2 | Change provider + storage_class |
| k3s (VPS) | null_resource + remote-exec | local-path | Manual kubeconfig |
