from dataclasses import dataclass

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

from config import MongoConfig


"""
Loghive seeder database context.

Manages connections to both the strong and eventual MongoDB replica sets and
exposes collection handles for each tier.
"""


@dataclass(frozen=True)
class TierCollections:
    """
    Collection handles for a single consistency tier.

    :param logs: Logs collection.
    :param admins: Admins collection.
    :param upvotes: Upvotes collection.
    """

    logs: Collection
    admins: Collection
    upvotes: Collection


@dataclass(frozen=True)
class DatabaseContext:
    """
    Database handles and collections for both consistency tiers.

    :param strong: Collections for the strong replica set.
    :param eventual: Collections for the eventual replica set.
    """

    strong: TierCollections
    eventual: TierCollections


def connect(cfg: MongoConfig) -> DatabaseContext:
    """
    Establish connections to both MongoDB replica sets and return a DatabaseContext.

    :param cfg: MongoConfig with URIs and database name.
    :return: DatabaseContext
    """
    strong_client = MongoClient(cfg.strong_uri, w="majority", readPreference="primary")
    eventual_client = MongoClient(cfg.eventual_uri, w=1, readPreference="secondaryPreferred")

    strong_db: Database = strong_client[cfg.db_name]
    eventual_db: Database = eventual_client[cfg.db_name]

    return DatabaseContext(
        strong=TierCollections(
            logs=strong_db["logs"],
            admins=strong_db["admins"],
            upvotes=strong_db["upvotes"],
        ),
        eventual=TierCollections(
            logs=eventual_db["logs"],
            admins=eventual_db["admins"],
            upvotes=eventual_db["upvotes"],
        ),
    )


def ensure_indexes(ctx: DatabaseContext) -> None:
    """
    Create required indexes on both replica sets.

    :param ctx: DatabaseContext with both tier connections.
    :return: None
    """
    for tier in (ctx.strong, ctx.eventual):
        tier.admins.create_index([("username", 1)], unique=True, name="uniq_username")
        tier.admins.create_index([("email", 1)], name="email")
        tier.upvotes.create_index(
            [("adminId", 1), ("logId", 1)], unique=True, name="uniq_admin_log_vote"
        )
        tier.upvotes.create_index(
            [("usernameUsed", 1), ("logId", 1), ("emailUsed", 1)],
            name="admin_logid_username_used",
        )
        tier.logs.create_index(
            [("day", 1), ("upvoteCount", -1)], name="day_upvotes_desc"
        )
        tier.logs.create_index([("upvoteCount", 1)], name="upvoteCount")
        tier.logs.create_index([("writtenAt", 1)], name="writtenAt")
        tier.logs.create_index([("level", 1)], name="level")

