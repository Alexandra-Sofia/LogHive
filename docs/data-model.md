# Data Model

Loghive uses two MongoDB databases — one per replica set — each with three collections: `logs`, `admins`, and `upvotes`. Both databases use the same schema; the only difference is which consistency tier they live on.

---

## Routing rules

| log.level | Replica set | MongoDB URI |
|---|---|---|
| CRITICAL | strong | rs-strong |
| WARNING | strong | rs-strong |
| INFO | eventual | rs-eventual |
| DEBUG | eventual | rs-eventual |

Routing is determined at write time by `loghive-api/router.py`. The routing decision is recorded in the `tier` field of every document.

---

## logs collection

All three log types share a base structure with type-specific fields.

### Base fields (all log types)

| Field | Type | Description |
|---|---|---|
| `_id` | ObjectId | MongoDB document ID |
| `logSet` | string | ACCESS, HDFS_DATAXCEIVER, or HDFS_NAMESYSTEM |
| `level` | string | CRITICAL, WARNING, INFO, or DEBUG |
| `ts` | datetime | Event timestamp (UTC) |
| `day` | string | YYYY-MM-DD derived from ts, used for day-scoped queries |
| `sourceIp` | string or null | Source IP address |
| `destIp` | string or null | Destination IP address |
| `blockId` | int or null | HDFS block identifier |
| `sizeBytes` | int or null | Transfer size in bytes |
| `actionType` | string | Log-set-specific action (see below) |
| `upvoteCount` | int | Denormalized upvote count, incremented on each vote |
| `writtenAt` | datetime | UTC wall-clock time when the document was inserted |
| `tier` | string | strong or eventual — the replica set that received this document |

### ACCESS-specific fields

| Field | Type | Description |
|---|---|---|
| `access.remoteName` | string | Remote hostname or `-` |
| `access.authUser` | string | Authenticated user or `-` |
| `access.method` | string | HTTP method (GET, POST, PUT, DELETE, HEAD, OPTIONS, PATCH) |
| `access.resource` | string | Requested resource path |
| `access.status` | int | HTTP response status code |
| `access.referrer` | string | Referrer header or `-` |
| `access.userAgent` | string | User-Agent header |

ACCESS `actionType` equals `access.method`.

ACCESS logs must not include `blockId` or `destIp`.

### HDFS_DATAXCEIVER-specific fields

`actionType`: receiving, received, or served.

`sourceIp`, `destIp`, and `blockId` are required. `sizeBytes` is populated for received and served events.

### HDFS_NAMESYSTEM-specific fields

`actionType`: replicate or update.

For replicate: `sourceIp`, `destIp`, and `blockId` required. `sizeBytes` must be null.

For update: `destIp` and `blockId` required. `sourceIp` must be null.

### Example document (HDFS_DATAXCEIVER)

```json
{
  "_id": "ObjectId('...')",
  "logSet": "HDFS_DATAXCEIVER",
  "level": "INFO",
  "ts": "2026-01-23T15:23:11.000Z",
  "day": "2026-01-23",
  "sourceIp": "10.0.0.1",
  "destIp": "10.0.0.2",
  "blockId": 52834719,
  "sizeBytes": 67108864,
  "actionType": "received",
  "upvoteCount": 3,
  "writtenAt": "2026-01-23T15:23:11.492Z",
  "tier": "eventual"
}
```

---

## admins collection

Administrators are inserted into both replica sets at seeding time so upvote resolution works regardless of which tier the referenced log lives on.

| Field | Type | Description |
|---|---|---|
| `_id` | ObjectId | MongoDB document ID |
| `username` | string | Unique username |
| `email` | string | Unique email address |
| `phone` | string | Phone number |
| `totalUpvotes` | int | Denormalized total upvote count, incremented on each vote |
| `createdAt` | datetime | UTC creation timestamp |

---

## upvotes collection

Upvote documents are stored in the same replica set as the log they reference. They carry denormalized fields from both the admin and the log to avoid cross-tier joins in analytics queries.

| Field | Type | Description |
|---|---|---|
| `_id` | ObjectId | MongoDB document ID |
| `adminId` | ObjectId | Reference to the admin who cast the vote |
| `logId` | ObjectId | Reference to the log that was upvoted |
| `ts` | datetime | UTC timestamp of the vote |
| `day` | string | YYYY-MM-DD copied from the log document |
| `emailUsed` | string | Admin email at vote time (denormalized) |
| `usernameUsed` | string | Admin username at vote time (denormalized) |
| `sourceIp` | string or null | sourceIp copied from the log document |
| `blockIds` | array of int | blockId from the log document, wrapped in an array |
| `logTier` | string | strong or eventual — which tier the log lives on |

---

## Indexes

Both replica sets carry the same index set.

### logs

| Index | Fields | Notes |
|---|---|---|
| day_upvotes_desc | day ASC, upvoteCount DESC | Powers Q7 (top upvoted logs per day) |
| upvoteCount | upvoteCount ASC | General upvote sorting |
| writtenAt | writtenAt ASC | Staleness queries and time-range scans |
| level | level ASC | Tier routing verification and level-filtered queries |

### admins

| Index | Fields | Notes |
|---|---|---|
| uniq_username | username ASC | Unique constraint |
| email | email ASC | Email lookup |

### upvotes

| Index | Fields | Notes |
|---|---|---|
| uniq_admin_log_vote | adminId ASC, logId ASC | Unique constraint — prevents duplicate votes |
| admin_logid_username_used | usernameUsed ASC, logId ASC, emailUsed ASC | Powers Q10 (multi-username detection) |

---

## Seeder configuration

The seeder generates synthetic data with the following default distribution:

| Parameter | Default | Description |
|---|---|---|
| N_LOGS | 50000 | Total log documents across both tiers |
| N_ADMINS | 500 | Administrator documents |
| EXTRA_VOTE_FRAC | 0.20 | Fraction of logs receiving extra upvotes |
| ADMIN_CAP | 200 | Maximum upvotes per admin |
| SEED | 42 | Random seed for reproducibility |
| MODE | fail | fail aborts if data exists; topup adds to existing |
| BATCH_SIZE | 5000 | Insert batch size |

Log level distribution per log set (determines tier split):

| Log set | INFO | DEBUG | WARNING | CRITICAL |
|---|---|---|---|---|
| ACCESS | 55% | 25% | 15% | 5% |
| HDFS_DATAXCEIVER | 60% | 20% | 15% | 5% |
| HDFS_NAMESYSTEM | 50% | 25% | 20% | 5% |

Combined, approximately 80% of generated logs land in the eventual tier and 20% in the strong tier.
