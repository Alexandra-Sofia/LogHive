# API Reference

All endpoints are accessible via Traefik at `http://localhost:8080`.

Interactive documentation (Swagger UI) is available at:
- `http://localhost:8080/api/docs` — loghive-api
- `http://localhost:8080/inject/docs` — loghive-injector

---

## loghive-api

Base path: `/api`

### Staleness metadata

Every read endpoint returns a `staleness` block alongside the query results:

```json
{
  "results": [...],
  "staleness": {
    "tier": "eventual",
    "served_at": "2026-01-23T15:23:11.492Z",
    "staleness_ms": 1842.7
  }
}
```

`staleness_ms` is the wall-clock delta in milliseconds between the `writtenAt` timestamp on the most recently written document in the result set and the time the replica served the response. Returns `null` when no documents carry a `writtenAt` field.

---

### Health

```
GET /api/health
```

Returns `{"ok": true, "ts": "<ISO timestamp>"}`. Used by Kubernetes liveness and readiness probes.

---

### Write endpoints

#### Insert log

```
POST /api/insert-logs
```

Ingests a single log document. Routes to the strong or eventual replica set based on `level`.

**Routing:**

| level | Replica set |
|---|---|
| CRITICAL | strong |
| WARNING | strong |
| INFO | eventual |
| DEBUG | eventual |

**Request body — ACCESS log:**

```json
{
  "logSet": "ACCESS",
  "level": "INFO",
  "ts": "2026-01-23T15:00:00Z",
  "sourceIp": "10.0.0.1",
  "access": {
    "method": "GET",
    "resource": "/api/v1/logs",
    "status": 200,
    "remoteName": "-",
    "authUser": "-",
    "referrer": "-",
    "userAgent": "curl/8.0"
  }
}
```

**Request body — HDFS_DATAXCEIVER log:**

```json
{
  "logSet": "HDFS_DATAXCEIVER",
  "level": "WARNING",
  "ts": "2026-01-23T15:00:00Z",
  "sourceIp": "10.0.0.1",
  "destIp": "10.0.0.2",
  "blockId": 12345678,
  "sizeBytes": 1048576,
  "actionType": "received"
}
```

**Request body — HDFS_NAMESYSTEM log:**

```json
{
  "logSet": "HDFS_NAMESYSTEM",
  "level": "CRITICAL",
  "ts": "2026-01-23T15:00:00Z",
  "sourceIp": "10.0.0.1",
  "destIp": "10.0.0.2",
  "blockId": 12345678,
  "actionType": "replicate"
}
```

**Response:**

```json
{"id": "<ObjectId>", "tier": "strong"}
```

---

#### Create admin

```
POST /api/create-admin
```

Creates an administrator. Always stored in the strong replica set.

```json
{
  "username": "mellon",
  "email": "mellon@example.com",
  "phone": "+30 210 0000000"
}
```

**Response:** `{"id": "<ObjectId>"}`

---

#### Cast upvote

```
POST /api/cast-upvote
```

```json
{
  "adminId": "<ObjectId hex string>",
  "logId": "<ObjectId hex string>"
}
```

**Response:** `{"ok": true}`

Returns 404 if admin or log not found. Returns 409 on duplicate vote.

---

### Debug

#### Log counts per tier

```
GET /api/debug/count
```

```json
{"strong": 10243, "eventual": 39757}
```

---

### Analytics endpoints

All analytics endpoints accept a `tier` query parameter (`strong` or `eventual`, default: `strong`).

#### Q1 — Logs per action type

```
GET /api/analytics/logs-per-type?start=<ISO>&end=<ISO>&tier=strong&logSet=ACCESS
```

Returns log count grouped by `actionType` within a time range. `logSet` is optional.

#### Q2 — Requests per day

```
GET /api/analytics/requests-per-day?logSet=ACCESS&start=<ISO>&end=<ISO>&tier=eventual
```

Returns request count grouped by day for a specific log set.

#### Q3 — Top 3 request signatures per source IP

```
GET /api/analytics/top3-per-sourceip?day=2026-01-23&tier=strong
```

For each `sourceIp` on the given day, returns the top 3 most frequent request signatures.

#### Q4 — Least used HTTP methods

```
GET /api/analytics/least-http-methods?start=<ISO>&end=<ISO>&tier=eventual
```

Returns the two least used HTTP methods in ACCESS logs.

#### Q5 — Referrers pointing to multiple resources

```
GET /api/analytics/referrers-multi-resource?tier=eventual
```

Returns referrers that appear with more than one distinct resource.

#### Q6 — Blocks replicated and served on the same day

```
GET /api/analytics/blocks-replicated-and-served?day=2026-01-23&tier=strong
```

Returns block IDs that were both replicated (NAMESYSTEM) and served (DATAXCEIVER) on the given day.

#### Q7 — Top upvoted logs

```
GET /api/analytics/top-upvoted-logs?day=2026-01-23&tier=eventual
```

Returns the top 50 upvoted log documents for the given day. Includes staleness metadata.

#### Q8 — Top admins by upvote count

```
GET /api/analytics/top-admins-upvotes?tier=strong
```

Returns the top 50 administrators ranked by `totalUpvotes`.

#### Q9 — Top admins by distinct source IPs voted on

```
GET /api/analytics/top-admins-sourceips?tier=eventual
```

Returns the top 50 administrators by number of distinct `sourceIp` values in their upvotes.

#### Q10 — Logs with multi-username votes per email

```
GET /api/analytics/logs-multi-username-per-email?tier=strong
```

Returns logs that received upvotes from the same email address using multiple usernames. Useful for detecting anomalous voting patterns.

#### Q11 — Block IDs voted on by username

```
GET /api/analytics/blockids-voted?username=mellon&tier=eventual
```

Returns all unique block IDs associated with upvotes cast by the given username.

---

## loghive-injector

Base path: `/inject`

### Health

```
GET /inject/health
```

Returns `{"ok": true}`.

---

### Fault primitives

#### Kill or restart a pod

```
POST /inject/fault/kill-pod
```

```json
{
  "target": "strong",
  "pod_index": 1,
  "action": "kill"
}
```

| Field | Values | Description |
|---|---|---|
| target | strong, eventual | Replica set to target |
| pod_index | 0, 1, 2 | Pod ordinal (0 = primary) |
| action | kill, restart | Both trigger a pod deletion; restart is semantic only |

**Response:** `{"ok": true, "operation": "kill_pod", "detail": "..."}`

---

#### Inject network delay

```
POST /inject/fault/network-delay
```

```json
{
  "target": "eventual",
  "pod_index": 0,
  "delay_ms": 500,
  "jitter_ms": 50
}
```

Send `delay_ms: 0` to clear all existing tc rules on the interface.

---

#### Drop requests

```
POST /inject/fault/drop-requests
```

```json
{
  "target": "eventual",
  "drop_percent": 30
}
```

Applies packet loss across all three pods in the target replica set. Send `drop_percent: 0` to clear.

---

### Scenarios

```
POST /inject/fault/scenario
```

```json
{
  "scenario": "A",
  "target": "eventual"
}
```

| Scenario | Description |
|---|---|
| A | Kill secondary (pod index 1), observe staleness, restart after 30s |
| B | Apply 500ms delay on primary (pod index 0), observe write latency, clear after 30s |
| C | Kill primary (pod index 0) of strong tier, observe failover. Target is ignored — always affects strong. |

**Response:**

```json
{
  "ok": true,
  "operation": "scenario_A",
  "detail": "Pod loghive-mongo-eventual-1 killed. | Waited 30s ... | Pod restarted."
}
```
