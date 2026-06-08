from datetime import datetime, timezone
from typing import Any, Optional

from bson import ObjectId
from fastapi import FastAPI, HTTPException, Query
from pymongo.errors import DuplicateKeyError

from router import ConsistencyTier, admins_collection, logs_collection, tier_for_level, upvotes_collection
from schemas import AdminCreate, LogCreate, StalenessMetadata, UpvoteCreate


"""
Loghive API.

This FastAPI service exposes endpoints to:
    * ingest logs routed by level to the appropriate consistency tier
    * create administrators
    * cast upvotes
    * run analytics queries (Q1 to Q11)
    * expose staleness metadata on every read response

Consistency routing:
    CRITICAL, WARNING  ->  strong replica set  (writeConcern majority)
    INFO, DEBUG        ->  eventual replica set (writeConcern 1)
"""

app = FastAPI(title="Loghive API", version="1.0.0")

_DEFAULT_TIER = ConsistencyTier.STRONG


def now_utc() -> datetime:
    """
    Return the current UTC datetime.

    :return: datetime
    """
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime) -> datetime:
    """
    Normalize a datetime value to UTC.

    If a naive datetime is provided it is interpreted as UTC.

    :param dt: Datetime value.
    :return: datetime
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def day_str(dt: datetime) -> str:
    """
    Convert a datetime value to an ISO-formatted UTC day string.

    Format example:
        2026-01-23

    :param dt: Datetime value.
    :return: str
    """
    return ensure_utc(dt).date().isoformat()


def oid(value: str) -> ObjectId:
    """
    Parse a string into a MongoDB ObjectId.

    :param value: ObjectId string.
    :return: ObjectId
    """
    try:
        return ObjectId(value)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid ObjectId")


def to_jsonable(value: Any) -> Any:
    """
    Convert a MongoDB object into JSON-serializable form.

    Converts ObjectId to str, datetime to ISO-8601 str, and recurses into
    lists and dicts.

    :param value: Arbitrary value.
    :return: Any
    """
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list):
        return [to_jsonable(v) for v in value]
    if isinstance(value, dict):
        return {k: to_jsonable(v) for k, v in value.items()}
    return value


def compute_staleness(doc: dict, served_at: datetime) -> Optional[float]:
    """
    Compute read staleness in milliseconds for a single document.

    Staleness is the wall-clock delta between when the document was written
    (writtenAt field) and when it was served by this replica.

    :param doc: MongoDB document dict.
    :param served_at: UTC datetime when the document was read.
    :return: Optional[float]
    """
    written_at = doc.get("writtenAt")
    if written_at is None:
        return None
    if written_at.tzinfo is None:
        written_at = written_at.replace(tzinfo=timezone.utc)
    delta = served_at - written_at
    return round(delta.total_seconds() * 1000, 3)


def staleness_for_docs(docs: list[dict], served_at: datetime) -> Optional[float]:
    """
    Compute the maximum staleness across a list of documents.

    Returns None when no document carries a writtenAt field.

    :param docs: List of MongoDB document dicts.
    :param served_at: UTC datetime when the documents were read.
    :return: Optional[float]
    """
    values = [compute_staleness(d, served_at) for d in docs if compute_staleness(d, served_at) is not None]
    return max(values) if values else None


def build_staleness_meta(tier: ConsistencyTier, staleness_ms: Optional[float]) -> dict:
    """
    Build the staleness metadata dict appended to every read response.

    :param tier: ConsistencyTier used to serve the request.
    :param staleness_ms: Computed staleness in milliseconds.
    :return: dict
    """
    return StalenessMetadata(
        tier=tier.value,
        served_at=now_utc(),
        staleness_ms=staleness_ms,
    ).model_dump()


@app.get("/health")
def health() -> dict[str, Any]:
    """
    Healthcheck endpoint.

    :return: dict[str, Any]
    """
    return {"ok": True, "ts": now_utc().isoformat()}


@app.post("/insert-logs")
def insert_log(payload: LogCreate) -> dict[str, str]:
    """
    Ingest a single log document.

    Routes to the strong or eventual replica set based on the log level field.
    Appends writtenAt for downstream staleness tracking.

    :param payload: LogCreate
    :return: dict[str, str]
    """
    tier = tier_for_level(payload.level)
    collection = logs_collection(tier)

    doc = payload.model_dump()
    ts = ensure_utc(payload.ts)
    doc["ts"] = ts
    doc["day"] = day_str(ts)
    doc["upvoteCount"] = 0
    doc["writtenAt"] = now_utc()
    doc["tier"] = tier.value

    if doc.get("logSet") == "ACCESS":
        if payload.access is None:
            raise HTTPException(status_code=400, detail="ACCESS log requires access fields")
        if payload.sourceIp is None:
            raise HTTPException(status_code=400, detail="ACCESS log requires sourceIp")
        doc["access"] = payload.access.model_dump()
        doc["actionType"] = payload.access.method

    result = collection.insert_one(doc)
    return {"id": str(result.inserted_id), "tier": tier.value}


@app.post("/create-admin")
def create_admin(payload: AdminCreate) -> dict[str, str]:
    """
    Create a single administrator document in the strong replica set.

    Administrators are always stored in the strong tier for consistency.

    :param payload: AdminCreate
    :return: dict[str, str]
    """
    collection = admins_collection(ConsistencyTier.STRONG)
    doc = payload.model_dump()
    doc["totalUpvotes"] = 0
    doc["createdAt"] = now_utc()
    result = collection.insert_one(doc)
    return {"id": str(result.inserted_id)}


@app.post("/cast-upvote")
def cast_upvote(payload: UpvoteCreate) -> dict[str, bool]:
    """
    Cast an upvote by an administrator on a log.

    Resolves the log tier to locate the correct replica set, then enforces
    uniqueness, stores denormalized fields, and increments counters.

    :param payload: UpvoteCreate
    :return: dict[str, bool]
    """
    admin_id = oid(payload.adminId)
    log_id = oid(payload.logId)

    strong_admins = admins_collection(ConsistencyTier.STRONG)
    admin = strong_admins.find_one({"_id": admin_id})
    if not admin:
        raise HTTPException(status_code=404, detail="Admin not found")

    log_doc = None
    log_tier = None
    for tier in ConsistencyTier:
        log_doc = logs_collection(tier).find_one({"_id": log_id})
        if log_doc:
            log_tier = tier
            break

    if log_doc is None:
        raise HTTPException(status_code=404, detail="Log not found")

    block_ids: list[int] = []
    if isinstance(log_doc.get("blockId"), int):
        block_ids.append(log_doc["blockId"])

    vote_doc = {
        "adminId": admin_id,
        "logId": log_id,
        "ts": now_utc(),
        "day": log_doc.get("day"),
        "emailUsed": admin.get("email"),
        "usernameUsed": admin.get("username"),
        "sourceIp": log_doc.get("sourceIp"),
        "blockIds": block_ids,
        "logTier": log_tier.value if log_tier else None,
    }

    try:
        upvotes_collection(log_tier).insert_one(vote_doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Duplicate vote for same admin and log")

    logs_collection(log_tier).update_one({"_id": log_id}, {"$inc": {"upvoteCount": 1}})
    strong_admins.update_one({"_id": admin_id}, {"$inc": {"totalUpvotes": 1}})

    return {"ok": True}


@app.get("/debug/count")
def debug_count() -> dict[str, Any]:
    """
    Debug endpoint returning total log counts per tier.

    :return: dict[str, Any]
    """
    return {
        "strong": logs_collection(ConsistencyTier.STRONG).count_documents({}),
        "eventual": logs_collection(ConsistencyTier.EVENTUAL).count_documents({}),
    }


@app.get("/analytics/logs-per-type")
def q1_logs_per_type(
    start: datetime,
    end: datetime,
    logSet: Optional[str] = None,
    tier: ConsistencyTier = _DEFAULT_TIER,
) -> dict[str, Any]:
    """
    Q1: Count logs per action type within a time range, optionally filtered by logSet.

    :param start: Start datetime (inclusive).
    :param end: End datetime (inclusive).
    :param logSet: Optional logSet filter.
    :param tier: Consistency tier to query.
    :return: dict[str, Any]
    """
    start = ensure_utc(start)
    end = ensure_utc(end)
    served_at = now_utc()

    match: dict[str, Any] = {"ts": {"$gte": start, "$lte": end}}
    if logSet:
        match["logSet"] = logSet

    pipeline = [
        {"$match": match},
        {"$group": {"_id": "$actionType", "total": {"$sum": 1}}},
        {"$sort": {"total": -1}},
    ]
    collection = logs_collection(tier)
    results = list(collection.aggregate(pipeline))

    return {
        "results": to_jsonable(results),
        "staleness": build_staleness_meta(tier, None),
    }


@app.get("/analytics/requests-per-day")
def q2_requests_per_day(
    logSet: str,
    start: datetime,
    end: datetime,
    tier: ConsistencyTier = _DEFAULT_TIER,
) -> dict[str, Any]:
    """
    Q2: Count requests per day for a specific logSet within a time range.

    :param logSet: Log set name.
    :param start: Start datetime (inclusive).
    :param end: End datetime (inclusive).
    :param tier: Consistency tier to query.
    :return: dict[str, Any]
    """
    start = ensure_utc(start)
    end = ensure_utc(end)
    served_at = now_utc()

    pipeline = [
        {"$match": {"logSet": logSet, "ts": {"$gte": start, "$lte": end}}},
        {"$group": {"_id": "$day", "total": {"$sum": 1}}},
        {"$sort": {"_id": -1}},
    ]
    results = list(logs_collection(tier).aggregate(pipeline))

    return {
        "results": to_jsonable(results),
        "staleness": build_staleness_meta(tier, None),
    }


@app.get("/analytics/top3-per-sourceip")
def q3_top3_per_sourceip(
    day: str = Query(..., description="YYYY-MM-DD"),
    tier: ConsistencyTier = _DEFAULT_TIER,
) -> dict[str, Any]:
    """
    Q3: For each sourceIp on a given day, return the top 3 most common request signatures.

    :param day: Day string in YYYY-MM-DD format.
    :param tier: Consistency tier to query.
    :return: dict[str, Any]
    """
    served_at = now_utc()
    pipeline = [
        {"$match": {"day": day, "sourceIp": {"$ne": None}}},
        {"$addFields": {
            "sig": {
                "$cond": [
                    {"$eq": ["$logSet", "ACCESS"]},
                    {"$concat": [
                        {"$ifNull": ["$access.method", ""]},
                        " ",
                        {"$ifNull": ["$access.resource", ""]},
                    ]},
                    {"$ifNull": ["$actionType", "UNKNOWN"]},
                ]
            }
        }},
        {"$group": {"_id": {"sourceIp": "$sourceIp", "sig": "$sig"}, "cnt": {"$sum": 1}}},
        {"$sort": {"_id.sourceIp": 1, "cnt": -1, "_id.sig": 1}},
        {"$group": {"_id": "$_id.sourceIp", "top": {"$push": {"sig": "$_id.sig", "cnt": "$cnt"}}}},
        {"$project": {"_id": 0, "sourceIp": "$_id", "top": {"$slice": ["$top", 3]}}},
    ]
    results = list(logs_collection(tier).aggregate(pipeline))

    return {
        "results": to_jsonable(results),
        "staleness": build_staleness_meta(tier, None),
    }


@app.get("/analytics/least-http-methods")
def q4_least_http_methods(
    start: datetime,
    end: datetime,
    tier: ConsistencyTier = _DEFAULT_TIER,
) -> dict[str, Any]:
    """
    Q4: Return the two least used HTTP methods in ACCESS logs within a time range.

    :param start: Start datetime (inclusive).
    :param end: End datetime (inclusive).
    :param tier: Consistency tier to query.
    :return: dict[str, Any]
    """
    start = ensure_utc(start)
    end = ensure_utc(end)

    pipeline = [
        {"$match": {"logSet": "ACCESS", "ts": {"$gte": start, "$lte": end}}},
        {"$group": {"_id": "$access.method", "cnt": {"$sum": 1}}},
        {"$sort": {"cnt": 1}},
        {"$limit": 2},
    ]
    results = list(logs_collection(tier).aggregate(pipeline))

    return {
        "results": to_jsonable(results),
        "staleness": build_staleness_meta(tier, None),
    }


@app.get("/analytics/referrers-multi-resource")
def q5_referrers_multi_resource(
    tier: ConsistencyTier = _DEFAULT_TIER,
) -> dict[str, Any]:
    """
    Q5: Find referrers that point to more than one distinct resource.

    :param tier: Consistency tier to query.
    :return: dict[str, Any]
    """
    pipeline = [
        {"$match": {"logSet": "ACCESS", "access.referrer": {"$nin": [None, "-", ""]}}},
        {"$group": {"_id": "$access.referrer", "resources": {"$addToSet": "$access.resource"}}},
        {"$project": {"resources": 1, "resourceCount": {"$size": "$resources"}}},
        {"$match": {"resourceCount": {"$gt": 1}}},
        {"$sort": {"resourceCount": -1}},
    ]
    results = list(logs_collection(tier).aggregate(pipeline))

    return {
        "results": to_jsonable(results),
        "staleness": build_staleness_meta(tier, None),
    }


@app.get("/analytics/blocks-replicated-and-served")
def q6_blocks_replicated_and_served(
    day: str = Query(..., description="YYYY-MM-DD"),
    tier: ConsistencyTier = _DEFAULT_TIER,
) -> dict[str, Any]:
    """
    Q6: Return blocks that were both replicated and served on a given day.

    :param day: Day string in YYYY-MM-DD format.
    :param tier: Consistency tier to query.
    :return: dict[str, Any]
    """
    pipeline = [
        {"$match": {
            "logSet": {"$in": ["HDFS_NAMESYSTEM", "HDFS_DATAXCEIVER"]},
            "actionType": {"$in": ["replicate", "served"]},
            "blockId": {"$ne": None},
        }},
        {"$group": {
            "_id": {"day": "$day", "blockId": "$blockId"},
            "hasReplicate": {"$max": {"$cond": [{"$eq": ["$actionType", "replicate"]}, 1, 0]}},
            "hasServed": {"$max": {"$cond": [{"$eq": ["$actionType", "served"]}, 1, 0]}},
        }},
        {"$match": {"hasReplicate": 1, "hasServed": 1}},
        {"$project": {"_id": 0, "day": "$_id.day", "blockId": "$_id.blockId"}},
        {"$sort": {"day": -1}},
    ]
    results = list(logs_collection(tier).aggregate(pipeline))

    return {
        "results": to_jsonable(results),
        "staleness": build_staleness_meta(tier, None),
    }


@app.get("/analytics/top-upvoted-logs")
def q7_top_upvoted_logs(
    day: str = Query(..., description="YYYY-MM-DD"),
    tier: ConsistencyTier = _DEFAULT_TIER,
) -> dict[str, Any]:
    """
    Q7: Return the top 50 upvoted logs for a given day.

    :param day: Day string in YYYY-MM-DD format.
    :param tier: Consistency tier to query.
    :return: dict[str, Any]
    """
    served_at = now_utc()
    docs = list(logs_collection(tier).find({"day": day}).sort("upvoteCount", -1).limit(50))

    return {
        "results": to_jsonable(docs),
        "staleness": build_staleness_meta(tier, staleness_for_docs(docs, served_at)),
    }


@app.get("/analytics/top-admins-upvotes")
def q8_top_admins_upvotes(
    tier: ConsistencyTier = ConsistencyTier.STRONG,
) -> dict[str, Any]:
    """
    Q8: Return the top 50 administrators by totalUpvotes.

    :param tier: Consistency tier to query.
    :return: dict[str, Any]
    """
    served_at = now_utc()
    docs = list(
        admins_collection(tier).find(
            {},
            {"username": 1, "email": 1, "phone": 1, "totalUpvotes": 1},
        ).sort("totalUpvotes", -1).limit(50)
    )

    return {
        "results": to_jsonable(docs),
        "staleness": build_staleness_meta(tier, staleness_for_docs(docs, served_at)),
    }


@app.get("/analytics/top-admins-sourceips")
def q9_top_admins_sourceips(
    tier: ConsistencyTier = _DEFAULT_TIER,
) -> dict[str, Any]:
    """
    Q9: Return the top 50 administrators by number of distinct sourceIp values they voted on.

    :param tier: Consistency tier to query.
    :return: dict[str, Any]
    """
    served_at = now_utc()
    pipeline = [
        {"$match": {"sourceIp": {"$ne": None}}},
        {"$group": {"_id": "$adminId", "ips": {"$addToSet": "$sourceIp"}}},
        {"$project": {"ipCount": {"$size": "$ips"}}},
        {"$sort": {"ipCount": -1}},
        {"$limit": 50},
        {"$lookup": {"from": "admins", "localField": "_id", "foreignField": "_id", "as": "admin"}},
        {"$unwind": "$admin"},
        {"$project": {
            "adminId": {"$toString": "$_id"},
            "username": "$admin.username",
            "email": "$admin.email",
            "ipCount": 1,
        }},
    ]
    results = list(upvotes_collection(tier).aggregate(pipeline))

    return {
        "results": to_jsonable(results),
        "staleness": build_staleness_meta(tier, None),
    }


@app.get("/analytics/logs-multi-username-per-email")
def q10_logs_multi_username_per_email(
    tier: ConsistencyTier = _DEFAULT_TIER,
) -> dict[str, Any]:
    """
    Q10: Return logs that received upvotes from the same email using multiple usernames.

    :param tier: Consistency tier to query.
    :return: dict[str, Any]
    """
    pipeline = [
        {"$group": {
            "_id": {"email": "$emailUsed", "logId": "$logId"},
            "usernames": {"$addToSet": "$usernameUsed"},
        }},
        {"$match": {"$expr": {"$gt": [{"$size": "$usernames"}, 1]}}},
        {"$lookup": {
            "from": "logs",
            "localField": "_id.logId",
            "foreignField": "_id",
            "as": "logDetails",
        }},
        {"$unwind": "$logDetails"},
        {"$project": {
            "_id": 0,
            "flaggedEmail": "$_id.email",
            "logId": {"$toString": "$_id.logId"},
            "usernamesUsed": "$usernames",
            "logContent": "$logDetails",
        }},
    ]
    results = list(upvotes_collection(tier).aggregate(pipeline))

    return {
        "results": to_jsonable(results),
        "staleness": build_staleness_meta(tier, None),
    }


@app.get("/analytics/blockids-voted")
def q11_blockids_voted(
    username: str,
    tier: ConsistencyTier = _DEFAULT_TIER,
) -> dict[str, Any]:
    """
    Q11: Return all unique blockIds voted on by a specific username.

    :param username: Username used in upvotes.
    :param tier: Consistency tier to query.
    :return: dict[str, Any]
    """
    pipeline = [
        {"$match": {"usernameUsed": username}},
        {"$unwind": "$blockIds"},
        {"$group": {"_id": "$blockIds"}},
        {"$sort": {"_id": 1}},
        {"$project": {"_id": 0, "blockId": "$_id"}},
    ]
    results = list(upvotes_collection(tier).aggregate(pipeline))

    return {
        "results": to_jsonable(results),
        "staleness": build_staleness_meta(tier, None),
    }

