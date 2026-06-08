from enum import Enum

from pymongo.collection import Collection

from db import get_eventual_db, get_strong_db


"""
Loghive consistency router.

Routes log documents to the appropriate MongoDB replica set based on log level:

    CRITICAL, WARNING  ->  strong replica set  (writeConcern majority)
    INFO, DEBUG        ->  eventual replica set (writeConcern 1)

The ConsistencyTier enum is the single source of truth for tier names used
across the API, Helm values, and experiment scripts.
"""

STRONG_LOG_LEVELS = {"CRITICAL", "WARNING"}
EVENTUAL_LOG_LEVELS = {"INFO", "DEBUG"}

ALL_LOG_LEVELS = STRONG_LOG_LEVELS | EVENTUAL_LOG_LEVELS


class ConsistencyTier(str, Enum):
    """Consistency tier identifier."""

    STRONG = "strong"
    EVENTUAL = "eventual"


def tier_for_level(level: str) -> ConsistencyTier:
    """
    Resolve the consistency tier for a given log level.

    CRITICAL and WARNING map to strong. INFO and DEBUG map to eventual.

    :param level: Log level string.
    :return: ConsistencyTier
    """
    if level.upper() in STRONG_LOG_LEVELS:
        return ConsistencyTier.STRONG
    return ConsistencyTier.EVENTUAL


def logs_collection(tier: ConsistencyTier) -> Collection:
    """
    Return the logs collection for the given consistency tier.

    :param tier: ConsistencyTier value.
    :return: Collection
    """
    db = get_strong_db() if tier == ConsistencyTier.STRONG else get_eventual_db()
    return db["logs"]


def admins_collection(tier: ConsistencyTier) -> Collection:
    """
    Return the admins collection for the given consistency tier.

    :param tier: ConsistencyTier value.
    :return: Collection
    """
    db = get_strong_db() if tier == ConsistencyTier.STRONG else get_eventual_db()
    return db["admins"]


def upvotes_collection(tier: ConsistencyTier) -> Collection:
    """
    Return the upvotes collection for the given consistency tier.

    :param tier: ConsistencyTier value.
    :return: Collection
    """
    db = get_strong_db() if tier == ConsistencyTier.STRONG else get_eventual_db()
    return db["upvotes"]

