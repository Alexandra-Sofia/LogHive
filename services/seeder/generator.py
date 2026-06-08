import random
from datetime import datetime, timedelta, timezone
from typing import Optional

from faker import Faker


"""
Loghive synthetic log generator.

Generates realistic log documents across all three log sets:

    ACCESS          -- HTTP access logs with method, resource, status, referrer
    HDFS_DATAXCEIVER -- HDFS block transfer events (receiving, received, served)
    HDFS_NAMESYSTEM  -- HDFS block management events (replicate, update)

Log level determines consistency tier routing:

    CRITICAL, WARNING  ->  strong replica set
    INFO, DEBUG        ->  eventual replica set

Level distribution is intentionally skewed: most logs are INFO/DEBUG so the
eventual replica set receives significantly higher write volume, which makes
the consistency comparison more interesting under load.
"""

_LOG_SET_WEIGHTS = [
    ("ACCESS", 0.50),
    ("HDFS_DATAXCEIVER", 0.30),
    ("HDFS_NAMESYSTEM", 0.20),
]

_LEVEL_WEIGHTS_BY_LOGSET = {
    "ACCESS": [
        ("INFO", 0.55),
        ("DEBUG", 0.25),
        ("WARNING", 0.15),
        ("CRITICAL", 0.05),
    ],
    "HDFS_DATAXCEIVER": [
        ("INFO", 0.60),
        ("DEBUG", 0.20),
        ("WARNING", 0.15),
        ("CRITICAL", 0.05),
    ],
    "HDFS_NAMESYSTEM": [
        ("INFO", 0.50),
        ("DEBUG", 0.25),
        ("WARNING", 0.20),
        ("CRITICAL", 0.05),
    ],
}

_HTTP_METHODS = ["GET", "POST", "PUT", "DELETE", "HEAD", "OPTIONS", "PATCH"]
_METHOD_WEIGHTS = [0.55, 0.20, 0.10, 0.07, 0.04, 0.02, 0.02]

_RESOURCES = [
    "/api/v1/logs",
    "/api/v1/admins",
    "/api/v1/upvotes",
    "/health",
    "/metrics",
    "/api/v1/analytics/logs-per-type",
    "/api/v1/analytics/requests-per-day",
    "/static/app.js",
    "/static/app.css",
    "/favicon.ico",
]

_STATUS_WEIGHTS = {
    "GET": [(200, 0.75), (304, 0.10), (404, 0.10), (500, 0.05)],
    "POST": [(201, 0.70), (400, 0.15), (409, 0.10), (500, 0.05)],
    "PUT": [(200, 0.70), (400, 0.15), (404, 0.10), (500, 0.05)],
    "DELETE": [(204, 0.70), (404, 0.20), (500, 0.10)],
    "HEAD": [(200, 0.80), (404, 0.15), (500, 0.05)],
    "OPTIONS": [(200, 0.95), (500, 0.05)],
    "PATCH": [(200, 0.70), (400, 0.20), (500, 0.10)],
}

_DATAX_ACTIONS = [("receiving", 0.35), ("received", 0.35), ("served", 0.30)]
_NAMESYS_ACTIONS = [("replicate", 0.60), ("update", 0.40)]

_DATE_RANGE_DAYS = 30
_BLOCK_ID_RANGE = (10_000_000, 99_999_999)


def _weighted_choice(choices: list[tuple]) -> str:
    """
    Select a value from a weighted list of (value, weight) tuples.

    :param choices: List of (value, weight) tuples.
    :return: str
    """
    values, weights = zip(*choices)
    return random.choices(values, weights=weights, k=1)[0]


def _random_ts(fake: Faker) -> datetime:
    """
    Generate a random UTC timestamp within the last N days.

    :param fake: Faker instance.
    :return: datetime
    """
    base = datetime.now(timezone.utc)
    offset = timedelta(
        days=random.randint(0, _DATE_RANGE_DAYS),
        hours=random.randint(0, 23),
        minutes=random.randint(0, 59),
        seconds=random.randint(0, 59),
    )
    return base - offset


def _random_ip(fake: Faker) -> str:
    """
    Generate a random IPv4 address.

    :param fake: Faker instance.
    :return: str
    """
    return fake.ipv4()


def _random_block_id() -> int:
    """
    Generate a random HDFS block identifier.

    :return: int
    """
    return random.randint(*_BLOCK_ID_RANGE)


def _build_access_doc(fake: Faker, ts: datetime, level: str) -> dict:
    """
    Build a synthetic ACCESS log document.

    :param fake: Faker instance.
    :param ts: Log timestamp.
    :param level: Log level string.
    :return: dict
    """
    method = _weighted_choice(list(zip(_HTTP_METHODS, _METHOD_WEIGHTS)))
    resource = random.choice(_RESOURCES)
    status_choices = _STATUS_WEIGHTS.get(method, [(200, 1.0)])
    status = _weighted_choice(status_choices)
    referrer = random.choice(["-", fake.url(), fake.url(), "-", "-"])
    user_agent = fake.user_agent()

    return {
        "logSet": "ACCESS",
        "level": level,
        "ts": ts,
        "day": ts.date().isoformat(),
        "sourceIp": _random_ip(fake),
        "destIp": None,
        "blockId": None,
        "sizeBytes": None,
        "actionType": method,
        "access": {
            "remoteName": fake.user_name(),
            "authUser": random.choice(["-", fake.user_name()]),
            "method": method,
            "resource": resource,
            "status": status,
            "referrer": referrer,
            "userAgent": user_agent,
        },
        "upvoteCount": 0,
        "writtenAt": datetime.now(timezone.utc),
        "tier": "strong" if level in ("CRITICAL", "WARNING") else "eventual",
    }


def _build_datax_doc(fake: Faker, ts: datetime, level: str) -> dict:
    """
    Build a synthetic HDFS_DATAXCEIVER log document.

    :param fake: Faker instance.
    :param ts: Log timestamp.
    :param level: Log level string.
    :return: dict
    """
    action = _weighted_choice(_DATAX_ACTIONS)
    size = random.randint(512, 134_217_728) if action in ("received", "served") else None

    return {
        "logSet": "HDFS_DATAXCEIVER",
        "level": level,
        "ts": ts,
        "day": ts.date().isoformat(),
        "sourceIp": _random_ip(fake),
        "destIp": _random_ip(fake),
        "blockId": _random_block_id(),
        "sizeBytes": size,
        "actionType": action,
        "upvoteCount": 0,
        "writtenAt": datetime.now(timezone.utc),
        "tier": "strong" if level in ("CRITICAL", "WARNING") else "eventual",
    }


def _build_namesys_doc(fake: Faker, ts: datetime, level: str) -> dict:
    """
    Build a synthetic HDFS_NAMESYSTEM log document.

    :param fake: Faker instance.
    :param ts: Log timestamp.
    :param level: Log level string.
    :return: dict
    """
    action = _weighted_choice(_NAMESYS_ACTIONS)

    source_ip: Optional[str] = None
    dest_ip: Optional[str] = None

    if action == "replicate":
        source_ip = _random_ip(fake)
        dest_ip = _random_ip(fake)
    else:
        dest_ip = _random_ip(fake)

    return {
        "logSet": "HDFS_NAMESYSTEM",
        "level": level,
        "ts": ts,
        "day": ts.date().isoformat(),
        "sourceIp": source_ip,
        "destIp": dest_ip,
        "blockId": _random_block_id(),
        "sizeBytes": None,
        "actionType": action,
        "upvoteCount": 0,
        "writtenAt": datetime.now(timezone.utc),
        "tier": "strong" if level in ("CRITICAL", "WARNING") else "eventual",
    }


_BUILDERS = {
    "ACCESS": _build_access_doc,
    "HDFS_DATAXCEIVER": _build_datax_doc,
    "HDFS_NAMESYSTEM": _build_namesys_doc,
}


def generate_log(fake: Faker) -> dict:
    """
    Generate a single synthetic log document.

    Randomly selects a log set and level according to configured weights,
    then delegates to the appropriate builder.

    :param fake: Faker instance.
    :return: dict
    """
    log_set = _weighted_choice(_LOG_SET_WEIGHTS)
    level = _weighted_choice(_LEVEL_WEIGHTS_BY_LOGSET[log_set])
    ts = _random_ts(fake)
    return _BUILDERS[log_set](fake, ts, level)


def is_strong_tier(doc: dict) -> bool:
    """
    Return True if a log document belongs to the strong consistency tier.

    :param doc: Log document dict.
    :return: bool
    """
    return doc.get("tier") == "strong"

