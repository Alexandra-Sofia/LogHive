# Experiments

This document describes the three pre-defined fault scenarios, how to run them, what to measure, and how to collect results for the project report.

---

## Prerequisites

- Loghive cluster running and healthy (`kubectl get pods -n loghive` — all Running)
- Seeder job completed (`kubectl logs -n loghive job/loghive-seeder` shows END summary)
- UI accessible at http://localhost:8080

---

## Baseline measurements

Before running any fault scenario, collect baseline metrics to use as a reference.

```bash
# Log counts per tier
curl -s http://localhost:8080/api/debug/count | python3 -m json.tool

# Baseline write latency (strong tier)
time curl -s -X POST http://localhost:8080/api/insert-logs \
  -H "Content-Type: application/json" \
  -d '{"logSet":"HDFS_NAMESYSTEM","level":"CRITICAL","ts":"2026-01-01T00:00:00Z","sourceIp":"10.0.0.1","destIp":"10.0.0.2","blockId":12345678,"actionType":"replicate"}'

# Baseline write latency (eventual tier)
time curl -s -X POST http://localhost:8080/api/insert-logs \
  -H "Content-Type: application/json" \
  -d '{"logSet":"ACCESS","level":"INFO","ts":"2026-01-01T00:00:00Z","sourceIp":"10.0.0.1","access":{"method":"GET","resource":"/api/v1/logs","status":200}}'

# Baseline staleness (should be near 0ms under no fault)
curl -s "http://localhost:8080/api/analytics/top-upvoted-logs?day=$(date +%Y-%m-%d)&tier=eventual" | python3 -m json.tool
```

Record the baseline write latency and staleness values before proceeding.

---

## Scenario A — Secondary node loss

**Hypothesis**: Killing a secondary node in the eventual replica set increases read staleness as the remaining secondaries fall behind under continued write load.

**Run via UI:**
1. Open http://localhost:8080 and navigate to FAULT CONTROL
2. Select scenario **A**
3. Set target to **eventual**
4. Click **RUN SCENARIO A**
5. Watch the result block for step completion

**Run via API:**
```bash
curl -s -X POST http://localhost:8080/inject/fault/scenario \
  -H "Content-Type: application/json" \
  -d '{"scenario": "A", "target": "eventual"}' | python3 -m json.tool
```

**What to measure during the 30-second observation window:**

```bash
# Poll staleness every 5 seconds during scenario execution
for i in $(seq 1 6); do
  curl -s "http://localhost:8080/api/analytics/top-upvoted-logs?day=$(date +%Y-%m-%d)&tier=eventual" \
    | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['staleness'])"
  sleep 5
done
```

**Expected observations:**
- staleness_ms increases while the secondary is down
- Write operations to the eventual tier continue succeeding (writeConcern: 1 only needs the primary)
- Staleness returns toward baseline after the secondary restarts and catches up

---

## Scenario B — Network delay on strong primary

**Hypothesis**: Injecting 500ms network delay on the strong replica set primary increases write latency proportionally, because majority writeConcern requires acknowledgment from the delayed node.

**Run via UI:**
1. Navigate to FAULT CONTROL
2. Select scenario **B**
3. Set target to **strong**
4. Click **RUN SCENARIO B**

**Run via API:**
```bash
curl -s -X POST http://localhost:8080/inject/fault/scenario \
  -H "Content-Type: application/json" \
  -d '{"scenario": "B", "target": "strong"}' | python3 -m json.tool
```

**What to measure during the observation window:**

```bash
# Measure write latency to the strong tier during delay injection
for i in $(seq 1 6); do
  time curl -s -X POST http://localhost:8080/api/insert-logs \
    -H "Content-Type: application/json" \
    -d '{"logSet":"HDFS_NAMESYSTEM","level":"WARNING","ts":"2026-01-01T00:00:01Z","sourceIp":"10.0.0.1","destIp":"10.0.0.2","blockId":99999999,"actionType":"replicate"}' \
    > /dev/null
  sleep 5
done
```

**Expected observations:**
- Write latency to strong tier increases by approximately 500ms per write
- Write latency to eventual tier is unaffected (different replica set)
- After scenario completes and delay is cleared, strong tier latency returns to baseline

---

## Scenario C — Primary failover

**Hypothesis**: Killing the primary of the strong replica set causes a temporary availability gap while MongoDB conducts a re-election. Write operations during re-election fail or block. The eventual tier is unaffected.

**Run via UI:**
1. Navigate to FAULT CONTROL
2. Select scenario **C**
3. Target is always **strong** (hardcoded — killing the eventual primary is a less interesting experiment)
4. Click **RUN SCENARIO C**

**Run via API:**
```bash
curl -s -X POST http://localhost:8080/inject/fault/scenario \
  -H "Content-Type: application/json" \
  -d '{"scenario": "C", "target": "strong"}' | python3 -m json.tool
```

**What to measure during the observation window:**

```bash
# Attempt writes to the strong tier — record failures and recovery time
for i in $(seq 1 12); do
  RESULT=$(curl -s -o /dev/null -w "%{http_code}" -X POST http://localhost:8080/api/insert-logs \
    -H "Content-Type: application/json" \
    -d '{"logSet":"HDFS_NAMESYSTEM","level":"CRITICAL","ts":"2026-01-01T00:00:02Z","sourceIp":"10.0.0.1","destIp":"10.0.0.2","blockId":11111111,"actionType":"replicate"}')
  echo "$(date +%H:%M:%S) strong write: HTTP $RESULT"
  sleep 2
done
```

```bash
# Simultaneously write to eventual tier — should succeed throughout
for i in $(seq 1 12); do
  RESULT=$(curl -s -o /dev/null -w "%{http_code}" -X POST http://localhost:8080/api/insert-logs \
    -H "Content-Type: application/json" \
    -d '{"logSet":"ACCESS","level":"INFO","ts":"2026-01-01T00:00:02Z","sourceIp":"10.0.0.1","access":{"method":"GET","resource":"/health","status":200}}')
  echo "$(date +%H:%M:%S) eventual write: HTTP $RESULT"
  sleep 2
done
```

Run both loops in parallel (separate terminals) to compare strong vs eventual availability during primary failover.

**Expected observations:**
- Strong tier writes return 500 errors for 5–15 seconds during re-election
- Eventual tier writes succeed throughout with no interruption
- Strong tier recovers automatically once a new primary is elected
- Monitor re-election in k9s or with: `kubectl logs -n loghive loghive-mongo-strong-1 -f`

---

## Collecting results for the report

### Staleness data

The `staleness` block in every read response is the primary data source:

```json
{
  "staleness": {
    "tier": "eventual",
    "served_at": "2026-01-23T15:23:11.492Z",
    "staleness_ms": 1842.7
  }
}
```

Collect a time series by polling the analytics endpoint during each scenario and recording `staleness_ms` values. A simple approach:

```bash
# Save staleness time series to CSV
echo "ts,tier,staleness_ms" > staleness.csv
for i in $(seq 1 30); do
  TS=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  DATA=$(curl -s "http://localhost:8080/api/analytics/top-upvoted-logs?day=$(date +%Y-%m-%d)&tier=eventual")
  MS=$(echo "$DATA" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['staleness'].get('staleness_ms','null'))")
  echo "$TS,eventual,$MS" >> staleness.csv
  sleep 5
done
```

### Write latency data

Use `curl`'s `-w "%{time_total}"` flag to record wall-clock write latency:

```bash
echo "ts,tier,latency_s" > latency.csv
for i in $(seq 1 20); do
  TS=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  LATENCY=$(curl -s -o /dev/null -w "%{time_total}" -X POST http://localhost:8080/api/insert-logs \
    -H "Content-Type: application/json" \
    -d '{"logSet":"HDFS_NAMESYSTEM","level":"WARNING","ts":"2026-01-01T00:00:00Z","sourceIp":"10.0.0.1","destIp":"10.0.0.2","blockId":99999998,"actionType":"replicate"}')
  echo "$TS,strong,$LATENCY" >> latency.csv
  sleep 3
done
```

### Availability data

During Scenario C, record HTTP status codes over time. Count failures and compute availability as:

```
availability = successful_writes / total_write_attempts
```

---

## Interpreting results

| Observation | CAP interpretation |
|---|---|
| Strong tier refuses writes during primary failover | CP system: chooses consistency over availability |
| Eventual tier continues serving during any fault | AP system: chooses availability over consistency |
| Staleness increases on eventual tier under secondary loss | Evidence of consistency violation: reads may return stale data |
| Write latency inflates on strong tier under network delay | Cost of majority writeConcern: latency is proportional to slowest replica |
| Eventual tier write latency unaffected by strong tier fault | Tiers are fully isolated: faults do not propagate across replica sets |

These observations directly support the project's research question: how do tunable consistency levels affect availability and staleness under realistic fault conditions?
